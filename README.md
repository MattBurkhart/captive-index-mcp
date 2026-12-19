# captive-index-mcp

*A draft. The install steps for Claude's apps come later.*

A small, read-only [MCP](https://modelcontextprotocol.io) server over the State Captive Index's public claims. Connect it to Claude, or to any MCP client, and it answers from the same public state files the index's site serves, pinned at one release.

- **It only reads.** No tool writes a file, and the server never goes online. It runs on your own machine, over stdio.
- **It checks its data before it starts.** Every file in `data/` is held to its SHA-256 in `data/SHA256SUMS`. If any file is changed, missing or added, the server refuses to start and says which file.
- **It holds only what the site shows.** The state files are the index's public files, copied byte for byte. `data/SOURCE.json` says where they came from.

## The tools

| Tool | What it returns |
|---|---|
| `list_states` | Every state and the District of Columbia, each with its two-letter code, its name and how many claims the index holds for it |
| `get_state` | One state's claims, in its page's order, as the public file holds them, with the sources they cite and the key to the tiers |
| `get_claim` | One claim by its id (such as `OH-DOM`), with its state and its sources |
| `find_states` | The states a question names, found the way the index's Ask page finds them. When a question names more states than Ask answers about, it declines |

An unknown state or claim is a tool error the model can read, with a pointer to the tool that lists the right ones.

Each state's file is also a resource, at `captive-index://states/<name>.json` (for example `captive-index://states/ohio.json`).

The server answers MCP clients of both the 2025-11-25 and the 2026-07-28 protocol revisions, through the official TypeScript SDK.

## Running it

It needs Node.js (the version in `server/package.json`'s `engines`) and, for the tests, Python 3.

```bash
cd server
npm ci
npm start
```

`npm start` runs the server over stdio. An MCP client starts it with the command `node <this folder>/server/src/main.ts`.

## The tests

```bash
cd server
npm test
npm run scan
```

- **The data:** every tool's output, for every state and every claim, against the files, field by field; and the check at start, which refuses a changed, missing or extra file.
- **The finder:** `find_states` is a port of Ask's state finder to TypeScript. The Python original is in `reference/`, held by its SHA-256, and the test runs both on every state name and code, every made-up public practice question, generated edge cases and a seeded fuzz. Any difference fails. Where Python's regular expressions and JavaScript's differ (some Unicode letters under case-insensitive matching, and what counts as a space), the port spells out Python's classes, and the test checks them against Python over every code point.
- **The protocol:** an MCP client from the SDK starts the server over stdio under each revision, calls `server/discover` (or, on 2025-11-25, its `initialize` handshake) and every tool, and reads a resource.
- **Read-only:** the server runs in a read-only copy of this folder, under Node's permission model with no write and no network allowed (and, on macOS, inside `sandbox-exec` as well). Every tool must still answer for every state and claim, and no file may change.
- **The scan:** no file holds a working-record label, a working paper's name, an account identifier, or a word from the barred list. The list in `tools/barred_example.json` is made up, and holds hashes only. The real list is private and is checked outside this repository.

No test makes a network call or calls a model.

## What it doesn't do

- It doesn't say whether a claim answers a question. It returns what the index holds; reading it is the model's job.
- It doesn't update itself. The state files are pinned, and replaced by hand with each release.

## The folders

- `server/`: the server, in TypeScript, and its tests.
- `data/`: the index's public state files, their source record and `SHA256SUMS`.
- `reference/`: Ask's state finder in Python, and the made-up public questions, for the finder's test only.
- `tools/`: the scan and its test.
- `SOURCES.json`: where every copied file came from, with its SHA-256.

## License

The code is MIT. The data's terms are set when the index is released.
