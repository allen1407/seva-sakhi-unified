"""Long-form Marathi transcription for grievances, on top of the app's speech providers.

With Sarvam, the spoken language is detected first so that speech in a non-Devanagari language (for example English) is
rejected rather than silently transliterated. Other providers use the normal speech facade."""
import httpx

from .. import config, sarvam, speech
from .audio import PcmAudio, split_for_asr
from .errors import fail

DEVANAGARI_LANGS = {"mr", "hi", "ne", "sa", "mai", "doi", "kok", "gom", "brx"}


def _sarvam(chunk: PcmAudio, language: str) -> dict:
    try:
        r = httpx.post(f"{sarvam.BASE}/speech-to-text", headers=sarvam._headers(), timeout=sarvam.TIMEOUT,
                       files={"file": ("grievance.wav", chunk.to_wav(), "audio/wav")},
                       data={"model": config.env("SARVAM_STT_MODEL", "saaras:v4"), "language_code": language})
        return sarvam._check(r)
    except (httpx.HTTPError, sarvam.SarvamError):
        raise fail("speech_failed", 502)


def transcribe(audio: PcmAudio) -> str:
    """Returns '' in mock mode (the citizen types instead)."""
    provider = speech.active()
    if provider == "mock":
        return ""
    chunks = split_for_asr(audio)  # the speech APIs accept about 30 s per request
    if provider != "sarvam":
        try:
            parts = [speech.speech_to_text(c.to_wav(), "grievance.wav", "audio/wav")[0] for c in chunks]
        except speech.SpeechError:
            raise fail("speech_failed", 502)
    else:
        first = _sarvam(chunks[0], "unknown")
        code = (first.get("language_code") or "mr-IN").split("-")[0].lower()
        if code not in DEVANAGARI_LANGS:
            raise fail("not_marathi")
        results = [first] if code == "mr" else [_sarvam(chunks[0], "mr-IN")]
        results += [_sarvam(c, "mr-IN") for c in chunks[1:]]
        parts = [r.get("transcript") or "" for r in results]
    return " ".join(p.strip() for p in parts if p.strip())


def devanagari_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(1 for c in letters if "ऀ" <= c <= "ॿ") / len(letters) if letters else 0.0
