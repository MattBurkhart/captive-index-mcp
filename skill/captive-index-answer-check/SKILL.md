---
name: captive-index-answer-check
description: Answers a question about a state's captive insurance law or premium taxes from the State Captive Index's public claims, and holds every drafted sentence to the index's own sentence check before anything is shown. Use it with the captive-index MCP server when someone asks what a state's law says about forming a captive, the tax on a fronted policy, or the tax on buying insurance direct.
---

# Answering from the State Captive Index, checked

The rule: **you read; code decides.** You draft the answer from the index's claims. A script then holds each sentence to the index's own check, and you show only the sentences that pass.

You need the `captive-index-mcp` server connected, and Python 3 to run the script.

## 1. Find the states

Call `find_states` with the user's question, as they wrote it.

- If `decline` is `too_many_states`, tell the user the index answers about two states at most in one question, and ask which they mean. Stop there.
- If no state is found, tell the user the index answers about a named state, and ask which one. Don't answer from general knowledge.

## 2. Read the claims

Call `get_state` for each state found. Read every claim; don't skip to the first that looks right. Each claim's `t` is its tier (its place in `tiers`, or null), and `ns: true` means the index marks it not settled. Note each claim's id and its link.

## 3. Draft

Write the draft as one JSON file:

```json
{
  "question": "the user's question, exactly",
  "states": ["VT"],
  "sentences": [
    {"text": "One sentence, in plain words.", "claims": ["VT-DOM"]}
  ]
}
```

`states` must be the codes `find_states` gave. For each sentence:

- Cite every claim it rests on, by id, in `claims`. A sentence with no claim fails.
- Write any figure exactly as the cited claim holds it: a rate, an amount or a percentage that isn't in the claim fails.
- If a cited claim has `ns: true`, say in that sentence that the point is not settled.
- Keep to one state per sentence, and name only the states the user named. With two states, don't compare them in one sentence ("lower", "higher", "same as" and the like fail).
- Put no web address, host name or claim id in the text. Links are added by you from the tools, after the check.
- Keep each sentence to 400 characters, and the answer to 10 sentences.

## 4. Run the check

```bash
python3 -I -B <this skill's folder>/scripts/check.py draft.json
```

To check for barred names against a list of your own (SHA-256 hashes, in the form `references/the_checks.md` describes), add `--barred <list.json>`. Without it, the output says the public-text check ran with no list.

If the output says `refused`, fix what it names and run it again.

## 5. Show only what passes

- Write no sentence of your own about the law, anywhere in the answer: no lead-in, no summary, and no "yes" or "no" outside a checked sentence. Besides the sentences in `shown` and their links, write only short lines about the check and the data: how many sentences passed, the line on the list, the dates the claims were read, and the closing line below.
- Show the sentences in `shown`, in their order, **word for word**. Rewording a sentence after the check means it is no longer the sentence that was checked.
- After each, you may give the link of the claim it cites, from `get_state` or `get_claim`.
- Don't show a sentence from `dropped`. You may redraft it and run the check again.
- If nothing passes, say the index's claims don't support an answer you can show, and point to the state's page.
- If the output's `public_text_check` says it ran with no list, say so in one line.
- End with: the answer comes only from the index's public claims, as read on the dates shown, and is not legal advice.

## What the check doesn't prove

It holds each sentence to the claims it cites. It doesn't prove the cited claim is the one the question needs, or that the answer is complete. `references/the_checks.md` lists every check in plain words.
