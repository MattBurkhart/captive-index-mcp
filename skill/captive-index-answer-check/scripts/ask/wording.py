# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/wording.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    4ab3027c1050e449d16ed03ced4d9afd21d9de627a6750cdf09d62b5ee8a8990  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The fixed wordings and comparing words, and how a text is matched against them.

ask/wordings.json holds the wordings of each must-say family, the wordings that don't count, and the comparing
words.

Matching is case-insensitive, by whole words. A wording listed under `wordings_not`
doesn't count: "no doubt" is not a `doubted` wording, though it holds "doubt".

Before anything is matched, curly apostrophes and quotation marks are made straight, so
"isn\u2019t settled" is "isn't settled". `straight` is the one function that does it.
"""
import json
import re
from pathlib import Path

WORDINGS = Path(__file__).resolve().parent / "wordings.json"
KEYS = ("wordings", "wordings_not", "comparing_words")


def load(path=WORDINGS):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: d[k] for k in KEYS}


_STRAIGHT = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"'})


def straight(text):
    """The text with curly apostrophes and quotation marks made straight. Every match of a wording or a comparing
    word is made on this."""
    return text.translate(_STRAIGHT)


def _pattern(phrase):
    return re.compile(r"\b" + re.escape(straight(phrase)) + r"\b", re.I)


def holds(text, phrase):
    """True when the text holds the phrase, case-insensitively, as whole words."""
    return bool(_pattern(phrase).search(straight(text)))


def matches(text, pattern):
    """True when the text matches a pattern, case-insensitively."""
    return bool(re.search(pattern, straight(text), re.I))


def says(text, family, wordings):
    """True when the text holds a wording of the family, after the family's `wordings_not` are set aside."""
    text = straight(text)
    for no in wordings["wordings_not"].get(family, []):
        text = _pattern(no).sub(" ", text)
    return any(holds(text, w) for w in wordings["wordings"][family])


def comparing_words_in(text, wordings):
    """The comparing words the text holds, in the list's order."""
    return [w for w in wordings["comparing_words"] if holds(text, w)]
