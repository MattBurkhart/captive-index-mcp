# The checks, in plain words

The script runs the index's own sentence check (the code in `scripts/ask/`, copied byte for byte and held by SHA-256). A sentence that fails any check is dropped, and the output gives every reason that applies.

| Reason | A sentence is dropped when |
|---|---|
| `no_claim` | it cites no claim |
| `unknown_claim` | it cites a claim that isn't in the state files read (or, with `retrieved`, isn't among the claims read) |
| `address` | it holds a web address or a host name. Sources and links are given by code, from the state file, never in the drafted text |
| `figure` | a figure in it (an amount, a rate, a percentage) isn't in the cited claims' text, by value and unit. 3.80% and 3.8% are the same figure; 3% and 2% are not |
| `not_settled` | it cites a claim the index marks not settled (`ns: true`) and doesn't say so ("not settled", "unsettled", "unresolved" and the like) |
| `two_states` | it cites claims of two states |
| `unnamed_state` | it names a state the question didn't name |
| `comparing` | it names two states and holds a comparing word ("lower", "higher", "same as" and the like), even when a claim's own text compares |
| `barred` | it holds a word whose SHA-256 is on the barred list. The word itself is never printed: only the first 12 characters of its hash |
| `label` | it holds a claim id, or a token shaped like a record label, that isn't in its cited claims' text |
| `length` | it is over the character limit, or comes after the last sentence allowed |
| `reach_subject` | it cites the claim of which insurers the direct tax reaches, and in one clause makes an exemption the thing that reaches ("the exemption reaches no captive" turns the claim around) |

Wordings and comparing words are matched after curly apostrophes and quotation marks are made straight.

The script also decides, by code, which states the question names (the same finder as `find_states`). It refuses a draft whose states differ, and it declines a question that names more states than the index answers about.

## The public-text check, and its list

The barred check needs a list of the words that must never be shown. The index's own list is private and isn't in this skill. **Without a list, the check runs with no list, and the output says so.** No sentence is then checked for barred names.

To use a list of your own, pass `--barred <file>`. The file holds SHA-256 hashes of whole words, matched case-sensitively, never the words:

```json
{"sha256": ["<64 hex characters>", "..."], "count": 2, "list_sha256": "<SHA-256 of the sorted hashes joined by newlines>"}
```

The hashes must be sorted with no repeats, `count` must match, and `list_sha256` must be the hash of the list. A file that isn't whole is refused, and nothing is checked.

## What the checks don't prove

- **That the answer is right.** A sentence that passes is held to the claims it cites. The check doesn't prove a cited claim is the one the question needs, or that the answer leaves nothing out.
- **That a reworded sentence passes.** Only the exact text that was checked has passed.
- **That the index is current.** The state files are pinned at one release. The links go to the live site, which follows later releases.
- **Anything about names without a list.** With no list, nothing is checked for barred names.
