"""HTTP surface for the spoken form-filling dialogue. Mount with app.include_router(dialog_api.router)."""
import base64

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile

from . import config, dialog, nlu_mr, reqlog, speech

router = APIRouter(prefix="/api/dialog")

DEFAULT_SCHEME = "ladki_bahin"


def _404():
    return HTTPException(404, "session not found or expired")


def _audio(text: str):
    if not text:
        return None
    try:
        wav, _ = speech.text_to_speech(text[:2000])
        return base64.b64encode(wav).decode() if wav else None
    except Exception:  # TTS must never break the text reply
        return None


def _finish(view: dict, endpoint: str) -> dict:
    out = dict(view)
    out["audio_b64"] = _audio(out.get("say_mr", ""))
    out["mock"] = config.mock_mode()
    # aggregate-only logging: never the heard text, parsed values or collected answers
    reqlog.log_event(endpoint, field=(out.get("field") or {}).get("id"), understood=out.get("understood"),
                     awaiting=out.get("awaiting"), done=out.get("done"),
                     flags=[f.get("rule_id") for f in out.get("flags", [])] if out.get("done") else None)
    return out


@router.post("/start")
def start(payload: dict = Body(default={})):
    from app import schemes
    scheme = (payload or {}).get("scheme") or DEFAULT_SCHEME
    try:
        pack = schemes.get_pack(scheme)
    except Exception:
        pack = None
    if not pack:
        raise HTTPException(404, "unknown scheme")
    sid, d = dialog.create_session(pack)
    out = _finish(d.start(), "/api/dialog/start")
    out["session_id"] = sid
    return out


def choose_transcript(d, heard: str, alt: str) -> str:
    """The server's transcript, unless it makes no sense for this question while the browser's backup does
    (a poor recording can come back as a stray word such as "skip")."""
    alt = (alt or "").strip()
    if not alt or d.done or d.stopped:
        return heard
    if not heard:
        return alt
    if d.stage == "confirm":
        sensible = lambda x: nlu_mr.parse_yesno(x) is not None
    else:
        sensible = lambda x: d._parse(d.field, x) is not None and not nlu_mr.parse_command(x)
    return heard if sensible(heard) or not sensible(alt) else alt


@router.post("/turn")
async def turn(session_id: str = Form(...), text: str | None = Form(None), audio: UploadFile | None = File(None),
               alt: str | None = Form(None)):
    d = dialog.get_session(session_id)
    if d is None:
        raise _404()
    transcript = (text or "").strip()
    if not transcript and audio is not None:
        data = await audio.read()  # memory only, never written to disk
        try:
            transcript, _ = speech.speech_to_text(data, audio.filename or "audio.webm",
                                                  audio.content_type or "audio/webm")
        except speech.SpeechError:
            transcript = ""
        finally:
            del data
        transcript = choose_transcript(d, (transcript or "").strip(), alt or "")
        if not transcript:
            return _finish(d.not_heard(), "/api/dialog/turn")
    elif not transcript:
        return _finish(d.not_heard(), "/api/dialog/turn")
    return _finish(d.turn(transcript), "/api/dialog/turn")


@router.post("/typed")
def typed(payload: dict = Body(...)):
    d = dialog.get_session(str(payload.get("session_id", "")))
    if d is None:
        raise _404()
    return _finish(d.typed(str(payload.get("value", ""))), "/api/dialog/typed")


@router.get("/state")
def state(session_id: str):
    d = dialog.get_session(session_id)
    if d is None:
        raise _404()
    f = d.field
    return {"field": {"id": f["id"], "type": f["type"]} if f and not d.done else None,
            "progress": d._progress(), "awaiting": "confirm" if d.stage == "confirm" else "value",
            "need_typed": d.need_typed, "done": d.done, "stopped": d.stopped}
