import base64
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .grievance import api as grievance_api
from . import bhashini, config, dialog_api, postprocess, readback as rb, reqlog, retrieval, sarvam, schemes, shield, speech, vachak_api

app = FastAPI(title="Seva Sakhi")
app.include_router(dialog_api.router)
app.include_router(grievance_api.router)
app.include_router(vachak_api.router)
STATIC = Path(__file__).resolve().parent.parent / "static"

CONF_MIN_COVERAGE = 0.6  # share of query words found in top chunk to call the match strong (tune with real data)
SYSTEM = ("तुम्ही सेवा सखी आहात. फक्त दिलेल्या संदर्भ मजकुरावरून, सोप्या मराठीत, २ वाक्यांत उत्तर द्या. "
          "संदर्भात उत्तर नसेल तर नेमके हेच म्हणा: " + config.NOT_FOUND_MR)


STATIC.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _page(name: str):
    f = STATIC / name
    if f.is_file():
        return FileResponse(f)
    return JSONResponse({"detail": f"{name} not found"}, status_code=404)


@app.get("/")
def index():
    return _page("index.html")


@app.get("/app")
def app_page():
    return _page("app.html")


@app.get("/grievance")
def grievance_page():
    return _page("grievance.html")


@app.get("/vachak")
def vachak_page():
    return _page("vachak.html")


@app.get("/officer")
def officer_page():
    return _page("officer.html")


@app.get("/api/health")
def health():
    idx = retrieval.get_index()
    return {"status": "ok", "mock_mode": config.mock_mode(), "llm": config.use_llm(),
            "chunks": idx.N, "schemes": [x["id"] for x in schemes.list_schemes()], "sarvam_key_present": bool(config.api_key()),
            "bhashini_keys_present": bhashini.configured(), "providers": speech.status()}


DEFAULT_SCHEME = "ladki_bahin"


def _scheme_or_404(scheme_id: str) -> str:
    try:
        schemes.get_pack(scheme_id)
    except KeyError:
        raise HTTPException(404, f"unknown scheme: {scheme_id}")
    return scheme_id


@app.get("/api/schemes")
def api_schemes():
    return schemes.list_schemes()


def _confidence(q: str, chunk) -> str:
    """'high' when most query words are covered by the top chunk (same coverage idea retrieval uses to gate)."""
    qw = set(retrieval.words(q))
    if not qw:
        return "low"
    ctoks = set(chunk.tokens)
    hit = sum(1 for w in qw if retrieval._word_hit(w, ctoks))
    return "high" if hit / len(qw) >= CONF_MIN_COVERAGE else "low"


def answer_question(q: str, scheme: str = DEFAULT_SCHEME) -> dict:
    hits = schemes.search(scheme, q, k=3)
    if not hits:
        return {"found": False, "answer": config.NOT_FOUND_MR, "source": None, "chunk_id": None, "checklist": [],
                "confidence": "low"}
    _, top = hits[0]
    answer = top.text
    if top.checklist:  # keep only the intro sentence in spoken answer; list goes to checklist
        answer = "\n".join(ln for ln in top.text.splitlines() if not ln.startswith("- ")).strip()
    if config.use_llm():
        try:
            answer = sarvam.chat(SYSTEM, f"संदर्भ:\n{top.text}\n\nप्रश्न: {q}")
        except sarvam.SarvamError:
            pass  # fall back to extractive answer
    return {"found": True, "answer": answer, "source": top.source, "chunk_id": top.id,
            "checklist": top.checklist, "confidence": _confidence(q, top)}


@app.post("/api/ask")
async def ask(text: str | None = Form(None), audio: UploadFile | None = File(None),
              scheme: str = Form(DEFAULT_SCHEME), alt: str | None = Form(None)):
    _scheme_or_404(scheme)
    transcript = (text or "").strip()
    used_audio = False
    provider = speech.active()
    if not transcript and audio is not None:
        data = await audio.read()  # held in memory only; never written to disk
        used_audio = True
        try:
            transcript, provider = speech.speech_to_text(data, audio.filename or "audio.webm",
                                                         audio.content_type or "audio/webm")
        except speech.SpeechError as e:
            if not (alt or "").strip():
                raise HTTPException(502, str(e))
            transcript = ""
        finally:
            del data
        transcript = transcript or (alt or "").strip()  # the browser's own text, when the server heard nothing
        transcript, _changes = postprocess.correct_transcript(transcript)  # glossary fix-ups; nothing is logged
    if not transcript:
        msg = ("(MOCK) कृपया प्रश्न टाईप करा." if config.mock_mode() and used_audio
               else "कृपया प्रश्न बोला किंवा टाईप करा.")
        reqlog.log_event("/api/ask", found=None, empty=True, used_audio=used_audio)
        return {"transcript": "", "found": False, "answer": msg, "source": None, "chunk_id": None,
                "checklist": [], "audio_b64": None, "mock": config.mock_mode(), "confidence": "low",
                "provider": provider}
    res = answer_question(transcript, scheme)
    audio_b64 = None
    try:
        wav, tts_provider = speech.text_to_speech(res["answer"])
        audio_b64 = base64.b64encode(wav).decode() if wav else None
    except speech.SpeechError:
        tts_provider = "none"  # text reply still works
    reqlog.log_event("/api/ask", text=transcript, found=res["found"], chunk_id=res["chunk_id"],
                     used_audio=used_audio)
    return {"transcript": transcript, **res, "audio_b64": audio_b64, "mock": config.mock_mode(),
            "provider": provider if used_audio else tts_provider}


@app.post("/api/validate")
def validate(form: dict = Body(...), scheme: str = DEFAULT_SCHEME):
    _scheme_or_404(scheme)
    flags = schemes.validate_form(scheme, form)
    reqlog.log_event("/api/validate", flags=[f["rule_id"] for f in flags])
    return {"ok": not any(f["severity"] == "high" for f in flags), "flags": flags}


@app.post("/api/readback")
def readback(payload: dict = Body(...)):
    try:
        words = rb.readback(payload.get("kind", "auto"), payload.get("value", ""))
    except ValueError as e:
        raise HTTPException(422, str(e))
    audio_b64 = None
    try:
        wav, _ = speech.text_to_speech(words)
        audio_b64 = base64.b64encode(wav).decode() if wav else None
    except speech.SpeechError:
        pass
    reqlog.log_event("/api/readback", kind=payload.get("kind", "auto"))  # value deliberately not logged
    return {"words": words, "audio_b64": audio_b64, "mock": config.mock_mode()}


@app.post("/api/speak")
def speak(payload: dict = Body(...)):
    text = str(payload.get("text", "")).strip()
    if not text:
        raise HTTPException(422, "text required")
    audio_b64 = None
    try:
        wav, _ = speech.text_to_speech(text[:2000])
        audio_b64 = base64.b64encode(wav).decode() if wav else None
    except speech.SpeechError:
        pass  # UI falls back to text
    return {"audio_b64": audio_b64, "mock": config.mock_mode()}
