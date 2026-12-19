"""Run the reference state finder (ask_states.py, beside this file) over texts, for the agreement test.

Reads JSON from stdin: {"texts": [...], "sweep": true|false}. Writes JSON to stdout:
  results: for each text, [states_in(text), scope(text)[1]]
  sweep:   for each check of a single character class, the characters Python's `re` matches, over every code
           point (surrogates left out), as a sorted list of code points
Standard library only. Run with python3 -I, so that nothing beside the caller's folder is imported.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write a cache file beside the reference
spec = importlib.util.spec_from_file_location("ask_states", HERE / "ask_states.py")
ask_states = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ask_states)

SWEEP = {
    # Each letter, case-insensitive, as the reference's name patterns match it.
    **{f"letter:{c}": (c, re.I) for c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"},
    "space": (r"\s", 0),
    "letters:i": (r"[A-Za-z]", re.I),
    "letters-dot:i": (r"[A-Za-z.]", re.I),
    "letters": (r"[A-Za-z]", 0),
}


def sweep():
    every = "".join(chr(c) for c in range(0x110000) if not 0xD800 <= c <= 0xDFFF)
    return {k: sorted({ord(m) for m in re.findall(p, every, f)}) for k, (p, f) in SWEEP.items()}


def main():
    req = json.load(sys.stdin)
    out = {"results": [[ask_states.states_in(t), ask_states.scope(t)[1]] for t in req["texts"]]}
    if req.get("sweep"):
        out["sweep"] = sweep()
    json.dump(out, sys.stdout)


if __name__ == "__main__":
    main()
