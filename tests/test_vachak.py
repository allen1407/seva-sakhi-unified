import os

os.environ["MOCK_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import vachak  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)

REJECT = "प्रिय लाभार्थी, तुमचा लाडकी बहीण योजनेचा अर्ज नाकारण्यात आला आहे. कारण: आधार कार्डवरील नाव व बँक खात्यावरील नाव जुळत नाही. कृपया १५ जानेवारी २०२७ पूर्वी सेविकेकडे संपर्क साधा."
SCAM = "Dear user your Ladki Bahin KYC expires. Share OTP now and pay Rs 99 processing fee at http://bit.ly/x1y2 or account blocked in 24 hours"


def ids(warnings):
    return {w["id"] for w in warnings}


def test_scam_signs_are_found():
    w = vachak.scam_warnings(SCAM)
    assert {"otp", "fee", "link", "urgent", "general"} <= ids(w)
    assert vachak.scam_warnings("ओटीपी सांगा") and vachak.scam_warnings("आपला पिन नंबर पाठवा")
    assert vachak.scam_warnings("install the app from here") and vachak.scam_warnings("file.apk")


def test_an_ordinary_message_has_no_scam_signs():
    assert vachak.scam_warnings(REJECT) == []
    assert vachak.scam_warnings("तुमच्या खात्यात ₹१५०० जमा झाले आहेत.") == []
    assert vachak.scam_warnings("spinning wheel option") == []  # "pin" inside other words is not a PIN request


def test_rules_read_the_message():
    r = vachak.read_by_rules(REJECT)
    assert r["kind"] == "rejection" and r["reason"] == "name_mismatch" and "१५ जानेवारी" in r["deadline"]
    assert vachak.read_by_rules("तुमचे पैसे थांबवले आहेत. ई-केवायसी करा.")["kind"] == "payment_stopped"
    assert vachak.read_by_rules("hello")["kind"] == "other"


def test_text_without_a_model_still_gets_an_answer():
    r = c.post("/api/vachak/explain", data={"text": REJECT}).json()
    assert r["mode"] == "rules-only" and r["kind"] == "rejection" and r["reason"] == "name_mismatch"
    assert r["next"] == ["form_check", "grievance"] and "१५ जानेवारी" in r["by_when_mr"]
    assert "नाकारला" in r["what_mr"] and r["do_mr"] and "तुम्ही काय करायचे" in r["speak_mr"]


def test_a_scam_gets_a_warning_and_no_next_steps():
    r = c.post("/api/vachak/explain", data={"text": SCAM}).json()
    assert r["scam"] is True and r["next"] == [] and r["speak_mr"].startswith("सावध राहा")
    assert r["do_mr"][0].startswith("ओटीपी, पिन") and len(r["do_mr"]) == 3


def test_the_model_answer_is_used_and_cleaned(monkeypatch):
    def fake(text="", image=None, mime=""):
        return {"text_read": "x", "kind": "payment_stopped", "scheme": "ladki_bahin", "reason": "ekyc",
                "what_mr": "तुमचे पैसे थांबले आहेत.", "what_en": "Your payment stopped.", "do_mr": ["ई-केवायसी करा.", "", "तपासा."],
                "do_en": ["Do eKYC."], "by_when_mr": "नमूद नाही", "by_when_en": "Not stated", "suspicious": False}
    monkeypatch.setattr(vachak, "ask_model", fake)
    r = c.post("/api/vachak/explain", data={"text": "तुमचा हप्ता थांबवला आहे"}).json()
    assert r["mode"] == "ai" and r["scheme"] == "ladki_bahin" and r["do_mr"] == ["ई-केवायसी करा.", "तपासा."]
    assert r["next"] == ["form_check", "grievance"] and "अंतिम तारीख संदेशात दिलेली नाही" in r["speak_mr"]


def test_a_photo_needs_a_model_and_must_be_readable(monkeypatch):
    jpeg = b"\xff\xd8\xff\xe0" + b"0" * 200
    r = c.post("/api/vachak/explain", files={"image": ("a.jpg", jpeg, "image/jpeg")})
    assert r.status_code == 502 and r.json()["detail"]["code"] == "read_failed"  # no model in this test run
    monkeypatch.setattr(vachak, "ask_model", lambda **k: {"text_read": ""})
    monkeypatch.setattr(vachak, "ask_model", lambda text="", image=None, mime="": {"text_read": ""})
    r = c.post("/api/vachak/explain", files={"image": ("a.jpg", jpeg, "image/jpeg")})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "unreadable"
    monkeypatch.setattr(vachak, "ask_model", lambda text="", image=None, mime="": {"text_read": REJECT, "kind": "rejection", "reason": "name_mismatch"})
    r = c.post("/api/vachak/explain", files={"image": ("a.jpg", jpeg, "image/jpeg")}).json()
    assert r["text_read"] == REJECT and r["reason"] == "name_mismatch"


def test_bad_input_is_refused():
    assert c.post("/api/vachak/explain", data={"text": ""}).json()["detail"]["code"] == "empty"
    assert c.post("/api/vachak/explain", files={"image": ("a.txt", b"hello", "text/plain")}).json()["detail"]["code"] == "not_image"
    big = b"\xff\xd8\xff" + b"0" * 4_100_000
    assert c.post("/api/vachak/explain", files={"image": ("a.jpg", big, "image/jpeg")}).status_code == 413
    assert c.post("/api/vachak/explain", data={"text": "क" * 3100}).json()["detail"]["code"] == "text_too_long"


def test_nothing_the_person_sent_is_logged(tmp_path, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "LOG_DIR", tmp_path)
    c.post("/api/vachak/explain", data={"text": REJECT})
    logged = (tmp_path / "requests.jsonl").read_text(encoding="utf-8")
    assert "नाकारण्यात" not in logged and "rejection" in logged


def test_page_and_links_exist():
    page = c.get("/vachak")
    assert page.status_code == 200 and "vachak.js" in page.text and "कागद वाचक" in page.text
    for path in ("/", "/app", "/grievance"):
        assert "/vachak" in c.get(path).text
    for f in ("/static/js/vachak.js", "/static/css/vachak.css"):
        assert c.get(f).status_code == 200
