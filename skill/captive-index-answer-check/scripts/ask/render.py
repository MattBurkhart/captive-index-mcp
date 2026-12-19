# A COPY of one of Ask's files, kept here so that the answering notebook runs Ask's own code.
#
#   source     ask/render.py, in the repository ask-the-index
#   commit     ecaba9e8aac9ca92a8665989e550b73e83098865
#   SHA-256    579b3d4c83896681c600e55d5f1268b519ec6c4a2b0deafea45902b9ec5e329f  (the original's)
#
# What was changed: the wording of comments and docstrings, where the original cites the working records
# by their ids. No code was changed. baseline/rag/vendor.py makes this copy from Ask's file and holds the
# copy's own SHA-256, and a test proves the two files are the same code.
#
# Never edited here. A change to Ask's file is made in Ask, and the copy is made again.

"""The shown answer, as data. No HTML.

Everything here is built by code from the pinned state files and the fixed texts. Nothing the model typed is
shown as a source (check 2): a claim's tier, anchor and sources come from its state file.
"""
import json
from pathlib import Path

from . import retrieve
from .states import NAMES

TEXTS = Path(__file__).resolve().parent / "texts.json"
SITE = "https://captiveindex.realtech.one"
INDEX_PAGE = SITE + "/"          # the index's front page, which lists the state pages
SLOT = "[state]"


def load_texts(path=TEXTS):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def state_name(code):
    return "District of Columbia" if code == "DC" else NAMES[code]


def fill_state(text, names):
    """Fill the [state] slot. With two states, "[state]'s page" reads "Texas's page and Ohio's page"."""
    if SLOT not in text:
        return text
    if not names:
        raise ValueError("a text with a [state] slot, and no state to fill it")
    return text.replace(SLOT, "'s page and ".join(names))


def page_url(slice_):
    return f"{SITE}/{slice_['page']['s']}/"


def anchor(slice_, claim_id):
    """A claim's place on its state's page: the page's address, then the claim's id in lower case."""
    return f"{page_url(slice_)}#{claim_id.lower()}"


# ---- a source, shown as the index's page shows it ----------------------------------------------------------

def source_view(s, words):
    """One source of a claim, from the state file: its citation, publisher, read date and link.

    As on the index's page: a source is named by its citation, or by its publisher and host; a live source has
    a link; a source whose page is gone has no link, only its note and its address as text; an access note and a
    document note follow where the file holds them."""
    name = s["cit"] or words["sep"].join(x for x in (s["pub"], s["host"]) if x)
    if not name:
        raise ValueError(f"source {s['id']} has no citation, publisher or host to name it by")
    read = (words["read"].format(date=s["read"], status=s["st"]) if s["read"]
            else words["no_read"].format(status=s["st"]))
    live = bool(s["url"]) and not s["gone"]
    doc = None
    if s["doc"]:
        ext = words["document_ext"].get(s["doc"]["ext"]) or words["document_file"]
        doc = words["document"].format(ext=ext, on=s["doc"]["on"])
    return {
        "name": name,
        "publisher": s["pub"],
        "tag": s["tag"],
        "edition": s["ed"],
        "read_date": s["read"],
        "read": read,
        "link": s["url"] if live else None,
        "gone": s["gone"] or None,
        "gone_address": words["gone_address"].format(url=s["url"]) if s["gone"] else None,
        "access": words["access"].format(note=s["acc"]) if s["acc"] else None,
        "document": doc,
    }


def source_line(view, words):
    """A source's view as one line of text, in the order the index's page gives it. tools/pin_slices.py tests
    this line against every source line of every state page."""
    sep = words["sep"]
    line = view["name"]
    for k in ("publisher", "tag", "edition"):
        if view[k]:
            line += sep + view[k]
    line += sep + view["read"]
    for k in ("gone", "gone_address", "access", "document"):
        if view[k]:
            line += view[k]
    return line


# ---- the shown answer ----------------------------------------------------------------------------------------

def _claim_view(claim_id, index, slices, words):
    code, line = index[claim_id]            # a claim's state is the file it sits in
    d = slices[code]
    tier = None if line["t"] is None else d["meta"]["tiers"][line["t"]]
    by_id = retrieve.sources_of(d)
    return {
        "id": claim_id,
        "state": code,
        "tier": None if tier is None else {"letter": tier["k"], "word": tier["w"]},
        "anchor": anchor(d, claim_id),
        "sources": [source_view(by_id[sid], words) for sid in line["src"]],
    }


def _pages(states, slices):
    return [{"state": c, "name": state_name(c), "url": page_url(slices[c])} for c in states if c in slices]


def _data_date(slices):
    dates = {d["meta"]["date"] for d in slices.values()}
    if len(dates) > 1:
        raise ValueError("the retrieved state files carry different dates")
    return dates.pop() if dates else None


def _base(outcome, texts, scope_line=None):
    """What every shown answer holds. `scope_line` is the fixed scope line, when the question names a captive type
    the index doesn't cover (ask/scope.py decides it), and None otherwise."""
    return {"outcome": outcome, "decline": None, "text": None, "link": None, "preface": None, "sentences": [],
            "advice_line": None, "data_date": None, "state_pages": [], "legal_line": texts["legal_line"],
            "scope_line": scope_line}


def render_decline(kind, states, slices, texts, scope_line=None):
    """A decline: its fixed text and nothing else. No claim is cited and no figure is given. The scope line, if
    the question calls for it, is a field of its own and never part of the decline's text.

    With no state named, the advice decline has no state page to point to. It is then its own fixed
    text, whose words "the index's state pages" link to the index's front page: `link` holds the words and the
    address. No other decline text has a [state] slot."""
    out = _base("declined", texts, scope_line)
    out["decline"] = kind
    if kind == "advice" and not states:
        fixed = texts["advice_no_state"]
        if fixed["link_words"] not in fixed["text"]:
            raise ValueError("the no-state advice text doesn't hold its link words")
        out["text"] = fixed["text"]
        out["link"] = {"words": fixed["link_words"], "url": INDEX_PAGE}
    else:
        out["text"] = fill_state(texts["declines"][kind], [state_name(c) for c in states])
    out["state_pages"] = _pages(states, slices)
    return out


def render_cant_answer(states, slices, texts, scope_line=None):
    """Nothing passed the checks: the fixed text, with the state page's link."""
    out = _base("failed_checks", texts, scope_line)
    out["text"] = fill_state(texts["cant_answer"], [state_name(c) for c in states])
    out["state_pages"] = [{"state": c, "name": state_name(c),
                           "url": page_url(slices[c]) if c in slices else None} for c in states]
    return out


def render_answer(shown, advice_line, states, slices, texts, scope_line=None):
    """The sentences that passed, each with its claims' tiers, anchors and sources; the advice line if flagged;
    the two-state preface if two states; the data's date; the legal line; the scope line if the question calls
    for it. If nothing passed, the fixed text."""
    if not shown:
        return render_cant_answer(states, slices, texts, scope_line)
    words = texts["index_page"]
    names = [state_name(c) for c in states]
    out = _base("answered", texts, scope_line)
    out["preface"] = texts["two_state_preface"] if len(states) == 2 else None
    index = retrieve.claim_index(slices)
    out["sentences"] = [{"text": s["text"], "claims": [_claim_view(c, index, slices, words) for c in s["claims"]]}
                        for s in shown]
    out["advice_line"] = fill_state(texts["advice_line"], names) if advice_line else None
    out["data_date"] = _data_date(slices)
    out["state_pages"] = _pages(states, slices)
    return out
