"""Bhashini (MeitY / Digital India Bhashini) ASR / TTS / translation via the Dhruva pipeline API.

Sources, checked 2026-10-30 (official docs, bhashini.gitbook.io/bhashini-apis):
 - Config call   https://bhashini.gitbook.io/bhashini-apis/pipeline-config-call
                 (+ /request-payload and /response-payload sub-pages)
   POST https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline
   headers: userID, ulcaApiKey (from "My Profile" on bhashini.gov.in), Content-Type: application/json
   body: {"pipelineTasks":[{"taskType":"asr","config":{"language":{"sourceLanguage":"mr"}}}],
          "pipelineRequestConfig":{"pipelineId":"<id>"}}
   response: pipelineResponseConfig[{taskType, config[{serviceId, modelId, language{sourceLanguage[,targetLanguage]},
             supportedVoices?}]}] and pipelineInferenceAPIEndPoint{callbackUrl, inferenceApiKey{name,value}}.
   Example callbackUrl in docs: https://dhruva-api.bhashini.gov.in/services/inference/pipeline
 - Compute call  https://bhashini.gitbook.io/bhashini-apis/pipeline-compute-call
   POST <callbackUrl>   header: <inferenceApiKey.name> (= "Authorization"): <inferenceApiKey.value>
   asr:  {"pipelineTasks":[{"taskType":"asr","config":{"language":{"sourceLanguage":"mr"},"serviceId":..,
          "audioFormat":"wav","samplingRate":16000}}],"inputData":{"audio":[{"audioContent":"<b64>"}]}}
   translation: config.language{sourceLanguage,targetLanguage}, serviceId; inputData.input[{"source":text}]
   tts:  config.language.sourceLanguage, serviceId, gender ("male"|"female"); inputData.input[{"source":text}]
   response: {"pipelineResponse":[{"taskType":..,"output":[{"source":..,"target":..}],
              "audio":[{"audioContent":"<b64 wav>"}]}]}
   (The fetched doc pages were summarised by a tool, so the exact JSON above was reconstructed from that summary
    plus a community client; field names should be re-checked against the live docs.)

NOT CONFIRMED against a live call (no key available when written; everything here is UNTESTED against real Bhashini):
 - The ASR transcript field: community clients put it in output[0].source; we also accept output[0].target.
 - Whether the default pipelineId below is valid for your account. It is configurable: BHASHINI_PIPELINE_ID
   (the default is the public MeitY pipeline id seen in community examples - UNCONFIRMED; get yours via the
   Pipeline Search call or ULCA).
 - Whether Marathi ASR/TTS services exist for your pipeline (the config call says; we raise a clear error if not).
 - Docs say production use / charging end users requires the paid tier; check terms.
Overrides (all optional): BHASHINI_CONFIG_URL, BHASHINI_CALLBACK_URL, BHASHINI_INFERENCE_API_KEY (if set it wins over
the key returned by the config call), BHASHINI_PIPELINE_ID, BHASHINI_TTS_GENDER, FFMPEG_PATH.
Credentials come only from env (BHASHINI_USER_ID, BHASHINI_ULCA_API_KEY); never logged or returned.
Audio: ASR wants base64 WAV 16 kHz mono. WAV already 16k mono is sent as-is; anything else (webm/opus from
MediaRecorder) is converted with ffmpeg if present (PATH or FFMPEG_PATH), else a clear BhashiniError is raised.
"""
import base64
import io
import os
import shutil
import subprocess
import wave

import httpx

from . import config

CONFIG_URL = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
DEFAULT_PIPELINE_ID = "64392f96daac500b55c543cd"  # UNCONFIRMED, see header
TIMEOUT = 60.0
_cache: dict = {}


class BhashiniError(RuntimeError):
    pass


def user_id() -> str:
    return os.environ.get("BHASHINI_USER_ID", "").strip()


def ulca_key() -> str:
    return os.environ.get("BHASHINI_ULCA_API_KEY", "").strip()


def configured() -> bool:
    return bool(user_id() and ulca_key())


def _check(r: httpx.Response) -> dict:
    if r.status_code != 200:
        raise BhashiniError(f"Bhashini HTTP {r.status_code}: {r.text[:200]}")
    try:
        return r.json()
    except ValueError:
        raise BhashiniError("Bhashini returned non-JSON response")


def _get_config(task: str, src: str, tgt: str | None = None) -> dict:
    """Pipeline config call -> {service_id, callback, auth_name, auth_value, voices}. Cached per process."""
    key = (task, src, tgt)
    if key in _cache:
        return _cache[key]
    if not configured():
        raise BhashiniError("BHASHINI_USER_ID / BHASHINI_ULCA_API_KEY not set")
    lang = {"sourceLanguage": src}
    if tgt:
        lang["targetLanguage"] = tgt
    body = {"pipelineTasks": [{"taskType": task, "config": {"language": lang}}],
            "pipelineRequestConfig": {"pipelineId": (config.env("BHASHINI_PIPELINE_ID", "") or DEFAULT_PIPELINE_ID)}}
    headers = {"userID": user_id(), "ulcaApiKey": ulca_key(), "Content-Type": "application/json"}
    try:
        r = httpx.post((config.env("BHASHINI_CONFIG_URL", "") or CONFIG_URL), headers=headers, json=body, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        raise BhashiniError(f"Bhashini config call failed: {type(e).__name__}")
    j = _check(r)
    svc, voices = None, []
    for t in j.get("pipelineResponseConfig", []):
        if t.get("taskType") != task:
            continue
        for c in t.get("config", []):
            lg = c.get("language", {})
            if lg.get("sourceLanguage") == src and (tgt is None or lg.get("targetLanguage") == tgt):
                svc, voices = c.get("serviceId"), c.get("supportedVoices", [])
                break
    if not svc:
        raise BhashiniError(f"No Bhashini {task} service for {src}{'->' + tgt if tgt else ''} in config response")
    ep = j.get("pipelineInferenceAPIEndPoint", {})
    ik = ep.get("inferenceApiKey", {})
    auth_value = config.env("BHASHINI_INFERENCE_API_KEY", "") or ik.get("value", "")
    callback = config.env("BHASHINI_CALLBACK_URL", "") or ep.get("callbackUrl", "")
    if not auth_value or not callback:
        raise BhashiniError("Bhashini config response lacked callbackUrl / inferenceApiKey")
    out = {"service_id": svc, "callback": callback, "auth_name": ik.get("name") or "Authorization",
           "auth_value": auth_value, "voices": voices}
    _cache[key] = out
    return out


def _compute(cfg: dict, task_config: dict, task: str, input_data: dict) -> dict:
    body = {"pipelineTasks": [{"taskType": task, "config": {**task_config, "serviceId": cfg["service_id"]}}],
            "inputData": input_data}
    try:
        r = httpx.post(cfg["callback"], headers={cfg["auth_name"]: cfg["auth_value"],
                                                 "Content-Type": "application/json"},
                       json=body, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        raise BhashiniError(f"Bhashini inference call failed: {type(e).__name__}")
    resp = _check(r).get("pipelineResponse") or []
    if not resp:
        raise BhashiniError("Bhashini response had no pipelineResponse")
    return resp[0]


def _is_wav_16k_mono(b: bytes) -> bool:
    try:
        with wave.open(io.BytesIO(b)) as w:
            return w.getframerate() == 16000 and w.getnchannels() == 1 and w.getsampwidth() == 2
    except Exception:
        return False


def to_wav16k(audio: bytes) -> bytes:
    """16 kHz mono 16-bit WAV bytes (ffmpeg via stdin/stdout; nothing touches disk)."""
    if _is_wav_16k_mono(audio):
        return audio
    ff = os.environ.get("FFMPEG_PATH", "").strip() or shutil.which("ffmpeg")
    if not ff:
        raise BhashiniError("Audio needs conversion to 16 kHz WAV but ffmpeg is not installed "
                            "(install ffmpeg or set FFMPEG_PATH, or send 16 kHz mono WAV)")
    try:
        p = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000",
                            "-f", "wav", "pipe:1"], input=audio, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise BhashiniError(f"ffmpeg failed: {type(e).__name__}")
    if p.returncode != 0 or not p.stdout:
        raise BhashiniError("ffmpeg could not decode the audio")
    return p.stdout


def speech_to_text(audio: bytes, filename: str = "audio.webm", content_type: str = "audio/webm",
                   language: str = "mr") -> str:
    wav = to_wav16k(audio)
    cfg = _get_config("asr", language)
    res = _compute(cfg, {"language": {"sourceLanguage": language}, "audioFormat": "wav", "samplingRate": 16000},
                   "asr", {"audio": [{"audioContent": base64.b64encode(wav).decode()}]})
    out = res.get("output") or []
    return (out[0].get("source") or out[0].get("target") or "").strip() if out else ""


def text_to_speech(text: str, language: str = "mr") -> bytes | None:
    """WAV bytes (Bhashini returns base64 WAV)."""
    cfg = _get_config("tts", language)
    gender = config.env("BHASHINI_TTS_GENDER", "") or "female"
    if cfg["voices"] and gender not in cfg["voices"]:
        gender = cfg["voices"][0]
    res = _compute(cfg, {"language": {"sourceLanguage": language}, "gender": gender}, "tts",
                   {"input": [{"source": text}]})
    audio = res.get("audio") or []
    if not audio or not audio[0].get("audioContent"):
        return None
    return base64.b64decode(audio[0]["audioContent"])


def translate(text: str, src: str = "mr", tgt: str = "en") -> str:
    cfg = _get_config("translation", src, tgt)
    res = _compute(cfg, {"language": {"sourceLanguage": src, "targetLanguage": tgt}}, "translation",
                   {"input": [{"source": text}]})
    out = res.get("output") or []
    return (out[0].get("target") or "").strip() if out else ""
