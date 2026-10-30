"""Marathi NLU helpers for the spoken form-filling dialogue. Pure functions, no network.

Design rule: return None when unsure. A wrong number read back as right is worse than a re-ask.
"""
import re
import unicodedata
from datetime import date as _date
from fractions import Fraction

from .readback import MONTHS, ONES

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")

# ---------------------------------------------------------------- normalisation

_STRIP = dict.fromkeys(map(ord, "‍‌़﻿"), None)  # ZWJ, ZWNJ, nukta, BOM
_CHARMAP = {ord("ऱ"): "र", ord("ँ"): "ं", ord("ऩ"): "न", ord("ॅ"): "े", ord("ॉ"): "ो"}

_TOKEN = re.compile(r"\d+(?:\.\d+)?|[ऀ-ॣ॰-ॿA-Za-z]+")


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFC", str(text or "")).translate(_DEV)
    t = t.translate(_STRIP).translate(_CHARMAP)
    return t.replace("।", " ")  # danda


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(_norm(text).lower())


def _skeleton(w: str) -> str:
    """Consonant skeleton: tolerates vowel-length, anusvara and conjunct spelling variants."""
    out = []
    for ch in _norm(w):
        o = ord(ch)
        if 0x0915 <= o <= 0x0939:  # consonants
            ch = {"ण": "न", "ळ": "ल", "ष": "स", "श": "स", "ठ": "ट", "ढ": "ड", "थ": "त", "ध": "द",
                  "ख": "क", "घ": "ग", "फ": "प", "भ": "ब"}.get(ch, ch)
            out.append(ch)
        elif ch in "ऐएऑऒ":
            out.append("ए")
        elif ch in "इईऋ":
            out.append("इ")
        elif ch in "उऊ":
            out.append("उ")
        elif ch in "अआ":
            out.append("अ")
    return "".join(out)


# ---------------------------------------------------------------- number words

_WORDS: dict[str, int] = {}
for _i, _w in enumerate(ONES):
    _WORDS[_norm(_w)] = _i
_EXTRA = {"नउ": 9, "नव": 9, "ऐशी": 80, "एंशी": 80, "अठ्ठावीस": 28, "अठावीस": 28, "अठरा": 18,
          "एकोनीस": 19, "एकुणीस": 19, "एकोणीस": 19, "एकूणीस": 19, "एकोणतीस": 29, "एकोनतीस": 29,
          "एकोनचाळीस": 39, "एकोणचाळीस": 39, "एकोनपन्नास": 49, "एकोणपन्नास": 49, "एकोनसाठ": 59,
          "एकोणसाठ": 59, "एकोनसत्तर": 69, "एकोणसत्तर": 69, "एकोनऐंशी": 79, "एकोणऐंशी": 79,
          "एकोननव्वद": 89, "एकोणनव्वद": 89, "सत्तेचाळीस": 47, "सेचाळीस": 46, "शहाचाळीस": 46,
          "पंचेचाळीस": 45, "पंचेचाळिस": 45, "चव्वेचाळीस": 44, "चौरेचाळीस": 44, "पासष्ठ": 65,
          "सदुसष्ठ": 67, "अडुसष्ठ": 68, "पंधरा": 15, "सोळा": 16, "सतरा": 17, "चौदा": 14,
          "बारा": 12, "तेरा": 13, "अकरा": 11, "दहा": 10, "वीस": 20, "विस": 20, "तिस": 30,
          "पन्नास": 50, "साठ": 60, "सत्तर": 70, "नव्वद": 90, "नव्बद": 90, "झिरो": 0, "सुन्न": 0,
          "शुन्य": 0, "ज़ीरो": 0, "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
          "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
for _w, _v in _EXTRA.items():
    _WORDS.setdefault(_norm(_w), _v)

# skeleton fallback (only for long words, only when unambiguous)
_SKEL: dict[str, int | None] = {}
for _w, _v in list(_WORDS.items()):
    if not _w.isascii():
        _k = _skeleton(_w)
        if _k in _SKEL and _SKEL[_k] != _v:
            _SKEL[_k] = None
        else:
            _SKEL[_k] = _v

_UNITS = {"शे": 100, "शें": 100, "शेे": 100, "सौ": 100, "हजार": 1000, "हज़ार": 1000, "हजारो": 1000,
          "लाख": 100_000, "लाखो": 100_000, "कोटी": 10_000_000, "करोड": 10_000_000,
          "करोड़": 10_000_000, "hundred": 100, "thousand": 1000, "lakh": 100_000, "lac": 100_000,
          "crore": 10_000_000}
_UNITS = {_norm(k): v for k, v in _UNITS.items()}
_FRAC_NUM = {"दीड": Fraction(3, 2), "डेढ": Fraction(3, 2), "अडीच": Fraction(5, 2), "पाऊण": Fraction(3, 4)}
_FRAC_NUM = {_norm(k): v for k, v in _FRAC_NUM.items()}
_MODS = {"साडे": "half", "साड़े": "half", "सव्वा": "quarter", "पावणे": "less", "पौणे": "less"}
_MODS = {_norm(k): v for k, v in _MODS.items()}
_FILLER = {_norm(w) for w in (
    "रुपये रुपया रुपयांचे रु रू rs inr rupees rupee वर्षे वर्ष वर्षांचे वर्षाचे वय आहे आहेत होते आहे. सुमारे साधारण "
    "जवळपास अंदाजे माझे माझं माझा माझी तुमचे आमचे आमचा मला मी आणि अन्,").split()}


def _word_value(tok: str):
    """token -> int for a 0-99 word / digit string, else None."""
    if tok.isdigit():
        return int(tok)
    if tok in _WORDS:
        return _WORDS[tok]
    if len(_skeleton(tok)) >= 3 and not tok.isascii():
        return _SKEL.get(_skeleton(tok))
    return None


def _resolve(tok: str, depth: int = 0):
    """token -> list of items ('num',Fraction) | ('mod',kind) | ('unit',int), or None."""
    if re.fullmatch(r"\d+\.\d+", tok):
        return [("num", Fraction(tok))]
    if tok.isdigit():
        return [("num", Fraction(int(tok)))]
    if tok == "शंभर" or tok == "शभर":
        return [("unit", 100)]
    if tok in _UNITS:
        return [("unit", _UNITS[tok])]
    if tok in _FRAC_NUM:
        return [("num", _FRAC_NUM[tok])]
    if tok in _MODS:
        return [("mod", _MODS[tok])]
    v = _WORDS.get(tok)
    if v is not None:
        return [("num", Fraction(v))]
    if depth < 2:
        # glued forms: साडेतीन, दोनशे, अडीचशे, दोनलाख, सव्वाशे ...
        for m, kind in _MODS.items():
            if tok.startswith(m) and len(tok) > len(m):
                rest = _resolve(tok[len(m):], depth + 1)
                if rest:
                    return [("mod", kind)] + rest
        for u, mag in sorted(_UNITS.items(), key=lambda kv: -len(kv[0])):
            if tok.endswith(u) and len(tok) > len(u):
                pre = _resolve(tok[:-len(u)], depth + 1)
                if pre and not any(k == "unit" for k, _ in pre):
                    return pre + [("unit", mag)]
    v = _word_value(tok)
    if v is not None and not tok.isascii():
        return [("num", Fraction(v))]
    return None


def _evaluate(items) -> int | None:
    total = Fraction(0)
    g = Fraction(0)          # accumulated below-thousand group
    pend = None              # pending number
    pend_mod = None
    last_mag = None
    for kind, val in items:
        if kind == "mod":
            if pend is not None or pend_mod is not None:
                return None
            pend_mod = val
        elif kind == "num":
            if pend is not None:
                return None
            if pend_mod is not None:
                if pend_mod == "half":
                    val += Fraction(1, 2)
                elif pend_mod == "quarter":
                    val += Fraction(1, 4)
                else:
                    val -= Fraction(1, 4)
                pend_mod = None
            pend = val
        else:  # unit
            if pend_mod is not None:
                if pend_mod != "quarter" or pend is not None:
                    return None
                pend, pend_mod = Fraction(5, 4), None
            mult = pend if pend is not None else Fraction(1)
            pend = None
            if val == 100:
                if g != 0 or (last_mag is not None and last_mag < 100):
                    return None
                g += mult * 100
                last_mag = 100 if last_mag is None else last_mag
                # hundreds sit inside the current group; keep ordering check on bigger units only
            else:
                if last_mag is not None and last_mag <= val and last_mag != 100:
                    return None
                total += (g + mult) * val
                g = Fraction(0)
                last_mag = val
    if pend_mod is not None:
        return None
    total += g + (pend or 0)
    if total.denominator != 1:
        return None
    return int(total)


def _group_digits(t: str) -> str:
    # 50,000 / 2,50,000 / 2 50 000 / 1 00 000  -> joined digits
    pat = re.compile(r"(?<![\d.])\d{1,3}(?:[, ]\d{2})*[, ]\d{3}(?![\d])|(?<![\d.])\d{1,3}(?:,\d{2,3})+(?![\d])")
    return pat.sub(lambda m: re.sub(r"[, ]", "", m.group(0)), t)


def _number(text: str) -> int | None:
    t = _group_digits(_norm(text).lower().replace("₹", " "))
    toks = _TOKEN.findall(t)
    if not toks:
        return None
    runs: list[list] = []
    cur: list = []
    for tok in toks:
        items = None if tok in _FILLER else _resolve(tok)
        if items is None:
            if cur:
                runs.append(cur)
                cur = []
        else:
            cur.extend(items)
    if cur:
        runs.append(cur)
    if len(runs) != 1:
        return None
    return _evaluate(runs[0])


def parse_int(text: str) -> int | None:
    """Spoken/written non-negative integer, e.g. 'सत्तेचाळीस', '४७', 'अडीच हजार'. None if unsure."""
    n = _number(text)
    return n if n is not None and n >= 0 else None


def parse_amount(text: str) -> int | None:
    """Rupee amount: 'दोन लाख पन्नास हजार', 'अडीच लाख', '3 लाख', '2,50,000 रुपये'."""
    return parse_int(text)


# ---------------------------------------------------------------- yes / no

_YES_STRONG = {_norm(w) for w in ("हो होय हां हा हाँ होना yes yeah yep ya हांजी होजी जी बरोबरच ok okay ओके")
               .split()}
_YES_WEAK = {_norm(w) for w in ("बरोबर बरं बरे ठीक आहे आहेत असेल केली केले केलं आहेच आहेतच खरं खरे सही बराबर बरोबरआहे "
                               "right correct true आहे.").split()}
_NO = {_norm(w) for w in ("नाही नाहीये नाहीय नाहीत नाहि नाहीं नको नकोय नकोत नव्हे नव्हता नव्हते नव्हती "
                          "नाय चुकीचे चुकीचं चुकीचा चुकीची चूक चुकले चुकलं चुकला चुकली नसेल नसते नसतो नहीं नहि "
                          "no nope nah not wrong incorrect").split()}


def parse_yesno(text: str) -> bool | None:
    toks = _tokens(text)
    if not toks:
        return None
    neg = [i for i, t in enumerate(toks) if t in _NO]
    strong = [i for i, t in enumerate(toks) if t in _YES_STRONG]
    weak = [i for i, t in enumerate(toks) if t in _YES_WEAK]
    if neg:
        if strong:
            # e.g. "हो, नाही" / "होय नाही" - contradictory
            return None
        if len(neg) >= 2 and toks.count("नाही") + toks.count("नको") >= 2 and len(toks) <= 3:
            return False  # "नाही नाही" = emphatic no
        # double negation ("चूक नाही" = not wrong) is not supported: treat mixed wrong+not as unsure
        wrongish = {"चुकीचे", "चुकीचं", "चूक", "चुकले", "चुकलं", "चुकला", "चुकली", "चुकीचा", "चुकीची",
                    "wrong", "incorrect"}
        notish = {"नाही", "नाहीये", "नाहीय", "नाहीत", "नको", "नव्हे", "no", "not"}
        if any(toks[i] in wrongish for i in neg) and any(toks[i] in notish for i in neg):
            return None
        return False
    if strong or weak:
        return True
    return None


# ---------------------------------------------------------------- commands

_CMD = [
    ("stop", {"थांबा", "थांबव", "थांबवा", "थांबूया", "बंद", "स्टॉप", "stop", "cancel", "रद्द", "बास", "exit"}),
    ("back", {"मागे", "मागील", "मागचा", "मागचे", "मागचं", "back", "previous", "पहिल्या", "आधीचा", "आधीच्या"}),
    ("skip", {"सोडा", "सोडून", "सोड", "पुढे", "पुढचा", "पुढचे", "वगळा", "स्किप", "skip", "next"}),
    ("repeat", {"पुन्हा", "परत", "पुनः", "पुनः", "repeat", "again", "रिपीट", "पुनरावृत्ती"}),
]


def parse_command(text: str) -> str | None:
    toks = _tokens(text)
    if not toks or len(toks) > 5:
        return None
    ts = set(toks)
    for name, words in _CMD:
        if ts & {_norm(w) for w in words}:
            return name
    if "ऐकू" in ts and ("नाही" in ts or "आले" in ts or "आलं" in ts):
        return "repeat"
    return None


# ---------------------------------------------------------------- names

_NAME_FILLER = {_norm(w) for w in (
    "माझे माझं माझा माझी नाव नांव नावं नावे मी आहे आहेत आहे. म्हणजे मला लोक सगळे सर्व म्हणतात बोलतात हाक मारतात "
    "my name is i am im the this mr mrs ms smt श्रीमती श्री सौ कु कुमारी नमस्कार नमस्ते हो होय "
    "माझंच तुमचे तुमचं असे आहे नाव आहे").split()}


def clean_name(text: str) -> str:
    toks = _TOKEN.findall(unicodedata.normalize("NFC", str(text or "")).translate(_STRIP))
    toks = [t for t in toks if not t.isdigit()]
    kept = [t for t in toks if _norm(t).lower() not in _NAME_FILLER]
    kept = [t.capitalize() if t.isascii() else t for t in kept]
    return " ".join(kept).strip()


# ---------------------------------------------------------------- dates

_MONTH_NAMES = {}
for _i, _m in enumerate(MONTHS, 1):
    _MONTH_NAMES[_norm(_m)] = _i
for _alt, _i in {"आगस्ट": 8, "ऑगष्ट": 8, "ऑक्टोंबर": 10, "ऑक्टोबर": 10, "ऑक्टोबर": 10, "सप्टेंबर": 9,
                 "सप्टेम्बर": 9, "नोव्हेम्बर": 11, "नोव्हेंबर": 11, "नोव्हेबर": 11, "फेब्रुवारी": 2,
                 "फेब्रवारी": 2, "जानेवारी": 1, "जाने": 1, "एप्रिल": 4, "अप्रैल": 4, "मे": 5, "जून": 6,
                 "जुलै": 7, "डिसेंबर": 12, "डिसेम्बर": 12, "मार्च": 3, "january": 1, "february": 2,
                 "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8, "september": 9,
                 "october": 10, "november": 11, "december": 12}.items():
    _MONTH_NAMES.setdefault(_norm(_alt), _i)


def _mk_date(d: int, m: int, y: int) -> str | None:
    if not 1900 <= y <= 2100:
        return None
    try:
        return _date(y, m, d).isoformat()
    except ValueError:
        return None


def parse_date(text: str) -> str | None:
    """-> 'YYYY-MM-DD' or None. Accepts 15/03/1990, 15-3-1990, 15.03.1990, 15031990,
    '१५ मार्च १९९०', 'पंधरा मार्च एकोणीसशे नव्वद'. Two-digit years are rejected as ambiguous."""
    t = _norm(text).strip()
    m = re.search(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", t)
    if m:
        y, mo, d = map(int, m.groups())
        return _mk_date(d, mo, y)
    m = re.search(r"(?<!\d)(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{4})(?!\d)", t)
    if m:
        d, mo, y = map(int, m.groups())
        return _mk_date(d, mo, y)
    m = re.fullmatch(r"\s*(\d{2})(\d{2})(\d{4})\s*", t)
    if m:
        d, mo, y = map(int, m.groups())
        return _mk_date(d, mo, y)
    toks = _TOKEN.findall(t.lower())
    mi = [i for i, tk in enumerate(toks) if tk in _MONTH_NAMES]
    if len(mi) != 1:
        return None
    i = mi[0]
    before = " ".join(x for x in toks[:i] if x not in ("तारीख", "ला", "रोजी", "date", "on"))
    after = " ".join(x for x in toks[i + 1:] if x not in ("सन", "साली", "रोजी", "year", "in"))
    d, y = parse_int(before), parse_int(after)
    if d is None or y is None:
        return None
    return _mk_date(d, _MONTH_NAMES[toks[i]], y)
