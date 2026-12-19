# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/figures.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    e7e0264afe42a4c3f5348a3f39fbaedb8f2342a5aae198db0ea42383990a69d5  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""Figures, matched by value and unit (an owner's ruling), and a claim's text.

`figvals` reads the figures out of a text, and `public_text` gives a line's text.
"""
import re
from decimal import Decimal

_FIG = re.compile(r"(\$\s?)?(\d[\d,]*(?:\.\d+)?)([¼½¾])?(\s?%|\s?percent\b|\s?per cent\b)?", re.I)
_FRAC = {"¼": Decimal("0.25"), "½": Decimal("0.5"), "¾": Decimal("0.75")}

# The keys of a line that are not its text (check 3).
NOT_TEXT = ("id", "src", "dep", "kind", "read")


def figvals(text):
    """Every figure in a text, as a set of (unit, value). The unit is '$', '%' or ''.

    Commas are removed; ¼, ½ and ¾ are added; "percent" and "per cent" read as %. So 3.80% = 3.8%,
    $250,000 = $250000, 5 percent = 5% and 4¼% = 4.25%."""
    out = set()
    for m in _FIG.finditer(text):
        num = m.group(2).replace(",", "")
        if not re.fullmatch(r"\d+(\.\d+)?", num):
            continue
        val = Decimal(num) + _FRAC.get(m.group(3) or "", Decimal(0))
        unit = "$" if m.group(1) else ("%" if m.group(4) else "")
        out.add((unit, val.normalize()))
    return out


def one_fig(figure):
    """The single (unit, value) a key's figure names. Anything else is an error."""
    v = figvals(figure)
    if len(v) != 1:
        raise ValueError(f"not one figure: {figure!r}")
    return v.pop()


def public_text(line):
    """A line's text fields, joined: every string in it, except under the NOT_TEXT keys."""
    out = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in NOT_TEXT:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(line)
    return " ".join(out)


def claim_text(line, sources):
    """A claim's text for the checks: its line's text fields, plus the citation and edition text of the line's
    sources. `sources` maps a source id to its record in the same state file."""
    parts = [public_text(line)]
    for sid in line.get("src") or []:
        s = sources[sid]
        for k in ("cit", "ed"):
            if s.get(k):
                parts.append(s[k])
    return " ".join(parts)
