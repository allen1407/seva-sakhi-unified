"""Settings from environment / .env (tiny loader, no extra dependency)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def api_key() -> str:
    return os.environ.get("SARVAM_API_KEY", "").strip()


def mock_mode() -> bool:
    # Mock if explicitly requested OR no key is available.
    if os.environ.get("MOCK_MODE", "").strip() in ("1", "true", "True"):
        return True
    return not api_key()


def use_llm() -> bool:
    return os.environ.get("USE_LLM", "0").strip() == "1" and not mock_mode()


def env(name: str, default: str) -> str:
    return os.environ.get(name, default)


SOURCES_DIR = ROOT / "data" / "sources"
LOG_DIR = ROOT / "logs"
NOT_FOUND_MR = "माहीत नाही, कृपया अंगणवाडी सेविकेशी संपर्क करा"
