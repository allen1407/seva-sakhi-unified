"""Extract every Marathi (Devanagari) string in the project into one CSV for native-speaker proofreading.

    python -m tools.extract_marathi [--out docs/marathi_strings.csv]

Scans: app/**/*.py (string constants via ast), data/schemes/*.json (all string values), data/sources/** and data/glossary_mr.txt (one
row per line), static/*.html and static/js/*.js. Columns: file, line, kind, string, reviewer_ok, suggestion
(the last two are blank for the reviewer). The CSV is UTF-8 with BOM so Excel shows Marathi correctly.
Read-only on the project: it only writes the CSV.
"""
import argparse
import ast
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEVA = re.compile("[ऀ-ॿ]")


def _has(s: str) -> bool:
    return bool(DEVA.search(s))


def from_py(path: Path):
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    doc_nodes = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                doc_nodes.add(id(first.value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and _has(n.value):
            yield n.lineno, "docstring" if id(n) in doc_nodes else "string", n.value
    for i, ln in enumerate(src.splitlines(), 1):  # comments
        if "#" in ln and _has(ln.split("#", 1)[1]) and not _has(ln.split("#", 1)[0]):
            yield i, "comment", ln.split("#", 1)[1].strip()


def _walk_json(o, path=""):
    if isinstance(o, str):
        if _has(o):
            yield path, o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from _walk_json(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _walk_json(v, f"{path}[{i}]")


def from_json(path: Path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    for jpath, s in _walk_json(json.loads(text)):
        needle = json.dumps(s, ensure_ascii=False)[1:-1]
        line = next((i for i, ln in enumerate(lines, 1) if needle[:40] in ln or s[:40] in ln), 0)
        yield line, f"json:{jpath}", s


def from_txt(path: Path):
    for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if _has(ln):
            yield i, "source-line", ln.strip()


def from_html(path: Path):
    for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not _has(ln):
            continue
        for attr in re.findall(r'\b[\w-]+="([^"]*)"', ln):
            if _has(attr):
                yield i, "html-attr", attr.strip()
        for node in re.split(r"<[^>]*>", re.sub(r"<(script|style)\b.*?</\1>", "", ln, flags=re.S)):
            if _has(node):
                yield i, "html-text", " ".join(node.split())


_JS_STR = re.compile(r"""(["'`])((?:\\.|(?!\1).)*)\1""")


def from_js(path: Path):
    for i, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not _has(ln):
            continue
        found = False
        for m in _JS_STR.finditer(ln):
            if _has(m.group(2)):
                found = True
                yield i, "js-string", m.group(2)
        if not found:
            yield i, "js-other", ln.strip()


def collect(root: Path = ROOT):
    rows = []

    def add(files, fn):
        for f in files:
            for line, kind, s in fn(f):
                rows.append((f.relative_to(root).as_posix(), line, kind, s))

    # postprocess.py holds only matching tables (suffixes), not user-facing text; the glossary file is scanned instead
    add(sorted(p for p in (root / "app").rglob("*.py") if p.name != "postprocess.py"), from_py)
    add([p for p in [root / "data" / "glossary_mr.txt"] if p.exists()], from_txt)
    add(sorted((root / "data" / "schemes").glob("*.json")), from_json)
    add(sorted(p for p in (root / "data" / "sources").rglob("*") if p.is_file() and p.suffix in (".txt", ".md")), from_txt)
    add(sorted((root / "static").glob("*.html")), from_html)
    add(sorted((root / "static" / "js").glob("*.js")), from_js)
    return rows


def write_csv(rows, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "line", "kind", "string", "reviewer_ok", "suggestion"])
        for r in rows:
            w.writerow([*r, "", ""])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tools.extract_marathi")
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "marathi_strings.csv")
    a = ap.parse_args(argv)
    rows = collect()
    write_csv(rows, a.out)
    files = len({r[0] for r in rows})
    print(f"{len(rows)} Marathi strings from {files} files -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
