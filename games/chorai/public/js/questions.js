// The questions. Every answer comes from the widths in streets.json, and a street is asked about only when they settle it.

// What has to fit, with the width it needs in metres. Sources and choices: README.md
export const ITEMS = {
  person: 0.7, wheelchair: 0.9, passing: 1.5,
  bath: 0.7, fridge: 0.6, single: 0.9, double: 1.6, pingpong: 1.53, taxi: 1.8, player: 2.1, piano: 1.5, donkey: 1.2,
};
const SURE = 0.75;     // the part of the metres read that has to agree
const MARGIN = 0.05;   // a width this close to what is needed is not asked about

const sum = (rows) => rows.reduce((n, r) => n + r[2], 0);
const part = (street, test) => sum(street.w.filter(test)) / sum(street.w);

// The width that stands for the street: half of the metres read are as narrow or narrower
export function typical(street) {
  let left = sum(street.w) / 2;
  for (const [from, to, m] of street.w) if ((left -= m) <= 0) return [from, to];
  return street.w.at(-1).slice(0, 2);
}

export const fits = (street, size) => part(street, ([from]) => from >= size + MARGIN);
export const tooNarrow = (street, size) => part(street, ([, to]) => to <= size - MARGIN);

const pick = (list, dice) => list[Math.floor(dice() * list.length)];
const distance = ([from, to], size) => (from >= size ? from - size : size - to);

function fit(street, dice) {
  const item = pick(Object.keys(ITEMS), dice), size = ITEMS[item];
  const yes = fits(street, size), no = tooNarrow(street, size);
  if (Math.max(yes, no) < SURE) return null;
  if (typical(street)[1] === 0 && dice() < 0.7) return null;     // that there is none at all is a surprise only now and then
  return { type: 'fit', item, size, a: street, side: yes > no ? -1 : 1, share: Math.max(yes, no), gap: distance(typical(street), size) };
}
function any(street) {
  const none = part(street, ([, to]) => to === 0);
  if (none < SURE && none > 1 - SURE) return null;
  return { type: 'any', a: street, side: none < SURE ? -1 : 1, share: Math.max(none, 1 - none), gap: 1 };
}
function pair(a, b) {
  if (a === b || a.t !== b.t || a.n === b.n) return null;
  const [A, B] = [typical(a), typical(b)];
  const gap = Math.max(A[0] - B[1], B[0] - A[1]);
  const apart = A[0] >= B[1] || B[0] >= A[1];
  if (!apart || (A[0] === B[0] && A[1] === B[1]) || (gap < 0.3 && A[1] - A[0] < 0.1 && B[1] - B[0] < 0.1)) return null;
  return { type: 'pair', a, b, side: A[0] >= B[1] ? -1 : 1, gap: gap + 0.4 };
}

// A question for this round: clear ones first, close ones later. `used` keeps a street from coming twice.
export function ask(streets, round, used, dice = Math.random) {
  const wanted = dice() < 0.5 ? -1 : 1, type = round > 1 && dice() < 0.3 ? 'pair' : dice() < 0.12 ? 'any' : 'fit';
  const towns = [...new Set(streets.map((s) => s.t))], found = [];
  for (let i = 0; i < 4000 && found.length < 7; i++) {
    // a small town comes up as well, though Athens has most of the streets
    const town = dice() < 0.65 ? null : pick(towns, dice);
    const from = town ? streets.filter((s) => s.t === town) : streets;
    const a = from[Math.floor(dice() ** 1.6 * from.length)];      // the longest streets of a town come first in the file, and more people know them
    if (used.has(a.id)) continue;
    const loose = i > 2000;
    let q;
    if (type === 'pair' && !loose) { const near = streets.filter((s) => s.t === a.t && !used.has(s.id)); q = pair(a, pick(near, dice)); }
    else if (type === 'any' && !loose) q = any(a);
    else q = fit(a, dice);
    if (q && q.side === wanted) found.push(q);
  }
  if (!found.length) return null;
  found.sort((x, y) => y.gap - x.gap);
  return found[Math.min(found.length - 1, Math.floor(round / 2))];
}

// What the players see before the answer, and what is shown with it
const face = (s) => s && { n: s.n, t: s.t, id: s.id, at: s.at, m: s.m };
export const shown = (q) => ({ type: q.type, item: q.item, size: q.size, a: face(q.a), b: face(q.b) });
export const truth = (q) => ({ side: q.side, share: q.share, a: typical(q.a), b: q.b && typical(q.b) });
