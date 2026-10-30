"""Small local BM25 retrieval over data/sources/*.txt (no downloads, no embeddings).

Source file format:
    SOURCE: <document name>          (header line, applies to all chunks in file)
    ---
    ID: <chunk id>
    <chunk text; lines starting with "- " are treated as checklist items>
    ---
    ID: ...
Tokens = Devanagari/Latin words (stopwords + very short words dropped) plus character trigrams,
which gives cheap robustness to Marathi suffixes (वय / वयाची / वयोमर्यादा).
"""
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import config

_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
STOP = set("""आहे आहेत होते आणि किंवा का की मी माझे माझा माझी मला तर हे हा ही ते त्या या यांना काय कसे कसा कशी
लाडकी लाडक्या बहीण बहिणी योजना योजनेसाठी योजनेची योजनेबद्दल योजनेत कोणती कोणता कोणते किती लागतात करा करावे करू लागेल लागते असे असा अशी नाही आहेच येथे तुम्ही आपण आम्ही the is are a an of to for and or what how""".split())
MIN_COVERAGE = 0.34  # fraction of query words that must appear in the chunk


@dataclass
class Chunk:
    id: str
    source: str
    text: str
    tokens: list = field(default_factory=list, repr=False)

    @property
    def checklist(self) -> list[str]:
        return [ln[2:].strip() for ln in self.text.splitlines() if ln.startswith("- ")]


def words(text: str) -> list[str]:
    text = text.translate(_DEV_DIGITS).lower()
    ws = re.findall(r"[ऀ-ॣ०-ॿ\w]+", text)
    return [w for w in ws if w not in STOP and len(w) >= 2]


def tokenize(text: str) -> list[str]:
    out = []
    for w in words(text):
        out.append(w)
        if len(w) >= 3:
            out += [w[i:i + 3] for i in range(len(w) - 2)]
    return out


def load_chunks(directory: Path | None = None) -> list[Chunk]:
    d = directory or config.SOURCES_DIR / "ladki_bahin"
    chunks = []
    files = sorted(d.glob("*.txt"))
    if directory is None and not files:  # legacy flat layout
        files = sorted(config.SOURCES_DIR.glob("*.txt"))
    for f in files:
        parts = f.read_text(encoding="utf-8").split("\n---")
        source = f.stem
        m = re.search(r"^SOURCE:\s*(.+)$", parts[0], re.M)
        if m:
            source = m.group(1).strip()
        for p in parts[1:]:
            p = p.strip()
            mm = re.match(r"ID:\s*(\S+)\s*\n(.*)", p, re.S)
            if not mm:
                continue
            c = Chunk(id=mm.group(1), source=source, text=mm.group(2).strip())
            c.tokens = tokenize(c.text)
            chunks.append(c)
    return chunks


def _word_hit(w: str, ctoks: set) -> bool:
    if w in ctoks:
        return True
    tris = [w[i:i + 3] for i in range(len(w) - 2)]
    return len(tris) >= 2 and sum(t in ctoks for t in tris) / len(tris) >= 0.5


class Index:
    def __init__(self, chunks: list[Chunk], k1=1.5, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.N = len(chunks)
        self.avg = (sum(len(c.tokens) for c in chunks) / self.N) if self.N else 0
        df = Counter()
        for c in chunks:
            df.update(set(c.tokens))
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(c.tokens) for c in chunks]

    def search(self, query: str, k: int = 3):
        """Returns [(score, chunk)] best first; empty if nothing relevant."""
        qt = tokenize(query)
        qw = set(words(query))
        if not qt or not self.N:
            return []
        res = []
        for c, tf in zip(self.chunks, self.tf):
            s = 0.0
            for t in qt:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * len(c.tokens) / self.avg))
            if s <= 0:
                continue
            # coverage: whole-word / 3-char-stem overlap guards against trigram noise
            ctoks = set(c.tokens)
            hit = sum(1 for w in qw if _word_hit(w, ctoks))
            if hit / max(len(qw), 1) >= MIN_COVERAGE:
                res.append((s, c))
        res.sort(key=lambda x: -x[0])
        return res[:k]


_indexes: dict[str, Index] = {}
DEFAULT_SCHEME = "ladki_bahin"


def get_index(scheme_id: str = DEFAULT_SCHEME) -> Index:
    """Per-scheme index built from the pack's knowledge_dir. KeyError for unknown scheme."""
    if scheme_id not in _indexes:
        from . import schemes
        d = config.ROOT / schemes.get_pack(scheme_id)["knowledge_dir"]
        _indexes[scheme_id] = Index(load_chunks(d))
    return _indexes[scheme_id]


def reset() -> None:
    """Drop cached indexes (tests / after editing knowledge files)."""
    _indexes.clear()
