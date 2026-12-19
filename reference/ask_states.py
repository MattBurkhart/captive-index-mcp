# A COPY of Ask's state finder, kept here so that the public version of this repository can run it.
#
#   source     ask/states.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    4cc801fb5c6a87e883cf0345f4d82861fdba5c7d0265c45c9cc4f11c9e3b5660  (the original's)
#
# What was changed: the wording of two docstrings and three comments, where the original cites the working
# records by their ids. No code was changed. In the working repository a test that needs the owner's clone of
# Ask shows it: the same tokens once comments and docstrings are taken out, and the same answer on every made-up
# question and on each of the test set's 75. This copy's own SHA-256 is held in baseline/ask.py, and a test
# holds the file to it.
#
# Never edited here. A change to Ask's function is made in Ask, and copied again.

"""Finding the states a text names (design note 3.1, step 2, and two of the owner's rulings).

The name table is exactly `states_in` of tests/test_set/check_answerable_v3_2.py, the frozen set's own check. A
test proves the two agree on every frozen question and on the check's self-tests. A finding: "D.C." inside a
code citation, such as "N.D.C.C." or "S.D.C.L.", is not the District of Columbia.

Scope (an owner's ruling, as a later one amends it):
  more than two named   -> code declines "too_many_states", before any model
  no state named        -> the model is called with no state file, and may only decline
  one or two named      -> the model is called with those states' files
"""
import re

NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming"}

# Two-letter codes count in capitals, except these.
# By the owner's ruling: HI, ID, IN, LA, ME, OK and OR are common words or abbreviations of other things.
# By a later ruling: AL, CA, GA and PA are insurance abbreviations.
CODE_EXCLUDED = {"HI", "ID", "IN", "LA", "ME", "OK", "OR", "AL", "CA", "GA", "PA"}

_B, _E = r"(?<![A-Za-z])", r"(?![A-Za-z])"
DC_PATTERNS = [r"washington,?\s*d\.?\s?c\.?", r"district\s+of\s+columbia", r"(?<![A-Za-z.])d\.c\.(?![A-Za-z])"]

# Every state the index holds, by code: the 50 states and DC.
ALL_CODES = sorted(list(NAMES) + ["DC"])

# The most states one question may name (the owner's ruling).
MAX_STATES = 2


def states_in(text):
    """The codes of the states a text names, sorted.

    Full names match in any case. "Washington, D.C." and its forms find DC, not Washington. Two-letter codes match
    in capitals only, except CODE_EXCLUDED. Longest names go first, and each match is removed before the next."""
    found = set()
    for p in DC_PATTERNS:
        if re.search(p, text, re.I):
            found.add("DC")
            text = re.sub(p, " ", text, flags=re.I)
    for code, name in sorted(NAMES.items(), key=lambda kv: -len(kv[1])):
        p = _B + re.escape(name) + _E
        if re.search(p, text, re.I):
            found.add(code)
            text = re.sub(p, " ", text, flags=re.I)
    for code in list(NAMES) + ["DC"]:
        if code in CODE_EXCLUDED:
            continue
        p = _B + code + _E
        if re.search(p, text):          # capitals only: no re.I
            found.add(code)
            text = re.sub(p, " ", text)
    return sorted(found)


def scope(question):
    """(states, decline): the states the question names, and the decline code decides, or None.

    Code decides only "too_many_states", with more than MAX_STATES, before any model. With no state named the
    model is called with no state file (a later ruling): `states` is empty and the decline is None."""
    found = states_in(question)
    if len(found) > MAX_STATES:
        return found, "too_many_states"
    return found, None
