/* What is typed under "from" and "to" of the walking routes (route.js), looked for with the code of the search box: find.js for streets, schools, hospitals and neighbourhoods,
   landmarks.js for stations, museums and so on, and guess.js for names with a slip. route.js fetches this file when the text is not simply the name of a street.
   - Only the open town counts, because a route stays inside one town. What another town has is told and not offered.
   - One place is taken by itself only when nothing else fits as well (sure). Otherwise the visitor chooses, and always after a slip.
   - The word for the centre of a town means that and nothing else (centred), or "Κέντρο" would be a health centre, or Κέδρων, which sounds alike.
   Nothing that is typed leaves the browser. */
const SHOWN = 8, SAME = 150, SPREAD = 500; // so many are offered, and metres within which a neighbourhood and a square or station with its whole name are one place. SPREAD: the same for a square and the street around it, when both have the very same name

/** A place as an end of a route. gate: it has an entrance, and nobody recorded where. */
const OPEN = ['beach', 'park', 'square'];
const ground = o => ({ name: o.place, at: o.at, kind: 'spot.'+o.kind, id: o.id, part: o.part, next: o.next, outside: o.outside && o.far, school: o.kind === 'school', gate: true });
const sight = o => ({ name: o.area, en: o.en, at: o.at, kind: 'landmark.'+o.kind, part: o.part, next: o.beside && [o.beside.en, o.beside.el], gate: !OPEN.includes(o.kind) });
const area = o => ({ name: o.area, en: o.en, at: o.at, kind: 'hood.area', part: o.part });

const CENTRE = new Set(['κεντρο', 'kentro', 'centre', 'center', 'downtown']), ROUND = new Set(['ιστορικο', 'historic', 'πολησ', 'πολη', 'city', 'town', 'τησ', 'του', 'των', 'of', 'the']);
/** Whether a text says the centre of the town with these names and nothing more, as "Κέντρο", "City centre" or "Κέντρο Λάρισας". */
export function centred(text, names) {
  const { plain, sound, words } = Towns, all = words(plain(text));
  if (!all.some(w => CENTRE.has(w))) return false;
  const own = new Set(names.flatMap(n => words(plain(n))).flatMap(Find.belongs).map(sound));
  return all.every(w => CENTRE.has(w) || ROUND.has(w) || own.has(sound(w)));
}

/** The schools, hospitals and landmarks of a town, for the names offered while one types, and for the ends of a route that somebody sent. */
export const all = ({ streets, sights }, town) => [...streets.spots(town).map(ground), ...(sights?.all(town) || []).map(sight)];

/** What fits the typed text: {sure} the one place meant, {choices, more} to choose from, {guesses} the nearest names, {elsewhere} what only another town has, or {centre} when the centre is meant and OpenStreetMap has no point for it.
    finder: what the search box looks through (towns.js). named(street) gives the street as an end of a route, or undefined when the routes do not have it. same(name) says whether a name is what was typed. */
export async function look({ typed, town, finder, named, same, script, here }) {
  const { streets, sights, titles } = finder, mine = o => o.town === town;
  if (centred(typed, titles(town))) {
    const there = streets.around('Κέντρο', town, titles).filter(mine).map(area).filter(o => centred(o.name, titles(town)));
    return there.length > 1 ? { choices: there, more: 0 } : there.length ? { sure: there[0] } : { centre: true, guesses: [] };
  }
  const hits = streets.search(typed, town, titles).streets, by = streets.near(typed, town, titles), about = streets.around(typed, town, titles), seen = sights?.find(typed, town, titles) || { meant: [], whole: [], part: [] };
  const ways = (list, test = () => true) => [...new Set(list.filter(mine).filter(test).map(s => named(s.street)).filter(Boolean))];
  const areas = about.filter(mine), full = ways(hits, s => s.full), places = by.places.filter(mine).map(ground);
  const beside = areas.filter(o => o.whole).map(area), whole = beside.filter(o => !full.some(s => s.name !== o.name && here(s.c, o.at) < SAME)), apart = s => !whole.some(o => o.name === s.name && here(s.c, o.at) < SPREAD), lines = full.filter(apart); // the square, the station and the neighbourhood of one name, all in one spot
  const marks = [...seen.whole, ...seen.meant].filter(mine).map(o => ({ ...sight(o), meant: seen.meant.includes(o) })).filter(o => o.meant || !beside.some(w => here(w.at, o.at) < SAME));
  const kind = by.kind || seen.meant.length > 0, exact = [...(kind ? [] : [...lines, ...whole]), ...marks.filter(o => !o.meant || o.name.split(', ').some(same)), ...places.filter(o => o.name.split(', ').some(same))];
  const parts = areas.filter(o => !o.whole).map(area); // Άνω Τούμπα for Τούμπα, before a school that is named after it
  const found = [...new Set([...(kind ? [...places, ...marks, ...whole, ...lines, ...parts] : [...whole, ...lines, ...marks, ...parts, ...places]), ...ways(hits, s => !s.full).filter(apart), ...seen.part.filter(mine).map(sight)])];
  // somebody who types Ευαγγελισμός may mean the hospital and not the station, so a place never hides a hospital. A street does: most streets have a practice named after them
  const hidden = exact[0]?.at && exact[0].kind !== 'spot.health' && found.some(o => o.kind === 'spot.health');
  if (found.length === 1 || (exact.length === 1 && !hidden)) return { sure: exact[0] || found[0] };
  if (found.length) return { choices: found.slice(0, SHOWN), more: Math.max(0, found.length - SHOWN) + by.own - places.length };
  // Nothing here. A place or a whole street name of another town is told, and beside it the names of this town that are nearest to the text
  const far = by.places[0] ? ground(by.places[0]) : [...seen.meant, ...seen.whole][0] && sight([...seen.meant, ...seen.whole][0]), other = by.places[0] || seen.meant[0] || seen.whole[0] || hits.find(s => s.full);
  const elsewhere = other && { ...(far || { name: other.street, street: true }), town: other.town };
  await script('guess.js');
  const stock = streets.stock(typed), own = { ...stock, whole: false, gone: [], areas: stock.areas.filter(mine), streets: stock.streets.map(s => ({ ...s, at: s.at.filter(mine) })).filter(s => s.at.length) };
  const guesses = [...new Set(Guess.near(own, town, [town], titles).map(o => (o.area ? area(o) : named(o.street))).filter(Boolean))];
  return { elsewhere, guesses };
}
