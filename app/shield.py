"""Backward-compatible wrapper: the Rejection Shield now lives in app/schemes (data-driven packs).
validate(form) delegates to the 'ladki_bahin' pack (data/schemes/ladki_bahin.json)."""
from .schemes import validate_form
from .schemes.names import _is_deva, _skeleton_token, name_skeleton, norm_name  # noqa: F401  (re-exported)

AGE_MIN, AGE_MAX = 21, 65
INCOME_CAP = 250000


def validate(form: dict) -> list[dict]:
    return validate_form("ladki_bahin", form)
