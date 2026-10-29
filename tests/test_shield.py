import json
from pathlib import Path

import pytest

from app.shield import validate

FORMS = sorted((Path(__file__).parent / "forms").glob("form_*.json"))


def test_ten_forms_present():
    assert len(FORMS) == 10


@pytest.mark.parametrize("path", FORMS, ids=lambda p: p.stem)
def test_form(path):
    case = json.loads(path.read_text(encoding="utf-8"))
    flags = validate(case["form"])
    assert sorted(f["rule_id"] for f in flags) == case["expected_rule_ids"]
    for f in flags:  # every flag must carry Marathi + English text and a source
        assert f["mr"] and f["en"] and f["source"]


def test_missing_fields_warn_not_crash():
    ids = {f["rule_id"] for f in validate({})}
    assert {"R-MISSING-NAME", "R-MISSING-AGE", "R-MISSING-INCOME"} <= ids
