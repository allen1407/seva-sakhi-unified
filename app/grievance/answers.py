"""Understands one spoken or typed answer of the grievance conversation (name, phone, village, problem, yes/no)."""
import re

from .. import nlu_mr
from .stt import devanagari_share

_SKIP_WORDS = {"मोबाईल", "मोबाइल", "नंबर", "क्रमांक", "फोन", "माझा", "माझे", "माझं", "आहे", "my", "number", "is", "mobile", "phone"}
_ENGLISH = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
            "eight": "8", "nine": "9"}
_REPEAT = {"डबल": 2, "double": 2, "दुहेरी": 2, "ट्रिपल": 3, "triple": 3}


def phone_digits(text: str) -> str:
    """'नऊ आठ सात ...', '98765 43210', 'double nine ...' -> '9876543210'."""
    out, times = "", 1
    for tok in nlu_mr._tokens(text):
        if tok in _SKIP_WORDS:
            continue
        if tok in _REPEAT:
            times = _REPEAT[tok]
            continue
        value = tok if tok.isdigit() else _ENGLISH.get(tok)
        if value is None:
            n = nlu_mr._word_value(tok)
            value = None if n is None else str(n)
        if value is None:
            continue
        out += value * times
        times = 1
    if len(out) == 12 and out.startswith("91"):
        out = out[2:]
    return out


def parse(field: str, heard: str) -> dict:
    """-> {ok, value, command}. `command` is back / repeat / skip when the person asked for that instead of answering."""
    heard = " ".join((heard or "").split())
    command = nlu_mr.parse_command(heard) if field != "problem" else None
    if command == "stop":
        command = None
    if not heard or command:
        return {"ok": False, "value": "", "command": command}
    if field == "confirm":
        yes = nlu_mr.parse_yesno(heard)
        return {"ok": yes is not None, "value": yes, "command": None}
    if field == "name":
        value = nlu_mr.clean_name(heard.rstrip(".।"))
        return {"ok": 2 <= len(value) <= 80, "value": value, "command": None}
    if field == "phone":
        value = phone_digits(heard)
        return {"ok": bool(re.fullmatch(r"[6-9]\d{9}", value)), "value": value, "command": None}
    if field == "village":
        value = heard.rstrip(".।")[:80]
        return {"ok": len(value) >= 2, "value": value, "command": None}
    return {"ok": len(heard) >= 10 and devanagari_share(heard) >= 0.5, "value": heard[:4000], "command": None}
