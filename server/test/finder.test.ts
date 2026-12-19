// The finder's agreement: the TypeScript port against the Python reference (reference/ask_states.py), on every
// state name and code, all the made-up public questions, generated edge cases and a seeded fuzz. Any difference
// fails. The character classes the port spells out are checked against Python's `re` over every code point.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { CODE_EXCLUDED, LETTERS_DOT_I, LETTERS_I, NAMES, PY_SPACE, letterClass, scope, statesIn } from '../src/finder.ts';
import { REPO, sha256 } from './helpers.ts';

const REF = join(REPO, 'reference');
const PYTHON = process.env.PYTHON ?? 'python3';

/** The reference's answers: states_in and scope's decline for each text, and the class sweep if asked. */
function reference(texts: string[], sweep = false): { results: [string[], string | null][]; sweep?: Record<string, number[]> } {
  const out = execFileSync(PYTHON, ['-I', join(REF, 'run_finder.py')], {
    input: JSON.stringify({ texts, sweep }),
    maxBuffer: 1 << 30,
  });
  return JSON.parse(out.toString('utf8'));
}

/** A text with every character outside printable ASCII shown as U+XXXX, so a failure can be read. */
const show = (t: string) =>
  [...t].map((ch) => (/[ -~]/.test(ch) ? ch : `U+${ch.codePointAt(0)!.toString(16).toUpperCase().padStart(4, '0')}`)).join('');

/** Run both finders over the texts and fail on any difference, listing the first few. */
function agree(t: { diagnostic(m: string): void }, label: string, texts: string[]) {
  const ref = reference(texts).results;
  assert.equal(ref.length, texts.length);
  const diffs: string[] = [];
  texts.forEach((t, i) => {
    const port = scope(t);
    assert.deepEqual(statesIn(t), port.states);
    const [rs, rd] = ref[i];
    if (JSON.stringify(port.states) !== JSON.stringify(rs) || port.decline !== rd) {
      diffs.push(`  "${show(t)}": reference ${JSON.stringify(rs)} ${rd}; port ${JSON.stringify(port.states)} ${port.decline}`);
    }
  });
  assert.equal(diffs.length, 0, `${label}: the port differs from the reference on ${diffs.length} of ${texts.length} texts:\n${diffs.slice(0, 12).join('\n')}`);
  t.diagnostic(`${label}: ${texts.length} texts, the same answer from both`);
}

const SOURCES = JSON.parse(readFileSync(join(REPO, 'SOURCES.json'), 'utf8'));
const NAME_LIST = [...Object.values(NAMES), 'District of Columbia'];
const CODE_LIST = [...Object.keys(NAMES), 'DC'];

test("the reference is the pinned copy of Ask's finder", () => {
  const entry = SOURCES.files.find((f: any) => f.path === 'reference/ask_states.py');
  const got = sha256(readFileSync(join(REF, 'ask_states.py')));
  assert.equal(got, entry.sha256, `the reference's SHA-256 is ${got}, not the one SOURCES.json holds (${entry.sha256})`);
});

test("the port's character classes equal Python's, over every code point", (t) => {
  const py = reference([], true).sweep!;
  let every = '';
  for (let c = 0; c < 0x110000; c++) if (c < 0xd800 || c > 0xdfff) every += String.fromCodePoint(c);
  const portSet = (cls: string) => [...every.matchAll(new RegExp(cls, 'g'))].map((m) => m[0].codePointAt(0)!).sort((a, b) => a - b);
  const classes: Record<string, string> = {
    space: PY_SPACE,
    'letters:i': LETTERS_I,
    'letters-dot:i': LETTERS_DOT_I,
    letters: '[A-Za-z]',
  };
  for (const ch of 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ') classes[`letter:${ch}`] = letterClass(ch);
  assert.deepEqual(Object.keys(classes).sort(), Object.keys(py).sort());
  for (const [k, cls] of Object.entries(classes)) {
    const port = portSet(cls);
    const hex = (cs: number[]) => cs.map((c) => `U+${c.toString(16).toUpperCase().padStart(4, '0')}`).join(' ');
    const onlyPy = py[k].filter((c) => !port.includes(c));
    const onlyPort = port.filter((c) => !py[k].includes(c));
    assert.ok(onlyPy.length === 0 && onlyPort.length === 0, `class ${k} differs: Python only [${hex(onlyPy)}]; port only [${hex(onlyPort)}]`);
  }
  t.diagnostic(`${Object.keys(classes).length} classes, each the same as Python's over ${[...every].length} code points`);
});

test('every state name and code', (t) => {
  const texts: string[] = [];
  for (const n of NAME_LIST) {
    texts.push(n, n.toLowerCase(), n.toUpperCase(), `in ${n}?`, `${n}'s tax`, `(${n})`, `${n}-based`, `x${n}`, `${n}x`, `${n}1`, `"${n}."`, `${n.replace(' ', '  ')}`, `${n.replace(' ', '\n')}`);
  }
  for (const c of CODE_LIST) {
    texts.push(c, c.toLowerCase(), `in ${c}.`, `${c},`, `x${c}`, `${c}x`, `${c}1`, `1${c}`, `_${c}_`, `(${c})`, `${c}'s`, `${c}-${c}`, `${c[0]}.${c[1]}.`, `${c[0]}${c[1].toLowerCase()}`);
  }
  agree(t, 'names and codes', texts);
});

test('all the made-up public questions, and the states recorded for each', (t) => {
  const doc = JSON.parse(readFileSync(join(REF, 'public_questions.json'), 'utf8'));
  assert.equal(doc.questions.length, 47, 'question count');
  assert.equal(doc.count, 47, 'recorded count');
  const texts = doc.questions.map((q: any) => q.question);
  agree(t, 'public questions', texts);
  for (const q of doc.questions) assert.deepEqual(statesIn(q.question), [...q.states].sort(), `recorded states differ: "${q.question}"`);
});

test('generated edge cases: two states, three, none, codes inside words, case, punctuation and Unicode', (t) => {
  const texts: string[] = ['', ' ', 'What is a captive?', 'no state here', '?!.,;:'];
  // Every pair of names, and every pair of codes.
  for (const a of NAME_LIST) for (const b of NAME_LIST) texts.push(`${a} and ${b}`);
  for (const a of CODE_LIST) for (const b of CODE_LIST) texts.push(`${a} or ${b}?`);
  // Three and more.
  for (let i = 0; i + 2 < NAME_LIST.length; i++) texts.push(`${NAME_LIST[i]}, ${NAME_LIST[i + 1]} and ${NAME_LIST[i + 2]}`);
  texts.push(NAME_LIST.join(' '), CODE_LIST.join(' '));
  // Codes and names inside words, and names inside names.
  texts.push(
    'MEDICAL', 'MEDIA', 'INDIANAPOLIS', 'KANSAS CITY', 'Arkansas', 'arkansas and kansas', 'West Virginia', 'Virginia and West Virginia',
    'NYSE', 'TXN', 'COBRA', 'MAINE', 'VIRGINIAN', 'New Yorker', 'New Mexico', 'Mexico', 'Jersey', 'Carolina', 'Dakota',
    'OHIO', 'IOWAN', 'CANADA', 'ALASKAN', 'MAMA', 'MOM', 'TNT', 'UTC', 'NCAA', 'SCOTUS', 'NJ1', 'NY2', 'WA.', 'W.Va.', 'Va.',
    'IN', 'OR', 'OK', 'HI', 'ID', 'LA', 'ME', 'AL', 'CA', 'GA', 'PA', 'in or ok', 'Is it OK in OR?', 'PA and CA', 'GA, AL',
    'Kansas Arkansas', 'Washington state', 'Washington', 'George Washington', 'Washingtonian',
  );
  // The District of Columbia's forms.
  texts.push(
    'Washington, D.C.', 'Washington D.C.', 'Washington DC', 'washington,dc', 'WASHINGTON, D. C.', 'Washington, D.C', 'Washington,  DC',
    'D.C.', 'd.c.', 'D.C', 'DC', 'dc', 'N.D.C.C.', 'S.D.C.L.', 'U.S.D.C.', 'a D.C. law', 'D.C.s', 'D.C.1', '.D.C.',
    'District of Columbia', 'district  of\tcolumbia', 'DISTRICT OF COLUMBIA', 'the District of Columbia and Washington',
    'Washington, D.C. and Washington', 'Washington DC Virginia', 'Districts of Columbia',
  );
  // Unicode: the characters Python's re.I treats as letters, and every kind of space.
  const swaps: [string, string][] = [['i', '\u0131'], ['I', '\u0130'], ['i', '\u0130'], ['s', '\u017f'], ['k', '\u212a'], ['K', '\u212a'], ['a', '\u00e0'], ['e', '\u00e9']];
  for (const n of NAME_LIST) {
    for (const [from, to] of swaps) if (n.includes(from)) texts.push(n.replace(from, to), n.split(from).join(to), `x${to}${n}`, `${n}${to}`);
  }
  for (const c of CODE_LIST) texts.push(`\u0130${c}`, `${c}\u017f`, `\u212a${c}`, `\u00e9${c}`, `${c}\u00e9`);
  const spaces = [0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x85, 0xa0, 0x1680, 0x180e, 0x2000, 0x2007, 0x200a, 0x200b, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000, 0xfeff];
  for (const s of spaces.map((c) => String.fromCharCode(c))) {
    texts.push(`Washington,${s}D.C.`, `Washington${s}DC`, `Washington,${s}D.${s}C.`, `District${s}of${s}Columbia`, `New${s}York`, `in${s}NY${s}and${s}TX`);
  }
  agree(t, 'edge cases', texts);
});

test('a seeded fuzz of state-like texts', (t) => {
  let seed = 20261218;
  const rand = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32);
  const pick = <T,>(xs: readonly T[]) => xs[Math.floor(rand() * xs.length)];
  const pool = [
    ...NAME_LIST, ...NAME_LIST.map((n) => n.toLowerCase()), ...CODE_LIST, ...CODE_LIST.map((c) => c.toLowerCase()),
    ...[...CODE_EXCLUDED], 'Washington', 'D.C.', 'D. C.', 'DC', 'd.c.', 'District', 'of', 'Columbia', 'New', 'North', 'South', 'West',
    'Kansas', 'Virginia', 'York', 'the', 'tax', 'captive', '?', '.', ',', "'s", '-', '(', ')', '/', '"', '1', '2026', '\n', '\t',
    '\u0130', '\u0131', '\u017f', '\u212a', '\u00a0', '\u0085', '\u2003', '\ufeff', 'x', 'X',
  ];
  const seps = [' ', ' ', ' ', '', ',', '.', '-', '\u00a0'];
  const texts: string[] = [];
  for (let i = 0; i < 20000; i++) {
    const n = 1 + Math.floor(rand() * 7);
    let t = '';
    for (let j = 0; j < n; j++) t += (j ? pick(seps) : '') + pick(pool);
    texts.push(t);
  }
  agree(t, 'fuzz', texts);
});
