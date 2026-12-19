// The protocol: an SDK client over stdio, under each revision, calls server/discover (or, on 2025-11-25, its
// initialize handshake), lists and calls every tool, and reads a resource.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { scope } from '../src/finder.ts';
import { call, connect, MODERN, REPO, REVISIONS, stateFiles } from './helpers.ts';
import type { Connected } from './helpers.ts';

const TOOLS = ['find_states', 'get_claim', 'get_state', 'list_states'];
const ohio = stateFiles().find((f) => f.doc.page.c === 'OH')!;
const QUESTIONS = JSON.parse(readFileSync(join(REPO, 'reference', 'public_questions.json'), 'utf8')).questions;

for (const revision of REVISIONS) {
  describe(`under ${revision}`, () => {
    let c: Connected;
    before(async () => {
      c = await connect(revision);
    });
    after(async () => {
      await c?.close();
    });

    test('the revision is the one negotiated', () => {
      assert.equal(c.client.getNegotiatedProtocolVersion(), revision, `negotiated ${c.client.getNegotiatedProtocolVersion()}, not ${revision}`);
      assert.equal(c.client.getProtocolEra(), revision === MODERN ? 'modern' : 'legacy');
      assert.deepEqual(c.client.getServerVersion(), { name: 'captive-index-mcp', version: '0.1.0' });
    });

    if (revision === MODERN) {
      // server/discover names 2026-era revisions only; a 2025 client reaches the same server through initialize,
      // which the 2025-11-25 block below tests. (The SDK's own rule, in its discover handler.)
      test('server/discover answers, naming this revision', async (t) => {
        const d = await c.client.discover();
        assert.ok(d.supportedVersions.includes(MODERN), `server/discover: ${JSON.stringify(d.supportedVersions)}`);
        assert.ok(d.capabilities.tools, 'server/discover: no tools capability');
        assert.ok(d.capabilities.resources, 'server/discover: no resources capability');
        t.diagnostic(`server/discover supportedVersions ${JSON.stringify(d.supportedVersions)}`);
      });
    } else {
      test('server/discover is not a method of this revision: the client says so before sending it', async () => {
        await assert.rejects(c.client.discover(), /server\/discover|protocol/i);
      });
    }

    test('tools/list: the four tools, each marked read-only', async () => {
      const { tools } = await c.client.listTools();
      assert.deepEqual(tools.map((t) => t.name).sort(), TOOLS, `tools/list gave ${JSON.stringify(tools.map((t) => t.name))}`);
      for (const t of tools) {
        assert.equal(t.annotations?.readOnlyHint, true, `${t.name} is not marked read-only`);
        assert.equal(t.annotations?.openWorldHint, false, `${t.name} is not marked closed-world`);
        assert.ok((t.description ?? '').length > 40, `${t.name} has no plain description`);
      }
      // The key to t and ns, and what the links are (rulings of the owner), in each tool that returns claims.
      for (const name of ['get_state', 'get_claim']) {
        const d = tools.find((t) => t.name === name)?.description ?? '';
        assert.match(d, /\bt is the claim's tier: its place in `tiers`, counted from 0, or null when the claim has none\./, `${name} description: no key to t`);
        assert.match(d, /\bns is the not-settled flag: true when the index marks the claim not settled/, `${name} description: no key to ns`);
        assert.match(d, /live site, which follows later releases/, `${name} description: does not say the links go to the live site`);
      }
    });

    test('every tool answers', async () => {
      const list = await call(c, 'list_states');
      assert.equal(list.isError, false, list.text);
      assert.equal(list.value.count, 51);
      const state = await call(c, 'get_state', { state: 'OH' });
      assert.equal(state.isError, false, state.text);
      assert.equal(state.value.claims.length, ohio.doc.page.claims.length);
      const id = ohio.doc.page.claims[0];
      const claim = await call(c, 'get_claim', { id });
      assert.equal(claim.isError, false, claim.text);
      assert.deepEqual(claim.value.claim, ohio.doc.page.lines[id]);
      assert.deepEqual(JSON.parse(claim.text), claim.value, 'the text and the structured content differ');
      const found = await call(c, 'find_states', { question: 'Is Ohio cheaper than Texas?' });
      assert.deepEqual(found.value, { states: [{ code: 'OH', name: 'Ohio' }, { code: 'TX', name: 'Texas' }], decline: null });
      const many = await call(c, 'find_states', { question: 'Ohio, Texas or Utah?' });
      assert.equal(many.value.decline, 'too_many_states');
    });

    test('find_states gives the port\'s answer on every made-up public question', async () => {
      for (const q of QUESTIONS) {
        const r = await call(c, 'find_states', { question: q.question });
        const want = scope(q.question);
        assert.deepEqual(r.value.states.map((s: any) => s.code), want.states, q.question);
        assert.equal(r.value.decline, want.decline, q.question);
      }
    });

    test('an unknown state or claim is a tool error, not a protocol error', async () => {
      for (const [name, args] of [['get_state', { state: 'ZZ' }], ['get_claim', { id: 'ZZ-1' }]] as const) {
        let r;
        try {
          r = await call(c, name, args);
        } catch (e) {
          assert.fail(`${name} with an unknown argument gave a protocol error, not a tool error: ${(e as Error).message}`);
        }
        assert.equal(r.isError, true, `${name} with an unknown argument did not answer with a tool error`);
      }
    });

    test('resources: listed, and read', async () => {
      const { resources } = await c.client.listResources();
      assert.equal(resources.length, 51);
      const r = await c.client.readResource({ uri: 'captive-index://states/ohio.json' });
      assert.equal((r.contents[0] as any).text, ohio.text);
    });
  });
}
