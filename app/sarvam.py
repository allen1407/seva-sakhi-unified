"""Sarvam AI wrappers. Endpoints/params per docs.sarvam.ai (checked 2026-10-29):
 - STT  POST https://api.sarvam.ai/speech-to-text   multipart: file, model (saaras:v4), language_code (mr-IN);
        header `api-subscription-key`; response {transcript, language_code}. REST limit ~30 s audio.
 - TTS  POST https://api.sarvam.ai/text-to-speech   JSON: text, language_code, speaker, model (bulbul:v3|v4-flash),
        pace, output_audio_codec; response {audios: [base64 wav]}; max 2500 chars (v3).
 - Chat POST https://api.sarvam.ai/v1/chat/completions  models sarvam-105b / sarvam-105b-conversations;
        headers `api-subscription-key` (+ Authorization: Bearer); OpenAI-style body.
Key is read only from the environment (.env). Nothing is hardcoded or logged.
"""
import base64

import httpx

from . import config

BASE = "https://api.sarvam.ai"
TIMEOUT = 60.0


class SarvamError(RuntimeError):
    pass


def _headers() -> dict:
    k = config.api_key()
    if not k:
        raise SarvamError("SARVAM_API_KEY not set")
    return {"api-subscription-key": k}


def _check(r: httpx.Response) -> dict:
    if r.status_code != 200:
        raise SarvamError(f"Sarvam HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def speech_to_text(audio: bytes, filename: str = "audio.webm", content_type: str = "audio/webm",
                   language_code: str = "mr-IN") -> str:
    if config.mock_mode():
        return ""  # mock mode cannot transcribe; caller asks the user to type
    files = {"file": (filename, audio, content_type)}
    data = {"model": config.env("SARVAM_STT_MODEL", "saaras:v4"), "language_code": language_code}
    r = httpx.post(f"{BASE}/speech-to-text", headers=_headers(), files=files, data=data, timeout=TIMEOUT)
    return _check(r).get("transcript", "").strip()


def text_to_speech(text: str, language_code: str = "mr-IN") -> bytes | None:
    """Returns WAV bytes, or None in mock mode."""
    if config.mock_mode():
        return None
    body = {
        "text": text[:2500],
        "language_code": language_code,
        "model": config.env("SARVAM_TTS_MODEL", "bulbul:v3"),
        "speaker": config.env("SARVAM_TTS_SPEAKER", "shubh"),
        "pace": 0.9,  # slightly slow for elderly listeners
    }
    r = httpx.post(f"{BASE}/text-to-speech", headers=_headers(), json=body, timeout=TIMEOUT)
    audios = _check(r).get("audios") or []
    return base64.b64decode("".join(audios)) if audios else None


def chat(system: str, user: str) -> str:
    """Optional rephrasing. Temperature 0."""
    if config.mock_mode():
        raise SarvamError("chat unavailable in mock mode")
    h = _headers()
    h["Authorization"] = "Bearer " + config.api_key()
    body = {
        "model": config.env("SARVAM_CHAT_MODEL", "sarvam-105b-conversations"),
        "temperature": 0,
        "max_tokens": 400,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    r = httpx.post(f"{BASE}/v1/chat/completions", headers=h, json=body, timeout=TIMEOUT)
    return _check(r)["choices"][0]["message"]["content"].strip()
