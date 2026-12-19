# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/barred.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    2c662f4b1742d53a0794f95401dae0de27dbc131492df55da019322a2a7b44be  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The barred list (an owner's ruling): no private firm is named in a shown sentence.

The list is held as SHA-256 hashes only, never the names. data/barred_sha256.json is written only by
tools/pin_barred.py, from the index at a named commit, and is never hand-edited. Words are whole words,
case-sensitive, as the index's own check matches them. A hit is reported by the first 12 characters of the
word's hash; the word itself is never printed.
"""
import hashlib
import json
import re
from pathlib import Path

BARRED = Path(__file__).resolve().parent.parent / "data" / "barred_sha256.json"
_HEX64 = re.compile(r"[0-9a-f]{64}")
_WORD = re.compile(r"\b\w+\b")


class BarredError(Exception):
    """The barred list is missing, or is not the list that was pinned. Nothing is shown without it."""


def list_hash(hashes):
    """The SHA-256 of the sorted hashes joined by newlines."""
    return hashlib.sha256("\n".join(sorted(hashes)).encode()).hexdigest()


def problems(doc):
    """What is wrong with a barred-list record; an empty list if nothing is."""
    out = []
    hashes = doc.get("sha256")
    if not isinstance(hashes, list) or not hashes:
        return ["the record holds no list of hashes"]
    for h in hashes:
        if not isinstance(h, str) or not _HEX64.fullmatch(h):
            out.append("an entry is not 64 hex characters")
    if out:
        return out
    if hashes != sorted(set(hashes)):
        out.append("the list is not sorted, or repeats an entry")
    if doc.get("count") != len(hashes):
        out.append(f"the record counts {doc.get('count')} entries; the list holds {len(hashes)}")
    if doc.get("list_sha256") != list_hash(hashes):
        out.append("the list's hash is not the hash recorded for it")
    return out


def load(path=BARRED):
    """The barred hashes, as a frozenset, read only if the record is whole. Fails closed."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        bad = problems(doc)
    except (OSError, ValueError, AttributeError):
        raise BarredError("the barred list can't be read") from None
    if bad:
        raise BarredError("; ".join(bad))
    return frozenset(doc["sha256"])


def hits(text, hashes):
    """The barred words in a text, each as the first 12 characters of its hash, sorted. Never the word."""
    found = set()
    for w in _WORD.findall(text):
        h = hashlib.sha256(w.encode()).hexdigest()
        if h in hashes:
            found.add(h[:12])
    return sorted(found)
