"""Turns a Marathi grievance transcript into a structured record via OpenRouter. Nothing is guessed: unknown fields say so."""
from __future__ import annotations

import json
import logging
import re
import os
from typing import Dict, Optional, Tuple

import httpx

from .. import config

log = logging.getLogger("grievance.analysis")
NA = "नमूद नाही"

# key -> (Marathi label, English label, Marathi department, English department)
CATEGORIES: Dict[str, Tuple[str, str, str, str]] = {
    "water": ("पाणीपुरवठा", "Water supply", "पाणीपुरवठा विभाग", "Water Supply Department"),
    "roads": ("रस्ते व वाहतूक", "Roads and transport", "सार्वजनिक बांधकाम विभाग", "Public Works Department"),
    "electricity": ("वीज", "Electricity", "वीज वितरण कंपनी", "Electricity Distribution Company"),
    "sanitation": ("स्वच्छता व कचरा", "Sanitation and waste", "स्वच्छता विभाग (ग्रामपंचायत / नगरपालिका)", "Sanitation (Gram Panchayat / Municipal)"),
    "health": ("आरोग्य", "Health", "आरोग्य विभाग", "Health Department"),
    "education": ("शिक्षण", "Education", "शिक्षण विभाग", "Education Department"),
    "ration": ("रेशन व अन्नधान्य", "Ration and food supply", "अन्न व नागरी पुरवठा विभाग", "Food and Civil Supplies Department"),
    "land": ("जमीन व महसूल", "Land and revenue", "महसूल विभाग", "Revenue Department"),
    "police": ("पोलीस व सुरक्षा", "Police and safety", "पोलीस विभाग", "Police Department"),
    "schemes": ("शासकीय योजना", "Government schemes", "संबंधित योजना कार्यालय", "Concerned scheme office"),
    "conduct": ("कर्मचाऱ्यांचे वर्तन / भ्रष्टाचार", "Staff conduct or corruption", "दक्षता व तक्रार निवारण कक्ष", "Vigilance and Grievance Cell"),
    "other": ("इतर", "Other", "सामान्य प्रशासन विभाग", "General Administration"),
}
PRIORITIES: Dict[str, Tuple[str, str]] = {"critical": ("अत्यंत तातडीचे", "Critical"), "high": ("तातडीचे", "High"), "medium": ("सामान्य", "Medium"), "low": ("कमी", "Low")}

FIELDS = ("category", "priority", "summary_mr", "summary_en", "transcript_english", "location", "duration", "requested_action")

SYSTEM_PROMPT = f"""You are a grievance-intake analyst for a Marathi-speaking citizen helpline in Maharashtra, India.
You receive the speech-to-text transcript of a citizen's spoken grievance in Marathi. It may contain recognition errors and dialect words.

Extract information STRICTLY from what the citizen said. Never invent places, dates, names, officials or amounts.
If something is not stated, use exactly "{NA}".

Return ONLY one JSON object (no markdown, no commentary) with exactly these keys:
{{
  "category": one of {list(CATEGORIES)},
  "priority": one of {list(PRIORITIES)},
  "summary_mr": "1-2 sentence neutral summary of the grievance in Marathi (Devanagari)",
  "summary_en": "the same summary in English",
  "transcript_english": "faithful English translation of the whole transcript",
  "location": "village, ward, street or place the citizen mentions, in Marathi, or {NA}",
  "duration": "how long the problem has existed, in Marathi, only if stated, or {NA}",
  "requested_action": "what the citizen wants done, in Marathi, one short sentence, or {NA}"
}}

Priority guide: critical = immediate danger to life or health, violence, medical emergency; high = an essential service (drinking water,
electricity, health care) has failed for days, or children, elderly or sick people are affected; medium = an ordinary problem needing action;
low = a suggestion, query or minor inconvenience.
"""


class AnalysisError(Exception):
    pass


def _extract_json(text: str) -> Dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b <= a:
        raise AnalysisError("no JSON in response")
    return json.loads(text[a:b + 1])


def _clean(v) -> str:
    if v is None or isinstance(v, (dict, list)):
        return NA
    t = " ".join(str(v).split())
    return NA if t.lower().strip(" .") in {"", "none", "null", "n/a", "na", "unknown", "not stated", "not mentioned", "not specified"} else t


def normalise(raw: Dict) -> Dict[str, str]:
    out = {f: _clean(raw.get(f)) for f in FIELDS}
    cat = out["category"].lower().strip()
    out["category"] = cat if cat in CATEGORIES else "other"
    pri = out["priority"].lower().strip()
    out["priority"] = pri if pri in PRIORITIES else "medium"
    return out


DEFAULT_MODELS = "nvidia/nemotron-3-ultra-550b-a55b:free,google/gemma-4-31b-it:free"


# Categories that clearly mean a village or city problem, not one with a scheme application.
CIVIC = {"water", "roads", "electricity", "sanitation", "health", "education", "ration", "land", "police"}


def analyse(transcript: str, scheme_name: str = "") -> Tuple[Dict[str, str], str]:
    """Returns (fields, model). Raises AnalysisError when no model can be used."""
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if config.mock_mode() or not key:
        raise AnalysisError("analysis not configured")
    models = [m.strip() for m in config.env("OPENROUTER_MODELS", DEFAULT_MODELS).split(",") if m.strip()]
    last: Optional[Exception] = None
    context = (f'Context: filed from the help page of the government scheme "{scheme_name}". Use category "schemes" for any problem with '
               "applying for it, its payments, documents, eKYC, age or income proof, or the linked bank account. Use another category only "
               "when the grievance is plainly about something else.\n") if scheme_name else ""
    for model in models:
        try:
            r = httpx.post("https://openrouter.ai/api/v1/chat/completions", timeout=40,
                           headers={"Authorization": f"Bearer {key}", "X-Title": "Seva Sakhi grievance"},
                           json={"model": model, "temperature": 0, "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                                                                             {"role": "user", "content": context + f'Marathi transcript:\n"""\n{transcript}\n"""'}]})
            if r.status_code != 200:
                raise AnalysisError(f"HTTP {r.status_code}")
            content = r.json()["choices"][0]["message"].get("content") or ""
            return normalise(_extract_json(content)), model
        except (AnalysisError, httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            last = exc
            log.warning("Analysis with %s failed: %s", model, str(exc)[:120])
    raise AnalysisError(f"all models failed: {last}")


def manual_review(transcript: str) -> Dict[str, str]:
    """Used when automatic analysis is unavailable: the grievance is still saved, nothing is guessed."""
    short = transcript if len(transcript) <= 220 else transcript[:217] + "…"
    return {"category": "other", "priority": "medium", "summary_mr": short, "summary_en": NA, "transcript_english": NA, "location": NA,
            "duration": NA, "requested_action": NA}
