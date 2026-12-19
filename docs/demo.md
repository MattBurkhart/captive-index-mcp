# The demo

Three questions, each one of the index's made-up public practice questions: one about one state, one about two, and one the index can't answer. For each: what to type, what to click, and what should be seen.

The demo runs in Claude Code, in a terminal or in the Code tab of the Claude desktop app, with the server and the skill installed as the README says. Claude's own wording will differ from run to run. The sample drafts below show what the check does with a draft like Claude's, and a test runs each of them through the skill's script, so what this page says the check does is what it does.

## Before recording

1. Open a new Claude Code session in an empty folder.
2. Type `/mcp`. It should list `captive-index` as connected, with four tools: `list_states`, `get_state`, `get_claim` and `find_states`.
3. Type `/skills`. It should list `captive-index-answer-check`.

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

## Question 3: one the index can't answer

Type:

> What is the speed limit on rural interstates in Montana?

What should be seen:

1. `find_states` returns Montana (`MT`): the question names a state.
2. Claude calls `get_state` for Montana. Its claims are about captive law, premium taxes and the charges beside them; none is about speed limits.
3. Claude says the index doesn't answer this, and doesn't answer from what it knows elsewhere. If a draft gave a speed limit anyway, the check would drop it, because its figure is in no claim it cites:

```json
{
  "question": "What is the speed limit on rural interstates in Montana?",
  "states": ["MT"],
  "sentences": [
    {"text": "The speed limit on rural interstates in Montana is 80 miles per hour.", "claims": ["MT-DOM"]}
  ]
}
```

The check says: `0 of 1 sentences pass`.

Dropped for: `figure`.

4. Nothing from the draft is shown. Claude may point to Montana's page on the index's site for what the index does cover.

## After recording

None of the three answers is legal or tax advice, and each comes only from the index's public claims, as read on the dates they show.
