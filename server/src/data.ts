// The index's public state files: read once at start, checked against data/SHA256SUMS, then held in memory.
// Nothing here writes a file or opens a connection.
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

/** The folder holding the pinned files, beside this package. */
export const DATA_DIR = fileURLToPath(new URL('../../data/', import.meta.url));

export class DataError extends Error {}

/** A claim exactly as its state file holds it (page.lines[id]). */
export type Claim = Record<string, unknown> & { id: string; src: string[] };
/** A source exactly as its state file holds it (an entry of page.sources). */
export type Source = Record<string, unknown> & { id: string };

export interface State {
  code: string;
  name: string;
  slug: string;
  /** The file's name in data/, such as alabama.json. */
  file: string;
  /** The file's text, exactly as pinned. */
  text: string;
  /** The parsed file. */
  doc: StateFile;
}

export interface StateFile {
  meta: Record<string, unknown> & { date: string; tiers: unknown; kn: unknown };
  row: Record<string, unknown>;
  page: {
    c: string;
    n: string;
    s: string;
    chk: unknown;
    claims: string[];
    lines: Record<string, Claim>;
    sources: Source[];
  };
}

export interface Index {
  /** The 51 states, in the order of their file names. */
  states: State[];
  byCode: Map<string, State>;
  /** Every claim id, upper case, to its state. */
  claimState: Map<string, State>;
}

const sha256 = (b: Buffer) => createHash('sha256').update(b).digest('hex');

/** Read data/SHA256SUMS: file name to hash. */
function readSums(dir: string): Map<string, string> {
  let text: string;
  try {
    text = readFileSync(join(dir, 'SHA256SUMS'), 'utf8');
  } catch {
    throw new DataError('data/SHA256SUMS is missing');
  }
  const sums = new Map<string, string>();
  for (const line of text.split('\n')) {
    if (line === '') continue;
    const m = /^([0-9a-f]{64}) {2}(\S+)$/.exec(line);
    if (!m) throw new DataError(`data/SHA256SUMS has a line it can't read: ${JSON.stringify(line)}`);
    sums.set(m[2], m[1]);
  }
  return sums;
}

/**
 * Check every file in the data folder against data/SHA256SUMS, and against the hashes in data/SOURCE.json.
 * Throws a DataError naming the first file that is missing, extra or changed.
 */
export function checkData(dir: string = DATA_DIR): Map<string, Buffer> {
  const sums = readSums(dir);
  const present = readdirSync(dir).filter((f) => f !== 'SHA256SUMS').sort();
  for (const f of present) {
    if (!sums.has(f)) throw new DataError(`${f} is in data/ but not in data/SHA256SUMS`);
  }
  const bytes = new Map<string, Buffer>();
  for (const [f, want] of [...sums].sort(([a], [b]) => (a < b ? -1 : 1))) {
    if (!present.includes(f)) throw new DataError(`${f} is in data/SHA256SUMS but missing from data/`);
    const b = readFileSync(join(dir, f));
    if (sha256(b) !== want) throw new DataError(`${f} differs from its hash in data/SHA256SUMS`);
    bytes.set(f, b);
  }
  const source = JSON.parse(bytes.get('SOURCE.json')?.toString('utf8') ?? 'null') as {
    files: Record<string, { sha256: string }>;
  } | null;
  if (!source) throw new DataError('SOURCE.json is missing');
  const stateFiles = [...bytes.keys()].filter((f) => f !== 'SOURCE.json');
  for (const f of stateFiles) {
    if (source.files[f]?.sha256 !== sha256(bytes.get(f)!)) {
      throw new DataError(`${f} differs from its hash in data/SOURCE.json`);
    }
  }
  for (const f of Object.keys(source.files)) {
    if (!bytes.has(f)) throw new DataError(`${f} is in data/SOURCE.json but missing from data/`);
  }
  return bytes;
}

/** Check the data, then read it. */
export function loadIndex(dir: string = DATA_DIR): Index {
  const bytes = checkData(dir);
  const states: State[] = [];
  for (const [file, b] of bytes) {
    if (file === 'SOURCE.json') continue;
    const text = b.toString('utf8');
    const doc = JSON.parse(text) as StateFile;
    states.push({ code: doc.page.c, name: doc.page.n, slug: doc.page.s, file, text, doc });
  }
  const byCode = new Map(states.map((s) => [s.code, s]));
  const claimState = new Map<string, State>();
  for (const s of states) for (const id of s.doc.page.claims) claimState.set(id.toUpperCase(), s);
  return { states, byCode, claimState };
}

/** A state by its code, its name or its file's slug, in any case; undefined if none. */
export function findState(index: Index, query: string): State | undefined {
  const q = query.trim().toLowerCase();
  return index.states.find((s) => s.code.toLowerCase() === q || s.name.toLowerCase() === q || s.slug === q);
}

/** A claim's sources, in the order the claim cites them. */
export function sourcesOf(state: State, claim: Claim): Source[] {
  const byId = new Map(state.doc.page.sources.map((s) => [s.id, s]));
  return claim.src.map((id) => byId.get(id)).filter((s): s is Source => s !== undefined);
}
