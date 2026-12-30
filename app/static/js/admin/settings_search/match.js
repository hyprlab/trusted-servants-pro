// SPDX-License-Identifier: AGPL-3.0-or-later
// The Settings search's matching: turns what was typed into terms with
// their related words, forgives a misspelling, and scores each setting.
//
// An entry (index.js) has fields, each { text, words } from field(), named
// as in WEIGHT: "find" is a setting's own related words, "about" those that
// fit it less closely (all that is in a section). Words of a setting's section and card count too, but only
// along with a word of its own: "smtp" finds the SMTP card, "smtp password"
// the password in it.
const shared = window.tspAdmin.settingsSearch;
const { SAME, SKIP } = shared;

const WEIGHT = { title: 10, find: 8, about: 5, options: 5, prose: 2, near: 4.5, section: 2 };
const OWN = ["title", "find", "about", "options", "prose"];
const RELATED = 0.7;
const MISSPELLED = 0.6;

function normalize(text) {
  return String(text || "").toLowerCase().normalize("NFD")
    .replace(/[\u0300-\u036f'’]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

function stem(word) {
  if (word.length < 4) return word;
  if (word.endsWith("ies")) return word.slice(0, -3) + "y";
  if (/(ch|sh|ss|x|z)es$/.test(word)) return word.slice(0, -2);
  if (/[^s]s$/.test(word)) return word.slice(0, -1);
  if (word.length > 5 && word.endsWith("ing")) return word.slice(0, -3);
  if (word.length > 4 && word.endsWith("ed")) return word.slice(0, -2);
  return word;
}

function field(text) {
  const clean = normalize(text);
  return { text: " " + clean + " ", words: clean ? clean.split(" ").map(w => ({ w, s: stem(w) })) : [] };
}

const stems = phrase => normalize(phrase).split(" ").map(stem).join(" ");
const GROUPS = SAME.map(group => group.map(phrase => ({ phrase: normalize(phrase), key: stems(phrase) })));

// ———— what was typed ————

// Every phrase that shares a line with this one. A single word of four
// letters or more also counts while it is still being typed.
function related(words) {
  const key = words.map(stem).join(" "), typed = words.join(" ");
  const partial = words.length === 1 && typed.length > 3 && !isPhrase(words);
  const found = new Set();
  GROUPS.forEach(group => {
    if (group.some(p => p.key === key || (partial && p.phrase.startsWith(typed)))) group.forEach(p => found.add(p.phrase));
  });
  found.delete(typed);
  return [...found];
}

function term(words) {
  return { typed: words, ways: [{ words, worth: 1 }, ...related(words).map(p => ({ words: p.split(" "), worth: RELATED }))] };
}

const isPhrase = words => {
  const key = words.map(stem).join(" ");
  return GROUPS.some(group => group.some(p => p.key === key));
};

// The search as terms: a known phrase ("sign in") is one, else each word.
function parse(query) {
  const words = normalize(query).split(" ").filter(Boolean);
  const terms = [];
  for (let i = 0; i < words.length;) {
    const size = [3, 2].find(n => i + n <= words.length && isPhrase(words.slice(i, i + n))) || 1;
    terms.push(words.slice(i, i + size));
    i += size;
  }
  const telling = terms.filter(t => t.length > 1 || !SKIP.has(t[0]));
  return (telling.length ? telling : terms).map(term);
}

// ———— how well a term fits ————

// The start or the middle of a word, for what is still being typed.
function partFit(word, typed, prose) {
  if (word.startsWith(typed) && typed.length >= (prose ? 4 : 1)) return typed.length > 2 ? 0.85 : 0.6;
  return !prose && typed.length > 3 && word.includes(typed) ? 0.5 : 0;
}

// `how.whole` takes whole words only, for related words: "bot" is not the
// start of "both".
function wordFit(word, typed, typedStem, { prose, whole }) {
  if (word.w === typed) return 1;
  if (word.s === typedStem) return 0.95;
  return whole ? 0 : partFit(word.w, typed, prose);
}

// "homescreen" for "home screen".
function joinedFit(words, typed) {
  return typed.length > 5 && words.some((x, i) => i && (words[i - 1].w + x.w).startsWith(typed)) ? 0.8 : 0;
}

function fit(target, words, how) {
  if (words.length > 1 && target.text.includes(" " + words.join(" "))) return 1;
  let worst = 1;
  for (const typed of words) {
    const typedStem = stem(typed);
    let best = how.prose || how.whole ? 0 : joinedFit(target.words, typed);
    for (const word of target.words) best = Math.max(best, wordFit(word, typed, typedStem, how));
    if (!best) return 0;
    worst = Math.min(worst, best);
  }
  return words.length > 1 ? worst * 0.7 : worst;
}

function termScore(entry, names, t) {
  let best = 0;
  for (const name of names) {
    for (const way of t.ways) {
      const how = { prose: name === "prose", whole: way.worth < 1 };
      best = Math.max(best, WEIGHT[name] * way.worth * fit(entry.fields[name], way.words, how));
    }
  }
  return best;
}

// ———— misspellings ————

// Letters added, dropped, swapped or replaced between two words.
function distance(a, b) {
  let before = [], last = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      const same = a[i - 1] === b[j - 1] ? 0 : 1;
      row[j] = Math.min(last[j] + 1, row[j - 1] + 1, last[j - 1] + same);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], before[j - 2] + 1);
    }
    before = last;
    last = row;
  }
  return last[b.length];
}

function vocabulary(entries) {
  const words = new Set();
  entries.forEach(e => ["title", "find", "about"].forEach(name => e.fields[name].words.forEach(x => words.add(x.w))));
  GROUPS.forEach(group => group.forEach(p => p.phrase.split(" ").forEach(w => words.add(w))));
  return [...words].filter(w => w.length > 3);
}

// A word no setting has: the known words closest to it, and theirs.
function corrected(t, known) {
  const typed = t.typed[0];
  if (t.typed.length > 1 || typed.length < 4) return t;
  let limit = typed.length < 8 ? 1 : 2, close = [];
  known.forEach(word => {
    if (Math.abs(word.length - typed.length) > limit) return;
    const d = distance(typed, word);
    if (d < limit) { limit = d; close = []; }
    if (d <= limit) close.push(word);
  });
  const ways = close.flatMap(word => term([word]).ways);
  return ways.length ? { typed: close, ways: ways.map(way => ({ words: way.words, worth: way.worth * MISSPELLED })) } : t;
}

// ———— the search ————

function score(entry, terms) {
  let total = 0, matched = 0, own = false;
  for (const t of terms) {
    const mine = termScore(entry, OWN, t), around = termScore(entry, ["near", "section"], t);
    if (mine || around) matched++;
    if (mine) own = true;
    total += Math.max(mine, around);
  }
  if (!own) return null;
  const title = entry.fields.title, typed = terms.map(t => t.typed.join(" ")).join(" ");
  if (title.text === " " + typed + " ") total += 6;
  else if (title.text.startsWith(" " + typed)) total += 2;
  return { entry, matched, score: total + entry.rank };
}

// The entries that match, best first. When none has every term, those
// with the most of them.
shared.search = function (query, entries) {
  let terms = parse(query);
  if (!terms.length) return { terms, hits: [] };
  const everywhere = Object.keys(WEIGHT);
  let known = null;
  terms = terms.map(t => entries.some(e => termScore(e, everywhere, t)) ? t
    : corrected(t, known = known || vocabulary(entries)));
  const hits = entries.map(e => score(e, terms)).filter(Boolean);
  const most = Math.max(0, ...hits.map(h => h.matched));
  const full = hits.filter(h => h.matched === most).sort((a, b) => b.score - a.score);
  return { terms, hits: full.filter(h => h.score >= full[0].score * 0.3) };
};
shared.field = field;
