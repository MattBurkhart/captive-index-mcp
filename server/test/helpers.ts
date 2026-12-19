// Shared by the tests: the repository's folders, the files read directly (never through the server's own code),
// and an SDK client over stdio under a chosen protocol revision.
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Client } from '@modelcontextprotocol/client';
import { StdioClientTransport } from '@modelcontextprotocol/client/stdio';

export const REPO = fileURLToPath(new URL('../../', import.meta.url));
export const DATA = join(REPO, 'data');
export const MAIN = join(REPO, 'server', 'src', 'main.ts');

/** The two revisions the server answers. */
export const MODERN = '2026-07-28';
export const LEGACY = '2025-11-25';
export const REVISIONS = [MODERN, LEGACY] as const;

export const sha256 = (b: Buffer | string) => createHash('sha256').update(b).digest('hex');

export interface FileState {
  file: string;
  text: string;
  doc: any;
}

/** The 51 state files, read and parsed by the test itself. */
export function stateFiles(): FileState[] {
  return readdirSync(DATA)
    .filter((f) => f.endsWith('.json') && f !== 'SOURCE.json')
    .sort()
    .map((file) => {
      const text = readFileSync(join(DATA, file), 'utf8');
      return { file, text, doc: JSON.parse(text) };
    });
}

export interface Connected {
  client: Client;
  stderr: () => string;
  close: () => Promise<void>;
}

/**
 * An SDK client connected over stdio to `node <args>` under one revision: the 2026-07-28 revision pinned (it
 * opens with server/discover), or the 2025-11-25 `initialize` handshake.
 */
export async function connect(revision: string, opts: { command?: string; args?: string[]; cwd?: string } = {}): Promise<Connected> {
  const transport = new StdioClientTransport({
    command: opts.command ?? process.execPath,
    args: opts.args ?? [MAIN],
    cwd: opts.cwd ?? REPO,
    stderr: 'pipe',
  });
  let err = '';
  transport.stderr?.on('data', (d: Buffer) => (err += d.toString()));
  const client = new Client(
    { name: 'captive-index-mcp-tests', version: '0.0.0' },
    { versionNegotiation: { mode: revision === MODERN ? { pin: MODERN } : 'legacy' } },
  );
  try {
    await client.connect(transport);
  } catch (e) {
    await transport.close().catch(() => {});
    throw new Error(`could not connect under ${revision}: ${(e as Error).message}\nstderr: ${err}`);
  }
  return { client, stderr: () => err, close: () => client.close() };
}

/** A tool's result: its structured content, or the text of its error. */
export async function call(c: Connected, name: string, args: Record<string, unknown> = {}) {
  const r = (await c.client.callTool({ name, arguments: args })) as any;
  return { isError: r.isError === true, value: r.structuredContent, text: r.content?.[0]?.text as string, raw: r };
}
