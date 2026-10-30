"""Check your speech API keys with one tiny real call per step. Run it yourself, locally:

    python -m tools.check_keys                    # every provider that has keys in .env
    python -m tools.check_keys --provider sarvam  # or bhashini

Steps per provider: TTS of a short Marathi sentence -> STT of that same audio -> (Bhashini only) translate mr->en.
Prints PASS/FAIL, the error class / HTTP status, a one-line fix hint and the latency in ms.
Exit code 0 only if every checked step passed. Keys and headers are never printed (output is also scrubbed of any
configured key value). Real calls: they use a little of your quota.
"""
import argparse
import os
import re
import sys
import time
from dataclasses import dataclass

from app import config  # loads .env on import
from app import bhashini, sarvam

SENTENCE = "नमस्कार, मी सेवा सखी आहे."
_SECRET_ENV = ("SARVAM_API_KEY", "BHASHINI_ULCA_API_KEY", "BHASHINI_INFERENCE_API_KEY", "BHASHINI_USER_ID")


@dataclass
class Result:
    provider: str
    step: str
    ok: bool
    ms: int
    detail: str = ""
    hint: str = ""


def scrub(s: str) -> str:
    for name in _SECRET_ENV:
        v = os.environ.get(name, "").strip()
        if len(v) >= 4:
            s = s.replace(v, "***")
    return s


def classify(provider: str, exc: Exception) -> tuple[str, str]:
    """-> (error description, one-line fix hint). Never includes header values."""
    msg = str(exc)
    m = re.search(r"HTTP (\d{3})", msg)
    status = int(m.group(1)) if m else None
    cls = type(exc).__name__
    desc = f"{cls}" + (f" HTTP {status}" if status else "")
    low = msg.lower()
    if status in (401, 403):
        hint = ("Wrong or expired key" + (": check SARVAM_API_KEY at dashboard.sarvam.ai" if provider == "sarvam"
                else ": check BHASHINI_USER_ID and BHASHINI_ULCA_API_KEY (bhashini.gov.in > My Profile)"))
    elif status == 429 or "quota" in low or "rate" in low:
        hint = "Quota or rate limit reached: wait, or check your plan/credits."
    elif status in (404, 400) and provider == "bhashini":
        hint = "Pipeline id probably wrong for your account: set BHASHINI_PIPELINE_ID (see Pipeline Search in the docs)."
    elif status == 400:
        hint = "Request rejected: check model/speaker/language env overrides (SARVAM_STT_MODEL, SARVAM_TTS_MODEL, SARVAM_TTS_SPEAKER)."
    elif status and status >= 500:
        hint = "Provider-side error: retry later."
    elif "no bhashini" in low and "service" in low:
        hint = "No Marathi service on this pipeline: try another BHASHINI_PIPELINE_ID or use Sarvam."
    elif "ffmpeg" in low:
        hint = "Install ffmpeg or set FFMPEG_PATH (Bhashini needs 16 kHz WAV)."
    elif "not set" in low:
        hint = "Add the key(s) to .env (see .env.example)."
    elif "timeout" in low or "connect" in low or cls.endswith(("Timeout", "ConnectError", "HTTPError")):
        hint = "Network problem: check your internet/proxy and try again."
    else:
        hint = "Unexpected error: see the message above."
    return desc, hint


def _timed(provider: str, step: str, fn):
    t = time.perf_counter()
    try:
        val = fn()
        ms = int((time.perf_counter() - t) * 1000)
        return Result(provider, step, True, ms), val
    except Exception as e:  # noqa: BLE001  (we report every class)
        ms = int((time.perf_counter() - t) * 1000)
        desc, hint = classify(provider, e)
        return Result(provider, step, False, ms, scrub(f"{desc}: {str(e)[:160]}"), hint), None


def check_provider(name: str) -> list[Result]:
    mod = sarvam if name == "sarvam" else bhashini
    results: list[Result] = []
    r, audio = _timed(name, "TTS", lambda: mod.text_to_speech(SENTENCE))
    if r.ok and not audio:
        r.ok, r.detail, r.hint = False, "empty audio returned", "Provider returned no audio: check voice/model settings."
    results.append(r)
    if not r.ok:
        results.append(Result(name, "STT", False, 0, "skipped (needs TTS audio)", "Fix TTS first."))
    else:
        r2, text = _timed(name, "STT", lambda: mod.speech_to_text(audio, "check.wav", "audio/wav"))
        if r2.ok:
            if not (text or "").strip():
                r2.ok, r2.detail, r2.hint = False, "empty transcript", "Audio accepted but nothing recognised: Marathi ASR may be unavailable."
            else:
                r2.detail = f"{len(text.split())} words transcribed"
        results.append(r2)
    if name == "bhashini":
        r3, tr = _timed(name, "TRANSLATE", lambda: bhashini.translate(SENTENCE, "mr", "en"))
        if r3.ok and not (tr or "").strip():
            r3.ok, r3.detail, r3.hint = False, "empty translation", "No mr->en translation service on this pipeline."
        results.append(r3)
    return results


def configured_providers() -> dict[str, bool]:
    return {"bhashini": bhashini.configured(), "sarvam": bool(config.api_key())}


def format_result(r: Result) -> str:
    line = f"[{'PASS' if r.ok else 'FAIL'}] {r.provider:<8} {r.step:<9} {r.ms:>6} ms"
    if r.detail:
        line += f"  {r.detail}"
    if not r.ok and r.hint:
        line += f"\n         fix: {r.hint}"
    return line


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tools.check_keys", description="Verify Bhashini / Sarvam keys with minimal real calls.")
    ap.add_argument("--provider", choices=["bhashini", "sarvam"], help="check only this provider")
    a = ap.parse_args(argv)
    os.environ["MOCK_MODE"] = "0"  # we want real calls
    have = configured_providers()
    names = [a.provider] if a.provider else [n for n in ("bhashini", "sarvam") if have[n]]
    if not names:
        print("No provider keys found in .env (SARVAM_API_KEY or BHASHINI_USER_ID + BHASHINI_ULCA_API_KEY).")
        return 1
    failed = False
    for n in names:
        if not have[n]:
            print(f"[FAIL] {n:<8} CONFIG    keys not set in .env/environment\n         fix: add them to .env (see .env.example)")
            failed = True
            continue
        for r in check_provider(n):
            print(format_result(r))
            failed |= not r.ok
    print("\nAll checks passed." if not failed else "\nSome checks FAILED (see fix lines above).")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
