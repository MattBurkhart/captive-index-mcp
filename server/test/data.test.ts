// The data: every tool's output for all 51 states against the pinned files, field by field; and the check at
// start, which refuses changed, missing or extra files.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { cpSync, mkdtempSync, readFileSync, rmSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { checkData, DataError } from '../src/data.ts';
import { call, connect, DATA, MAIN, MODERN, REPO, sha256, stateFiles } from './helpers.ts';
import type { Connected } from './helpers.ts';

const files = stateFiles();

/** A claim's link, built here from its state's file name and its id, as ruled: the page is named for the file. */
const linkOf = (file: string, id: string) => `https://captiveindex.realtech.one/${file.replace(/\.json$/, '')}/#${id.toLowerCase()}`;
const source = JSON.parse(readFileSync(join(DATA, 'SOURCE.json'), 'utf8'));

/** Compare two objects key by key, so a failure names the field. */
function sameFields(actual: any, expected: any, where: string) {
  assert.ok(actual && typeof actual === 'object', `${where}: no object returned`);
  assert.deepEqual(Object.keys(actual).sort(), Object.keys(expected).sort(), `${where}: the fields differ`);
  for (const k of Object.keys(expected)) {
    assert.deepEqual(actual[k], expected[k], `${where}: field ${k} differs`);
  }
}

describe('the data, through every tool', () => {
  let c: Connected;
  before(async () => {
    c = await connect(MODERN);
  });
  after(async () => {
    await c.close();
  });

  test("every claim has an anchor on its page, by SOURCE.json's own record", () => {
    // SOURCE.json records that every claim has an anchor on its state's page equal to its id in lower case.
    assert.equal(source.anchors.with_anchor, source.anchors.claims, 'SOURCE.json anchors');
    assert.deepEqual(source.anchors.missing, [], 'SOURCE.json anchors missing');
    assert.equal(source.anchors.claims, files.reduce((a, f) => a + f.doc.page.claims.length, 0), 'anchors counted');
  });

  test('there are 51 state files, each listed in SOURCE.json with its claim count', () => {
    assert.equal(files.length, 51);
    for (const f of files) {
      assert.equal(source.files[f.file]?.claims, f.doc.page.claims.length, `SOURCE.json ${f.file} claims`);
      assert.deepEqual(Object.keys(f.doc.page.lines), f.doc.page.claims, `${f.file}: lines and claims differ`);
    }
  });

  test('list_states: name, code and claim count for all 51', async () => {
    const r = await call(c, 'list_states');
    assert.equal(r.isError, false, r.text);
    assert.equal(r.value.count, 51, 'list_states count');
    assert.equal(r.value.data_date, files[0].doc.meta.date, 'list_states data_date');
    assert.equal(r.value.states.length, 51, 'list_states states');
    files.forEach((f, i) => {
      const got = r.value.states[i];
      const code = f.doc.page.c;
      assert.equal(got.code, code, `list_states row ${i} code`);
      assert.equal(got.name, f.doc.page.n, `list_states ${code} name`);
      assert.equal(got.claims, f.doc.page.claims.length, `list_states ${code} claims: ${got.claims} != ${f.doc.page.claims.length}`);
      assert.deepEqual(Object.keys(got).sort(), ['claims', 'code', 'name'], `list_states ${code} fields`);
    });
  });

  test("get_state: every state's claims and sources, field by field", async () => {
    for (const f of files) {
      const p = f.doc.page;
      const code = p.c;
      for (const asked of [code, p.n, code.toLowerCase()]) {
        const r = await call(c, 'get_state', { state: asked });
        assert.equal(r.isError, false, `get_state ${asked}: ${r.text}`);
        const v = r.value;
        assert.equal(v.code, code, `get_state ${code} code`);
        assert.equal(v.name, p.n, `get_state ${code} name`);
        assert.equal(v.data_date, f.doc.meta.date, `get_state ${code} data_date`);
        assert.deepEqual(v.checked, p.chk, `get_state ${code} checked`);
        assert.equal(v.resource, `captive-index://states/${p.s}.json`, `get_state ${code} resource`);
        assert.deepEqual(v.tiers, f.doc.meta.tiers, `get_state ${code} tiers`);
        assert.deepEqual(v.kinds, f.doc.meta.kn, `get_state ${code} kinds`);
        assert.equal(v.claims.length, p.claims.length, `get_state ${code} claim count`);
        p.claims.forEach((id: string, i: number) => sameFields(v.claims[i], p.lines[id], `get_state ${code} claims[${i}] ${id}`));
        assert.equal(v.sources.length, p.sources.length, `get_state ${code} source count`);
        p.sources.forEach((s: any, i: number) => sameFields(v.sources[i], s, `get_state ${code} sources[${i}]`));
        assert.deepEqual(Object.keys(v.links ?? {}), p.claims, `get_state ${code} links: not one per claim, in page order`);
        for (const id of p.claims) assert.equal(v.links[id], linkOf(f.file, id), `get_state ${code} link of ${id}`);
        assert.deepEqual(
          Object.keys(v).sort(),
          ['checked', 'claims', 'code', 'data_date', 'kinds', 'links', 'name', 'resource', 'sources', 'tiers'],
          `get_state ${code} fields`,
        );
      }
    }
  });

  test('get_claim: every one of the claims, with the sources it cites, field by field', async () => {
    let n = 0;
    for (const f of files) {
      const p = f.doc.page;
      const byId = new Map(p.sources.map((s: any) => [s.id, s]));
      for (const id of p.claims) {
        const line = p.lines[id];
        const cited = line.src.map((s: string) => byId.get(s));
        assert.ok(cited.every(Boolean), `${id}: a source it cites is not on its page`);
        for (const asked of [id, id.toLowerCase()]) {
          const r = await call(c, 'get_claim', { id: asked });
          assert.equal(r.isError, false, `get_claim ${asked}: ${r.text}`);
          assert.deepEqual(r.value.state, { code: p.c, name: p.n }, `get_claim ${id} state`);
          assert.equal(r.value.data_date, f.doc.meta.date, `get_claim ${id} data_date`);
          assert.deepEqual(r.value.tiers, f.doc.meta.tiers, `get_claim ${id} tiers`);
          sameFields(r.value.claim, line, `get_claim ${id}`);
          assert.equal(r.value.link, linkOf(f.file, id), `get_claim ${id} link`);
          assert.deepEqual(Object.keys(r.value).sort(), ['claim', 'data_date', 'link', 'sources', 'state', 'tiers'], `get_claim ${id} fields`);
          assert.equal(r.value.sources.length, cited.length, `get_claim ${id} sources: ${r.value.sources.length} != ${cited.length}`);
          cited.forEach((s: any, i: number) => sameFields(r.value.sources[i], s, `get_claim ${id} sources[${i}]`));
        }
        n++;
      }
    }
    assert.equal(n, Object.values<any>(source.files).reduce((a, f) => a + f.claims, 0), 'claims checked');
  });

  test("find_states: each state's name finds that state, named as its file names it", async () => {
    for (const f of files) {
      const r = await call(c, 'find_states', { question: `What does ${f.doc.page.n} charge?` });
      assert.equal(r.isError, false, r.text);
      assert.deepEqual(r.value, { states: [{ code: f.doc.page.c, name: f.doc.page.n }], decline: null }, `find_states ${f.doc.page.n}`);
    }
  });

  test("resources: each state's file at its fixed address, exactly as pinned", async () => {
    const listed = await c.client.listResources();
    assert.equal(listed.resources.length, 51, 'resources listed');
    for (const f of files) {
      const uri = `captive-index://states/${f.doc.page.s}.json`;
      const r = await c.client.readResource({ uri });
      assert.equal(r.contents.length, 1, `${uri} contents`);
      assert.equal((r.contents[0] as any).text, f.text, `${uri} text`);
      assert.equal(r.contents[0].mimeType, 'application/json', `${uri} mimeType`);
    }
  });

  test('an unknown state or claim is a tool error the model can read', async () => {
    for (const state of ['XX', 'Narnia', '']) {
      const r = await call(c, 'get_state', { state });
      assert.equal(r.isError, true, `get_state with an unknown state "${state}" answered without isError`);
      assert.match(r.text, /list_states/, `get_state unknown "${state}": the error does not say where to look`);
    }
    for (const id of ['XX-1', 'OH-NOSUCH', '']) {
      const r = await call(c, 'get_claim', { id });
      assert.equal(r.isError, true, `get_claim with an unknown claim "${id}" answered without isError`);
      assert.match(r.text, /get_state/, `get_claim unknown "${id}": the error does not say where to look`);
    }
  });
});

describe('the check at start', () => {
  test('the server starts on the pinned data', async () => {
    const child = spawn(process.execPath, [MAIN], { cwd: REPO, stdio: ['pipe', 'pipe', 'pipe'] });
    let err = '';
    child.stderr.on('data', (d) => (err += d));
    const code = await new Promise<number | null>((resolve) => {
      child.on('exit', resolve);
      setTimeout(() => child.stdin.end(), 1500);
    });
    assert.doesNotMatch(err, /refused to start/, `the server refused to start: ${err}`);
    assert.equal(code, 0, `the server exited with ${code}: ${err}`);
  });

  /** A copy of data/ with one change, and the check's verdict on it. */
  function verdict(change: (dir: string) => void): string {
    const dir = mkdtempSync(join(tmpdir(), 'captive-index-data-'));
    try {
      cpSync(DATA, dir, { recursive: true });
      change(dir);
      checkData(dir);
      return 'accepted';
    } catch (e) {
      assert.ok(e instanceof DataError, `not a DataError: ${e}`);
      return (e as Error).message;
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  }

  test('the unchanged data is accepted', () => {
    assert.equal(verdict(() => {}), 'accepted');
  });

  test('one changed byte is refused, and the file named', () => {
    const msg = verdict((dir) => {
      const p = join(dir, 'ohio.json');
      const b = readFileSync(p);
      b[b.length - 2] ^= 1;
      writeFileSync(p, b);
    });
    assert.match(msg, /ohio\.json differs/);
  });

  test('a missing file is refused, and named', () => {
    assert.match(verdict((dir) => unlinkSync(join(dir, 'utah.json'))), /utah\.json .*missing/);
  });

  test('an extra file is refused, and named', () => {
    assert.match(verdict((dir) => writeFileSync(join(dir, 'more.json'), '{}')), /more\.json is in data\//);
  });

  test('a changed SHA256SUMS does not pass a changed file: SOURCE.json still holds its hash', () => {
    const msg = verdict((dir) => {
      const p = join(dir, 'ohio.json');
      writeFileSync(p, readFileSync(p, 'utf8').replace('"Ohio"', '"Ohiio"'));
      const sums = readFileSync(join(dir, 'SHA256SUMS'), 'utf8').split('\n');
      const h = sha256(readFileSync(p));
      writeFileSync(join(dir, 'SHA256SUMS'), sums.map((l) => (l.endsWith('  ohio.json') ? `${h}  ohio.json` : l)).join('\n'));
    });
    assert.match(msg, /ohio\.json differs from its hash in data\/SOURCE\.json/);
  });
});
