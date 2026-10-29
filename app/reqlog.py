"""Privacy-preserving request log (JSONL) for a later dashboard.
Stores: timestamp, endpoint, mode, found/not-found, top chunk id, anonymised short text.
NEVER stores audio, raw text, IP addresses or user identifiers."""
import json
import re
import time

from . import config

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")


def anonymise(text: str) -> str:
    t = (text or "").translate(_DEV)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<EMAIL>", t)
    t = re.sub(r"\d[\d\s\-]{2,}\d|\d{2,}", "<NUM>", t)  # Aadhaar, phone, account, amounts, dates
    return t[:200]


def log_event(endpoint: str, **fields) -> None:
    rec = {"ts": int(time.time()), "endpoint": endpoint, "mock": config.mock_mode()}
    if "text" in fields:
        fields["text"] = anonymise(fields["text"])
    rec.update(fields)
    try:
        config.LOG_DIR.mkdir(exist_ok=True)
        with open(config.LOG_DIR / "requests.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass  # logging must never break the request
