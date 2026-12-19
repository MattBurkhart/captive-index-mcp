// A port of Ask's state finder (reference/ask_states.py) to TypeScript.
//
// The reference runs Python's `re` module. Two things there differ from JavaScript's RegExp, so they are spelled
// out here rather than left to a flag:
//   1. Case-insensitive matching (re.I). Python treats U+0130 and U+0131 as forms of "i", U+017F as a form of "s"
//      and U+212A as a form of "k". JavaScript's `i` flag does not. Each letter of a case-insensitive pattern is
//      written as the class of every character Python matches for it.
//   2. `\s`. Python's matches U+001C to U+001F and U+0085, and not U+FEFF; JavaScript's is the other way round.
//      It is written as Python's class.
// The agreement test checks both tables against Python over every code point, and the finder against the
// reference on every state name and code, the made-up public questions and generated cases.

/** The 50 states by code, as the reference holds them. The District of Columbia is found by DC_PATTERNS. */
export const NAMES: Readonly<Record<string, string>> = {
  AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California', CO: 'Colorado',
  CT: 'Connecticut', DE: 'Delaware', FL: 'Florida', GA: 'Georgia', HI: 'Hawaii', ID: 'Idaho',
  IL: 'Illinois', IN: 'Indiana', IA: 'Iowa', KS: 'Kansas', KY: 'Kentucky', LA: 'Louisiana',
  ME: 'Maine', MD: 'Maryland', MA: 'Massachusetts', MI: 'Michigan', MN: 'Minnesota',
  MS: 'Mississippi', MO: 'Missouri', MT: 'Montana', NE: 'Nebraska', NV: 'Nevada',
  NH: 'New Hampshire', NJ: 'New Jersey', NM: 'New Mexico', NY: 'New York', NC: 'North Carolina',
  ND: 'North Dakota', OH: 'Ohio', OK: 'Oklahoma', OR: 'Oregon', PA: 'Pennsylvania',
  RI: 'Rhode Island', SC: 'South Carolina', SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas',
  UT: 'Utah', VT: 'Vermont', VA: 'Virginia', WA: 'Washington', WV: 'West Virginia',
  WI: 'Wisconsin', WY: 'Wyoming',
};

/** Two-letter codes count in capitals, except these: common words, or abbreviations of other things. */
export const CODE_EXCLUDED: ReadonlySet<string> = new Set(['HI', 'ID', 'IN', 'LA', 'ME', 'OK', 'OR', 'AL', 'CA', 'GA', 'PA']);

/** The most states one question may name. */
export const MAX_STATES = 2;

/** Every state the index holds, by code: the 50 states and DC, sorted. */
export const ALL_CODES: readonly string[] = [...Object.keys(NAMES), 'DC'].sort();

/** The characters Python's re.I matches for a letter, beyond its two ASCII cases. */
export const CASE_EXTRAS: Readonly<Record<string, string>> = {
  i: '\u0130\u0131',
  k: '\u212a',
  s: '\u017f',
};

/** Python's `\s` for str patterns, as a class. */
export const PY_SPACE = '[\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]';

/** Every non-ASCII character Python's re.I adds to [A-Za-z]. */
const LETTER_EXTRAS = Object.values(CASE_EXTRAS).join('');

/** One letter, matched as Python's re.I matches it. */
export function letterClass(ch: string): string {
  const lower = ch.toLowerCase();
  return `[${lower}${lower.toUpperCase()}${CASE_EXTRAS[lower] ?? ''}]`;
}

/** A plain text (letters and spaces), matched as Python's re.I matches re.escape(text). */
function ci(text: string): string {
  return [...text].map((ch) => (/[A-Za-z]/.test(ch) ? letterClass(ch) : ch === ' ' ? ' ' : `\\${ch}`)).join('');
}

/** Python's [A-Za-z] and [A-Za-z.] under re.I. */
export const LETTERS_I = `[A-Za-z${LETTER_EXTRAS}]`;
export const LETTERS_DOT_I = `[A-Za-z.${LETTER_EXTRAS}]`;

/** Python's (?<![A-Za-z]) and (?![A-Za-z]) under re.I, and without it. */
const B_I = `(?<!${LETTERS_I})`;
const E_I = `(?!${LETTERS_I})`;
const B = '(?<![A-Za-z])';
const E = '(?![A-Za-z])';

/** The three forms of DC, each a port of the reference's pattern under re.I. */
const DC_PATTERNS: readonly string[] = [
  // washington,?\s*d\.?\s?c\.?
  `${ci('washington')},?${PY_SPACE}*${ci('d')}\\.?${PY_SPACE}?${ci('c')}\\.?`,
  // district\s+of\s+columbia
  `${ci('district')}${PY_SPACE}+${ci('of')}${PY_SPACE}+${ci('columbia')}`,
  // (?<![A-Za-z.])d\.c\.(?![A-Za-z])
  `(?<!${LETTERS_DOT_I})${ci('d')}\\.${ci('c')}\\.${E_I}`,
];

/** Longest names first; ties keep the reference's order (Python's sort is stable, and so is Array.sort). */
const BY_LENGTH = Object.entries(NAMES).sort((a, b) => b[1].length - a[1].length);

interface Step {
  code: string;
  find: RegExp;
  all: RegExp;
}

const step = (code: string, pattern: string): Step => ({
  code,
  find: new RegExp(pattern),
  all: new RegExp(pattern, 'g'),
});

const STEPS: readonly Step[] = [
  ...DC_PATTERNS.map((p) => step('DC', p)),
  ...BY_LENGTH.map(([code, name]) => step(code, `${B_I}${ci(name)}${E_I}`)),
  ...[...Object.keys(NAMES), 'DC'].filter((c) => !CODE_EXCLUDED.has(c)).map((c) => step(c, `${B}${c}${E}`)),
];

/**
 * The codes of the states a text names, sorted.
 *
 * Full names match in any case. "Washington, D.C." and its forms find DC, not Washington. Two-letter codes match
 * in capitals only, except CODE_EXCLUDED. Longest names go first, and each match is removed before the next.
 */
export function statesIn(text: string): string[] {
  const found = new Set<string>();
  for (const s of STEPS) {
    if (s.find.test(text)) {
      found.add(s.code);
      text = text.replace(s.all, ' ');
    }
  }
  return [...found].sort();
}

/** The states a question names, and Ask's decline when there are more than MAX_STATES. */
export function scope(question: string): { states: string[]; decline: 'too_many_states' | null } {
  const states = statesIn(question);
  return { states, decline: states.length > MAX_STATES ? 'too_many_states' : null };
}
