import base64
import io
import wave

import httpx
import pytest

from app import bhashini
from tools import check_keys

SECRET = "sk-super-secret-1234567"


def wav_bytes():
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 1600)
    return b.getvalue()


class Resp:
    def __init__(self, status=200, js=None, text=""):
        self.status_code, self._js, self.text = status, js, text

    def json(self):
        return self._js


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for k in ("SARVAM_API_KEY", "BHASHINI_USER_ID", "BHASHINI_ULCA_API_KEY", "BHASHINI_INFERENCE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("MOCK_MODE", "0")
    bhashini._cache.clear()
    yield
    bhashini._cache.clear()


def sarvam_ok(url, **kw):
    if url.endswith("/text-to-speech"):
        return Resp(200, {"audios": [base64.b64encode(wav_bytes()).decode()]})
    return Resp(200, {"transcript": "नमस्कार मी सेवा सखी आहे"})


def test_sarvam_all_pass(monkeypatch, capsys):
    monkeypatch.setenv("SARVAM_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", sarvam_ok)
    assert check_keys.main(["--provider", "sarvam"]) == 0
    out = capsys.readouterr().out
    assert out.count("PASS") == 2 and "FAIL" not in out and "ms" in out
    assert SECRET not in out


def test_sarvam_wrong_key_fails_with_hint_and_no_key_leak(monkeypatch, capsys):
    monkeypatch.setenv("SARVAM_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", lambda url, **kw: Resp(403, text=f"forbidden for key {SECRET}"))
    assert check_keys.main(["--provider", "sarvam"]) == 1
    out = capsys.readouterr().out
    assert "HTTP 403" in out and "Wrong or expired key" in out and "skipped" in out
    assert SECRET not in out


def test_sarvam_quota(monkeypatch, capsys):
    monkeypatch.setenv("SARVAM_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", lambda url, **kw: Resp(429, text="slow down"))
    assert check_keys.main(["--provider", "sarvam"]) == 1
    assert "Quota" in capsys.readouterr().out


def bhashini_post(missing_marathi=False, asr_empty=False):
    def post(url, headers=None, json=None, **kw):
        if "getModelsPipeline" in url:
            task = json["pipelineTasks"][0]["taskType"]
            lang = json["pipelineTasks"][0]["config"]["language"]
            cfgs = [] if missing_marathi else [{"serviceId": "svc", "language": lang}]
            return Resp(200, {"pipelineResponseConfig": [{"taskType": task, "config": cfgs}],
                              "pipelineInferenceAPIEndPoint": {"callbackUrl": "https://x.test/infer",
                                                               "inferenceApiKey": {"name": "Authorization", "value": SECRET}}})
        task = json["pipelineTasks"][0]["taskType"]
        if task == "tts":
            return Resp(200, {"pipelineResponse": [{"audio": [{"audioContent": base64.b64encode(wav_bytes()).decode()}]}]})
        if task == "asr":
            return Resp(200, {"pipelineResponse": [{"output": [{"source": "" if asr_empty else "नमस्कार मी सेवा सखी"}]}]})
        return Resp(200, {"pipelineResponse": [{"output": [{"target": "Hello, I am Seva Sakhi"}]}]})
    return post


def test_bhashini_all_pass(monkeypatch, capsys):
    monkeypatch.setenv("BHASHINI_USER_ID", "uid12345")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", bhashini_post())
    assert check_keys.main(["--provider", "bhashini"]) == 0
    out = capsys.readouterr().out
    assert out.count("PASS") == 3 and "TRANSLATE" in out and SECRET not in out


def test_bhashini_no_marathi_service(monkeypatch, capsys):
    monkeypatch.setenv("BHASHINI_USER_ID", "uid12345")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", bhashini_post(missing_marathi=True))
    assert check_keys.main(["--provider", "bhashini"]) == 1
    out = capsys.readouterr().out
    assert "No Marathi service" in out and SECRET not in out


def test_bhashini_wrong_pipeline_404(monkeypatch, capsys):
    monkeypatch.setenv("BHASHINI_USER_ID", "uid12345")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", lambda url, **kw: Resp(404, text="not found"))
    assert check_keys.main(["--provider", "bhashini"]) == 1
    assert "BHASHINI_PIPELINE_ID" in capsys.readouterr().out


def test_empty_transcript_is_fail(monkeypatch, capsys):
    monkeypatch.setenv("BHASHINI_USER_ID", "uid12345")
    monkeypatch.setenv("BHASHINI_ULCA_API_KEY", SECRET)
    monkeypatch.setattr(httpx, "post", bhashini_post(asr_empty=True))
    assert check_keys.main(["--provider", "bhashini"]) == 1
    assert "empty transcript" in capsys.readouterr().out


def test_network_error_classified(monkeypatch, capsys):
    monkeypatch.setenv("SARVAM_API_KEY", SECRET)

    def boom(url, **kw):
        raise httpx.ConnectError("x")

    monkeypatch.setattr(httpx, "post", boom)
    assert check_keys.main(["--provider", "sarvam"]) == 1
    assert "ConnectError" in capsys.readouterr().out


def test_no_keys_nonzero(capsys):
    assert check_keys.main([]) == 1
    assert "No provider keys" in capsys.readouterr().out


def test_explicit_provider_not_configured_fails(capsys):
    assert check_keys.main(["--provider", "sarvam"]) == 1
    assert "keys not set" in capsys.readouterr().out
