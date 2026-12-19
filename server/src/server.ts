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

const READ_ONLY = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };

const KEYS =
  'Each claim is as the public state file holds it, with its short keys: id; kind; v, the value; t, the tier, ' +
  'as a place in `tiers` counted from 0, or null; grade; read, the date the source was read; ns, true where the index marks the point ' +
  'not settled; src, the ids of its sources. Other keys vary by kind.';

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
        'they cite and the key to the tiers. ' + KEYS,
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
        resource: resourceUri(s),
      });
    },
  );

  server.registerTool(
    'get_claim',
    {
      title: 'Get one claim',
      description: 'Gets one claim by its id (such as OH-DOM), with its state and the sources it cites. ' + KEYS,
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
