# captive-index-mcp

[![tests](https://github.com/MattBurkhart/captive-index-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/MattBurkhart/captive-index-mcp/actions/workflows/test.yml)

Answers about US states' captive insurance law and premium taxes, from the State Captive Index's public claims, for Claude or any [MCP](https://modelcontextprotocol.io) client. It has two parts:

1. **A read-only MCP server** over the index's public state files, pinned at one release. It runs on your own machine, over stdio.
2. **A Claude skill**, `captive-index-answer-check`, that holds every sentence of a drafted answer to the index's own sentence check before anything is shown.

## The video

[![The demo video: an MCP server and a Claude skill](docs/video_thumbnail.jpg)](https://www.youtube.com/watch?v=Xd-S1y9e778)

An 8-minute walkthrough in Claude Code: the server's four tools, the skill called by name, a question about one state, a question the finder declines, a draft the check drops, and what the check doesn't prove.

## The rule

**The model reads; code decides.** Claude finds the states and reads the claims through the server, and drafts an answer with a claim id on every sentence. A script, not the model, then decides which sentences may be shown: each must rest on the claims it cites, with no figure, state or comparison the claims don't hold. Claude shows only the sentences that pass, word for word.

The server holds the same line on its own side:

- **It only reads.** No tool writes a file, and the server never goes online.
- **It checks its data before it starts.** Every file in `data/` is held to its SHA-256 in `data/SHA256SUMS`. If any file is changed, missing or added, the server refuses to start and says which file.
- **It holds only what the site shows.** The state files are the index's public files, copied byte for byte.

## The tools

| Tool | What it returns |
|---|---|
| `list_states` | Every state and the District of Columbia, each with its two-letter code, its name and how many claims the index holds for it |
| `get_state` | One state's claims, in its page's order, as the public file holds them, with the sources they cite, the key to the tiers and each claim's link |
| `get_claim` | One claim by its id (such as `OH-DOM`), with its state, its sources and its link |
| `find_states` | The states a question names, found the way the index's Ask page finds them. When a question names more states than Ask answers about, it declines |

An unknown state or claim is a tool error the model can read, with a pointer to the tool that lists the right ones.

Claims keep the short keys the public files use. The tool descriptions give the key: `t` is a claim's tier, its place in `tiers` (or null when it has none), and `ns` is the not-settled flag.

Each claim's link is its place on the index's live site: `https://captiveindex.realtech.one/<state>/#<claim id in lower case>`. The live site follows later releases, while the server's data is pinned at one, so a page may since have changed.

Each state's file is also a resource, at `captive-index://states/<name>.json` (for example `captive-index://states/ohio.json`).

The server answers MCP clients of both the 2025-11-25 and the 2026-07-28 protocol revisions, through the official TypeScript SDK.

## The skill

`skill/captive-index-answer-check/` is a Claude skill:

- `SKILL.md` gives Claude the steps: find the states, read every claim, draft with a claim id on every sentence, run the check, and show only what passes.
- `scripts/check.py` runs the check. It needs Python 3 and nothing else. The check itself is the index's own, copied into `scripts/ask/` byte for byte and held by SHA-256, and it runs against the skill's own copy of the pinned state files (`assets/states/`, the same bytes as `data/`). If any of those files differs, the script refuses to run.
- `references/the_checks.md` gives every check in plain words.

The check for barred names needs a list. The index's own list is private and isn't here, so by default that check runs with no list, and the output says so. You may pass a list of your own, as SHA-256 hashes.

## Install

You need Node.js, at the version `server/package.json`'s `engines` names, and Python 3 for the skill. First get this folder and install the server's packages (the one time anything is downloaded):

```bash
cd captive-index-mcp/server
npm ci
```

In the steps below, `/absolute/path/to/captive-index-mcp` stands for where this folder is on your machine.

### Claude Desktop

Claude Desktop runs the server itself. In Claude Desktop, open **Settings**, then **Developer**, then **Edit Config**, which opens `claude_desktop_config.json` (on macOS in `~/Library/Application Support/Claude/`, on Windows in `%APPDATA%\Claude\`). Add the server:

```json
{
  "mcpServers": {
    "captive-index": {
      "command": "/absolute/path/to/node",
      "args": ["/absolute/path/to/captive-index-mcp/server/src/main.ts"]
    }
  }
}
```

Give `node` by its full path (`which node` prints it on macOS and Linux), since an app started from the Dock may not see your shell's path, and check that it is the version `engines` names. If the file already has other servers, add `captive-index` beside them. Then quit Claude Desktop completely and open it again.

This gives Claude Desktop the four tools. The skill is for Claude Code (below): its script runs on your machine, next to the server.

### Claude Code

Add the server (the `--` separates Claude Code's own options from the command that starts the server):

```bash
claude mcp add --scope user captive-index -- node /absolute/path/to/captive-index-mcp/server/src/main.ts
```

`--scope user` makes it available in every project; leave it out to add it to the current project only. `claude mcp list` should then show `captive-index` as connected.

Add the skill by copying its folder into a skills folder, for yourself (`~/.claude/skills/`) or for one project (`.claude/skills/` inside it):

```bash
mkdir -p ~/.claude/skills
cp -R /absolute/path/to/captive-index-mcp/skill/captive-index-answer-check ~/.claude/skills/
```

In Claude Code, `/skills` should then list `captive-index-answer-check`. If it doesn't, run `/reload-skills`.

To use it, type `/captive-index-answer-check`, then ask your question. Calling the skill by name makes its steps, and its check, the ones Claude follows. Without the skill, Claude can still call the server's tools, but nothing checks what it writes.

`docs/demo.md` is a short demo: three questions, what to type and what should be seen. The video shows the first and the third, and the draft the check drops.

## The tests

```bash
cd server
npm test
npm run skill
npm run scan
npm run docs
```

- **The data:** every tool's output, for every state and every claim, against the files, field by field; and the check at start, which refuses a changed, missing or extra file.
- **The finder:** `find_states` is a port of Ask's state finder to TypeScript. The Python original is in `reference/`, held by its SHA-256, and the test runs both on every state name and code, every made-up public practice question, generated edge cases and a seeded fuzz. Any difference fails. Where Python's regular expressions and JavaScript's differ (some Unicode letters under case-insensitive matching, and what counts as a space), the port spells out Python's classes, and the test checks them against Python over every code point.
- **The protocol:** an MCP client from the SDK starts the server over stdio under each revision, calls `server/discover` (or, on 2025-11-25, its `initialize` handshake) and every tool, and reads a resource.
- **Read-only:** the server runs in a read-only copy of this folder, under Node's permission model with no write and no network allowed (and, on macOS, inside `sandbox-exec` as well). Every tool must still answer for every state and claim, and no file may change. The test first proves the block: it listens on a loopback port of its own, shows a script outside the block can reach it, and shows the same script inside is denied by Node. Node's permission model blocks the network only from the version `engines` names; on an older Node.js the test fails and says why. It is never skipped.
- **The skill:** every one of the check's fixtures, through the skill's script and through the copied check directly, gives the same verdict, and both equal what Ask's own files give (`skill/tests/expected.json`). Without a list, the output says the public-text check had no list; with the made-up list, a planted word is withheld.
- **The scan:** no file holds a working-record label, a working paper's name, an account identifier, or a word from the barred list. The list in `tools/barred_example.json` is made up, and holds hashes only. The real list is private and is checked outside this repository.
- **The documents:** the demo's questions are made-up public questions, and each sample draft in it gets, from the skill's script, the result the demo says. This README's install blocks, tool table and data date match the code and the files; it and the demo give the same video link, and the skill's command by the name in its `SKILL.md`; and the GitHub workflow runs every suite on Linux with Node.js 26.

No test makes a network call or calls a model. `.github/workflows/test.yml` runs them all on GitHub at every push.

## What it doesn't prove

- **That an answer is right.** A sentence that passes the check is held to the claims it cites. The check doesn't prove the cited claim is the one the question needs, or that the answer leaves nothing out.
- **That the index is current.** The data is pinned at one release, and replaced by hand with each release. The links go to the live site, which may since have changed.
- **Anything about barred names without a list.** With no list, nothing is checked for them.
- **That the server passes the official MCP conformance suite.** The suite tests servers over HTTP; this server speaks stdio only, so it hasn't been run against it. The protocol test above covers both revisions over stdio.
- **Legal or tax advice.** It isn't any. It reports what the index's public claims say, as read on the dates they show.

## How it was built

With Claude Code, in three stages: the server and its tests, then the skill, then these documents and the GitHub workflow. Each stage had a written brief before any code was written. Each stage's commit was checked by a separate reviewer session, on Linux, and approved by me before the next began. Each new check came with a control: a planted fault it had to catch, for a reason written down first.

Two fixes came from recording the demo: the skill now writes nothing of its own about the law beyond the checked sentences, and the demo gained a question that names three states.

## What's next

This is the first half of the build. It runs on one machine, and nothing here counts its use. Next: the same server hosted, with sign-in and a scope for each tool, every call logged, and a cap on spending; a second skill; and both skills measured on frozen question sets, against bars set before any run.

## The data

The state files are the State Captive Index's public files for 50 states and the District of Columbia, dated 2026-12-16. They are copied byte for byte from the public baseline repository `index-retrieval-baseline-public`, at its tag `v1.1.0`, which pins them as the index's Ask page does. `data/SOURCE.json` records where they came from and their hashes, and `SOURCES.json` records every file this repository copied, with its source and SHA-256.

## The folders

- `server/`: the server, in TypeScript, and its tests.
- `data/`: the index's public state files, their source record and `SHA256SUMS`.
- `reference/`: Ask's state finder in Python, and the made-up public questions, for the finder's test only.
- `skill/`: the skill, and its tests with the check's fixtures.
- `docs/`: the demo, and the video's thumbnail.
- `tools/`: the scan, and the tests of the scan and of these documents.
- `SOURCES.json`: where every copied file came from, with its SHA-256.

## License

The code is MIT (see `LICENSE`). The data's terms are set when the index is released.
