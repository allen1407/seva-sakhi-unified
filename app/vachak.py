"""Kagad Vachak: explains a letter, SMS or notice in plain Marathi (what it is, what to do, by when) and warns about scams.

Two layers. Fixed rules always run on the text and catch scam patterns (OTP, fees, links) and common rejection reasons.
An AI model, when one is reachable, reads a photo, explains it and fills in the rest. Nothing is guessed: a missing date says so.
Nothing the person sends is stored or logged.
"""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Dict, List, Optional

import httpx

from . import config, schemes
from .grievance.analysis import _extract_json

log = logging.getLogger("vachak")
NA = "नमूद नाही"
DEFAULT_MODELS = ("meta/muse-ember-1.1:free,google/gemma-4-31b-it:free,google/gemma-4-26b-a4b-it:free,"
                  "nvidia/nemotron-3.5-super-vl:free")
BUDGET_SECONDS = 50  # the whole request must finish inside the host's time limit

KINDS = ("rejection", "payment_stopped", "payment_received", "deadline_notice", "document_request", "approval", "info", "suspicious", "other")
REASONS = ("name_mismatch", "ekyc", "bank_link", "documents", "income", "age", "unknown")

# what the plain Marathi / English sentence says when only the fixed rules could read the text
KIND_SENTENCE = {
    "rejection": ("हा संदेश सांगतो की तुमचा अर्ज नाकारला गेला आहे.", "This message says your application was rejected."),
    "payment_stopped": ("हा संदेश सांगतो की तुमचे पैसे थांबवले गेले आहेत.", "This message says your payment has been stopped."),
    "payment_received": ("हा संदेश सांगतो की तुमच्या खात्यात पैसे जमा झाले आहेत.", "This message says money was paid into your account."),
    "deadline_notice": ("या संदेशात एक अंतिम तारीख दिली आहे.", "This message gives a deadline."),
    "document_request": ("या संदेशात काही कागदपत्रे मागितली आहेत.", "This message asks for some documents."),
    "approval": ("हा संदेश सांगतो की तुमचा अर्ज मंजूर झाला आहे.", "This message says your application was approved."),
}
REASON_STEPS = {
    "name_mismatch": ("आधार आणि बँकेवरील नाव सारखे आहे का ते तपासा आणि चूक दुरुस्त करा.", "Check that the Aadhaar and bank names match, and correct the mistake."),
    "ekyc": ("ई-केवायसी पूर्ण करा.", "Complete eKYC."),
    "bank_link": ("बँक खाते आधारशी जोडा.", "Link the bank account to Aadhaar."),
    "documents": ("लागणारी कागदपत्रे तयार करा.", "Get the required documents ready."),
    "income": ("उत्पन्नाचा दाखला आणि उत्पन्न तपासा.", "Check the income certificate and income."),
    "age": ("वयाची अट पूर्ण होते का ते तपासा.", "Check that you meet the age condition."),
}

# ---------------------------------------------------------------- fixed rules: scam signs
# (id, regex, severity, Marathi, English). Latin words are matched on their own; Devanagari by substring.
_L = lambda w: rf"(?<![a-z0-9]){w}(?![a-z0-9])"
SCAM_RULES = [
    ("otp", re.compile(_L("otp") + r"|ओटीपी|" + _L("pin") + r"|पिन नंबर|पिन क्रमांक|" + _L("cvv") + r"|पासवर्ड|" + _L("password"), re.I), "high",
     "या संदेशात ओटीपी, पिन किंवा पासवर्ड मागितला आहे. तो कोणालाही सांगू नका.",
     "This message asks for an OTP, PIN or password. Never share it with anyone."),
    ("fee", re.compile(r"प्रक्रिया शुल्क|शुल्क भरा|फी भरा|पैसे भरा|रक्कम भरा|पेमेंट करा|" + _L("processing fee") + r"|" + _L("registration fee")
                       + r"|" + _L("pay") + r"\s*(?:rs\.?|inr|₹)|" + _L("upi") + r"|" + _L("gpay") + r"|" + _L("phonepe") + r"|" + _L("paytm"), re.I), "high",
     "या संदेशात पैसे किंवा शुल्क मागितले आहे. सरकारी योजनेचा लाभ मिळवण्यासाठी असे पैसे देण्याआधी सेविकेकडून खात्री करा.",
     "This message asks you to pay money or a fee. Check with your sevika before paying anything to get a scheme benefit."),
    ("apk", re.compile(r"\.apk\b|" + _L("install") + r"\s+(?:the\s+)?app|अॅप इन्स्टॉल|ॲप इन्स्टॉल", re.I), "high",
     "या संदेशात अॅप डाउनलोड करायला सांगितले आहे. अनोळखी अॅप कधीही घेऊ नका.",
     "This message asks you to install an app. Never install an app from a message."),
    ("link", re.compile(r"https?://|www\.|bit\.ly|tinyurl|t\.co/|\.in/[a-z0-9]{4,}|\.xyz|\.top\b|\.cc\b", re.I), "medium",
     "या संदेशात लिंक आहे. लिंकवर दाबण्यापूर्वी तो खरा आहे का ते तपासा.",
     "This message has a link. Check that it is genuine before you tap it."),
    ("urgent", re.compile(r"आजच|त्वरित|तात्काळ|२४ तास|24 hours|" + _L("urgent") + r"|" + _L("immediately") + r"|खाते बंद|खाते ब्लॉक|" + _L("blocked") + r"|" + _L("suspended"), re.I), "medium",
     "संदेश घाई करायला लावतो. घाई करायला लावणे हे फसवणुकीचे लक्षण असू शकते.",
     "The message pushes you to hurry. Pressure to act fast can be a sign of fraud."),
    ("ids", re.compile(r"आधार (?:क्रमांक|नंबर) पाठवा|खाते (?:क्रमांक|नंबर) पाठवा|" + _L("send") + r"\s+(?:your\s+)?(?:aadhaar|account number)", re.I), "medium",
     "या संदेशात आधार किंवा खाते क्रमांक मागितला आहे. फोन किंवा संदेशातून असे क्रमांक देऊ नका.",
     "This message asks for your Aadhaar or account number. Do not give these over phone or message."),
]
GENERAL_WARNING = ("सहसा सरकारी योजनेचे कार्यालय संदेशातून ओटीपी किंवा पैसे मागत नाही. संशय असल्यास आधी अंगणवाडी सेविकेकडून खात्री करा.",
                   "A scheme office does not normally ask for an OTP or money by message. If in doubt, check with your Anganwadi worker first.")

# ---------------------------------------------------------------- fixed rules: what the message is about
_KIND_RULES = [
    ("payment_stopped", re.compile(r"थांबव|हप्ता.{0,25}(?:जमा झाला नाही|मिळाला नाही)|payment.{0,20}(?:stopped|on hold|withheld)|पैसे जमा.{0,15}नाही", re.I)),
    ("rejection", re.compile(r"नाकारण|नामंजूर|अपात्र|" + _L("rejected") + r"|" + _L("ineligible") + r"|" + _L("declined"), re.I)),
    ("approval", re.compile(r"मंजूर झाल|पात्र ठरला|पात्र ठरल|" + _L("approved") + r"|" + _L("sanctioned"), re.I)),
    ("payment_received", re.compile(r"जमा झाले|जमा करण्यात आले|credited|" + _L("deposited"), re.I)),
    ("document_request", re.compile(r"कागदपत्र|दाखला|" + _L("documents?") + r"\s+(?:required|needed|pending)", re.I)),
    ("deadline_notice", re.compile(r"पूर्वी|अंतिम तारीख|शेवटची तारीख|" + _L("deadline") + r"|" + _L("last date"), re.I)),
]
_REASON_RULES = [
    ("name_mismatch", re.compile(r"नाव.{0,50}(?:जुळत नाही|वेगळे|भिन्न)|" + _L("name") + r".{0,40}(?:mismatch|does not match|not match)", re.I)),
    ("ekyc", re.compile(r"ई-?केवायसी|" + _L("e-?kyc"), re.I)),
    ("bank_link", re.compile(r"आधार.{0,30}(?:लिंक|जोड|सीडिंग)|" + _L("dbt") + r"|" + _L("seeding"), re.I)),
    ("income", re.compile(r"उत्पन्न|" + _L("income"), re.I)),
    ("age", re.compile(r"वयोमर्यादा|वयाची अट|" + _L("age limit"), re.I)),
    ("documents", re.compile(r"कागदपत्र|दाखला|" + _L("documents?"), re.I)),
]
# a deadline phrase the person can read back: "१५ जानेवारी २०२७", "15/01/2027", "15 January 2027"
_DATE = re.compile(r"[०-९0-9]{1,2}\s*(?:/|-|\.)\s*[०-९0-9]{1,2}\s*(?:/|-|\.)\s*[०-९0-9]{2,4}|[०-९0-9]{1,2}\s+(?:जानेवारी|फेब्रुवारी|मार्च|एप्रिल|मे|जून|जुलै|ऑगस्ट|सप्टेंबर|ऑक्टोबर|नोव्हेंबर|डिसेंबर|january|february|march|april|may|june|july|august|september|october|november|december)[a-z]*\s*[०-९0-9]{0,4}", re.I)


def scam_warnings(text: str) -> List[dict]:
    """Scam signs found in the text. Always run, with or without an AI model."""
    found = [{"id": i, "severity": sev, "mr": mr, "en": en} for i, rx, sev, mr, en in SCAM_RULES if rx.search(text or "")]
    if any(w["severity"] == "high" for w in found):
        found.append({"id": "general", "severity": "info", "mr": GENERAL_WARNING[0], "en": GENERAL_WARNING[1]})
    return found


def read_by_rules(text: str) -> dict:
    """What fixed rules can tell about the text: kind, reason and a deadline if one is written."""
    kind = next((k for k, rx in _KIND_RULES if rx.search(text or "")), "other")
    reason = next((k for k, rx in _REASON_RULES if rx.search(text or "")), "unknown")
    m = _DATE.search(text or "")
    return {"kind": kind, "reason": reason, "deadline": " ".join(m.group(0).split()) if m else ""}


# ---------------------------------------------------------------- the AI model
def _system_prompt() -> str:
    names = "; ".join(f'{s["id"]} = {s["name_en"]}' for s in schemes.list_schemes())
    return f"""You explain letters, SMS messages and notices to Marathi-speaking citizens of Maharashtra, India, in very simple Marathi.
The input is the text of a message or a photo of one. It may be about a government scheme ({names}), a bank, or something else.

Use ONLY what the message says. Never invent a date, amount, reason, office or phone number. If something is not stated, use exactly "{NA}".
Write for someone who reads little: short sentences, no officialese.

Return ONLY one JSON object (no markdown, no commentary) with exactly these keys:
{{
  "text_read": "the exact text of the message as written (for a photo, copy it out faithfully)",
  "kind": one of {list(KINDS)},
  "scheme": one of {[s["id"] for s in schemes.list_schemes()]} or "" if the message is not about one of them,
  "reason": if the message rejects or stops something, the stated reason: one of {list(REASONS)}; otherwise "unknown",
  "what_mr": "1-2 short sentences in Marathi (Devanagari): what this message is and what it says",
  "what_en": "the same in English",
  "do_mr": ["up to 3 short Marathi steps: what the person must do, only if the message says or clearly implies it"],
  "do_en": ["the same steps in English"],
  "by_when_mr": "the deadline exactly as written, in Marathi, or {NA}",
  "by_when_en": "the deadline in English, or Not stated",
  "suspicious": true or false (true if it asks for an OTP, PIN, fee, an app install or a suspicious link, or looks like a scam),
  "why_suspicious_mr": "one short Marathi sentence on why, or an empty string"
}}
If the photo is unreadable, return "text_read": "" and leave the rest empty."""


def _models() -> List[str]:
    return [m.strip() for m in config.env("VACHAK_MODELS", DEFAULT_MODELS).split(",") if m.strip()]


class VachakError(Exception):
    pass


def ask_model(text: str = "", image: Optional[bytes] = None, mime: str = "image/jpeg") -> Dict:
    """One JSON answer from the first model that works. Raises VachakError when none can be used."""
    import base64
    import os
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if config.mock_mode() or not key:
        raise VachakError("not configured")
    if image:
        user = [{"type": "text", "text": "Read and explain this message."},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(image).decode()}"}}]
    else:
        user = f'Message text:\n"""\n{text}\n"""'
    started, last = time.monotonic(), None
    for model in _models():
        left = BUDGET_SECONDS - (time.monotonic() - started)
        if left < 6:
            break
        try:
            r = httpx.post("https://openrouter.ai/api/v1/chat/completions", timeout=min(30, left),
                           headers={"Authorization": f"Bearer {key}", "X-Title": "Seva Sakhi Kagad Vachak"},
                           json={"model": model, "temperature": 0,
                                 "messages": [{"role": "system", "content": _system_prompt()}, {"role": "user", "content": user}]})
            if r.status_code != 200:
                raise VachakError(f"HTTP {r.status_code}")
            return _extract_json(r.json()["choices"][0]["message"].get("content") or "")
        except (VachakError, httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            last = exc
            log.warning("Kagad Vachak model %s failed: %s", model, str(exc)[:100])
    raise VachakError(f"no model could be used: {last}")


# ---------------------------------------------------------------- assembling the answer
def _clean(v, limit: int = 400) -> str:
    if v is None or isinstance(v, (dict, list)):
        return ""
    return " ".join(str(v).split())[:limit]


def _steps(v) -> List[str]:
    if isinstance(v, str):
        v = [v]
    return [s for s in (_clean(x, 200) for x in (v or [])[:3]) if s] if isinstance(v, list) else []


def next_steps(kind: str, reason: str, scam: bool) -> List[str]:
    """Where to send the person from here: 'form_check' (check the form) and/or 'grievance'."""
    if scam:
        return []
    out = []
    if reason in REASON_STEPS and kind in ("rejection", "document_request", "payment_stopped", "deadline_notice"):
        out.append("form_check")
    if kind in ("rejection", "payment_stopped"):
        out.append("grievance")
    return out


def explain(text: str = "", image: Optional[bytes] = None, mime: str = "image/jpeg") -> dict:
    """The full answer for one message. A photo needs a model; plain text still gets the fixed rules when no model can be reached."""
    raw: Dict = {}
    mode = "ai"
    try:
        raw = ask_model(text, image, mime)
    except VachakError as exc:
        if image:
            raise
        log.warning("Explaining with fixed rules only: %s", exc)
        mode = "rules-only"
    read = _clean(raw.get("text_read"), 4000) if image else (text or "")
    if image and not read:
        raise VachakError("unreadable")
    rules = read_by_rules(read)
    kind = raw.get("kind") if raw.get("kind") in KINDS else rules["kind"]
    if kind == "other" and rules["kind"] != "other":
        kind = rules["kind"]
    reason = raw.get("reason") if raw.get("reason") in REASONS else "unknown"
    if reason == "unknown":
        reason = rules["reason"]
    known = {s["id"] for s in schemes.list_schemes()}
    scheme = raw.get("scheme") if raw.get("scheme") in known else ""
    warnings = scam_warnings(read)
    if raw.get("suspicious") is True and not any(w["severity"] == "high" for w in warnings):
        why = _clean(raw.get("why_suspicious_mr"), 200)
        warnings.append({"id": "ai", "severity": "medium", "mr": why or "हा संदेश संशयास्पद वाटतो. आधी अंगणवाडी सेविकेकडून खात्री करा.",
                         "en": "This message looks suspicious. Check with your Anganwadi worker first."})
    scam = any(w["severity"] == "high" for w in warnings) or raw.get("suspicious") is True and kind == "suspicious"

    what_mr, what_en = _clean(raw.get("what_mr")), _clean(raw.get("what_en"))
    do_mr, do_en = _steps(raw.get("do_mr")), _steps(raw.get("do_en"))
    if not what_mr and kind in KIND_SENTENCE:
        what_mr, what_en = KIND_SENTENCE[kind]
    if not do_mr and reason in REASON_STEPS and kind in ("rejection", "payment_stopped", "document_request"):
        do_mr, do_en = [REASON_STEPS[reason][0]], [REASON_STEPS[reason][1]]
    by_mr = _clean(raw.get("by_when_mr")) or rules["deadline"] or NA
    by_en = _clean(raw.get("by_when_en")) or (rules["deadline"] if rules["deadline"] else "Not stated")
    if by_mr.strip() in ("", NA) and rules["deadline"]:
        by_mr = by_en = rules["deadline"]
    if scam:  # the model's own steps could repeat or even obey the message, so give fixed advice
        do_mr = ["ओटीपी, पिन किंवा पैसे देऊ नका.", "लिंकवर दाबू नका.", "संशय असल्यास अंगणवाडी सेविकेकडून खात्री करा."]
        do_en = ["Do not give any OTP, PIN or money.", "Do not tap the link.", "If in doubt, check with your Anganwadi worker."]

    steps = next_steps(kind, reason, scam)
    return {"mode": mode, "text_read": read, "kind": kind, "reason": reason, "scheme": scheme,
            "what_mr": what_mr, "what_en": what_en, "do_mr": do_mr, "do_en": do_en,
            "by_when_mr": by_mr, "by_when_en": by_en, "warnings": warnings, "scam": bool(scam), "next": steps,
            "speak_mr": spoken(warnings, what_mr, do_mr, by_mr, mode)}


def spoken(warnings: List[dict], what_mr: str, do_mr: List[str], by_mr: str, mode: str) -> str:
    """The whole explanation as one piece of spoken Marathi."""
    parts = []
    loud = [w["mr"] for w in warnings if w["severity"] == "high"]
    if loud:
        parts.append("सावध राहा. हा संदेश फसवणुकीसारखा वाटतो. " + " ".join(loud))
    elif warnings:
        parts.append("एक गोष्ट लक्षात ठेवा. " + warnings[0]["mr"])
    if what_mr:
        parts.append("हे काय आहे: " + what_mr)
    elif mode == "rules-only":
        parts.append("या संदेशाचे पूर्ण स्पष्टीकरण आत्ता मिळू शकले नाही.")
    if do_mr:
        words = ["पहिले", "दुसरे", "तिसरे"]
        parts.append("तुम्ही काय करायचे: " + " ".join(f"{words[i]}, {s}" for i, s in enumerate(do_mr[:3])))
    if by_mr and by_mr != NA:
        parts.append("कधीपर्यंत: " + by_mr)
    elif what_mr:
        parts.append("अंतिम तारीख संदेशात दिलेली नाही.")
    return " ".join(parts)[:1800]
