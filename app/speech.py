"""Provider facade. SPEECH_PROVIDER = auto|bhashini|sarvam (default auto).
auto: Bhashini if its keys exist, else Sarvam if its key exists, else mock. On error the other provider is tried.
MOCK_MODE=1 forces mock (no network). SpeechError is raised only if every available provider failed."""
import os

from . import bhashini, config, sarvam


class SpeechError(RuntimeError):
    pass


def _available() -> dict:
    if os.environ.get("MOCK_MODE", "").strip() in ("1", "true", "True"):
        return {"bhashini": False, "sarvam": False}
    return {"bhashini": bhashini.configured(), "sarvam": bool(config.api_key())}


def order() -> list[str]:
    """Providers to try, in order (empty list = mock)."""
    pref = os.environ.get("SPEECH_PROVIDER", "auto").strip().lower()
    seq = ["sarvam", "bhashini"] if pref == "sarvam" else ["bhashini", "sarvam"]
    av = _available()
    return [s for s in seq if av[s]]


def active() -> str:
    o = order()
    return o[0] if o else "mock"


def _run(fn: str, *args):
    errs = []
    for name in order():
        mod = bhashini if name == "bhashini" else sarvam
        try:
            return name, getattr(mod, fn)(*args)
        except (bhashini.BhashiniError, sarvam.SarvamError) as e:
            errs.append(f"{name}: {e}")
    if errs:
        raise SpeechError("; ".join(errs))
    return "mock", None


def speech_to_text(audio: bytes, filename: str, content_type: str) -> tuple[str, str]:
    """-> (transcript, provider). Mock gives ('', 'mock')."""
    name, res = _run("speech_to_text", audio, filename, content_type)
    return (res or ""), name


def text_to_speech(text: str) -> tuple[bytes | None, str]:
    name, res = _run("text_to_speech", text)
    return res, name


def status() -> dict:
    return {"stt": active(), "tts": active()}
