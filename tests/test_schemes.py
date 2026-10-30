import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import retrieval, schemes
from app.main import app
from app.schemes import check_pack

FORMS = Path(__file__).parent / "forms_pensions"
c = TestClient(app)


def ids(scheme, form):
    return {f["rule_id"] for f in schemes.validate_form(scheme, form)}


def test_discovery_and_listing():
    got = {s["id"]: s for s in schemes.list_schemes()}
    assert {"ladki_bahin", "sanjay_gandhi_pension"} <= set(got)
    assert set(got["ladki_bahin"]) == {"id", "name_mr", "name_en", "status"}
    assert all(s["status"] == "SAMPLE" for s in got.values())
    assert [f["id"] for f in schemes.get_pack("ladki_bahin")["fields"]] == [
        "name_aadhaar", "name_bank", "age", "income", "has_income_cert", "ekyc_done", "bank_dbt_linked"]


def test_reload_safe():
    schemes.load_packs()
    assert len(schemes.list_schemes()) >= 2


def test_unknown_scheme():
    with pytest.raises(KeyError):
        schemes.get_pack("nope")
    assert c.post("/api/validate?scheme=nope", json={}).status_code == 404
    assert c.post("/api/ask", data={"text": "वय", "scheme": "nope"}).status_code == 404
    assert "detail" in c.post("/api/validate?scheme=nope", json={}).json()


def test_all_pack_rules_unverified():
    for s in schemes.list_schemes():
        for r in schemes.get_pack(s["id"])["rules"]:
            assert r["verified"] is False and "SAMPLE" in r["source"]


@pytest.mark.parametrize("f", sorted(FORMS.glob("*.json")), ids=lambda p: p.stem)
def test_pension_forms(f):
    d = json.loads(f.read_text(encoding="utf-8"))
    assert ids("sanjay_gandhi_pension", d["form"]) == set(d["expected_rule_ids"])


def test_pension_form_count():
    assert len(list(FORMS.glob("*.json"))) == 8


def test_ladki_flag_shape_and_text():
    fl = schemes.validate_form("ladki_bahin", {"name_aadhaar": "A B", "name_bank": "A B", "age": 70, "income": 300000,
                                               "has_income_cert": True, "ekyc_done": True, "bank_dbt_linked": True})
    assert [f["rule_id"] for f in fl] == ["R-AGE-RANGE", "R-INCOME-CAP"]
    assert set(fl[0]) == {"rule_id", "severity", "mr", "en", "source", "verified"}
    assert "₹3,00,000" not in fl[1]["mr"] and "₹300,000" in fl[1]["mr"] and "70" in fl[0]["mr"]


def test_missing_values():
    assert ids("ladki_bahin", {}) == {"R-MISSING-NAME", "R-MISSING-AGE", "R-MISSING-INCOME"}


def test_api_validate_scheme():
    r = c.post("/api/validate?scheme=sanjay_gandhi_pension",
               json={"name_aadhaar": "A", "name_bank": "A", "age": 50, "income": 1, "bank_aadhaar_seeded": True,
                     "has_age_proof": True, "has_living_cert": True}).json()
    assert not r["ok"] and r["flags"][0]["rule_id"] == "R-PEN-AGE"
    assert c.get("/api/schemes").json() == schemes.list_schemes()
    assert "sanjay_gandhi_pension" in c.get("/api/health").json()["schemes"]


def test_retrieval_per_scheme():
    q = "कुटुंबाचे उत्पन्न किती असावे?"
    assert schemes.search("ladki_bahin", q)[0][1].id == "SAMPLE-INCOME"
    assert schemes.search("sanjay_gandhi_pension", q)[0][1].id == "PEN-INCOME"
    assert retrieval.get_index("sanjay_gandhi_pension").N >= 6
    j = c.post("/api/ask", data={"text": "हयातीचा दाखला म्हणजे काय?", "scheme": "sanjay_gandhi_pension"}).json()
    assert j["chunk_id"] == "PEN-LIVING"
    assert c.post("/api/ask", data={"text": "उत्पन्न किती असावे?"}).json()["chunk_id"] == "SAMPLE-INCOME"


def test_malformed_packs(tmp_path):
    good = json.loads(Path(schemes.SCHEMES_DIR / "ladki_bahin.json").read_text(encoding="utf-8"))
    bad_rule = json.loads(json.dumps(good))
    bad_rule["rules"][0]["type"] = "bogus"
    bad_field = json.loads(json.dumps(good))
    bad_field["rules"][1]["field"] = "no_such_field"
    nokey = {k: v for k, v in good.items() if k != "rules"}
    for p in (bad_rule, bad_field, nokey, []):
        with pytest.raises(ValueError):
            check_pack(p)
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "bad.json").write_text(json.dumps(bad_rule), encoding="utf-8")
    (tmp_path / "ok.json").write_text(json.dumps(good), encoding="utf-8")
    try:
        assert list(schemes.load_packs(tmp_path)) == ["ladki_bahin"]  # malformed skipped, not fatal
    finally:
        schemes.load_packs()
