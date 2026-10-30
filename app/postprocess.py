"""Conservative domain post-correction of Marathi ASR transcripts using data/glossary_mr.txt.

    from app.postprocess import correct_transcript
    text, changes = correct_transcript(transcript)      # changes = [(before, after), ...]

Design goals: fix known scheme terms that ASR spells differently (लाडकी बहिण, ई केवायसी, ekyc, बैंक पासबुक ...) and
touch NOTHING else. Rules:
 * Only whole glossary terms are matched (1..N consecutive tokens, spaces ignored, so "आधार कार्ड" == "आधारकार्ड").
   Single words of a multi-word term are never matched alone, so a name like "संजय" is never altered.
 * Comparison key ignores nukta, chandrabindu/anusvara, short/long i-u, ण/न, ष/श, ळ/ल, hyphens, spaces.
 * Aliases (misspellings, Latin spellings) must match exactly on that key.
 * Fuzzy matching of the canonical term: edit distance on the key, length-aware (keys < 5 chars: never fuzzy;
   5-8: 1 edit; 9-13: 2; 14+: 3), and first letter and last two key characters must agree; token count must equal the term's. This blocks inflected forms
   (बहिणींना, अर्जदार, पेन्शनर ...) from being "corrected" into the wrong word.
 * A token already equal to a canonical term is never changed. Tokens with digits (Latin or Devanagari) are barriers:
   numbers, ages, amounts and Aadhaar-like digit strings are never part of a match.
 * A few postpositions (साठी, ला, ची ...) are kept when attached to a corrected term.
Privacy: this module never logs or stores anything; `changes` holds only glossary terms. If you log, log len(changes).

Coordinator hook (app/main.py, right after STT gives `transcript`):
    transcript, _changes = postprocess.correct_transcript(transcript)
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

GLOSSARY_PATH = Path(__file__).resolve().parent.parent / "data" / "glossary_mr.txt"
SUFFIXES = sorted(["साठी", "मध्ये", "कडून", "पासून", "कडे", "च्या", "ची", "चा", "चे", "ला", "ना", "ने"], key=len, reverse=True)
_DEVA = re.compile("[\u0900-\u097f]")
_WORDCH = "\\w\u0900-\u0963\u0966-\u097f"  # word chars incl. Devanagari marks, excluding danda
_TOKEN = re.compile(rf"([^{_WORDCH}\s]*)([{_WORDCH}](?:.*[{_WORDCH}])?)?([^{_WORDCH}\s]*)")

_KEYMAP = str.maketrans({
    "\u093c": None, "\u0901": None, "\u0902": None, "\u200c": None, "\u200d": None, "-": None, "‑": None,
    "\u093f": "\u0940", "\u0941": "\u0942", "\u0907": "\u0908", "\u0909": "\u090a",
    "\u0923": "\u0928", "\u0937": "\u0936", "\u0933": "\u0932",
    "\u0949": "\u094b", "\u0945": "\u0947",
})


def key(s: str) -> str:
    """Comparison key (see module docstring)."""
    s = unicodedata.normalize("NFC", s).lower()
    s = unicodedata.normalize("NFD", s)  # split precomposed nukta letters so the nukta can be dropped
    s = unicodedata.normalize("NFC", s.translate(_KEYMAP))
    return "".join(ch for ch in s if unicodedata.category(ch)[0] in "LMN")


def max_dist(n: int) -> int:
    return 0 if n < 5 else 1 if n < 9 else 2 if n < 14 else 3


def edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


class Glossary:
    def __init__(self, lines):
        self.exact: dict[str, str] = {}      # key -> canonical
        self.terms: list[tuple[str, str]] = []  # (canonical, key)
        self.max_words = 1
        for ln in lines:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            parts = [p.strip() for p in ln.split("|") if p.strip()]
            canon = parts[0]
            k = key(canon)
            if not k:
                continue
            if k not in self.exact:
                self.exact[k] = canon
                self.terms.append((canon, k))
            for form in [canon] + parts[1:]:
                self.exact.setdefault(key(form), canon)
                self.max_words = max(self.max_words, len(form.split()) + 1)

    def lookup(self, stem: str, ntok: int = 1):
        """-> (canonical, kind) with kind 'exact'|'fuzzy', or None."""
        k = key(stem)
        if not k:
            return None
        c = self.exact.get(k)
        if c:
            return c, "exact"
        if _DEVA.search(k) and len(k) >= 5:
            best = None
            for canon, tk in self.terms:
                md = max_dist(len(tk))
                if md == 0 or k[0] != tk[0] or k[-2:] != tk[-2:] or len(canon.split()) != ntok or abs(len(k) - len(tk)) > md:
                    continue
                d = edit_distance(k, tk)
                if 0 < d <= md and (best is None or d < best[0]):
                    best = (d, canon)
            if best:
                return best[1], "fuzzy"
        return None


@lru_cache(maxsize=4)
def load_glossary(path: str | None = None) -> Glossary:
    p = Path(path) if path else GLOSSARY_PATH
    return Glossary(p.read_text(encoding="utf-8").splitlines() if p.exists() else [])


def _match(g: Glossary, raw: str, ntok: int = 1):
    """-> (replacement_text, changed) or None for one window of tokens (raw is the cores joined by one space)."""
    stems = [(raw, "")]
    k = key(raw)
    for sfx in SUFFIXES:
        if raw.endswith(sfx) and not raw[: -len(sfx)].endswith(" ") and len(key(raw[: -len(sfx)])) >= 3:
            stems.append((raw[: -len(sfx)], sfx))
    for kind in ("exact", "fuzzy"):
        for stem, sfx in stems:
            r = g.lookup(stem, ntok)
            if r and r[1] == kind:
                canon = r[0]
                if kind == "exact" and stem == canon:
                    return raw, False
                return canon + sfx, True
    return None


def correct_transcript(text: str, glossary: Glossary | None = None) -> tuple[str, list[tuple[str, str]]]:
    """-> (corrected text, [(before, after), ...]). Empty/None-safe. Whitespace and punctuation are preserved."""
    if not text or not text.strip():
        return text or "", []
    g = glossary or load_glossary()
    toks = []  # (core_start, core_end, lead, core, trail, barrier)
    for m in re.finditer(r"\S+", text):
        mm = _TOKEN.fullmatch(m.group(0))
        lead, core, trail = (mm.group(1), mm.group(2), mm.group(3)) if mm else ("", None, "")
        if core is None:
            toks.append((m.start(), m.end(), lead, "", trail, True))
            continue
        s = m.start() + len(lead)
        toks.append((s, s + len(core), lead, core, trail, bool(re.search(r"\d", core))))
    reps, changes, i, n = [], [], 0, len(toks)
    while i < n:
        if toks[i][5]:
            i += 1
            continue
        hit = None
        for size in range(min(g.max_words, n - i), 0, -1):
            w = toks[i:i + size]
            if any(t[5] for t in w):
                continue
            if any(t[4] for t in w[:-1]) or any(t[2] for t in w[1:]):  # punctuation inside the window
                continue
            raw = " ".join(t[3] for t in w)
            r = _match(g, raw, size)
            if r:
                hit = (size, w, raw, r)
                break
        if not hit:
            i += 1
            continue
        size, w, raw, (rep, changed) = hit
        if changed:
            original = text[w[0][0]:w[-1][1]]
            reps.append((w[0][0], w[-1][1], rep))
            changes.append((original, rep))
        i += size
    out = text
    for s, e, rep in reversed(reps):
        out = out[:s] + rep + out[e:]
    return out, changes
