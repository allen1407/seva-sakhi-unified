import math
import os
import struct
import tempfile

os.environ["MOCK_MODE"] = "1"
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "g.db")
os.environ["OFFICER_KEY"] = "test-officer-key"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)
TEXT = "आमच्या गावात पाच दिवसांपासून पिण्याचे पाणी येत नाही."


def wav(seconds=4, level=8000):
    pcm = b"".join(struct.pack("<h", int(level * math.sin(i / 8))) for i in range(int(16000 * seconds)))
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(pcm), b"WAVE", b"fmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", len(pcm)) + pcm


def register(**over):
    data = {"name": "सुनिता जाधव", "phone": "98765 43210", "transcript": TEXT, "consent": "true", "scheme": "ladki_bahin", **over}
    return c.post("/api/grievance/register", data=data, files={"audio": ("a.wav", wav(), "audio/wav")})


def code(r):
    return r.json()["detail"]["code"]


def test_pages_served():
    assert c.get("/grievance").status_code == 200 and c.get("/officer").status_code == 200


def test_transcribe_mock_mode_lets_citizen_type():
    r = c.post("/api/grievance/transcribe", files={"audio": ("a.wav", wav(), "audio/wav")})
    assert r.json() == {"transcript": "", "mock": True}


def test_transcribe_rejects_short_and_silent():
    assert code(c.post("/api/grievance/transcribe", files={"audio": ("a.wav", wav(1), "audio/wav")})) == "audio_too_short"
    assert code(c.post("/api/grievance/transcribe", files={"audio": ("a.wav", wav(level=0), "audio/wav")})) == "no_speech"


def test_register_saves_for_manual_review_without_analysis():
    j = register().json()
    assert j["grievance_id"].startswith("GRV-") and j["analysis_mode"] == "manual-review"
    assert j["scheme"] == "ladki_bahin" and j["has_audio"] and "phone" not in j and j["phone_masked"].endswith("43210")
    spoken = c.get(f"/api/grievance/{j['grievance_id']}/speak").json()
    assert "तक्रार क्रमांक" in spoken["words"]


def test_register_validation():
    assert code(register(consent="false")) == "consent_required"
    assert code(register(phone="12345")) == "invalid_phone"
    assert code(register(name="x")) == "invalid_name"
    assert code(register(transcript="The road in my village is broken")) == "not_marathi_text"
    assert register(scheme="nope").json()["scheme"] is None


def test_officer_needs_key():
    gid = register().json()["grievance_id"]
    assert c.get("/api/grievance/officer/list").status_code == 401
    assert c.get("/api/grievance/officer/list", headers={"X-Officer-Key": "wrong"}).status_code == 401
    h = {"X-Officer-Key": "test-officer-key"}
    assert c.get("/api/grievance/officer/list", headers=h).json()[0]["phone"] == "9876543210"
    assert c.get(f"/api/grievance/officer/{gid}/audio", headers=h).content[:4] == b"RIFF"
    assert c.get(f"/api/grievance/officer/{gid}/audio").status_code == 401


def ask(field, text):
    return c.post("/api/grievance/answer", data={"field": field, "text": text}).json()


def test_spoken_answers_are_understood():
    assert ask("name", "माझे नाव सुनिता जाधव आहे.")["value"] == "सुनिता जाधव"
    assert ask("phone", "98765 43210")["value"] == "9876543210"
    assert ask("phone", "नऊ आठ सात सहा पाच चार तीन दोन एक शून्य")["value"] == "9876543210"
    assert ask("phone", "माझा मोबाईल नंबर ९८७६५४३२१० आहे")["value"] == "9876543210"
    assert not ask("phone", "बारा तेरा")["ok"]
    assert ask("village", "वगळा")["command"] == "skip"
    assert ask("confirm", "हो")["value"] is True
    assert ask("confirm", "नाही")["value"] is False
    assert ask("problem", TEXT)["ok"]
    assert not ask("problem", "The road is broken here")["ok"]


def test_short_audio_answer_is_accepted():
    r = c.post("/api/grievance/answer", data={"field": "confirm"}, files={"audio": ("a.wav", wav(0.8), "audio/wav")})
    assert r.status_code == 200 and r.json()["mock"] is True


def test_scheme_grievance_is_limited_to_that_scheme(monkeypatch):
    from app.grievance import analysis

    def says(category):
        return lambda text, scheme_name="": ({**analysis.manual_review(text), "category": category}, "test")

    data = {"name": "सुनिता जाधव", "phone": "9876543210", "consent": "true", "transcript": TEXT, "scheme": "ladki_bahin"}
    monkeypatch.setattr(analysis, "analyse", says("roads"))
    r = c.post("/api/grievance/register", data=data)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "not_scheme"
    monkeypatch.setattr(analysis, "analyse", says("other"))
    assert c.post("/api/grievance/register", data=data).json()["category"]["en"] == "Government schemes"
    monkeypatch.setattr(analysis, "analyse", says("roads"))  # the general grievance page still takes anything
    assert c.post("/api/grievance/register", data={**data, "scheme": ""}).status_code == 200


def test_browser_text_backs_up_a_bad_recording():
    r = c.post("/api/grievance/answer", data={"field": "name", "alt": "आर्य म्हात्रे"}, files={"audio": ("a.wav", b"not audio", "audio/wav")})
    assert r.status_code == 200 and r.json()["value"] == "आर्य म्हात्रे"
    r = c.post("/api/grievance/answer", data={"field": "name"}, files={"audio": ("a.wav", b"not audio", "audio/wav")})
    assert r.status_code == 400
