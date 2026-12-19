# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/retrieve.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    7e176910778abd8b3a201c8c5bfca41ca236fa1fa82f77ec2adfb4efa3dfd0dc  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""Retrieval: the pinned state file, or files, for the states found.

Retrieval is the graph itself: pick the state, take its file. Every file's SHA-256 is verified against
data/slices/SOURCE.json on each load, and anything that doesn't match fails closed: nothing is returned.
The pinned files are written only by tools/pin_slices.py and are never hand-edited.

A claim's state is the file it sits in.

Tuning fixtures are changed copies of state files, for tuning the
instructions only. A fixture file carries a `fixture` flag in its `meta`, and so does the SOURCE.json of the one
folder that holds them. A flagged file is served only from a folder whose SOURCE.json carries the flag, and such
a folder serves nothing else. The pinned folder, which every default here names, can never be one: a flag on its
SOURCE.json or on any of its files fails closed.
"""
import hashlib
import json
from pathlib import Path

SLICES = Path(__file__).resolve().parent.parent / "data" / "slices"
SOURCE = "SOURCE.json"
FIXTURE_FLAG = "fixture"            # the key that marks a tuning fixture, in a file's meta and in a SOURCE.json


class RetrievalError(Exception):
    """A pinned file is missing, changed or not what SOURCE.json records. Nothing is served."""


def load_source(slices_dir=SLICES):
    """SOURCE.json: where the pinned files came from, and each file's SHA-256."""
    try:
        src = json.loads((Path(slices_dir) / SOURCE).read_text(encoding="utf-8"))
        files, export = src["files"], src["export_sha256"]
        if not isinstance(files, dict) or not isinstance(export, str):
            raise TypeError
    except (OSError, ValueError, KeyError, TypeError):
        raise RetrievalError("SOURCE.json can't be read as the record of the pinned files") from None
    if FIXTURE_FLAG in src and Path(slices_dir).resolve() == SLICES.resolve():
        raise RetrievalError("the pinned folder's SOURCE.json is marked as a fixture record")
    return src


def _file_of(source, code):
    names = [n for n, rec in source["files"].items() if rec.get("state") == code]
    if len(names) != 1:
        raise RetrievalError(f"SOURCE.json records {len(names)} files for {code}")
    return names[0]


def load_slice(code, slices_dir=SLICES, source=None):
    """One state's pinned file, parsed, after its hash is verified. Fails closed."""
    source = source or load_source(slices_dir)
    name = _file_of(source, code)
    try:
        data = (Path(slices_dir) / name).read_bytes()
    except OSError:
        raise RetrievalError(f"{name} can't be read") from None
    if hashlib.sha256(data).hexdigest() != source["files"][name]["sha256"]:
        raise RetrievalError(f"{name} doesn't have the SHA-256 that SOURCE.json records")
    try:
        d = json.loads(data)
        if d["page"]["c"] != code:
            raise RetrievalError(f"{name} is not {code}'s file")
        if d["meta"]["sha"] != source["export_sha256"]:
            raise RetrievalError(f"{name} is not from the export that SOURCE.json records")
        if (FIXTURE_FLAG in d["meta"]) != (FIXTURE_FLAG in source):
            raise RetrievalError(f"{name} is a tuning fixture outside a fixture folder, or a state file inside one")
        for cid, line in d["page"]["lines"].items():
            if line["id"] != cid or cid.split("-")[0] != code:
                raise RetrievalError(f"{name} holds a claim that isn't {code}'s")
        sources_of(d)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise RetrievalError(f"{name} isn't a state file of the shape expected") from None
    return d


def retrieve(states, slices_dir=SLICES):
    """{code: state file} for the states found, in the order given. Fails closed if any one can't be verified."""
    source = load_source(slices_dir)
    return {code: load_slice(code, slices_dir, source) for code in states}


def sources_of(slice_):
    """{source id: source record} for one state file."""
    return {s["id"]: s for s in slice_["page"]["sources"]}


def claim_index(slices):
    """{claim id: (state code, line)} over the retrieved files. A claim's state is the file it sits in."""
    out = {}
    for code, d in slices.items():
        for cid, line in d["page"]["lines"].items():
            if cid in out:
                raise RetrievalError(f"{cid} sits in two retrieved files")
            out[cid] = (code, line)
    return out
