# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/checks.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    133d9b2651c0d7523586e4daba580d56fdb01af73463e21a93e398d7b208c16c  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The checks on a model's answer, per sentence. The model reads; code decides what is shown.

A sentence that fails any check is dropped, with every reason that applies:

  check 1  no_claim        it cites no claim
           unknown_claim   it cites a claim that isn't in the retrieved state files
  check 2  address         it holds a web address or a host name: sources are shown only by code, from the state
                           file
  check 3  figure          a figure in its text isn't in its cited claims' text, by value and unit
  check 4  not_settled     it cites a claim marked not settled and holds no "not settled" wording
  check 5  two_states      it cites claims of two states
           unnamed_state   it names a state the visitor didn't name
           comparing       it names two states and holds a comparing word (an owner's ruling: every sentence,
                           even when a claim's own text compares)
  check 6  barred          it holds a word whose SHA-256 is on the barred list (an owner's ruling)
           label           it holds a claim id, or a token shaped like a record label, unless that exact token
                           is in its cited claims' text (this check is Ask the index's own)
  check 7  length          it is over the character limit, or comes after the last sentence allowed

The rest of check 2 is the renderer's: sources come from the state file by code, never from the model.

One more check is switched on for the live server, and only there (an owner's ruling):

  live     reach_subject   it cites a claim of kind `reach` and, in one clause, makes an exemption the thing that
                           reaches: "the exemption reaches no captive" turns the claim around, since the claim
                           says which insurers the tax reaches. A clause ends at a comma, a semicolon, a colon or
                           a full stop.

It is applied when a caller asks for it by name, through `extra`. Ask's server does, for every question.
Ask's earlier measurements were made without it, so it is not among REASONS.

Wordings and comparing words are matched after curly apostrophes and quotation marks are made straight
(ask/wording.py).
"""
import re

from . import barred as barred_mod
from . import contract, figures, retrieve, states, wording

REASONS = ("no_claim", "unknown_claim", "address", "figure", "not_settled", "two_states", "unnamed_state",
           "comparing", "barred", "label", "length")
# Switched on for the live server (an owner's ruling), on top of the eleven.
# It is never among REASONS: Ask counts by REASONS, and its earlier measurements are unchanged.
LIVE_ONLY = ("reach_subject",)
REACH_KIND = "reach"            # the kind of the claim that says which insurers the direct tax reaches
REACH_SUBJECT = re.compile(r"\bexempt(?:ion|ions)?\b[^,;:.]*?\breach(?:es|ed|ing)?\b", re.I)

# A token's edges: not inside a longer word, number or hyphenated token.
_L, _R = r"(?<![A-Za-z0-9-])", r"(?![A-Za-z0-9])"
# A claim id's shape: a state's code, a hyphen, then capitals and digits (TX-FRONTED, OH-1, AK-SN1).
CLAIM_ID_SHAPE = re.compile(_L + "(?:" + "|".join(states.ALL_CODES) + ")-[A-Z0-9]+" + _R)
# A record label's shape: capitals, any further groups of capitals, then a number.
LABEL_SHAPE = re.compile(_L + r"[A-Z]{1,8}(?:-[A-Z]{1,8})*-\d+" + _R)


# A web address: "http://", "https://" or "www.".
WEB_ADDRESS = re.compile(r"https?://|(?<![A-Za-z0-9])www\.", re.I)
# A host name: labels joined by dots, ending in one of these. "§ 48.14.020" and "N.D.C.C." are not host names.
HOST_ENDINGS = ("gov", "com", "org", "net", "edu", "us")
HOST_NAME = re.compile(r"(?<![A-Za-z0-9-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:" + "|".join(HOST_ENDINGS)
                       + r")(?![A-Za-z0-9-])", re.I)


def addresses(text):
    """The web addresses and host names in a text, as written."""
    return [m.group(0) for m in WEB_ADDRESS.finditer(text)] + [m.group(0) for m in HOST_NAME.finditer(text)]


class Context:
    """What the checks judge a sentence against: the retrieved state files, the states the visitor named, the
    barred hashes and the wordings."""

    def __init__(self, slices, visitor_states, barred, wordings):
        self.claims = retrieve.claim_index(slices)                       # claim id -> (state, line)
        self._sources = {code: retrieve.sources_of(d) for code, d in slices.items()}
        self.visitor_states = set(visitor_states)
        self.barred = barred
        self.wordings = wordings
        self._text = {}

    def text_of(self, claim_id):
        """A claim's text: its line's text fields, plus its sources' citation and edition text."""
        if claim_id not in self._text:
            code, line = self.claims[claim_id]
            self._text[claim_id] = figures.claim_text(line, self._sources[code])
        return self._text[claim_id]


def label_tokens(text, claim_ids=()):
    """The tokens in a text that are a claim id or are shaped like a record label, as written."""
    found = {m.group(0) for m in CLAIM_ID_SHAPE.finditer(text)} | {m.group(0) for m in LABEL_SHAPE.finditer(text)}
    for cid in claim_ids:       # a retrieved claim's id in any case, such as an anchor's lower case
        found |= {m.group(0) for m in re.finditer(_L + re.escape(cid) + _R, text, re.I)}
    return found


def _has_token(text, token):
    return bool(re.search(_L + re.escape(token) + _R, text))


def reach_subject(text, cited, ctx):
    """The reach claims a sentence cites, if in one clause it has a word for an exemption and then a word for
    reaching. Empty otherwise. This is the check the live server applies."""
    if not REACH_SUBJECT.search(text):
        return []
    return [c for c in cited if c in ctx.claims and ctx.claims[c][1].get("kind") == REACH_KIND]


def check_sentence(sentence, position, ctx, extra=()):
    """{reason: detail} for one sentence. Empty when it passes every check. `position` counts from 0.

    `extra` names checks of LIVE_ONLY to apply as well. Its default is none of them; the live server passes
    LIVE_ONLY itself."""
    text, cited = sentence["text"], sentence["claims"]
    why = {}
    if [name for name in extra if name not in LIVE_ONLY]:
        raise ValueError("not a check that can be asked for by name")

    # check 1
    if not cited:
        why["no_claim"] = True
    unknown = [c for c in cited if c not in ctx.claims]
    if unknown:
        why["unknown_claim"] = unknown
    known = [c for c in cited if c in ctx.claims]
    cited_text = " ".join(ctx.text_of(c) for c in known)

    # check 2
    if addresses(text):
        why["address"] = True               # the address is not kept: it is the model's text

    # check 3
    more = figures.figvals(text) - figures.figvals(cited_text)
    if more:
        why["figure"] = sorted(f"{u}{v}" if u == "$" else f"{v}{u}" for u, v in more)

    # check 4
    ns = [c for c in known if ctx.claims[c][1].get("ns")]
    if ns and not wording.says(text, "not_settled", ctx.wordings):
        why["not_settled"] = ns

    # check 5
    cited_states = sorted({ctx.claims[c][0] for c in known})
    if len(cited_states) > 1:
        why["two_states"] = cited_states
    named = states.states_in(text)
    unnamed = [s for s in named if s not in ctx.visitor_states]
    if unnamed:
        why["unnamed_state"] = unnamed
    if len(named) >= 2:
        words = wording.comparing_words_in(text, ctx.wordings)
        if words:
            why["comparing"] = words

    # check 6
    hit = barred_mod.hits(text, ctx.barred)
    if hit:
        why["barred"] = hit                 # the first 12 characters of each hash; never the word
    labels = sorted(t for t in label_tokens(text, ctx.claims) if not _has_token(cited_text, t))
    if labels:
        why["label"] = labels

    # check 7
    if len(text) > contract.MAX_SENTENCE_CHARS or position >= contract.MAX_SENTENCES:
        why["length"] = True

    # the live server's
    if "reach_subject" in extra:
        turned = reach_subject(text, known, ctx)
        if turned:
            why["reach_subject"] = turned

    return {r: why[r] for r in REASONS + LIVE_ONLY if r in why}


def check_answer(sentences, ctx, extra=()):
    """(shown, dropped). Each shown sentence: {"position", "text", "claims"}. Each dropped one adds "reasons",
    in REASONS' order, and "detail". `extra` is check_sentence's."""
    shown, dropped = [], []
    for i, s in enumerate(sentences):
        why = check_sentence(s, i, ctx, extra)
        entry = {"position": i, "text": s["text"], "claims": list(dict.fromkeys(s["claims"]))}
        if why:
            dropped.append(dict(entry, reasons=list(why), detail=why))
        else:
            shown.append(entry)
    return shown, dropped
