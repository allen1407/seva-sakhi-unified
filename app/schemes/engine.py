"""Generic declarative rules engine. Rule types: range, max, required_true, required, name_match.
Optional per-rule extras: "missing": {id,severity,mr,en} (flag when value absent);
name_match also takes "spelling": {id,severity,mr,en}. Messages are str.format templates."""
from .names import _is_deva, name_skeleton, norm_name


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class _Vals(dict):
    def __missing__(self, k):
        return "{" + k + "}"


def _fmt(tpl, ctx):
    try:
        return str(tpl).format_map(ctx)
    except (ValueError, IndexError, KeyError, TypeError):
        return str(tpl)


def _ctx(rule, form):
    c = _Vals()
    for k, v in form.items():
        c[k] = int(v) if _num(v) and float(v).is_integer() else v
    for k in ("min", "max", "value"):
        if k in rule:
            c[k] = rule[k]
    if "value" in rule:
        c["cap"] = rule["value"]
    return c


def _flag(rule, ctx, base=None):
    r = base or rule
    return {"rule_id": r.get("id", rule["id"]), "severity": r.get("severity", rule.get("severity", "high")),
            "mr": _fmt(r["mr"], ctx), "en": _fmt(r["en"], ctx), "source": rule.get("source", ""),
            "verified": bool(rule.get("verified", False))}


def evaluate(rule: dict, form: dict) -> list[dict]:
    t = rule["type"]
    ctx = _ctx(rule, form)
    miss = rule.get("missing")
    if t == "name_match":
        fa, fb = rule["fields"]
        na, nb = form.get(fa), form.get(fb)
        ctx["a"], ctx["b"] = na, nb
        if not na or not nb:
            return [_flag(rule, ctx, miss)] if miss else []
        if norm_name(na) == norm_name(nb):
            return []
        sp = rule.get("spelling")
        if sp and _is_deva(na) != _is_deva(nb) and name_skeleton(na) == name_skeleton(nb):
            return [_flag(rule, ctx, sp)]
        return [_flag(rule, ctx)]
    v = form.get(rule.get("field"))
    if t == "range":
        if not _num(v):
            return [_flag(rule, ctx, miss)] if miss else []
        lo, hi = rule.get("min"), rule.get("max")
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            return [_flag(rule, ctx)]
        return []
    if t == "max":
        if _num(v):
            return [_flag(rule, ctx)] if v > rule["value"] else []
        return [_flag(rule, ctx, miss)] if (v is None and miss) else []
    if t == "required_true":
        return [_flag(rule, ctx)] if v is False else []
    if t == "required":
        return [_flag(rule, ctx)] if v is None or v == "" else []
    raise ValueError(f"unknown rule type {t!r}")


def validate(pack: dict, form: dict) -> list[dict]:
    out = []
    for rule in pack["rules"]:
        out += evaluate(rule, form)
    return out
