# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/scope.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    89069c329bc0b4548a40321468b8582edfd5116c23d02e673898243379940c44  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The scope line: whether a question names a captive type the index doesn't cover (two of the owner's
rulings).

The index covers captives of your own. Asked about another type, such as a group captive or a risk retention
group, Ask still answers from the index's lines, and each statement is true of the index. The scope line tells the
reader what the index covers. It is shown before the first statement of an answer and after a decline's text.

Code decides it, from the question alone, and never a model. The line and the list of terms are data, in
ask/texts.json's `scope` table, each held to its ruled source by a check. Nothing here is told to the model, and
nothing is kept: not that a question matched, and not which term it named.

The match (as the owner rules it):
  - in any case;
  - as whole words: no letter or digit stands right before the term or right after it;
  - one "s" may follow the term's last word, so a plural matches;
  - between the words of a term a hyphen and a space are the same, and any run of spaces or line breaks is one
    space. So "rent-a-captive" is also found written with spaces, and "risk retention" with a hyphen.
No term is added without the owner's ruling. The bare words "group", "association", "sponsored", "cell" and "pool"
are not on the list: they are too common.
"""
import re

from . import wording

TABLE = "scope"
_GAP = r"[\s-]+"                    # between a term's words: a hyphen is a space, and a run of them is one
_EDGE_BEFORE, _EDGE_AFTER = r"(?<![^\W_])", r"(?![^\W_])"      # no letter or digit on either side


class ScopeError(Exception):
    """The scope table is not of the shape this module reads. The message is fixed text."""


def table(texts):
    """ask/texts.json's `scope` table: (the line, the terms). It refuses a table with no line or no terms."""
    t = texts.get(TABLE) if isinstance(texts, dict) else None
    if not isinstance(t, dict):
        raise ScopeError("ask/texts.json holds no scope table")
    line, terms = t.get("line"), t.get("terms")
    if not isinstance(line, str) or not line.strip():
        raise ScopeError("the scope table holds no line")
    if not isinstance(terms, list) or not terms or not all(isinstance(x, str) and words_of(x) for x in terms):
        raise ScopeError("the scope table holds no list of terms")
    return line, terms


def words_of(term):
    """A term's words: what stands between its hyphens and spaces."""
    return [w for w in re.split(_GAP, term.strip()) if w]


def pattern(term):
    """The term as a pattern: whole words, any case, a hyphen or spaces between its words, one optional "s"."""
    return re.compile(_EDGE_BEFORE + _GAP.join(re.escape(w) for w in words_of(term)) + "s?" + _EDGE_AFTER, re.I)


def names_a_type(question, terms):
    """True when the question names one of the listed types. Which one is not said."""
    if not isinstance(question, str):
        return False
    text = wording.straight(question)
    return any(pattern(term).search(text) for term in terms)


def line(question, texts):
    """The fixed scope line if the question names a listed type, or None."""
    fixed, terms = table(texts)
    return fixed if names_a_type(question, terms) else None
