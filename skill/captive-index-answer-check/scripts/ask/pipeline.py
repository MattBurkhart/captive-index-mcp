# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/pipeline.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    02cf4483c68c0c84f31e4bf22b1c616f53efa65202200cefd676cc3e0cd4d7bc  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The whole path for one question: question -> states -> retrieve -> model -> checks -> render.

The model is any callable taking (instructions, slices, question) and returning a string. `slices` is
{state code: state file}, for the states the question names. The real model call, its instructions and its key
are elsewhere; nothing here calls an API.

Scope (an owner's ruling, as a later one amends it):
  three or more states   code declines "too_many_states", before any model;
  no state               the model is called with no state file. It may only decline, with any of the five
                         kinds. Any sentence it writes is dropped: no state file holds a claim it could cite. If
                         nothing is left, the visitor sees the fixed no-state text;
  one or two states      the model is called with those states' files.

The pipeline writes nothing to disk and keeps no question text (an owner's ruling). Its result holds no part of
the question. It does hold the dropped sentences, which a model wrote and which may echo the question, so a
caller must not log or store them as text: only their reasons may be counted.

The scope line (an owner's ruling) is decided here, once, by code, from the question alone (ask/scope.py): the
fixed line if the question names a captive type the index doesn't cover, or None. Every shown answer carries it,
as `scope_line`: an answer, a decline and the "can't answer" text. The model is told nothing of it.

Everything fails closed. If the state files can't be verified, the model raises, or its output breaks the
contract, nothing the model wrote is shown: the visitor gets the fixed "can't answer that reliably" text, or,
when the question named no state, the fixed no-state text, since there is no state page to link.
"""
from . import barred as barred_mod
from . import checks, contract, render, retrieve, scope, states, wording


def answer(question, model, instructions="", *, slices_dir=retrieve.SLICES, barred=None, wordings=None,
           texts=None, extra=()):
    """Run one question. `extra` names the checks to apply on top of the eleven (ask/checks.py, LIVE_ONLY): none
    by default, and the live server's own for a visitor. Returns:

      "states"        the states the question names
      "model_called"  False when code declined before any model
      "shown"         the shown answer, as data (ask/render.py)
      "dropped"       the sentences the checks dropped, each with its reasons
      "failure"       None, or why nothing the model wrote could be shown: "retrieval", "model_error" or
                      "contract:<code>"
    """
    texts = texts or render.load_texts()
    found, decline = states.scope(question)
    scope_line = scope.line(question, texts)        # the fixed scope line, or None
    result = {"states": found, "model_called": False, "shown": None, "dropped": [], "failure": None}

    def nothing(slices):
        """The fixed text when nothing can be shown."""
        if not found:
            return render.render_decline("no_state", [], {}, texts, scope_line)
        return render.render_cant_answer(found, slices, texts, scope_line)

    # code decides too_many_states, before any model
    if decline:
        result["shown"] = render.render_decline(decline, [], {}, texts, scope_line)
        return result

    try:
        slices = retrieve.retrieve(found, slices_dir)       # no state: no state file
        barred = barred_mod.load() if barred is None else barred
    except (retrieve.RetrievalError, barred_mod.BarredError):
        result["failure"] = "retrieval"
        result["shown"] = nothing({})
        return result
    wordings = wordings or wording.load()

    result["model_called"] = True
    try:
        raw = model(instructions, slices, question)
    except Exception:                       # fail closed; the error's text is not kept: it may hold the question
        result["failure"] = "model_error"
        result["shown"] = nothing(slices)
        return result
    try:
        parsed = contract.parse(raw)
    except contract.ContractError as e:
        result["failure"] = f"contract:{e}"
        result["shown"] = nothing(slices)
        return result

    if parsed["decline"]:
        result["shown"] = render.render_decline(parsed["decline"], found, slices, texts, scope_line)
        return result

    ctx = checks.Context(slices, found, barred, wordings)
    shown, dropped = checks.check_answer(parsed["sentences"], ctx, extra)
    result["dropped"] = dropped
    # With no state file, check 1 drops every sentence: it cites nothing, or a claim no file holds. So `shown`
    # is empty there, and the visitor sees the no-state text.
    result["shown"] = (render.render_answer(shown, parsed["advice_line"], found, slices, texts, scope_line)
                       if shown and found else nothing(slices))
    return result
