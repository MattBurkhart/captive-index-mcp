"""The scan: no record label, working-paper name, barred name or account identifier in any file of the repository.

Run with: python3 -I -B tools/scan.py [--root DIR] [--barred FILE]
Prints one line per hit, the file and the kind found, never the text found. Exits 1 on any hit, 0 on none.

  record label         an id of the owner's working records
  working paper name   the name of a brief, plan, ruling, report or stop, or the folder that holds them
  barred name          a whole word whose SHA-256 is in the barred list (by default the made-up list in
                       tools/barred_example.json; the real list is private and is never in this repository)
  account identifier   an email address, a home folder's path, or a key or token's shape

Words are matched as Ask's barred check matches them: whole words (Python's \\w), case-sensitive, by hash.
Test-set case ids are kept out by where the inputs come from, not by a pattern. Standard library only.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BARRED = ROOT / "tools" / "barred_example.json"
SKIP_DIRS = {".git", "node_modules", "__pycache__"}  # never committed: .gitignore holds them

PATTERNS = {
    "record label": [
        re.compile(r"\b[A-Z]{1,4}-SITE-"),
        re.compile(r"\bJQ-\d"),
    ],
    "working paper name": [
        # Written with [_] so that this file does not hold the names it looks for.
        re.compile(r"(?i)\b(?:build[_]brief|plan[_]build|rulings[_]|report[_]build|records[_]build|controls[_]build)"),
        re.compile(r"(?i)\bstop\s?\d\b"),
        re.compile(r"Claude\soutputs"),
    ],
    "account identifier": [
        re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
        # A home folder's path that starts on its own: not the path part of an address such as a state's site.
        re.compile(r"(?<![\w.:/-])/(?:Users|home)/[A-Za-z0-9._-]+"),
        re.compile(r"(?i)\b[A-Z]:\\Users\\"),
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
        re.compile(r"\bsk-ant-[A-Za-z0-9_-]+"),
        re.compile(r"\bxox[abprs]-[A-Za-z0-9-]+"),
    ],
}
_WORD = re.compile(r"\b\w+\b")
_HEX64 = re.compile(r"[0-9a-f]{64}")


class ListError(Exception):
    """The barred list is missing or not whole. The scan does not run without it."""


def load_barred(path):
    """The list's hashes, read only if the record is whole, as Ask's check reads its own. Fails closed."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        hashes = doc["sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        raise ListError(f"the barred list can't be read: {path}") from None
    if not isinstance(hashes, list) or not hashes or not all(isinstance(h, str) and _HEX64.fullmatch(h) for h in hashes):
        raise ListError("the barred list holds no list of 64-character hashes")
    if hashes != sorted(set(hashes)) or doc.get("count") != len(hashes):
        raise ListError("the barred list is not sorted, repeats an entry, or miscounts")
    if doc.get("list_sha256") != hashlib.sha256("\n".join(hashes).encode()).hexdigest():
        raise ListError("the barred list's hash is not the hash recorded for it")
    return frozenset(hashes)


def files(root):
    """Every file under the root, except in .git, node_modules and __pycache__, sorted."""
    out = []
    for p in sorted(Path(root).rglob("*")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts) or not p.is_file():
            continue
        out.append(p)
    return out


def scan_text(text, barred):
    """The kinds found in a text, sorted. Never the text found."""
    kinds = {kind for kind, pats in PATTERNS.items() if any(p.search(text) for p in pats)}
    if any(hashlib.sha256(w.encode()).hexdigest() in barred for w in _WORD.findall(text)):
        kinds.add("barred name")
    return sorted(kinds)


def scan(root, barred):
    """(file, kind) for every hit under the root. A file's path is scanned as well as its text."""
    hits = []
    for p in files(root):
        rel = p.relative_to(root).as_posix()
        text = p.read_bytes().decode("utf-8", errors="replace")
        for kind in sorted(set(scan_text(text, barred)) | set(scan_text(rel, barred))):
            hits.append((rel, kind))
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--barred", default=str(BARRED))
    args = ap.parse_args(argv)
    try:
        barred = load_barred(args.barred)
    except ListError as e:
        print(f"scan not run: {e}")
        return 2
    root = Path(args.root).resolve()
    hits = scan(root, barred)
    for rel, kind in hits:
        print(f"{rel}: {kind}")
    print(f"scanned {len(files(root))} files; {len(hits)} hits")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
