# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/contract.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    575f31363b4fb19f2c7a05e314cfb83ee2de2e194697680f68c4359faa250118  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The model's answer format. One JSON object, validated strictly.

    {"decline": null | "advice" | "outside_index" | "not_a_question" | "no_state" | "too_many_states",
     "sentences": [{"text": "<at most 400 characters>", "claims": ["<claim id>", ...]}],
     "advice_line": true | false}

With a decline: no sentences, and `advice_line` false. Anything that isn't exactly this shape fails closed: the
whole answer is refused, and nothing the model wrote is shown.

The two limits below are constants, here and nowhere else. A sentence over
MAX_SENTENCE_CHARS, or one that comes after the MAX_SENTENCES-th, is dropped by check 7 of ask/checks.py with the
reason `length`; the rest of the answer stands.
"""
import json

MAX_SENTENCE_CHARS = 400
MAX_SENTENCES = 10

DECLINES = ("advice", "outside_index", "not_a_question", "no_state", "too_many_states")
# The decline code decides, before any model (ask/states.py). With no state named, the model picks the decline
# (an owner's ruling).
CODE_DECLINES = ("too_many_states",)

_KEYS = {"decline", "sentences", "advice_line"}
_SENTENCE_KEYS = {"text", "claims"}


class ContractError(Exception):
    """The model's output isn't the one JSON object the contract allows. The message is a fixed code: it never
    holds anything the model or the visitor wrote."""


def _no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ContractError("duplicate_key")
    return dict(pairs)


def _no_constants(_):
    raise ContractError("not_json")      # NaN, Infinity and -Infinity are not JSON


def parse(raw):
    """The validated answer: {"decline", "sentences": [{"text", "claims"}], "advice_line"}. Raises ContractError."""
    if not isinstance(raw, str):
        raise ContractError("not_a_string")
    try:
        d = json.loads(raw, object_pairs_hook=_no_duplicates, parse_constant=_no_constants)
    except ContractError:
        raise
    except (ValueError, RecursionError):
        raise ContractError("not_json") from None
    if not isinstance(d, dict):
        raise ContractError("not_an_object")
    if set(d) != _KEYS:
        raise ContractError("wrong_keys")
    decline, sentences, advice = d["decline"], d["sentences"], d["advice_line"]
    if decline is not None and (not isinstance(decline, str) or decline not in DECLINES):
        raise ContractError("unknown_decline")
    if not isinstance(advice, bool):
        raise ContractError("advice_line_not_boolean")
    if not isinstance(sentences, list):
        raise ContractError("sentences_not_a_list")
    out = []
    for s in sentences:
        if not isinstance(s, dict) or set(s) != _SENTENCE_KEYS:
            raise ContractError("sentence_wrong_keys")
        text, claims = s["text"], s["claims"]
        if not isinstance(text, str) or not text.strip():
            raise ContractError("sentence_text_not_text")
        if not isinstance(claims, list) or not all(isinstance(c, str) and c for c in claims):
            raise ContractError("sentence_claims_not_ids")
        out.append({"text": text, "claims": list(claims)})
    if decline is not None and (out or advice):
        raise ContractError("decline_with_content")
    return {"decline": decline, "sentences": out, "advice_line": advice}
