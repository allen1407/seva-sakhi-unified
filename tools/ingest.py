"""Turn an official scheme document (.txt / .html / .pdf) into a knowledge chunk file for app/retrieval.py.

    python -m tools.ingest INPUT --source "Official name, GR no., date" \
        --out data/sources/ladki_bahin/gr.txt [--chunk-chars 600] [--id-prefix LB-GR] [--dry-run]

Output format (exactly what app.retrieval.load_chunks reads):
    SOURCE: <name>
    # comment lines
    ---
    ID: LB-GR-01
    <text; list items are lines starting with "- ">
    ---

PDF support needs `pypdf` (listed in requirements.txt; imported lazily, only for .pdf input).
Many old Marathi PDFs use legacy non-Unicode fonts (Kruti Dev, Shree-Lipi, DV-TT...) that extract as garbage.
This tool detects that and REFUSES (exit code 2) instead of writing garbage: use OCR or type the text by hand.
Always have a human read the output before it is used: ingestion is mechanical.
"""
import argparse
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

DEVA = re.compile("[ऀ-ॿ]")
LATIN1_SYM = re.compile("[\u0080-¿À-ÿĀ-ɏˆ˜‘-›ƒ™]")
PUA = re.compile("[-�]")
UTF8_AS_LATIN1 = re.compile("(?:à¤|à¥|Ã.|â€)")
LIST_RE = re.compile(r"^\s*(?:[-•●▪*]|\(?\d{1,2}[.)]|\(?[a-zA-Zअ-ह][.)])\s+(.*\S)")
BULLETS = "-•●▪*"


_EN_COMMON = set("the of and to is in for a an be shall will are by with on as at or from that this any".split())


class IngestError(Exception):
    pass


# ---------------------------------------------------------------- readers
class _HTMLText(HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "head"):
            self.skip += 1
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in self.BLOCK:
            self.out.append("\n\n" if tag != "br" else "\n")
        elif tag in ("td", "th"):
            self.out.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "head"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK or tag == "li":
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(html: str) -> str:
    p = _HTMLText()
    p.feed(html)
    return "".join(p.out)


def read_input(path: Path) -> str:
    suf = path.suffix.lower()
    if suf == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise IngestError("PDF input needs pypdf: pip install pypdf (it is in requirements.txt)")
        try:
            reader = PdfReader(str(path))
            return "\n\n".join((pg.extract_text() or "") for pg in reader.pages)
        except Exception as e:  # corrupt / encrypted
            raise IngestError(f"Could not read PDF ({type(e).__name__}). Try OCR or copy the text by hand.")
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-16"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeError:
            continue
    else:
        raise IngestError("File is not UTF-8/UTF-16 text; re-save it as UTF-8.")
    return html_to_text(txt) if suf in (".html", ".htm") else txt


# ---------------------------------------------------------------- garbage detector
def check_text_quality(text: str) -> None:
    """Raise IngestError if text looks empty or like legacy-font / mojibake garbage."""
    body = re.sub(r"\s+", "", text)
    if len(body) < 20:
        raise IngestError("Almost no text was extracted. If this is a scanned PDF/image, run OCR first "
                          "(e.g. Google Drive/Docs OCR or Tesseract with the 'mar' language pack) or type the text by hand.")
    n = len(body)
    deva = len(DEVA.findall(body))
    sym = len(LATIN1_SYM.findall(body))
    pua = len(PUA.findall(body))
    reasons = []
    if UTF8_AS_LATIN1.search(text) and sym / n > 0.03:
        reasons.append("UTF-8 bytes decoded as Latin-1 (patterns like 'a-grave + currency sign')")
    if pua / n > 0.02:
        reasons.append("many private-use/replacement characters (legacy font glyphs)")
    if sym / n > 0.12 and deva / n < 0.30:
        reasons.append(f"{100 * sym / n:.0f}% odd Latin-1 symbols vs {100 * deva / n:.0f}% Devanagari")
    # Kruti Dev style: ASCII text with punctuation glued inside words, no Devanagari at all
    if deva == 0:
        glued = len(re.findall(r"[A-Za-z][;\[\]{}|\\^~`@#<>]+[A-Za-z]?", text))
        if glued / max(len(text.split()), 1) > 0.15:
            reasons.append("Latin letters mixed with punctuation inside words (Kruti Dev / Shree-Lipi style)")
    if deva == 0 and not reasons:
        ws = re.findall(r"[A-Za-z]+", text.lower())
        if len(ws) >= 30 and sum(w in _EN_COMMON for w in ws) / len(ws) < 0.06:
            reasons.append("no Devanagari and not recognisable English: probably Marathi typed in a legacy "
                           "ASCII-mapped font (Kruti Dev / Shree-Lipi)")
    if 0 < deva and sym > deva and deva / n < 0.30:
        reasons.append("Devanagari is outnumbered by odd symbols")
    if reasons:
        raise IngestError(
            "REFUSING: the extracted text looks like garbage from a legacy (non-Unicode) Marathi font: "
            + "; ".join(reasons) + ".\nNothing was written. Options: (1) OCR the PDF pages with a Marathi OCR "
            "(Tesseract 'mar', Google Drive 'Open with Docs'), (2) copy the text from a Unicode HTML/web version of "
            "the GR, or (3) type the key clauses by hand into a .txt file and ingest that.")


# ---------------------------------------------------------------- chunking
def _clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(" ", " ").replace("​", "").replace("﻿", "").replace("\x0c", "\n\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"-\n(?=[a-z])", "", text)  # English hyphenation at line end
    return text


_SENT_SPLIT = re.compile(r"(?<=[।?!])\s+|(?<=[^\d\s.][.])\s+(?=[^\s\d])")


def split_sentences(par: str) -> list[str]:
    """Split on danda / ? / ! / full stop followed by space. Decimals (2.5) stay intact."""
    return [s.strip() for s in _SENT_SPLIT.split(par) if s.strip()]


def units_from_text(text: str) -> list[tuple[str, str]]:
    """-> [(kind, text)] kind in {'s' sentence, 'li' list item}. Paragraph breaks are blank lines."""
    units = []
    for block in re.split(r"\n\s*\n", _clean(text)):
        lines = [l for l in block.split("\n") if l.strip()]
        para: list[str] = []

        def flush():
            if para:
                for s in split_sentences(" ".join(x.strip() for x in para)):
                    units.append(("s", s))
                para.clear()

        for ln in lines:
            m = LIST_RE.match(ln)
            if m:
                flush()
                units.append(("li", m.group(1).strip()))
            else:
                para.append(ln)
        flush()
    return units


def pack(units: list[tuple[str, str]], max_chars: int) -> list[str]:
    def join(items):
        out = ""
        for kind, t in items:
            if kind == "li":
                out += ("\n" if out else "") + "- " + t
            elif not out:
                out = t
            elif out.split("\n")[-1].startswith("- "):
                out += "\n" + t
            else:
                out += " " + t
        return out.strip()

    chunks, cur, cur_len = [], [], 0
    for u in units:
        ln = len(u[1]) + 1
        if cur and cur_len + ln > max_chars:
            chunks.append(join(cur))
            cur, cur_len = [], 0
        cur.append(u)
        cur_len += ln
    if cur:
        chunks.append(join(cur))
    chunks = [c.strip() for c in chunks if len(c.strip()) >= 8]
    # a chunk text must never contain a line starting with '---' (retrieval splits on it)
    return [re.sub(r"(?m)^---+", "—", c) for c in chunks]


def default_prefix(out: Path | None) -> str:
    stem = out.stem if out else "DOC"
    return re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-").upper() or "DOC"


def render(source: str, chunks: list[str], prefix: str, origin: str) -> str:
    lines = [f"SOURCE: {' '.join(source.split())}",
             f"# Generated by tools.ingest from {origin}. Machine-chunked: a human must proofread against the original.",
             "---"]
    for i, c in enumerate(chunks, 1):
        lines += [f"ID: {prefix}-{i:02d}", c, "---"]
    return "\n".join(lines) + "\n"


def review_table(chunks: list[str], prefix: str) -> str:
    rows = ["| id | first 60 chars | length |", "|---|---|---|"]
    for i, c in enumerate(chunks, 1):
        first = c.replace("\n", " ")[:60].replace("|", "/")
        rows.append(f"| {prefix}-{i:02d} | {first} | {len(c)} |")
    return "\n".join(rows)


def ingest(inp: Path, source: str, chunk_chars: int = 600, prefix: str | None = None,
           out: Path | None = None) -> tuple[str, list[str], str]:
    text = read_input(inp)
    check_text_quality(text)
    chunks = pack(units_from_text(text), chunk_chars)
    if not chunks:
        raise IngestError("No usable text chunks were produced.")
    prefix = prefix or default_prefix(out)
    return render(source, chunks, prefix, inp.name), chunks, prefix


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tools.ingest", description=__doc__.split("\n")[0])
    ap.add_argument("input", type=Path)
    ap.add_argument("--source", required=True, help='e.g. "Ladki Bahin GR, No. XYZ, dd Mon yyyy"')
    ap.add_argument("--out", type=Path, help="chunk file to write, e.g. data/sources/ladki_bahin/gr.txt")
    ap.add_argument("--chunk-chars", type=int, default=600)
    ap.add_argument("--id-prefix", help="chunk id prefix, e.g. LB-GR (default: from --out file name)")
    ap.add_argument("--dry-run", action="store_true", help="show the review table, write nothing")
    a = ap.parse_args(argv)
    if not a.dry_run and not a.out:
        ap.error("--out is required unless --dry-run")
    try:
        text, chunks, prefix = ingest(a.input, a.source, a.chunk_chars, a.id_prefix, a.out)
    except IngestError as e:
        print(str(e), file=sys.stderr)
        return 2
    except FileNotFoundError:
        print(f"Input not found: {a.input}", file=sys.stderr)
        return 1
    print(review_table(chunks, prefix))
    if a.dry_run:
        print(f"\nDry run: {len(chunks)} chunks, nothing written.")
        return 0
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(text, encoding="utf-8")
    print(f"\nWrote {len(chunks)} chunks to {a.out}. Proofread against the original before use.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
