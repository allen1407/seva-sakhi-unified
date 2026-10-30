import os
import sys
import types

os.environ["MOCK_MODE"] = "1"

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app as app_pkg  # noqa: E402
from app import config, dialog  # noqa: E402

PACK = {
    "id": "fixture", "name_mr": "चाचणी", "name_en": "Fixture", "status": "demo",
    "disclaimer_mr": "ही माहिती अधिकृत नाही.", "disclaimer_en": "Not official.",
    "fields": [
        {"id": "name", "type": "name", "prompt_mr": "तुमचे नाव काय?", "prompt_en": "Your name?",
         "help_mr": "नाव सांगा.", "help_en": "Say your name.", "required": True},
        {"id": "age", "type": "int", "prompt_mr": "तुमचे वय किती?", "prompt_en": "Your age?",
         "help_mr": "वर्षे सांगा.", "help_en": "Say years.", "required": True, "min": 0, "max": 120},
        {"id": "income", "type": "amount", "prompt_mr": "उत्पन्न किती?", "prompt_en": "Income?",
         "help_mr": "रुपये सांगा.", "help_en": "Say rupees.", "required": True},
        {"id": "dob", "type": "date", "prompt_mr": "जन्मतारीख?", "prompt_en": "Date of birth?",
         "help_mr": "", "help_en": "", "required": False},
        {"id": "certificate", "type": "yesno", "prompt_mr": "दाखला आहे का?", "prompt_en": "Certificate?",
         "help_mr": "", "help_en": "", "required": True},
    ],
    "rules": [],
}
FLAGS = [{"rule_id": "R1", "severity": "high", "mr": "वय जास्त आहे.", "en": "Age high.",
          "source": "x", "verified": False}]
CALLS = {}


@pytest.fixture(autouse=True)
def fake_schemes(monkeypatch, tmp_path):
    try:
        from app import schemes
    except ImportError:
        schemes = types.ModuleType("app.schemes")
        monkeypatch.setitem(sys.modules, "app.schemes", schemes)
        monkeypatch.setattr(app_pkg, "schemes", schemes, raising=False)
    CALLS.clear()

    def get_pack(sid):
        if sid in ("fixture", "ladki_bahin"):
            return PACK
        raise KeyError(sid)

    def validate_form(sid, form):
        CALLS["form"] = dict(form)
        return list(CALLS.get("flags", []))

    monkeypatch.setattr(schemes, "get_pack", get_pack, raising=False)
    monkeypatch.setattr(schemes, "validate_form", validate_form, raising=False)
    monkeypatch.setattr(config, "LOG_DIR", tmp_path / "logs", raising=False)
    dialog._SESSIONS.clear()


def new():
    return dialog.Dialog(PACK)


def say(d, t):
    return d.turn(t)


def run_to_age(d):
    d.start()
    say(d, "माझे नाव सुनीता पाटील आहे")
    say(d, "हो")


def test_happy_path():
    CALLS["flags"] = FLAGS
    d = new()
    v = d.start()
    assert v["field"] == {"id": "name", "type": "name"} and v["progress"] == {"i": 1, "n": 5}
    v = say(d, "माझे नाव सुनीता पाटील आहे")
    assert v["awaiting"] == "confirm" and "सुनीता पाटील" in v["confirm_prompt_mr"]
    assert v["parsed"] == {"field": "name", "value": "सुनीता पाटील"}
    v = say(d, "हो")
    assert v["field"]["id"] == "age" and v["awaiting"] == "value"
    v = say(d, "सत्तेचाळीस")
    assert "सत्तेचाळीस वर्षे" in v["confirm_prompt_mr"] and "47" in v["confirm_prompt_en"]
    say(d, "बरोबर")
    v = say(d, "अडीच लाख")
    assert "दोन लाख पन्नास हजार रुपये" in v["confirm_prompt_mr"]
    say(d, "होय")
    v = say(d, "१५ मार्च १९९०")
    assert "मार्च" in v["confirm_prompt_mr"]
    say(d, "हो")
    v = say(d, "माझ्याकडे दाखला नाही")  # yesno: no spoken confirmation
    assert v["done"] and v["collected"] == {"name": "सुनीता पाटील", "age": 47, "income": 250000,
                                            "dob": "1990-03-15", "certificate": False}
    assert CALLS["form"]["age"] == 47
    assert v["flags"] == FLAGS and "वय जास्त आहे" in v["summary_mr"]
    assert v["summary_en"].startswith("1 issue found")
    assert v["progress"] == {"i": 5, "n": 5}
    assert v["disclaimer_mr"] and v["disclaimer_en"]


def test_no_flags_summary():
    d = new()
    d.start()
    for t in ["सुनीता", "हो", "४०", "हो", "एक लाख", "हो", "सोडा"]:
        say(d, t)
    v = say(d, "हो")
    assert v["done"] and v["flags"] == [] and "काही अडचण सापडली नाही" in v["summary_mr"]
    assert "dob" not in v["collected"]


def test_confirm_no_reasks():
    d = new()
    run_to_age(d)
    say(d, "सत्तेचाळीस")
    v = say(d, "नाही")
    assert v["awaiting"] == "value" and v["field"]["id"] == "age" and "पुन्हा" in v["say_mr"]
    assert "age" not in d.form
    v = say(d, "अठ्ठेचाळीस")
    assert "अठ्ठेचाळीस" in v["confirm_prompt_mr"]


def test_confirm_no_with_correction():
    d = new()
    run_to_age(d)
    say(d, "सत्तेचाळीस")
    v = say(d, "नाही, अठ्ठेचाळीस")
    assert v["awaiting"] == "confirm" and d.pending == 48


def test_confirm_unclear_then_yes():
    d = new()
    run_to_age(d)
    say(d, "47")
    v = say(d, "कदाचित")
    assert v["awaiting"] == "confirm" and "हो" in v["say_mr"]
    assert say(d, "हो")["field"]["id"] == "income"


def test_three_failures_need_typed():
    d = new()
    run_to_age(d)
    v = say(d, "काहीतरी")
    assert not v["understood"] and v["need_typed"] is False and v["help_mr"] == "वर्षे सांगा."
    assert "माफ करा" in v["prompt_mr"]
    say(d, "अं")
    v = say(d, "ऊं")
    assert v["need_typed"] is True and "टाईप" in v["prompt_mr"]
    v = d.typed("52")  # typed path commits directly
    assert v["field"]["id"] == "income" and d.form["age"] == 52 and v["need_typed"] is False


def test_typed_invalid_stays():
    d = new()
    run_to_age(d)
    assert d.typed("abc")["field"]["id"] == "age"


def test_out_of_range_is_not_accepted():
    d = new()
    run_to_age(d)
    v = say(d, "दोनशे")
    assert not v["understood"] and "बरोबर वाटत नाही" in v["prompt_mr"]


def test_back_skip_repeat_stop():
    d = new()
    run_to_age(d)
    v = say(d, "पुन्हा सांगा")
    assert v["field"]["id"] == "age" and v["prompt_mr"] == "तुमचे वय किती?"
    v = say(d, "सोडा")  # age is required
    assert v["field"]["id"] == "age" and "आवश्यक" in v["prompt_mr"]
    v = say(d, "मागे")
    assert v["field"]["id"] == "name" and "name" not in d.form
    for t in ["गीता", "हो", "३०", "हो", "पन्नास हजार", "हो"]:
        say(d, t)
    v = say(d, "सोडा")  # dob optional -> skipped
    assert v["field"]["id"] == "certificate" and "dob" not in d.form
    v = say(d, "थांबा")
    assert v.get("stopped") and d.form == {}
    assert say(d, "हो").get("stopped")


def test_back_on_first_field():
    d = new()
    d.start()
    v = say(d, "मागे")
    assert v["field"]["id"] == "name" and "पहिलाच" in v["prompt_mr"]


def test_confirm_stage_back_command():
    d = new()
    run_to_age(d)
    say(d, "47")
    v = say(d, "मागे")
    assert v["field"]["id"] == "name"


def test_empty_text_is_not_heard():
    d = new()
    d.start()
    v = d.turn("")
    assert not v["understood"] and "ऐकू आले नाही" in v["prompt_mr"]


def test_ttl_expiry(monkeypatch):
    t = [1000.0]
    monkeypatch.setattr(dialog, "_now", lambda: t[0])
    sid, d = dialog.create_session(PACK)
    t[0] += 29 * 60
    assert dialog.get_session(sid) is d
    t[0] += 29 * 60  # get_session does not refresh; a turn does
    assert dialog.get_session(sid) is None
    sid, d = dialog.create_session(PACK)
    t[0] += 20 * 60
    d.turn("सुनीता")
    t[0] += 20 * 60
    assert dialog.get_session(sid) is d


def test_session_ids_random():
    ids = {dialog.create_session(PACK)[0] for _ in range(20)}
    assert len(ids) == 20 and all(len(i) >= 24 for i in ids)


# ---------------------------------------------------------------- API
@pytest.fixture
def client():
    from app import dialog_api
    a = FastAPI()
    a.include_router(dialog_api.router)
    return TestClient(a)


def test_api_flow(client):
    CALLS["flags"] = FLAGS
    j = client.post("/api/dialog/start", json={"scheme": "ladki_bahin"}).json()
    sid = j["session_id"]
    assert j["field"] == {"id": "name", "type": "name"} and j["mock"] is True and j["audio_b64"] is None
    assert j["prompt_mr"] and j["prompt_en"] and j["progress"]["n"] == 5
    for t in ["सुनीता पाटील", "हो", "४७", "हो", "दोन लाख", "हो"]:
        j = client.post("/api/dialog/turn", data={"session_id": sid, "text": t}).json()
    assert j["field"]["id"] == "dob"
    s = client.get("/api/dialog/state", params={"session_id": sid}).json()
    assert s["progress"] == {"i": 4, "n": 5} and not s["done"]
    assert "सुनीता" not in str(s) and "47" not in str(s)
    for t in ["सोडा", "हो"]:
        j = client.post("/api/dialog/turn", data={"session_id": sid, "text": t}).json()
    assert j["done"] and j["collected"]["income"] == 200000 and j["flags"] == FLAGS


def test_api_typed_and_unknown(client):
    sid = client.post("/api/dialog/start", json={}).json()["session_id"]
    client.post("/api/dialog/turn", data={"session_id": sid, "text": "सुनीता"})
    client.post("/api/dialog/turn", data={"session_id": sid, "text": "हो"})
    j = client.post("/api/dialog/typed", json={"session_id": sid, "value": "33"}).json()
    assert j["field"]["id"] == "income" and j["audio_b64"] is None
    assert client.post("/api/dialog/start", json={"scheme": "nope"}).status_code == 404
    assert client.post("/api/dialog/turn", data={"session_id": "zzz", "text": "x"}).status_code == 404
    assert client.post("/api/dialog/typed", json={"session_id": "zzz", "value": "1"}).status_code == 404
    assert client.get("/api/dialog/state", params={"session_id": "zzz"}).status_code == 404


def test_api_audio_mock_gives_could_not_hear(client):
    sid = client.post("/api/dialog/start", json={}).json()["session_id"]
    r = client.post("/api/dialog/turn", data={"session_id": sid},
                    files={"audio": ("a.webm", b"\x00\x01", "audio/webm")})
    j = r.json()
    assert r.status_code == 200 and not j["understood"] and "ऐकू आले नाही" in j["prompt_mr"]
    j = client.post("/api/dialog/turn", data={"session_id": sid}).json()
    assert not j["understood"]


def test_api_tts_error_is_swallowed(client, monkeypatch):
    from app import speech

    def boom(t):
        raise speech.SpeechError("x")

    monkeypatch.setattr(speech, "text_to_speech", boom)
    j = client.post("/api/dialog/start", json={}).json()
    assert j["audio_b64"] is None and j["prompt_mr"]


def test_api_expired_session_404(client, monkeypatch):
    sid = client.post("/api/dialog/start", json={}).json()["session_id"]
    real = dialog._now()
    monkeypatch.setattr(dialog, "_now", lambda: real + 31 * 60)
    assert client.post("/api/dialog/turn", data={"session_id": sid, "text": "x"}).status_code == 404


def test_logging_has_no_personal_values(client):
    sid = client.post("/api/dialog/start", json={}).json()["session_id"]
    client.post("/api/dialog/turn", data={"session_id": sid, "text": "सुनीता पाटील"})
    log = (config.LOG_DIR / "requests.jsonl").read_text(encoding="utf-8")
    assert "सुनीता" not in log and sid not in log


def test_spoken_summary_turns_digits_and_rupees_into_marathi_words():
    from app.dialog import _spoken
    out = _spoken("उत्पन्न ₹300,000 आहे; मर्यादा ₹250,000. वय 47.")
    assert "तीन लाख रुपये" in out and "दोन लाख पन्नास हजार रुपये" in out and "सत्तेचाळीस" in out
    assert not any(ch.isdigit() for ch in out)
