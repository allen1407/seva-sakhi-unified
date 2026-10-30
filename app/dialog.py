"""Spoken, one-field-at-a-time form-filling dialogue (Marathi first, English alongside).

State machine driven by a scheme pack dict (see app/schemes). Sessions live in memory only, with a TTL.
No audio and no personal values are ever logged or written to disk by this module.
Wording: short, simple spoken Marathi, kind to low-literacy users.
"""
import secrets
import time

from . import nlu_mr as nlu
from . import readback as rb

TTL_SECONDS = 30 * 60
MAX_FAILS = 3
_now = time.time  # tests may monkeypatch

_SESSIONS: dict[str, "Dialog"] = {}

_CONFIRM_TYPES = {"name", "int", "amount", "date"}

# Optional per-field-id confirmation templates; packs can override with confirm_mr/confirm_en keys ({v} = value).
_KNOWN = {
    "age": ("तुमचे वय {v} वर्षे बरोबर आहे का?", "Your age is {e} years. Is that correct?"),
    "income": ("तुमचे वार्षिक उत्पन्न {v} बरोबर आहे का?", "Your yearly income is {e}. Is that correct?"),
    "annual_income": ("तुमचे वार्षिक उत्पन्न {v} बरोबर आहे का?", "Your yearly income is {e}. Is that correct?"),
    "family_income": ("तुमच्या कुटुंबाचे वार्षिक उत्पन्न {v} बरोबर आहे का?",
                      "Your family's yearly income is {e}. Is that correct?"),
}
_GENERIC = {
    "name": ("तुमचे नाव {v} बरोबर आहे का?", "Your name is {e}. Is that correct?"),
    "int": ("तुम्ही {v} सांगितले. बरोबर आहे का?", "You said {e}. Is that correct?"),
    "amount": ("तुम्ही {v} सांगितले. बरोबर आहे का?", "You said {e}. Is that correct?"),
    "date": ("तारीख {v} बरोबर आहे का?", "The date is {e}. Is that correct?"),
}


class Dialog:
    def __init__(self, pack: dict):
        self.pack = pack
        self.fields = list(pack.get("fields", []))
        self.scheme_id = pack.get("id")
        self.idx = 0
        self.form: dict = {}
        self.stage = "ask"          # ask | confirm
        self.pending = None
        self.fails = 0
        self.need_typed = False
        self.done = False
        self.stopped = False
        self.flags: list = []
        self.summary = ("", "")
        self.touched = _now()

    # ------------------------------------------------------------ helpers
    @property
    def field(self) -> dict | None:
        return self.fields[self.idx] if self.idx < len(self.fields) else None

    def _progress(self) -> dict:
        n = len(self.fields)
        return {"i": n if self.done else min(self.idx + 1, n), "n": n}

    def _confirm_text(self, f: dict, value) -> tuple[str, str]:
        t = f.get("type")
        if t == "name":
            w = e = str(value)
        elif t == "amount":
            w, e = f"{rb.number_to_words(value)} {rb.CURRENCY}", f"Rs {value:,}"
        elif t == "date":
            w, e = rb.date(value), value
        else:
            w, e = rb.number_to_words(value), str(value)
        if f.get("confirm_mr"):
            mr, en = f["confirm_mr"], f.get("confirm_en") or _GENERIC[t][1]
        elif f.get("id") in _KNOWN and t in ("int", "amount"):
            mr, en = _KNOWN[f["id"]]
        else:
            mr, en = _GENERIC[t]
        return mr.replace("{v}", w), en.replace("{e}", e).replace("{v}", e)

    def _view(self, heard="", understood=False, parsed=None, preface=("", ""), help_=False, extra=None) -> dict:
        f = self.field
        v = {
            "heard": heard, "understood": understood, "parsed": parsed,
            "awaiting": "confirm" if self.stage == "confirm" else "value",
            "field": {"id": f["id"], "type": f["type"]} if f else None,
            "confirm_prompt_mr": "", "confirm_prompt_en": "",
            "prompt_mr": "", "prompt_en": "", "help_mr": "", "help_en": "",
            "progress": self._progress(), "need_typed": self.need_typed, "done": self.done,
        }
        pmr, pen = preface
        if f and not self.done:
            v["help_mr"], v["help_en"] = f.get("help_mr", ""), f.get("help_en", "")
            core_mr, core_en = f.get("prompt_mr", ""), f.get("prompt_en", "")
            if self.stage == "confirm":
                v["prompt_mr"], v["prompt_en"] = core_mr, core_en
                v["confirm_prompt_mr"], v["confirm_prompt_en"] = self._confirm_text(f, self.pending)
                say_mr, say_en = v["confirm_prompt_mr"], v["confirm_prompt_en"]
            else:
                v["prompt_mr"], v["prompt_en"] = f"{pmr} {core_mr}".strip(), f"{pen} {core_en}".strip()
                say_mr, say_en = v["prompt_mr"], v["prompt_en"]
                pmr = pen = ""
            if self.stage == "confirm":
                say_mr, say_en = f"{pmr} {say_mr}".strip(), f"{pen} {say_en}".strip()
            if help_:
                say_mr, say_en = f"{say_mr} {v['help_mr']}".strip(), f"{say_en} {v['help_en']}".strip()
            v["say_mr"], v["say_en"] = say_mr, say_en
        else:
            v["say_mr"], v["say_en"] = self.summary
        if self.done:
            v.update(collected=dict(self.form), flags=self.flags,
                     summary_mr=self.summary[0], summary_en=self.summary[1],
                     disclaimer_mr=self.pack.get("disclaimer_mr", ""),
                     disclaimer_en=self.pack.get("disclaimer_en", ""))
        if self.stopped:
            v.update(stopped=True, summary_mr=self.summary[0], summary_en=self.summary[1])
        if extra:
            v.update(extra)
        return v

    # ------------------------------------------------------------ public API
    def start(self) -> dict:
        if not self.fields:
            return self._finish()
        return self._view(preface=("नमस्कार! मी तुम्हाला फॉर्म भरायला मदत करेन. एकेक प्रश्न विचारेन.",
                                   "Hello! I will help you fill the form, one question at a time."))

    def turn(self, text: str) -> dict:
        self.touched = _now()
        text = (text or "").strip()
        if self.done or self.stopped:
            return self._view(heard=text)
        if not text:
            return self.not_heard()
        if self.stage == "confirm":
            return self._turn_confirm(text)
        return self._turn_ask(text)

    def not_heard(self) -> dict:
        self.touched = _now()
        if self.done or self.stopped:
            return self._view()
        return self._fail(("ऐकू आले नाही. कृपया पुन्हा सांगा.", "I could not hear you. Please say it again."),
                          heard="")

    def typed(self, value: str) -> dict:
        """'Type it instead' path: typed text is visible to the user, so no spoken confirmation."""
        self.touched = _now()
        value = (value or "").strip()
        if self.done or self.stopped:
            return self._view(heard=value)
        f = self.field
        v = self._parse(f, value)
        if v is None:
            return self._fail(*self._bad_msg(f, value), heard=value, typed=True)
        return self._commit(v, heard=value)

    def reset_fields_privacy(self) -> None:
        self.form.clear()
        self.pending = None

    # ------------------------------------------------------------ parsing
    def _parse(self, f: dict, text: str):
        t = f["type"]
        if t == "name":
            n = nlu.clean_name(text)
            return n if len(n) >= 2 and len(n) <= 80 else None
        if t == "yesno":
            return nlu.parse_yesno(text)
        if t == "date":
            return nlu.parse_date(text)
        n = nlu.parse_int(text) if t == "int" else nlu.parse_amount(text)
        if n is None:
            return None
        lo, hi = f.get("min"), f.get("max")
        if (lo is not None and n < lo) or (hi is not None and n > hi):
            return None
        return n

    def _bad_msg(self, f: dict, text: str):
        """Gentle message, distinguishing 'out of range' from 'not understood'."""
        t = f["type"]
        if t in ("int", "amount"):
            raw = nlu.parse_int(text)
            if raw is not None:
                return (("ही संख्या बरोबर वाटत नाही. कृपया पुन्हा सांगा.",
                         "That number does not look right. Please say it again."),)
        return (None,)

    # ------------------------------------------------------------ turns
    def _turn_ask(self, text: str) -> dict:
        f = self.field
        # commands only when the utterance does not itself carry a valid value
        val = self._parse(f, text)
        cmd = nlu.parse_command(text) if (val is None or f["type"] == "name") else None
        if cmd and f["type"] == "name" and val is not None and len(text.split()) > 2:
            cmd = None  # a long phrase is more likely a name than a command
        if cmd:
            return self._command(cmd, text)
        if val is None:
            pre = self._bad_msg(f, text)[0]
            return self._fail(*((pre,) if pre else ()), heard=text)
        if f["type"] in _CONFIRM_TYPES:
            self.pending, self.stage = val, "confirm"
            self.fails = 0
            return self._view(heard=text, understood=True, parsed={"field": f["id"], "value": val})
        return self._commit(val, heard=text)

    def _turn_confirm(self, text: str) -> dict:
        f = self.field
        yn = nlu.parse_yesno(text)
        if yn is True:
            return self._commit(self.pending, heard=text)
        if yn is False:
            new = self._parse(f, text)  # "नाही, अठ्ठेचाळीस" -> corrected value offered for confirmation
            if new is not None and new != self.pending and f["type"] != "name":
                self.pending = new
                return self._view(heard=text, understood=True, parsed={"field": f["id"], "value": new})
            self.stage, self.pending, self.fails = "ask", None, 0
            return self._view(heard=text, preface=("ठीक आहे, पुन्हा सांगा.", "Okay, please tell me again."),
                              help_=True)
        cmd = nlu.parse_command(text)
        if cmd == "repeat":
            return self._view(heard=text)
        if cmd:
            self.stage, self.pending = "ask", None
            return self._command(cmd, text)
        self.fails += 1
        if self.fails >= MAX_FAILS:
            self.need_typed = True
        return self._view(heard=text, preface=("कृपया फक्त 'हो' किंवा 'नाही' म्हणा.",
                                               "Please just say 'yes' or 'no'."))

    def _command(self, cmd: str, heard: str) -> dict:
        f = self.field
        if cmd == "repeat":
            return self._view(heard=heard, help_=True)
        if cmd == "back":
            if self.idx == 0:
                return self._view(heard=heard, preface=("हा पहिलाच प्रश्न आहे.", "This is the first question."))
            self.idx -= 1
            self.form.pop(self.field["id"], None)
            self._reset_field()
            return self._view(heard=heard, preface=("ठीक आहे, मागच्या प्रश्नाकडे जाऊ.", "Okay, going back."))
        if cmd == "skip":
            if f.get("required", True):
                return self._view(heard=heard, help_=True, preface=(
                    "हे सांगणे आवश्यक आहे, सोडता येणार नाही.", "This one is required, it cannot be skipped."))
            self.form.pop(f["id"], None)
            return self._advance(heard)
        if cmd == "stop":
            self.stopped = True
            self.reset_fields_privacy()
            self.summary = ("ठीक आहे, थांबलो. तुम्हाला हवे तेव्हा पुन्हा सुरू करा.",
                            "Okay, stopped. You can start again whenever you like.")
            return self._view(heard=heard)
        return self._view(heard=heard)

    def _reset_field(self):
        self.stage, self.pending, self.fails, self.need_typed = "ask", None, 0, False

    def _fail(self, msg=None, heard="", typed=False) -> dict:
        self.fails += 1
        if self.fails >= MAX_FAILS:
            self.need_typed = True
        if msg is None:
            if self.fails == 1:
                msg = ("माफ करा, मला समजले नाही. कृपया पुन्हा सांगा.", "Sorry, I did not understand. Please say it again.")
            elif self.fails == 2:
                msg = ("हळू आणि स्पष्ट सांगा, मी ऐकतेय.", "Please speak slowly and clearly, I am listening.")
            else:
                msg = ("आपण हे टाईप करूनही लिहू शकता.", "You can also type it instead.")
        elif self.need_typed:
            msg = (msg[0] + " आपण हे टाईप करूनही लिहू शकता.", msg[1] + " You can also type it instead.")
        return self._view(heard=heard, preface=msg, help_=True)

    def _commit(self, value, heard="") -> dict:
        f = self.field
        self.form[f["id"]] = value
        return self._advance(heard, parsed={"field": f["id"], "value": value})

    def _advance(self, heard="", parsed=None) -> dict:
        self.idx += 1
        self._reset_field()
        if self.idx >= len(self.fields):
            return self._finish(heard, parsed)
        return self._view(heard=heard, understood=True, parsed=parsed,
                          preface=("ठीक आहे.", "Okay.") if parsed else ("ठीक आहे, पुढचा प्रश्न.", "Okay, next question."))

    # ------------------------------------------------------------ finish
    def _finish(self, heard="", parsed=None) -> dict:
        from app import schemes  # lazy: the pack engine is built separately
        self.done = True
        try:
            flags = list(schemes.validate_form(self.scheme_id, dict(self.form)) or [])
        except Exception:
            flags = []
        order = {"high": 0, "medium": 1, "low": 2}
        flags.sort(key=lambda x: order.get(x.get("severity"), 3))
        self.flags = flags
        self.summary = _summary(flags)
        return self._view(heard=heard, understood=True, parsed=parsed)


def _spoken(text: str) -> str:
    """Digits and rupee amounts to Marathi words, so TTS does not mangle '300,000'."""
    import re

    def words(m):
        try:
            return rb.number_to_words(int(m.group(1).replace(",", "")))
        except (ValueError, OverflowError, KeyError):
            return m.group(0)
    text = re.sub(r"₹\s?(\d[\d,]*)", lambda m: words(m) + " रुपये", text)
    return re.sub(r"(?<![\w.])(\d[\d,]*)(?![\w])", words, text)


def _summary(flags: list) -> tuple[str, str]:
    if not flags:
        return ("तुमची माहिती तपासली. काही अडचण सापडली नाही. तरीही अर्ज करण्यापूर्वी अधिकृत कार्यालयात खात्री करा.",
                "I checked your answers and found no problems. Still, please confirm with the official office before applying.")
    n = len(flags)
    top = flags[:5]
    mr = f"{rb.number_to_words(n)} अडचणी सापडल्या. " + " ".join(f"{i}. {_spoken(f.get('mr', ''))}" for i, f in enumerate(top, 1))
    en = f"{n} issue{'s' if n != 1 else ''} found. " + " ".join(f"{i}. {f.get('en', '')}" for i, f in enumerate(top, 1))
    if n > len(top):
        mr += " बाकीचे स्क्रीनवर पहा."
        en += " See the screen for the rest."
    return mr.strip(), en.strip()


# ---------------------------------------------------------------- sessions

def _purge() -> None:
    t = _now()
    for sid in [s for s, d in _SESSIONS.items() if t - d.touched > TTL_SECONDS]:
        _SESSIONS.pop(sid, None)


def create_session(pack: dict) -> tuple[str, Dialog]:
    _purge()
    sid = secrets.token_urlsafe(24)
    d = Dialog(pack)
    _SESSIONS[sid] = d
    return sid, d


def get_session(sid: str) -> Dialog | None:
    _purge()
    return _SESSIONS.get(sid or "")


def drop_session(sid: str) -> None:
    _SESSIONS.pop(sid, None)
