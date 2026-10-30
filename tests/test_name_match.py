import pytest

from app import shield


def ids(a, b):
    f = {"name_aadhaar": a, "name_bank": b, "age": 40, "income": 100000,
         "has_income_cert": True, "ekyc_done": True, "bank_dbt_linked": True}
    return {x["rule_id"] for x in shield.validate(f) if x["rule_id"].startswith("R-NAME")}


@pytest.mark.parametrize("a,b", [("सुनीता पाटील", "Sunita Patil"), ("पाटील सुनीता", "sunita patil"),
                                 ("Suneeta Patil", "सुनीता पाटील")])
def test_same_name_other_script_is_only_a_warning(a, b):
    out = ids(a, b)
    assert "R-NAME-MISMATCH" not in out


def test_exact_match_has_no_flag():
    assert ids("Sunita Patil", "sunita  patil") == set()


@pytest.mark.parametrize("a,b", [("सुनीता पाटील", "Rekha Jadhav"), ("Sunita Patil", "Meena Shinde"),
                                 ("Sunita Patil", "Sunita Patel"), ("Sunita Patil", "Suneeta Patil")])
def test_different_names_still_high(a, b):
    assert ids(a, b) == {"R-NAME-MISMATCH"}


def test_devanagari_to_latin_spelling_gets_spelling_warning():
    assert ids("सुनीता पाटील", "Sunita Patil") == {"R-NAME-SPELLING"}
