"""Rejection Shield: pure-Python rule engine. Rule params are UNVERIFIED (third-party news) until
confirmed from the official GR - edit RULES below / the `source` strings when you have official text.

Input form keys: name_aadhaar, name_bank, age, income, has_income_cert, ekyc_done, bank_dbt_linked.
Output: list of flag dicts {rule_id, severity, mr, en, source, verified}.
"""
import re
import unicodedata

SRC = "SAMPLE - NOT OFFICIAL (unverified, third-party news); replace with official GR clause"
AGE_MIN, AGE_MAX = 21, 65
INCOME_CAP = 250000


def norm_name(s) -> str:
    """Case/space/punctuation-insensitive normalisation (NFC; keeps Devanagari + Latin letters)."""
    s = unicodedata.normalize("NFC", str(s or "")).lower()
    s = re.sub(r"[^\wऀ-ॿ ]", " ", s)
    toks = sorted(t for t in s.split() if t)  # order-insensitive (Sharma Sunita == Sunita Sharma)
    return " ".join(toks)


def _flag(rule_id, severity, mr, en):
    return {"rule_id": rule_id, "severity": severity, "mr": mr, "en": en, "source": SRC, "verified": False}


def validate(form: dict) -> list[dict]:
    flags = []
    g = form.get

    # Name mismatch Aadhaar vs bank
    na, nb = g("name_aadhaar"), g("name_bank")
    if not na or not nb:
        flags.append(_flag("R-MISSING-NAME", "warn",
                           "आधार किंवा बँकेवरील नाव दिलेले नाही; दोन्ही नावे तपासा.",
                           "Aadhaar or bank name not provided; please check both."))
    elif norm_name(na) != norm_name(nb):
        flags.append(_flag("R-NAME-MISMATCH", "high",
                           f"आधारवरील नाव ('{na}') आणि बँक खात्यावरील नाव ('{nb}') जुळत नाही. अर्ज नाकारला जाऊ शकतो; बँकेत किंवा आधारमध्ये नाव दुरुस्त करा.",
                           f"Aadhaar name ('{na}') and bank name ('{nb}') do not match; likely rejection. Correct one of them."))

    # Age
    age = g("age")
    if not isinstance(age, (int, float)) or isinstance(age, bool):
        flags.append(_flag("R-MISSING-AGE", "warn", "वय दिलेले नाही.", "Age not provided."))
    elif age < AGE_MIN or age > AGE_MAX:
        flags.append(_flag("R-AGE-RANGE", "high",
                           f"वय {int(age)} वर्षे आहे; योजनेची वयोमर्यादा {AGE_MIN} ते {AGE_MAX} वर्षे (असत्यापित) आहे. पात्रता तपासा.",
                           f"Age {int(age)} is outside {AGE_MIN}-{AGE_MAX} (unverified); check eligibility."))

    # Income
    inc = g("income")
    if isinstance(inc, (int, float)) and not isinstance(inc, bool) and inc > INCOME_CAP:
        flags.append(_flag("R-INCOME-CAP", "high",
                           f"कुटुंबाचे उत्पन्न ₹{int(inc):,} आहे; मर्यादा ₹{INCOME_CAP:,} (असत्यापित) आहे.",
                           f"Family income Rs {int(inc):,} exceeds cap Rs {INCOME_CAP:,} (unverified)."))
    elif inc is None:
        flags.append(_flag("R-MISSING-INCOME", "warn", "उत्पन्न दिलेले नाही.", "Income not provided."))

    if g("has_income_cert") is False:
        flags.append(_flag("R-INCOME-CERT", "high",
                           "उत्पन्नाचा दाखला नाही; तो तहसील/सेतू कार्यालयातून काढा.",
                           "Income certificate missing; obtain it before applying."))

    if g("ekyc_done") is False:
        flags.append(_flag("R-EKYC", "high",
                           "ई-केवायसी पूर्ण नाही; ती न केल्यास हप्ता थांबू शकतो.",
                           "eKYC not completed; payments may be withheld."))

    if g("bank_dbt_linked") is False:
        flags.append(_flag("R-DBT", "high",
                           "बँक खाते आधारशी जोडलेले (DBT) नाही; पैसे जमा होणार नाहीत. बँकेत जाऊन जोडा.",
                           "Bank account not Aadhaar/DBT-linked; payment will fail. Link it at the bank."))
    return flags
