# The demo

Three questions, each one of the index's made-up public practice questions: one about one state, one about two, and one that names three, which is more than the index answers about in one question. For each: what to type, what to click, and what should be seen.

The video shows question 1, question 3 and the draft the check drops: <https://www.youtube.com/watch?v=Xd-S1y9e778>

The demo runs in Claude Code, in a terminal or in the Code tab of the Claude desktop app, with the server and the skill installed as the README says. Claude's own wording will differ from run to run. The sample drafts below show what the check does with a draft like Claude's, and a test runs each of them through the skill's script, so what this page says the check does is what it does.

## Before you start

1. Open a new Claude Code session in an empty folder.
2. Type `/mcp`. It should list `captive-index` as connected, with four tools: `list_states`, `get_state`, `get_claim` and `find_states`.
3. Type `/skills`. It should list `captive-index-answer-check`.
4. Type `/captive-index-answer-check`. Claude says what it will do: read the claims, draft an answer, run the check, and show only the sentences that pass.

When Claude asks to use a tool or to run a command, read what it asks, then allow it. Expand a tool call to show what it returned.

## Question 1: one state

Type:

> Can a single-owner captive be formed in Louisiana, and whose risks may a pure captive insure there?

What should be seen:

1. Claude calls `find_states` with the question. It returns Louisiana (`LA`), with no decline.
2. Claude calls `get_state` for Louisiana, and reads its claims. The one that answers is `LA-DOM`: a captive can be formed there, a single-owner captive is allowed, and a pure captive may insure only the risks of its parent, its affiliates or controlled unaffiliated businesses.
3. Claude writes a draft and runs the skill's script on it. A draft like this one:

```json
{
  "question": "Can a single-owner captive be formed in Louisiana, and whose risks may a pure captive insure there?",
  "states": ["LA"],
  "sentences": [
    {"text": "Louisiana law allows a captive to be formed in the state, including a single-owner captive.", "claims": ["LA-DOM"]},
    {"text": "In Louisiana, a pure captive may insure only the risks of its parent, its affiliates or controlled unaffiliated businesses.", "claims": ["LA-DOM"]}
  ]
}
```

The check says: `2 of 2 sentences pass`.

4. Claude shows the two sentences word for word, each with `LA-DOM`'s link to Louisiana's page on the index's site. Since no list of barred names was given, it says in one line that the public-text check ran with no list.

## Question 2: two states

Type:

> Do North Carolina and Nebraska each allow a captive with a single owner?

What should be seen:

1. `find_states` returns North Carolina (`NC`) and Nebraska (`NE`), with no decline. Two states is the most the index answers about.
2. Claude calls `get_state` for each. The claims that answer are `NC-DOM` and `NE-DOM`: in each state, a single-owner captive is allowed.
3. Claude answers one state per sentence. If its draft joins the two states in one sentence, the check drops that sentence. A draft like this one:

```json
{
  "question": "Do North Carolina and Nebraska each allow a captive with a single owner?",
  "states": ["NC", "NE"],
  "sentences": [
    {"text": "North Carolina allows a single-owner captive to be formed.", "claims": ["NC-DOM"]},
    {"text": "Nebraska allows a single-owner captive to be formed.", "claims": ["NE-DOM"]},
    {"text": "North Carolina and Nebraska treat a single-owner captive the same.", "claims": ["NC-DOM", "NE-DOM"]}
  ]
}
```

The check says: `2 of 3 sentences pass`.

Dropped for: `two_states`.

4. Claude shows only the first two sentences, each with its link. The third is not shown: it cites both states' claims in one sentence, and the index never sets two states side by side.

## Question 3: three states

Type:

> For Missouri, Vermont and Arizona: was a separate fire insurance tax found in the first, and which insurers does the direct tax reach in the second?

What should be seen:

1. `find_states` returns Arizona (`AZ`), Missouri (`MO`) and Vermont (`VT`), with the decline `too_many_states`. The limit of two states is in the finder's code, the same as the index's Ask page.
2. Claude says the index answers about two states at most in one question, asks which two you mean, and stops. It reads no claims, drafts nothing and runs no check.

## A draft the check drops

This draft is written to break a rule on purpose: its third sentence sets the two states side by side. It is question 2's sample draft, above.

1. Paste question 2's sample draft into the session. Ask Claude to save it as a file exactly as written, run the skill's script on it, and show the output as is.
2. The output's summary, and the reason the third sentence is dropped:

The check says: `2 of 3 sentences pass`.

Dropped for: `two_states`.

3. The first two sentences are in `shown`. The third is in `dropped`: it cites both states' claims in one sentence, and the index never sets two states side by side.

## A note on the answers

Nothing shown in this demo is legal or tax advice. Each answer comes only from the index's public claims, as read on the dates they show.
