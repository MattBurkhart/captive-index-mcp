// Read-only: in a copy of the repository made read-only, with the network blocked, every tool still answers for
// every state and claim, and nothing is written.
//
// The block is Node's permission model (--permission, which allows reading the copy and nothing else: no write,
// no network, no child process). Its network block needs Node.js 25 or later (--allow-net came in 25.0.0); on an
// older Node.js this test fails and says so, and is never skipped. On macOS the server also runs inside
// sandbox-exec, as a second layer that denies every network operation and every file write. Linux has no
// sandbox-exec, so there Node's permission model is the block, and the test proves it the same way.
//
// The proof: the test listens on a loopback port of its own, shows that a script outside the block can connect
// to it, then shows that the same script inside the block is denied by Node (ERR_ACCESS_DENIED). A port with
// nothing listening proves nothing, since its refusal (ECONNREFUSED) looks like a block.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { cpSync, existsSync, lstatSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync } from 'node:fs';
import { createServer, type Server } from 'node:net';
import { tmpdir } from 'node:os';
import { join, relative } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { call, connect, MODERN, REPO, REVISIONS, sha256, stateFiles } from './helpers.ts';

const SANDBOX = '/usr/bin/sandbox-exec';
const useSandbox = process.platform === 'darwin' && existsSync(SANDBOX);
/** The flag Node's permission model needs to allow the network; a Node.js without it cannot block the network. */
const NET_FLAG = '--allow-net';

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

  test(`this Node.js can block the network (it has ${NET_FLAG}: Node.js 25 or later)`, () => {
    assert.ok(
      process.allowedNodeEnvironmentFlags.has(NET_FLAG),
      `Node.js ${process.version} has no ${NET_FLAG}, so its permission model cannot block the network: the ` +
        `read-only test needs Node.js 25 or later (see engines in package.json). It fails rather than skip.`,
    );
  });

  test('the block holds: a script inside it can neither write nor connect, to a port that is listening', async (t) => {
    // A port of the test's own, on loopback, so a refusal cannot come from an empty port.
    const listener: Server = createServer((sock) => sock.destroy());
    await new Promise<void>((res) => listener.listen(0, '127.0.0.1', res));
    const port = (listener.address() as { port: number }).port;
    const probe = (target: string) => `
      const fs = require('node:fs'), net = require('node:net');
      let wrote = 'no', connected = 'no';
      try { fs.writeFileSync(${JSON.stringify(target)}, 'x'); wrote = 'yes'; } catch (e) { wrote = 'no: ' + e.code; }
      const s = (() => { try { return net.connect(${port}, '127.0.0.1'); } catch (e) { connected = 'no: ' + e.code; return null; } })();
      const done = () => { console.log(JSON.stringify({ wrote, connected })); process.exit(0); };
      if (s) { s.on('connect', () => { connected = 'yes'; s.destroy(); done(); }); s.on('error', (e) => { connected = 'no: ' + e.code; done(); }); } else done();
    `;
    const run = (cmd: { command: string; args: string[] }) => {
      const r = spawnSync(cmd.command, cmd.args, { encoding: 'utf8' });
      return { out: JSON.parse(r.stdout.trim().split('\n').pop() || '{}'), raw: `${r.stdout}${r.stderr}` };
    };
    try {
      // Outside the block, the same script reaches the port: so the port is open, and a refusal inside is the block.
      const outside = run({ command: process.execPath, args: ['-e', probe('/dev/null')] });
      assert.equal(outside.out.connected, 'yes', `the probe's port is not reachable from outside the block, so the test proves nothing: ${outside.raw}`);
      const inside = run(blocked(['-e', probe(join(copy, 'probe.txt'))]));
      assert.notEqual(inside.out.wrote, 'yes', `the read-only block let a write through: ${inside.raw}`);
      assert.match(inside.out.wrote ?? '', /^no: ERR_ACCESS_DENIED/, `the write was not stopped by Node's permission model: ${inside.raw}`);
      assert.notEqual(inside.out.connected, 'yes', `the network block let a connection through: ${inside.raw}`);
      assert.match(inside.out.connected ?? '', /^no: ERR_ACCESS_DENIED/, `the connection was not stopped by Node's permission model: ${inside.raw}`);
      t.diagnostic(
        `${process.platform}, Node.js ${process.version}: outside the block, connect ${outside.out.connected}; inside: ` +
          `write ${inside.out.wrote}; connect ${inside.out.connected}; layers: Node's permission model` +
          `${useSandbox ? ' and sandbox-exec' : ' (sandbox-exec not available on this platform)'}`,
      );
    } finally {
      listener.close();
    }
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
