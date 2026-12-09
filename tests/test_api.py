import json
import os

os.environ["MOCK_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import config, reqlog  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)


def test_health():
    j = c.get("/api/health").json()
    assert j["status"] == "ok" and j["mock_mode"] is True and j["chunks"] > 0


def test_ask_age_found_with_source():
    j = c.post("/api/ask", data={"text": "माझे वय किती असावे लागते?"}).json()
    assert j["found"] and j["chunk_id"] == "SAMPLE-AGE" and "SAMPLE" in j["source"]
    assert j["audio_b64"] is None


def test_ask_documents_checklist():
    j = c.post("/api/ask", data={"text": "कोणती कागदपत्रे लागतात?"}).json()
    assert j["found"] and len(j["checklist"]) >= 4


def test_ask_unknown_says_dont_know():
    j = c.post("/api/ask", data={"text": "आज पावसाचा अंदाज काय आहे"}).json()
    assert not j["found"] and j["answer"] == config.NOT_FOUND_MR


def test_ask_audio_in_mock_mode_asks_to_type():
    j = c.post("/api/ask", files={"audio": ("a.webm", b"xx", "audio/webm")}).json()
    assert j["transcript"] == "" and not j["found"]


def test_validate_and_readback():
    r = c.post("/api/validate", json={"name_aadhaar": "A B", "name_bank": "A C", "age": 30, "income": 1,
                                      "has_income_cert": True, "ekyc_done": True, "bank_dbt_linked": True})
    assert r.json()["flags"][0]["rule_id"] == "R-NAME-MISMATCH"
    assert c.post("/api/readback", json={"kind": "amount", "value": "250000"}).json()["words"].startswith("दोन लाख")
    assert c.post("/api/readback", json={"kind": "aadhaar", "value": "1"}).status_code == 422


def test_anonymise():
    out = reqlog.anonymise("माझा आधार 1234 5678 9012 फोन 9876543210 a@b.com")
    assert "1234" not in out and "9876" not in out and "a@b.com" not in out


def test_ask_income_limit_question():
    j = c.post("/api/ask", data={"text": "लाडकी बहीण योजनेसाठी उत्पन्न मर्यादा किती आहे?"}).json()
    assert j["chunk_id"] == "SAMPLE-INCOME"


def test_ask_ekyc_and_bank_name():
    assert c.post("/api/ask", data={"text": "ई-केवायसी करावी लागते का?"}).json()["chunk_id"] == "SAMPLE-EKYC"
    assert c.post("/api/ask", data={"text": "बँकेतील नाव आधारशी जुळत नसेल तर?"}).json()["chunk_id"] == "SAMPLE-BANK"


def _start_dialog():
    return c.post("/api/dialog/start", json={"scheme": "ladki_bahin"}).json()["session_id"]


def test_browser_text_is_the_backup_when_the_server_hears_nothing():
    sid = _start_dialog()
    r = c.post("/api/dialog/turn", data={"session_id": sid, "alt": "आर्य म्हात्रे"},
               files={"audio": ("a.webm", b"x", "audio/webm")}).json()
    assert r["understood"] is True and r["parsed"]["value"] == "आर्य म्हात्रे"


def test_a_stray_skip_word_does_not_beat_the_browser_text(monkeypatch):
    from app import speech
    monkeypatch.setattr(speech, "speech_to_text", lambda *a: ("पुढे", "test"))
    sid = _start_dialog()
    r = c.post("/api/dialog/turn", data={"session_id": sid, "alt": "आर्य म्हात्रे"},
               files={"audio": ("a.webm", b"x", "audio/webm")}).json()
    assert r["understood"] is True and r["parsed"]["value"] == "आर्य म्हात्रे"
    # a real skip that the browser also heard is still a skip
    sid = _start_dialog()
    r = c.post("/api/dialog/turn", data={"session_id": sid, "alt": "वगळा"},
               files={"audio": ("a.webm", b"x", "audio/webm")}).json()
    assert r["understood"] is False and r["progress"]["i"] == 1


def test_a_good_server_transcript_is_kept(monkeypatch):
    from app import speech
    monkeypatch.setattr(speech, "speech_to_text", lambda *a: ("सुनीता पाटील", "test"))
    sid = _start_dialog()
    r = c.post("/api/dialog/turn", data={"session_id": sid, "alt": "सुनिता पाटिल"},
               files={"audio": ("a.webm", b"x", "audio/webm")}).json()
    assert r["parsed"]["value"] == "सुनीता पाटील"
