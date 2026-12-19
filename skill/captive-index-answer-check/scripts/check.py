"""Hold a drafted answer to the index's own sentence check: the model reads; code decides what is shown.

Run with: python3 -I -B scripts/check.py <draft.json> [--barred <list.json>]

The draft is one JSON object:

    {"question": "<the user's question>",
     "states": ["<code>", ...],                  the states the question names (find_states gives them)
     "sentences": [{"text": "<one sentence>", "claims": ["<claim id>", ...]}, ...],
     "retrieved": ["<claim id>", ...]}           optional: only these claims count as read

The check is Ask's own, copied byte for byte into scripts/ask/ and held by SHA-256 in the skill's SHA256SUMS,
with the pinned state files in assets/states/. Before anything runs, every one of those files is checked against
SHA256SUMS; if any differs, nothing is checked and nothing is shown.

The public-text check (no barred name in a shown sentence) needs a list of barred names, held as SHA-256 hashes.
The index's own list is private and is not here. Without --barred, the check runs with no list and the output
says so. With --barred, a file in the same form as Ask's (sha256, count, list_sha256) is read, whole or not at all.

Output: one JSON object on stdout, with the sentences shown and the sentences dropped, each dropped one with every
reason. Exit 0 when the check ran, 2 when it refused to run. Standard library only.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
STATES = SKILL / "assets" / "states"
SUMS = SKILL / "SHA256SUMS"

NO_LIST = ("The public-text check ran with no list: no sentence was checked for barred names. "
           "Pass --barred <file> to check against a list of your own.")
WITH_LIST = ("The public-text check ran with the list given. A withheld word is shown only by the first 12 "
             "characters of its hash.")
DRAFT_KEYS, DRAFT_OPTIONAL = {"question", "states", "sentences"}, {"retrieved"}


class Refused(Exception):
    """The check did not run. The message says why; it never holds the draft's text."""


def verify_pinned():
    """Every pinned file of the skill against SHA256SUMS, and no pinned folder holding a file it doesn't list."""
    try:
        lines = SUMS.read_text(encoding="utf-8").splitlines()
    except OSError:
        raise Refused("SHA256SUMS is missing") from None
    listed = {}
    for line in lines:
        h, _, rel = line.partition("  ")
        listed[rel] = h
    for folder in (HERE / "ask", STATES):
        for p in folder.iterdir():
            rel = p.relative_to(SKILL).as_posix()
            if p.is_file() and rel not in listed:
                raise Refused(f"{rel} is not in SHA256SUMS")
    for rel, h in sorted(listed.items()):
        p = SKILL / rel
        if not p.is_file():
            raise Refused(f"{rel} is in SHA256SUMS but missing")
        if hashlib.sha256(p.read_bytes()).hexdigest() != h:
            raise Refused(f"{rel} differs from its SHA-256 in SHA256SUMS")
    return len(listed)


def read_draft(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("the draft can't be read as JSON") from None
    if not isinstance(d, dict) or not DRAFT_KEYS <= set(d) or set(d) - DRAFT_KEYS - DRAFT_OPTIONAL:
        raise Refused('the draft must hold "question", "states" and "sentences", and may hold "retrieved"')
    if not isinstance(d["question"], str) or not d["question"].strip():
        raise Refused("the draft's question is not text")
    if not isinstance(d["states"], list) or not all(isinstance(s, str) for s in d["states"]):
        raise Refused("the draft's states are not a list of codes")
    if not isinstance(d["sentences"], list):
        raise Refused("the draft's sentences are not a list")
    for s in d["sentences"]:
        if (not isinstance(s, dict) or set(s) != {"text", "claims"} or not isinstance(s["text"], str)
                or not s["text"].strip() or not isinstance(s["claims"], list)
                or not all(isinstance(c, str) and c for c in s["claims"])):
            raise Refused('each sentence must be {"text": "<text>", "claims": ["<claim id>", ...]}')
    if "retrieved" in d and (not isinstance(d["retrieved"], list) or not all(isinstance(c, str) for c in d["retrieved"])):
        raise Refused("the draft's retrieved claims are not a list of ids")
    return d


def cut(slices, retrieved, claim_index):
    """The state files cut down to the claims read, in each file's own order. Fails closed."""
    if len(set(retrieved)) != len(retrieved):
        raise Refused("a retrieved claim is listed twice")
    if any(cid not in claim_index for cid in retrieved):
        raise Refused("a retrieved claim is not in the files of the states the question names")
    got = set(retrieved)
    return {code: dict(d, page=dict(d["page"], lines={c: l for c, l in d["page"]["lines"].items() if c in got}))
            for code, d in slices.items()}


def run(draft_path, barred_path=None):
    pinned = verify_pinned()
    sys.path.insert(0, str(HERE))
    from ask import barred, checks, retrieve, states, wording  # only once every copy is verified

    draft = read_draft(draft_path)
    found, decline = states.scope(draft["question"])
    if sorted(set(draft["states"])) != found:
        raise Refused(f"the draft's states {sorted(set(draft['states']))} are not the states the question "
                      f"names {found}: find_states gives them")
    if barred_path is None:
        hashes, public_text = frozenset(), {"list": None, "note": NO_LIST}
    else:
        try:
            hashes = barred.load(barred_path)
        except barred.BarredError as e:
            raise Refused(f"the list given can't be used: {e}") from None
        public_text = {"list": Path(barred_path).name, "hashes": len(hashes), "note": WITH_LIST}
    out = {"question_states": found, "decline": decline, "public_text_check": public_text,
           "pinned_files_verified": pinned}
    if decline:
        out.update(shown=[], dropped=[], summary=f"declined ({decline}): the index answers about {states.MAX_STATES} states at most")
        return out
    try:
        slices = retrieve.retrieve(found, STATES)
    except retrieve.RetrievalError as e:
        raise Refused(f"a state file can't be used: {e}") from None
    if "retrieved" in draft:
        slices = cut(slices, draft["retrieved"], retrieve.claim_index(slices))
    ctx = checks.Context(slices, found, hashes, wording.load(HERE / "ask" / "wordings.json"))
    shown, dropped = checks.check_answer(draft["sentences"], ctx, checks.LIVE_ONLY)
    out.update(shown=shown, dropped=json.loads(json.dumps(dropped)),
               summary=f"{len(shown)} of {len(draft['sentences'])} sentences pass")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Hold a drafted answer to the index's sentence check.")
    ap.add_argument("draft")
    ap.add_argument("--barred", help="a list of barred names, as SHA-256 hashes, in the form of Ask's list")
    a = ap.parse_args(argv)
    try:
        out = run(a.draft, a.barred)
    except Refused as e:
        print(json.dumps({"refused": str(e)}, indent=1))
        return 2
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
