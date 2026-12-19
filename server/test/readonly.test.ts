// Read-only: in a copy of the repository made read-only, with the network blocked, every tool still answers for
// every state and claim, and nothing is written.
//
// The block is Node's permission model (--permission, which allows reading the copy and nothing else: no write,
// no network, no child process). On macOS the server also runs inside sandbox-exec, which denies every network
// operation and every file write. The test first proves the block holds, with a script that tries to write and
// to connect.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { cpSync, existsSync, lstatSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, relative } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { call, connect, MODERN, REPO, REVISIONS, sha256, stateFiles } from './helpers.ts';

const SANDBOX = '/usr/bin/sandbox-exec';
const useSandbox = process.platform === 'darwin' && existsSync(SANDBOX);

let root = '';
let copy = '';

/** The command that runs `node <args>` inside the block. */
function blocked(args: string[]): { command: string; args: string[] } {
  const node = [process.execPath, '--permission', `--allow-fs-read=${copy}`, ...args];
  if (!useSandbox) return { command: node[0], args: node.slice(1) };
  const profile = '(version 1)(allow default)(deny network*)(deny file-write* (require-not (literal "/dev/null")))';
  return { command: SANDBOX, args: ['-p', profile, ...node] };
}

/** Every file and folder under the root: its kind, size, time and, for a file, its hash. */
function snapshot(dir: string): Map<string, string> {
  const out = new Map<string, string>();
  const walk = (d: string) => {
    for (const name of readdirSync(d)) {
      const p = join(d, name);
      const st = lstatSync(p);
      const rel = relative(root, p);
      if (st.isDirectory()) {
        out.set(rel, `dir ${st.mode} ${st.mtimeMs}`);
        walk(p);
      } else {
        out.set(rel, `file ${st.mode} ${st.size} ${st.mtimeMs} ${st.isFile() ? sha256(readFileSync(p)) : ''}`);
      }
    }
  };
  walk(dir);
  return out;
}

describe('read-only, with the network blocked', () => {
  let before_: Map<string, string>;

  before(() => {
    root = realpathSync(mkdtempSync(join(tmpdir(), 'captive-index-readonly-')));
    copy = join(root, 'repo');
    cpSync(REPO, copy, { recursive: true, filter: (src) => !src.split(/[\\/]/).includes('.git') });
    execFileSync('chmod', ['-R', 'a-w', copy]);
    before_ = snapshot(root);
  });

  after(() => {
    if (root) {
      execFileSync('chmod', ['-R', 'u+w', root]);
      rmSync(root, { recursive: true, force: true });
    }
  });

  test('the block holds: a script inside it can neither write nor connect', (t) => {
    const probe = `
      const fs = require('node:fs'), net = require('node:net');
      let wrote = 'no', connected = 'no';
      try { fs.writeFileSync(${JSON.stringify(join(copy, 'probe.txt'))}, 'x'); wrote = 'yes'; } catch (e) { wrote = 'no: ' + e.code; }
      const s = (() => { try { return net.connect(9, '127.0.0.1'); } catch (e) { connected = 'no: ' + e.code; return null; } })();
      const done = () => { console.log(JSON.stringify({ wrote, connected })); process.exit(0); };
      if (s) { s.on('connect', () => { connected = 'yes'; done(); }); s.on('error', (e) => { connected = 'no: ' + e.code; done(); }); } else done();
    `;
    const cmd = blocked(['-e', probe]);
    const r = spawnSync(cmd.command, cmd.args, { encoding: 'utf8' });
    const out = JSON.parse(r.stdout.trim().split('\n').pop() || '{}');
    assert.match(out.wrote ?? '', /^no: ERR_ACCESS_DENIED/, `the read-only block let a write through: ${r.stdout}${r.stderr}`);
    assert.match(out.connected ?? '', /^no: ERR_ACCESS_DENIED/, `the network block let a connection through: ${r.stdout}${r.stderr}`);
    t.diagnostic(`inside the block: write ${out.wrote}; connect ${out.connected}; sandbox-exec ${useSandbox ? 'used' : 'not available'}`);
  });

  for (const revision of REVISIONS) {
    test(`under ${revision}, every tool answers for every state and claim`, async (t) => {
      const c = await connect(revision, { ...blocked([join(copy, 'server', 'src', 'main.ts')]), cwd: copy });
      let calls = 0;
      const answer = async (name: string, args: Record<string, unknown> = {}) => {
        let r;
        try {
          r = await call(c, name, args);
        } catch (e) {
          assert.fail(`${name} ${JSON.stringify(args)} did not answer in the read-only run: ${(e as Error).message}\nstderr: ${c.stderr()}`);
        }
        calls++;
        assert.equal(r.isError, false, `${name} ${JSON.stringify(args)} did not answer in the read-only run: ${r.text}`);
        return r.value;
      };
      try {
        assert.equal((await answer('list_states')).count, 51);
        for (const f of stateFiles()) {
          const st = await answer('get_state', { state: f.doc.page.c });
          assert.equal(st.claims.length, f.doc.page.claims.length);
          for (const id of f.doc.page.claims) assert.equal((await answer('get_claim', { id })).claim.id, id);
          await answer('find_states', { question: `What about ${f.doc.page.n}?` });
          const res = await c.client.readResource({ uri: `captive-index://states/${f.doc.page.s}.json` });
          assert.equal((res.contents[0] as any).text, f.text);
        }
      } finally {
        await c.close();
      }
      assert.doesNotMatch(c.stderr(), /ERR_ACCESS_DENIED/, `the server was denied something in the read-only run: ${c.stderr()}`);
      t.diagnostic(`${revision}: ${calls} tool calls answered inside the block`);
    });
  }

  test('nothing was written', () => {
    const after_ = snapshot(root);
    const changed = [...new Set([...before_.keys(), ...after_.keys()])].filter((k) => before_.get(k) !== after_.get(k));
    assert.deepEqual(changed, [], `files changed or added in the read-only run: ${changed.join(', ')}`);
  });
});

// The snapshot's own check: it sees a change.
test('the snapshot sees an added file (a check of the check)', () => {
  const d = realpathSync(mkdtempSync(join(tmpdir(), 'captive-index-snap-')));
  const saved = root;
  root = d;
  try {
    const a = snapshot(d);
    execFileSync('touch', [join(d, 'new.txt')]);
    assert.notDeepEqual(snapshot(d), a);
  } finally {
    root = saved;
    rmSync(d, { recursive: true, force: true });
  }
});
