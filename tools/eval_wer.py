"""Measure Marathi ASR word/character error rate on your own recordings, grouped by dialect.

Manifest CSV (UTF-8) columns: audio_path, reference, dialect, speaker_id
Run (real mode, needs SARVAM_API_KEY and MOCK_MODE=0):
    python -m tools.eval_wer manifest.csv > results.md
Audio must be < 30 s each. Reference = what the speaker was asked to say (or a careful human transcript).
"""
import csv
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "").lower()
    keep = lambda ch: ch.isspace() or unicodedata.category(ch)[0] in "LNM"  # M: keep Devanagari matras
    return " ".join("".join(ch if keep(ch) else " " for ch in s).split())


def edit_distance(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def wer(ref: str, hyp: str) -> tuple[int, int]:
    r, h = _norm(ref).split(), _norm(hyp).split()
    return edit_distance(r, h), len(r)


def cer(ref: str, hyp: str) -> tuple[int, int]:
    r, h = list(_norm(ref).replace(" ", "")), list(_norm(hyp).replace(" ", ""))
    return edit_distance(r, h), len(r)


def summarise(rows: list[dict]) -> str:
    groups = defaultdict(lambda: [0, 0, 0, 0, 0])  # werE, werN, cerE, cerN, files
    for r in rows:
        for key in (r["dialect"] or "unspecified", "ALL"):
            g = groups[key]
            e, n = wer(r["reference"], r["hypothesis"]); g[0] += e; g[1] += n
            e, n = cer(r["reference"], r["hypothesis"]); g[2] += e; g[3] += n
            g[4] += 1
    lines = ["| dialect | files | words | WER % | CER % |", "|---|---|---|---|---|"]
    for k in sorted(groups, key=lambda x: (x == "ALL", x)):
        we, wn, ce, cn, f = groups[k]
        lines.append(f"| {k} | {f} | {wn} | {100 * we / max(wn, 1):.1f} | {100 * ce / max(cn, 1):.1f} |")
    lines.append("\nSmall samples: report the file and word counts next to every number.")
    return "\n".join(lines)


def main(manifest: str) -> None:
    from app import config, sarvam
    if config.mock_mode():
        sys.exit("MOCK_MODE=1: set MOCK_MODE=0 and SARVAM_API_KEY in .env to transcribe real audio.")
    base = Path(manifest).parent
    rows = []
    with open(manifest, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            p = Path(row["audio_path"])
            p = p if p.is_absolute() else base / p
            hyp = sarvam.speech_to_text(p.read_bytes(), p.name, "audio/wav" if p.suffix == ".wav" else "audio/webm")
            rows.append({**row, "hypothesis": hyp})
    print(summarise(rows))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
