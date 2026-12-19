// The MCP server: four read-only tools and one resource per state, over the checked data.
import { McpServer } from '@modelcontextprotocol/server';
import type { CallToolResult } from '@modelcontextprotocol/server';
import { z } from 'zod';
import { findState, sourcesOf } from './data.ts';
import type { Index, State } from './data.ts';
import { NAMES, MAX_STATES, scope } from './finder.ts';

export const SERVER_NAME = 'captive-index-mcp';
export const SERVER_VERSION = '0.1.0';
export const TOOL_NAMES = ['list_states', 'get_state', 'get_claim', 'find_states'] as const;

/** The address of a state's file, as a resource. */
export const resourceUri = (s: State) => `captive-index://states/${s.slug}.json`;

/** The index's public site. */
export const SITE = 'https://captiveindex.realtech.one';

/** A claim's link on its state's page: the page is named for the state's file, the anchor is the id in lower case. */
export const claimLink = (s: State, id: string) => `${SITE}/${s.slug}/#${id.toLowerCase()}`;

const READ_ONLY = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };

/** The key to a claim's short keys, as the index's own builder writes them. */
export const KEYS =
  'Each claim is as the public state file holds it, with its short keys: id; kind; v, the value; grade; read, ' +
  'the date the source was read; src, the ids of its sources. ' +
  't is the claim\'s tier: its place in `tiers`, counted from 0, or null when the claim has none. ' +
  'ns is the not-settled flag: true when the index marks the claim not settled; say so when citing it. ' +
  'Other keys vary by kind.';

/** What the links are. */
export const LINKS =
  "Each claim's link goes to its place on the index's live site, which follows later releases; this server's " +
  'data is pinned at one release, so the page may since have changed.';

function ok(value: Record<string, unknown>): CallToolResult {
  return { content: [{ type: 'text', text: JSON.stringify(value, null, 1) }], structuredContent: value };
}

function toolError(text: string): CallToolResult {
  return { content: [{ type: 'text', text }], isError: true };
}

const brief = (s: State) => ({ code: s.code, name: s.name });

/** A new server over the index. serveStdio calls this once for each connection. */
export function createServer(index: Index): McpServer {
  const server = new McpServer(
    { name: SERVER_NAME, version: SERVER_VERSION },
    {
      capabilities: { tools: {}, resources: {} },
      instructions:
        "Answers from the State Captive Index's public claims, pinned at one release. It reads; it never writes " +
        'and never goes online. Cite claims by their ids.',
    },
  );

  server.registerTool(
    'list_states',
    {
      title: 'List the states',
      description:
        'Lists the 50 states and the District of Columbia, each with its two-letter code, its name and how many ' +
        'claims the index holds for it.',
      inputSchema: z.object({}),
      annotations: READ_ONLY,
    },
    async () =>
      ok({
        data_date: index.states[0]?.doc.meta.date ?? null,
        count: index.states.length,
        states: index.states.map((s) => ({ ...brief(s), claims: s.doc.page.claims.length })),
      }),
  );

  server.registerTool(
    'get_state',
    {
      title: "Get a state's claims",
      description:
        "Gets every claim the index holds for one state, in the order of the state's page, with the sources " +
        "they cite, the key to the tiers, and each claim's link (in `links`, by id). " + KEYS + ' ' + LINKS,
      inputSchema: z.object({
        state: z.string().describe('The state: its two-letter code (such as OH), or its name (such as Ohio).'),
      }),
      annotations: READ_ONLY,
    },
    async ({ state }) => {
      const s = findState(index, state);
      if (!s) {
        return toolError(
          `The index has no state "${state}". Give a two-letter code or a name; list_states lists all 51.`,
        );
      }
      const p = s.doc.page;
      return ok({
        ...brief(s),
        data_date: s.doc.meta.date,
        checked: p.chk,
        claims: p.claims.map((id) => p.lines[id]),
        sources: p.sources,
        tiers: s.doc.meta.tiers,
        kinds: s.doc.meta.kn,
        links: Object.fromEntries(p.claims.map((id) => [id, claimLink(s, id)])),
        resource: resourceUri(s),
      });
    },
  );

  server.registerTool(
    'get_claim',
    {
      title: 'Get one claim',
      description:
        'Gets one claim by its id (such as OH-DOM), with its state, the sources it cites and its link. ' + KEYS + ' ' + LINKS,
      inputSchema: z.object({
        id: z.string().describe("The claim's id, such as OH-DOM. Ids are listed by get_state."),
      }),
      annotations: READ_ONLY,
    },
    async ({ id }) => {
      const s = index.claimState.get(id.trim().toUpperCase());
      if (!s) {
        return toolError(`The index has no claim "${id}". get_state lists a state's claims and their ids.`);
      }
      const realId = s.doc.page.claims.find((c) => c.toUpperCase() === id.trim().toUpperCase())!;
      const claim = s.doc.page.lines[realId];
      return ok({
        state: brief(s),
        data_date: s.doc.meta.date,
        claim,
        link: claimLink(s, realId),
        sources: sourcesOf(s, claim),
        tiers: s.doc.meta.tiers,
      });
    },
  );

  server.registerTool(
    'find_states',
    {
      title: 'Find the states a question names',
      description:
        "Finds the states a question names, the way the index's Ask page does: full names in any case, two-letter " +
        `codes in capitals (some codes, such as OR and IN, are left out as common words), and the District of ` +
        `Columbia by its forms. Ask answers about ${MAX_STATES} states at most: with more, decline is ` +
        '"too_many_states".',
      inputSchema: z.object({ question: z.string().describe('The question, as the user wrote it.') }),
      annotations: READ_ONLY,
    },
    async ({ question }) => {
      const { states, decline } = scope(question);
      return ok({
        states: states.map((code) => ({ code, name: index.byCode.get(code)?.name ?? NAMES[code] })),
        decline,
      });
    },
  );

  for (const s of index.states) {
    server.registerResource(
      `state-${s.slug}`,
      resourceUri(s),
      {
        title: `${s.name}: the public state file`,
        description: `The index's public file for ${s.name}, exactly as pinned.`,
        mimeType: 'application/json',
      },
      async (uri) => ({ contents: [{ uri: uri.href, mimeType: 'application/json', text: s.text }] }),
    );
  }

  return server;
}
