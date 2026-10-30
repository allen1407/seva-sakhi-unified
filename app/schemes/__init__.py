"""Scheme packs: data/schemes/*.json (fields + declarative rules) + per-scheme knowledge text files.
Adding a scheme = a JSON file + source .txt files; see README 'Scheme packs'."""
import json
import logging
from pathlib import Path

from . import engine

ROOT = Path(__file__).resolve().parent.parent.parent
SCHEMES_DIR = ROOT / "data" / "schemes"
log = logging.getLogger(__name__)
_packs: dict[str, dict] = {}
_RULE_TYPES = {"range", "max", "required_true", "required", "name_match"}
_FIELD_TYPES = {"name", "int", "amount", "yesno", "date"}


def check_pack(p) -> dict:
    """Raise ValueError if a pack does not follow the contract."""
    if not isinstance(p, dict):
        raise ValueError("pack must be an object")
    for k in ("id", "name_mr", "name_en", "status", "knowledge_dir", "fields", "rules"):
        if k not in p:
            raise ValueError(f"missing key {k!r}")
    ids = set()
    for f in p["fields"]:
        if not isinstance(f, dict) or "id" not in f or f.get("type") not in _FIELD_TYPES:
            raise ValueError(f"bad field {f!r}")
        ids.add(f["id"])
    for r in p["rules"]:
        if not isinstance(r, dict) or "id" not in r or r.get("type") not in _RULE_TYPES:
            raise ValueError(f"bad rule {r!r}")
        if "mr" not in r or "en" not in r:
            raise ValueError(f"rule {r['id']} needs mr and en")
        used = r["fields"] if r["type"] == "name_match" else [r.get("field")]
        if not isinstance(used, list) or any(u not in ids for u in used) or (r["type"] == "name_match" and len(used) != 2):
            raise ValueError(f"rule {r['id']} refers to unknown field(s)")
        if r["type"] == "max" and "value" not in r:
            raise ValueError(f"rule {r['id']} needs value")
        if r["type"] == "range" and "min" not in r and "max" not in r:
            raise ValueError(f"rule {r['id']} needs min and/or max")
    return p


def load_packs(directory: Path | None = None) -> dict[str, dict]:
    """(Re)discover packs. A malformed pack is skipped with a warning, not fatal."""
    global _packs
    packs = {}
    for f in sorted((directory or SCHEMES_DIR).glob("*.json")):
        try:
            p = check_pack(json.loads(f.read_text(encoding="utf-8")))
            packs[p["id"]] = p
        except (ValueError, json.JSONDecodeError, OSError) as e:
            log.warning("skipping scheme pack %s: %s", f.name, e)
    _packs = packs
    return packs


def list_schemes() -> list[dict]:
    return [{"id": p["id"], "name_mr": p["name_mr"], "name_en": p["name_en"], "status": p["status"]}
            for p in _packs.values()]


def get_pack(scheme_id: str) -> dict:
    if scheme_id not in _packs:
        raise KeyError(scheme_id)
    return _packs[scheme_id]


def validate_form(scheme_id: str, form: dict) -> list[dict]:
    return engine.validate(get_pack(scheme_id), form)


def search(scheme_id: str, query: str, k: int = 3):
    from .. import retrieval
    return retrieval.get_index(scheme_id).search(query, k=k)


load_packs()
