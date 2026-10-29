"""Digits -> Marathi words / spoken digits for spoken confirmation.
NOTE: Marathi 1-99 are irregular; table below should be reviewed by a native speaker
(alternate spellings exist, e.g. चौऱ्याऐंशी / चौर्‍याऐंशी).
"""
import re

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")

ONES = ("शून्य एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस "
        "एकवीस बावीस तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस "
        "एकतीस बत्तीस तेहतीस चौतीस पस्तीस छत्तीस सदतीस अडतीस एकोणचाळीस चाळीस "
        "एक्केचाळीस बेचाळीस त्रेचाळीस चव्वेचाळीस पंचेचाळीस सेहेचाळीस सत्तेचाळीस अठ्ठेचाळीस एकोणपन्नास पन्नास "
        "एक्कावन्न बावन्न त्रेपन्न चोपन्न पंचावन्न छप्पन्न सत्तावन्न अठ्ठावन्न एकोणसाठ साठ "
        "एकसष्ट बासष्ट त्रेसष्ट चौसष्ट पासष्ट सहासष्ट सदुसष्ट अडुसष्ट एकोणसत्तर सत्तर "
        "एकाहत्तर बाहत्तर त्र्याहत्तर चौऱ्याहत्तर पंच्याहत्तर शहात्तर सत्याहत्तर अठ्ठ्याहत्तर एकोणऐंशी ऐंशी "
        "एक्क्याऐंशी व्याऐंशी त्र्याऐंशी चौऱ्याऐंशी पंच्याऐंशी शहाऐंशी सत्त्याऐंशी अठ्ठ्याऐंशी एकोणनव्वद नव्वद "
        "एक्क्याण्णव ब्याण्णव त्र्याण्णव चौऱ्याण्णव पंच्याण्णव शहाण्णव सत्त्याण्णव अठ्ठ्याण्णव नव्व्याण्णव").split()
assert len(ONES) == 100

HUNDREDS = {1: "एकशे", 2: "दोनशे", 3: "तीनशे", 4: "चारशे", 5: "पाचशे", 6: "सहाशे", 7: "सातशे", 8: "आठशे", 9: "नऊशे"}
MONTHS = "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split()
CURRENCY = "रुपये"


def _digits(s: str) -> str:
    return re.sub(r"[,\s]", "", str(s).translate(_DEV))


def number_to_words(n: int) -> str:
    if n < 0:
        return "उणे " + number_to_words(-n)
    if n < 100:
        return ONES[n]
    parts = []
    for unit, name in ((10_000_000, "कोटी"), (100_000, "लाख"), (1000, "हजार")):
        q, n = divmod(n, unit)
        if q:
            parts.append(f"{number_to_words(q)} {name}")
    h, r = divmod(n, 100)
    if h:
        parts.append("शंभर" if (h == 1 and r == 0) else HUNDREDS[h])
        if h == 1 and r:
            pass
    if r:
        parts.append(ONES[r])
    return " ".join(parts)


def spoken_digits(s: str, group: int = 0) -> str:
    """Digit by digit; group>0 inserts a comma pause every `group` digits (TTS pauses on commas)."""
    d = _digits(s)
    if not d.isdigit():
        raise ValueError("digits only")
    words = [ONES[int(c)] for c in d]
    if not group:
        return " ".join(words)
    return ", ".join(" ".join(words[i:i + group]) for i in range(0, len(words), group))


def aadhaar(s: str) -> str:
    d = _digits(s)
    if not re.fullmatch(r"\d{12}", d):
        raise ValueError("Aadhaar must be 12 digits")
    return spoken_digits(d, 4)


def amount(s) -> str:
    d = _digits(s)
    if not d.isdigit():
        raise ValueError("amount must be digits")
    return f"{number_to_words(int(d))} {CURRENCY}"


def date(s: str) -> str:
    """Accepts DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY or YYYY-MM-DD (ASCII or Devanagari digits)."""
    t = str(s).translate(_DEV).strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", t)
        if not m:
            raise ValueError("unrecognised date")
        d, mo, y = map(int, m.groups())
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        raise ValueError("invalid date")
    return f"{number_to_words(d)} {MONTHS[mo - 1]} {number_to_words(y)}"


def readback(kind: str, value: str) -> str:
    kind = (kind or "auto").lower()
    v = str(value).strip()
    if kind == "auto":
        d = _digits(v)
        if re.search(r"[/\-.]", v.translate(_DEV)) and re.fullmatch(r"[\d/\-. ]+", v.translate(_DEV)):
            kind = "date"
        elif re.fullmatch(r"\d{12}", d):
            kind = "aadhaar"
        else:
            kind = "amount" if len(d) <= 9 else "digits"
    fn = {"aadhaar": aadhaar, "amount": amount, "date": date, "digits": lambda x: spoken_digits(x, 4)}.get(kind)
    if not fn:
        raise ValueError("kind must be aadhaar|amount|date|digits|auto")
    return fn(v)
