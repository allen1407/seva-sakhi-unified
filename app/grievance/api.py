"""/api/grievance: transcribe -> (citizen checks the text) -> register -> read the number back. Officer endpoints need OFFICER_KEY."""
import base64
import hmac
import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select

from .. import config, reqlog, schemes, speech
from . import analysis, answers, audio as audio_utils, db, stt
from .errors import fail

router = APIRouter(prefix="/api/grievance", tags=["grievance"])
log = logging.getLogger("grievance")
IST = timezone(timedelta(hours=5, minutes=30))
MIN_SECONDS, MAX_SECONDS, SILENCE_PEAK = 3, 90, 300
MARATHI_DIGITS = ["शून्य", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ"]


def _load(upload: UploadFile) -> audio_utils.PcmAudio:
    data = upload.file.read(8 * 1024 * 1024 + 1)
    if not data:
        raise fail("audio_missing")
    if len(data) > 8 * 1024 * 1024:
        raise fail("audio_too_long")
    return audio_utils.load_audio(data)


def _phone(raw: str) -> str:
    d = re.sub(r"\D", "", raw or "")
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if not re.fullmatch(r"[6-9]\d{9}", d):
        raise fail("invalid_phone", field="phone")
    return d


def view(g: db.Grievance, officer: bool = False) -> dict:
    cat = analysis.CATEGORIES.get(g.category, analysis.CATEGORIES["other"])
    pri = analysis.PRIORITIES.get(g.priority, analysis.PRIORITIES["medium"])
    out = {"grievance_id": g.grievance_id, "submitted_at": g.created_at.isoformat(), "name": g.name, "village": g.village,
           "scheme": g.scheme, "phone_masked": f"+91 XXXXX {g.phone[-5:]}", "transcript": g.transcript,
           "category": {"mr": cat[0], "en": cat[1]}, "department": {"mr": cat[2], "en": cat[3]},
           "priority": {"key": g.priority, "mr": pri[0], "en": pri[1]}, "summary_mr": g.summary_mr, "summary_en": g.summary_en,
           "transcript_english": g.transcript_english, "location": g.location, "duration": g.duration,
           "requested_action": g.requested_action, "analysis_mode": g.analysis_mode, "has_audio": bool(g.audio_data)}
    if officer:
        out["phone"] = g.phone
    return out


@router.post("/transcribe")
def transcribe(audio: UploadFile = File(...)):
    pcm = _load(audio)
    if pcm.duration < MIN_SECONDS:
        raise fail("audio_too_short")
    if pcm.duration > MAX_SECONDS + 5:
        raise fail("audio_too_long")
    if audio_utils.peak_level(pcm) < SILENCE_PEAK:
        raise fail("no_speech")
    text = stt.transcribe(pcm)
    mock = speech.active() == "mock"
    if not text and not mock:
        raise fail("no_speech")
    return {"transcript": text, "mock": mock}


ANSWER_FIELDS = ("name", "phone", "village", "problem", "confirm")


@router.post("/answer")
def answer(field: str = Form(...), text: str = Form(""), audio: UploadFile | None = File(None), alt: str = Form("")):
    """One turn of the spoken conversation. Short answers ("हो") are fine here, unlike a full recording."""
    if field not in ANSWER_FIELDS:
        raise fail("unknown_field")
    heard, mock = " ".join(text.split()), False
    alt = " ".join(alt.split())
    if not heard and audio is not None:
        try:
            pcm = _load(audio)
            if pcm.duration > MAX_SECONDS + 5:
                raise fail("audio_too_long")
            if audio_utils.peak_level(pcm) < SILENCE_PEAK:
                raise fail("no_speech")
            if field == "problem":
                heard = stt.transcribe(pcm)
            elif speech.active() != "mock":
                try:
                    heard = speech.speech_to_text(pcm.to_wav(), "answer.wav", "audio/wav")[0]
                except speech.SpeechError:
                    raise fail("speech_failed", 502)
            mock = speech.active() == "mock"
        except HTTPException:
            if not alt:
                raise
            mock = False
        # the browser's own text is the backup when the recording gave nothing usable
        if alt and not (heard and answers.parse(field, heard)["ok"]) and answers.parse(field, alt)["ok"]:
            heard, mock = alt, False
    return {"heard": heard, "mock": mock, **answers.parse(field, heard)}


@router.post("/register")
def register(name: str = Form(""), phone: str = Form(""), village: str = Form(""), scheme: str = Form(""),
             transcript: str = Form(""), consent: bool = Form(False), audio: UploadFile | None = File(None)):
    name = " ".join(name.split())
    if not 2 <= len(name) <= 80 or any(c.isdigit() for c in name):
        raise fail("invalid_name", field="name")
    number = _phone(phone)
    if not consent:
        raise fail("consent_required", field="consent")
    text = " ".join(transcript.split())
    if not 10 <= len(text) <= 4000:
        raise fail("text_too_short", field="transcript")
    if stt.devanagari_share(text) < 0.5:
        raise fail("not_marathi_text", field="transcript")
    known = {x["id"]: x["name_en"] for x in schemes.list_schemes()}
    recording = _load(audio).to_wav() if audio is not None else None
    try:
        fields, model = analysis.analyse(text, known.get(scheme, ""))
        mode = "ai"
    except analysis.AnalysisError as exc:
        log.warning("Saved for manual review: %s", exc)
        fields, mode = analysis.manual_review(text), "manual-review"
    if scheme in known:  # a grievance filed from scheme help is about that scheme only
        if fields["category"] in analysis.CIVIC:
            raise fail("not_scheme", field="transcript")
        if fields["category"] != "conduct":
            fields["category"] = "schemes"
    g = db.create(dict(name=name, phone=number, village=" ".join(village.split())[:120] or None,
                       scheme=scheme if scheme in known else None, transcript=text, analysis_mode=mode, audio_data=recording, **fields),
                  datetime.now(IST))
    reqlog.log_event("/api/grievance/register", category=g.category, mode=mode)  # no text, name or number
    return view(g)


@router.get("/{gid}/speak")
def readback(gid: str):
    """The grievance number spoken in Marathi words."""
    with db.session() as s:
        if s.scalar(select(db.Grievance.id).where(db.Grievance.grievance_id == gid)) is None:
            raise fail("not_found", 404)
    _, year, num = gid.split("-")
    spoken = lambda v: " ".join(MARATHI_DIGITS[int(c)] for c in v)
    words = f"तुमची तक्रार नोंदवली गेली आहे. तुमचा तक्रार क्रमांक जी आर व्ही, {spoken(year)}, {spoken(num)}. धन्यवाद."
    wav = None
    try:
        wav, _ = speech.text_to_speech(words)
    except speech.SpeechError:
        pass
    return {"words": words, "audio_b64": base64.b64encode(wav).decode() if wav else None}


def _officer(key: str | None) -> None:
    expected = config.env("OFFICER_KEY", "").strip()
    if not expected:
        raise fail("officer_disabled", 503)
    if not key or not hmac.compare_digest(key.encode(), expected.encode()):
        raise fail("unauthorized", 401)


@router.get("/officer/list")
def officer_list(x_officer_key: str | None = Header(default=None)):
    _officer(x_officer_key)
    with db.session() as s:
        rows = s.scalars(select(db.Grievance).order_by(db.Grievance.created_at.desc()).limit(200)).all()
    return [view(g, officer=True) for g in rows]


@router.get("/officer/{gid}/audio")
def officer_audio(gid: str, x_officer_key: str | None = Header(default=None)):
    _officer(x_officer_key)
    with db.session() as s:
        g = s.scalar(select(db.Grievance).where(db.Grievance.grievance_id == gid))
    if g is None or not g.audio_data:
        raise fail("not_found", 404)
    return Response(g.audio_data, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})
