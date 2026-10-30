import base64
import io
import os
import wave

import httpx
import pytest

os.environ["MOCK_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import bhashini, sarvam, speech  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)
SECRETS = ["uid-SECRET", "ulca-SECRET", "inf-SECRET", "sarv-SECRET"]


def wav16k() -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * 160)
    return b.getvalue()


CONFIG_RESP = {
    "pipelineResponseConfig": [
        {"taskType": "asr", "config": [{"serviceId": "asr-mr", "language": {"sourceLanguage": "mr"}}]},
        {"taskType": "tts", "config": [{"serviceId": "tts-mr", "language": {"sourceLanguage": "mr"},
                                        "supportedVoices": ["male", "female"]}]},
        {"taskType": "translation", "config": [{"serviceId": "nmt-mr-en",
                                                "language": {"sourceLanguage": "mr", "targetLanguage": "en"}}]}],
    "pipelineInferenceAPIEndPoint": {"callbackUrl": "https://dhruva.example/pipeline",
                                     "inferenceApiKey": {"name": "Authorization", "value": "inf-SECRET"}}}


@pytest.fixture
def bh(monkeypatch):
    bhashini._cache.clear()
    monkeypatch.setenv("MOCK_MODE", "0")
    monkeypatch.setenv("BHASHINI_USER_ID", "uid-SECRET")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", "ulca-SECRET")
    monkeypatch.delenv("BHASHINI_INFERENCE_API_KEY", raising=False)
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.setattr("app.config.api_key", lambda: "")
    monkeypatch.setenv("SPEECH_PROVIDER", "auto")
    calls = []
    out = {"compute": None}

    def post(url, **kw):
        calls.append((url, kw))
        if "getModelsPipeline" in url:
            return httpx.Response(200, json=CONFIG_RESP)
        return httpx.Response(200, json=out["compute"])

    monkeypatch.setattr(bhashini.httpx, "post", post)
    yield calls, out
    bhashini._cache.clear()


def test_asr_request_and_parse(bh):
    calls, out = bh
    out["compute"] = {"pipelineResponse": [{"taskType": "asr", "output": [{"source": " नमस्कार "}]}]}
    assert bhashini.speech_to_text(wav16k(), "a.wav", "audio/wav") == "नमस्कार"
    (curl, ckw), (url, kw) = calls
    assert ckw["headers"]["userID"] == "uid-SECRET" and ckw["headers"]["ulcaApiKey"] == "ulca-SECRET"
    assert ckw["json"]["pipelineTasks"][0] == {"taskType": "asr", "config": {"language": {"sourceLanguage": "mr"}}}
    assert url == "https://dhruva.example/pipeline" and kw["headers"]["Authorization"] == "inf-SECRET"
    t = kw["json"]["pipelineTasks"][0]
    assert t["taskType"] == "asr" and t["config"]["serviceId"] == "asr-mr"
    assert t["config"]["audioFormat"] == "wav" and t["config"]["samplingRate"] == 16000
    assert base64.b64decode(kw["json"]["inputData"]["audio"][0]["audioContent"]) == wav16k()


def test_tts_request_and_parse(bh):
    calls, out = bh
    out["compute"] = {"pipelineResponse": [{"taskType": "tts",
                                            "audio": [{"audioContent": base64.b64encode(b"WAV").decode()}]}]}
    assert bhashini.text_to_speech("नमस्कार") == b"WAV"
    t = calls[-1][1]["json"]["pipelineTasks"][0]
    assert t["config"]["gender"] == "female" and t["config"]["serviceId"] == "tts-mr"
    assert calls[-1][1]["json"]["inputData"]["input"] == [{"source": "नमस्कार"}]


def test_translate(bh):
    calls, out = bh
    out["compute"] = {"pipelineResponse": [{"taskType": "translation", "output": [{"source": "x", "target": "hello"}]}]}
    assert bhashini.translate("x") == "hello"
    lang = calls[-1][1]["json"]["pipelineTasks"][0]["config"]["language"]
    assert lang == {"sourceLanguage": "mr", "targetLanguage": "en"}


def test_non_wav_without_ffmpeg_clear_error(bh, monkeypatch):
    monkeypatch.setattr(bhashini.shutil, "which", lambda _: None)
    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    with pytest.raises(bhashini.BhashiniError, match="ffmpeg"):
        bhashini.speech_to_text(b"not wav", "a.webm", "audio/webm")


def test_http_error_raises(bh, monkeypatch):
    monkeypatch.setattr(bhashini.httpx, "post", lambda url, **kw: httpx.Response(401, text="nope"))
    with pytest.raises(bhashini.BhashiniError):
        bhashini.text_to_speech("x")


def test_provider_order(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "0")
    monkeypatch.setenv("SPEECH_PROVIDER", "auto")
    for k in ("BHASHINI_USER_ID", "BHASHINI_ULCA_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr("app.config.api_key", lambda: "")
    assert speech.order() == [] and speech.active() == "mock"
    monkeypatch.setattr("app.config.api_key", lambda: "sarv-SECRET")
    assert speech.order() == ["sarvam"]
    monkeypatch.setenv("BHASHINI_USER_ID", "u")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", "k")
    assert speech.order() == ["bhashini", "sarvam"]
    monkeypatch.setenv("SPEECH_PROVIDER", "sarvam")
    assert speech.order() == ["sarvam", "bhashini"]
    monkeypatch.setenv("MOCK_MODE", "1")
    assert speech.order() == []


def test_fallback_to_other_provider(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "0")
    monkeypatch.setenv("SPEECH_PROVIDER", "auto")
    monkeypatch.setenv("BHASHINI_USER_ID", "u")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", "k")
    monkeypatch.setattr("app.config.api_key", lambda: "s")

    def boom(*a, **k):
        raise bhashini.BhashiniError("down")

    monkeypatch.setattr(bhashini, "text_to_speech", boom)
    monkeypatch.setattr(sarvam, "text_to_speech", lambda t: b"SARVAMWAV")
    assert speech.text_to_speech("x") == (b"SARVAMWAV", "sarvam")

    def boom2(*a, **k):
        raise sarvam.SarvamError("x")

    monkeypatch.setattr(sarvam, "text_to_speech", boom2)
    with pytest.raises(speech.SpeechError):
        speech.text_to_speech("x")


def test_speak_mock_mode():
    j = c.post("/api/speak", json={"text": "नमस्कार"}).json()
    assert j == {"audio_b64": None, "mock": True}
    assert c.post("/api/speak", json={"text": " "}).status_code == 422


def test_speak_with_bhashini(bh):
    calls, out = bh
    out["compute"] = {"pipelineResponse": [{"audio": [{"audioContent": base64.b64encode(b"W").decode()}]}]}
    j = c.post("/api/speak", json={"text": "नमस्कार"}).json()
    assert base64.b64decode(j["audio_b64"]) == b"W" and j["mock"] is False


def test_health_no_secrets(bh):
    r = c.get("/api/health")
    j = r.json()
    assert j["providers"] == {"stt": "bhashini", "tts": "bhashini"} and j["bhashini_keys_present"] is True
    assert not any(s in r.text for s in SECRETS)


def test_health_mock_provider():
    assert c.get("/api/health").json()["providers"] == {"stt": "mock", "tts": "mock"}


def test_ask_has_confidence_and_provider():
    j = c.post("/api/ask", data={"text": "माझे वय किती असावे लागते?"}).json()
    assert j["confidence"] in ("high", "low") and j["provider"] == "mock"
    j = c.post("/api/ask", data={"text": "आज पावसाचा अंदाज काय आहे"}).json()
    assert j["confidence"] == "low"


def test_pages_do_not_crash():
    for path in ("/", "/app"):
        assert c.get(path).status_code in (200, 404)
