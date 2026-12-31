/* The page of one school, and with other texts of one hospital or health centre (scripts/build_hospital.py) or of one bus stop (scripts/build_stop.py): the streets around it without a good side, a picture of them to share, and a letter to the municipality. scripts/build_school.py says what is counted.
   - A school with something to send has an address of its own, /school/<town>/<lat>-<lon>, so that an app shows its picture beside the link. That is a small file which leads on to
     /school#<town>/<lat>,<lon>, and this page then writes the first form in the address bar again, because people copy it from there. Both forms are in people's messages: keep them working.
   - /school without a school leads on to /schools, where one is chosen (place-pick.js).
   - /el/school/<town>/<lat>-<lon> is the same page in Greek only, for search engines, with its text already in it (own_pages() in scripts/build_school.py). The address stays while that school is shown.
   - The page sends nothing and stores nothing.
   - The letter is in Greek, because the municipality reads it. The English page has a translation.
   - Under it, folded, is a reminder for somebody who got no answer (reminder.js).
   - Where no street is known to be without a good side there is neither a picture nor a letter.
   tests/test_school.py, tests/test_hospital.py and tests/test_stop.py work the figures out again from the data. */
import { beside as near_, called as called_, esc, named, placeChoices, townChoices, words as said, written } from './place-names.js';
import { chosen } from './choice.js';
import { fieldOf, typed } from './place-field.js';
import { figure } from './number.js';
import { buttons, inside, reminder } from './reminder.js';
const told = document.getElementById('known'), { page: own, whole: list, near, towns, text } = told.dataset.from ? await arrived(told.dataset.from, () => fetch(told.dataset.from).then(r => { if (!r.ok) throw Error(r.status); return r.json(); })) : JSON.parse(told.textContent);
const STATES = ['none', 'narrow', 'fine', 'unknown', 'foot'], COLOUR = { none: 'w0', narrow: 'w1', fine: 'w3', unknown: 'unknown', foot: 'ped' };
const WORDS = 428, TRIES = [[8, 0], [8, 0.5], [8, 1], [8, 2], [6, 2], [6, 3], [5, 3], [4, 3], [6, 4], [5, 4], [4, 4], [3, 4], [6, 5], [5, 5], [4, 5], [3, 5], [2, 4], [2, 5]], ROWS = 5, MOST = 3, SAME = 60; // about how many words the letter may have, how many streets it names and how short it is about them (compose), the first that fits, streets on the picture, how many streets or kinds of obstacle are named for one more fact, and metres: a school further than this from where the link points is another one
const page = document.documentElement, lang = () => page.lang;
/** Texts in a language of their own, because the letter is Greek on the English page too. */
const words = said(text);
const number = (l, v) => figure(v, l);
const files = {};
const load = town => (files[town] ||= fetch(`/${own}/${town}.json`).then(r => { if (!r.ok) throw Error(r.status); return r.json(); }).catch(e => { delete files[town]; throw e; }));

function read() {
  const m = new RegExp(`^(?:/el)?/${own}/([a-z-]+)/([\\d.]+)-([\\d.]+)$`).exec(location.pathname) || /^#([a-z-]+)(?:\/(-?[\d.]+)(?:,|%2C)(-?[\d.]+))?$/i.exec(location.hash);
  return m && Object.hasOwn(towns, m[1]) ? { town: m[1], at: m[2] && [+m[2], +m[3]] } : {};
}
function find(t, [lat, lon]) {
  const far = s => Math.min(...[s.at, ...(s.was || [])].map(p => Math.hypot((p[1] - lon) * Math.cos(lat * Math.PI / 180), p[0] - lat) * 111195)); // "was": the other pieces of a school that the map has in several
  const best = t.places.reduce((a, b) => (far(b) < far(a) ? b : a));
  return far(best) <= SAME ? best : null;
}
const link = (town, s) => `${location.origin}/${own}${s.streets.length ? `/${town}/${s.at.join('-')}` : `#${town}/${s.at.join()}`}`;
const beside = (l, s, name) => near_(words(l), l, s, name);
const called = (l, s) => called_(words(l), l, s);
/** The name that no other school of the town has. */
const whole = (l, s) => named(words(l), l, s);
/** Where the school is: the town, or the municipality next door, where only the streets on the town's own side are counted. */
const place = (l, t, s) => (s.next || t.name)[l], side = (l, t, s) => (s.next ? words(l)('next', { town: t.name[l] }) : '');
/** What a bus stop itself has: nothing for the other places. */
const here = (l, t, s) => (s.stop ? words(l)('at_stop', { street: s.stop[0] ? written(l, s.stop[0]) : words(l)('no_name'), widths: t.widths[s.stop[1]][l] }).replace(/([^.])$/, '$1.') : '');
/** How much of it has no sidewalk at all: some metres, all of them, or nothing to say. */
const missing = (W, [bad, none]) => (none && (none === bad ? W('all_none') : W('say_none', { none })));
const source = (l, t, i) => `${t.sources[i][l]} (${t.sources[i].year || words(l)('undated')})`;

/** most: how many kinds are named for each street, 0 for all streets together, -1 for that in fewer words. also: the letter has just said what the same survey finds of the condition. What the survey marks in a wheelchair's way on these streets, as lines of the letter, or none. It chooses no street: they are those that the letter names for their widths. */
function hinders(l, t, streets, most, also) {
  const W = words(l), on = streets.filter(r => r[5]); if (!on.length) return [];
  const { year, kinds } = t.marks, intro = W(also ? 'marked_also' : 'marked', { year }); // the source is that of the widths
  const named = (some, n) => `${some.slice(0, n).map(k => kinds[k][l]).join(', ')}${some.length > n ? `, ${W('marked_more', { n: some.length - n })}` : ''}`;
  const all = () => { const n = new Map(); for (const r of on) for (const k of r[6]) n.set(k, (n.get(k) || 0) + 1); return { n: on.reduce((m, r) => m + r[5], 0), kinds: named([...n.keys()].sort((a, b) => n.get(b) - n.get(a)), MOST) }; };
  if (most < 0) return [W('marked_short', all()), ''];
  if (!most) { // for all of the streets together, the kinds of the most streets first
    return [`${intro} ${W('marked_total', { near, ...all() })}`.replace(/\.\.$/, '.'), ''];
  }
  return [
    intro, W(also ? 'marked_where_also' : 'marked_where', { near }),
    ...on.map(([name, , , , , n, some]) => `- ${name ? written(l, name) : W('street')} (${W('m', { n })}): ${named(some, most)}`), '',
  ];
}

/** For how many of the rated metres of the same sides the survey finds the sidewalk in poor condition, for all of these streets together. */
function poor(l, t, s, streets) {
  const on = (s.poor || []).filter(([i]) => i < streets.length), sum = k => on.reduce((m, n) => m + n[k], 0);
  return on.length ? [words(l)('poor', { year: t.marks.year, n: sum(1), all: sum(2) })] : [];
}

/** The same where the source marks exact places: what lies near the school on each of these streets, and how far from it. */
function spotted(l, t, s, streets) {
  const W = words(l), at = W('place'), on = (s.spots || []).filter(([i]) => i < streets.length); if (!on.length) return [];
  const kind = ([k, n]) => (n === 1 && t.spots.kinds[`${k}.one`] || t.spots.kinds[k])[l].replace('{n}', figure(n, l));
  return [
    W('spots', { year: t.spots.year, source: t.spots.source[l], near, at }),
    ...on.map(([i, a, b, kinds]) => `- ${streets[i][0] ? written(l, streets[i][0]) : W('street')} (${a === b ? W('spots_at', { a }) : W('spots_from', { a, b })}): ${kinds.map(kind).join(', ')}`), '',
  ];
}

/** Of [number in streets, metres of each value] the streets that the letter names, the worst MOST of them as lines. weigh(metres) says how bad, and says(metre, number of the value, all) names one. */
function worst(l, rows, streets, weigh, says, and = '. ') {
  const W = words(l), on = (rows || []).filter(([i]) => i < streets.length).sort((a, b) => weigh(b.slice(1)) - weigh(a.slice(1)));
  return { more: on.length > MOST, lines: on.slice(0, MOST).map(([i, ...n]) => `- ${streets[i][0] ? written(l, streets[i][0]) : W('street')}: ${n.map((m, k) => m && says(m, k, n)).filter(Boolean).join(and)}`.replace(/\.\./g, '.')) };
}
/** Which ramps the source found missing where one crosses these streets, or in poor condition, or rates not adequate. A plan can draw its crossings apart from the ramps that it rates (t.ramps.crossings), and then both are given. The view "Crossings, ramps" on the map has the same records.
    total: for all of the streets together. */
function slopes(l, t, s, streets, total) {
  const W = words(l), rated = t.ramps?.source, rows = ((t.ramps && s.slopes) || []).filter(([i]) => i < streets.length);
  // [text, which number of the street, out of which], the worst first
  const drawn = t.ramps?.crossings, said = rated ? [...(drawn ? [['plan_none', 2, 4], ['plan_one', 3, 4]] : []), ['ramps_bad', 0, 1]] : [['ramps_none', 0, 2], ['ramps_one', 1, 2], ['ramps_poor', 3, 4]], bad = rows.filter(([, ...n]) => said.some(([, k]) => n[k])); if (!bad.length) return [];
  const intro = drawn && bad.some(([, ...n]) => n[2] || n[3]) ? W('ramps_plan', { year: t.ramps.year, source: rated[l], crossings: drawn[l], near }) : rated ? W('ramps_rated', { year: t.ramps.year, source: rated[l], near }) : W('ramps', { year: t.ramps.year, near }), sum = k => rows.reduce((m, n) => m + n[k + 1], 0);
  if (total && !rated) return [intro, ...said.map(([key, k, all]) => (k > 2 ? [key, k + 2, all + 2] : [key, k, all])).map(([key, k, all]) => sum(k) && `- ${W(key, { n: sum(k), all: sum(all) })}`), '']; // a crossing belongs to one street, but a ramp at a corner to two
  const { more, lines } = worst(l, bad, streets, n => said.reduce((m, [, k]) => m * 1e3 + n[k], 0), (n, k, all) => said.filter(x => x[1] === k).map(([key, , of]) => W(key, { n, all: all[of] }))[0], ', ');
  return [intro, ...lines, more && W('ramps_most', { n: MOST }), ''];
}
/** Where the guide path for blind people is missing or stops on these streets, in the words of the letter about a street. total: how short, 0 for each street by itself. */
function guides(l, t, s, streets, total) {
  const W = words(l), { more, lines } = worst(l, t.guide && s.guide, streets, ([none, part]) => none + part, (n, k) => W(['guide_none', 'guide_part', 'guide_whole'][k], { n }), ', '); if (!lines.length) return [];
  const sum = k => s.guide.reduce((m, n) => m + (n[0] < streets.length ? n[k + 1] : 0), 0);
  if (total) return [W(total > 4 ? 'guide_least' : 'guide_short', { near }), ...['guide_none', 'guide_part'].map((key, k) => sum(k) && `- ${W(key, { n: sum(k) })}`), ''];
  return [W('guide'), ...lines, [W('blocks', { near }), more && W('guide_most', { n: MOST })].filter(Boolean).join(' '), ''];
}
/** What can be moved out of a wheelchair's way near the school where the sidewalk itself is wide (loose in fit.js), as {ask, lines}: the request, and where. null without any. short: as in compose. */
function movable(l, s, t, short) {
  const W = words(l), on = s.loose || []; if (!on.length) return null; // the most metres first
  const street = r => (r[0] ? written(l, r[0]) : W('street')), said = kinds => kinds.map(k => t.marks.kinds[k][l]).join(', '), n = new Map();
  for (const [, m, kinds] of on) for (const k of kinds) n.set(k, (n.get(k) || 0) + m);
  const kinds = said([...n.keys()].sort((a, b) => n.get(b) - n.get(a))), sum = on.reduce((m, r) => m + r[1], 0);
  // in a longer letter the request itself says where, and only the metres follow
  if (short) return { ask: W('ask_loose_at', { kinds, at: `${on.length > 1 ? `${W('loose_top')} ` : ''}${typeof on[0][0] === 'string' ? `${W('on')} ${street(on[0])}` : W('on_nameless')}` }), lines: [W('loose_short', { n: sum, near }), ''] };
  return { ask: W('ask_loose', { kinds }), lines: [`${W('loose', { near, n: sum })}${on.length > MOST ? `, ${W('loose_top')}` : ''}:`, ...on.slice(0, MOST).map(r => `- ${street(r)} (${W('m', { n: r[1] })}): ${said(r[2])}`), ''] };
}
/** The vehicles that the source counted on the sidewalks near the school, on any street: in one sentence with the streets that had the most. */
function vehicles(l, t, s) {
  const W = words(l), on = s.parked || []; if (!on.length) return [];
  return [`${W('vehicles', { source: t.parked[l], near, n: on.reduce((m, r) => m + r[1], 0) })} ${W(on.length > MOST ? 'vehicles_most' : 'vehicles_on', { streets: on.slice(0, MOST).map(([name, n]) => `${name ? written(l, name) : W('street')} (${n})`).join(', ') })}`, ''];
}
/** The condition of their sidewalks, where the source of the widths rates it. */
function state(l, t, s, streets) {
  const W = words(l), { more, lines } = worst(l, t.state && s.state, streets, ([poor, worn, ...rest]) => (poor + worn) * 1e6 + rest.reduce((a, b) => a + b, 0), (n, k) => `${W('m', { n })} ${t.state[k][l]}`, ', '); if (!lines.length) return [];
  return [W('state'), ...lines, [W('blocks', { near }), more && W('state_most', { n: MOST })].filter(Boolean).join(' '), ''];
}

/** The letter with as many streets as it can name without growing too long to be read. Both languages name the same. */
function letter(l, town, t, s) {
  const fit = TRIES.map(x => [x, ['el', 'en'].map(k => compose(k, town, t, s, ...x))]).filter(([, both]) => both.every(v => v.body.split(/\s+/).length <= WORDS));
  // fewer streets can leave out the only one without a ramp or a guide path, and the request with it, so a shorter way to say it all goes before that
  const asked = Math.max(...fit.map(([, [v]]) => v.asked)), [most] = fit.find(([, [v]]) => v.asked === asked) || [TRIES.at(-1)];
  // what the municipality's own plan finds comes only where nothing has to go for it
  const fits = (...more) => ['el', 'en'].every(k => compose(k, town, t, s, ...most, ...more).body.split(/\s+/).length <= WORDS), own = !!t.finding && fits(true);
  // and so do the committees of the municipality that should hear of it
  return compose(l, town, t, s, ...most, own, fits(own, true));
}
/** most: how many streets. short: from 0.5 on what can be moved is said in one sentence, from 1 on the guide path is given for all of them together, from 2 on the ramps too, with 3 one kind of obstacle less is named for each, with 4 the obstacles are given for all of them together, and with 5 the obstacles and the guide path are said in fewer words. own: with what the municipality's own plan finds. committee: with the request to bring it to the advisory committees that the law asks of every municipality. */
function compose(l, town, t, s, most, short, own, committee) {
  const W = words(l), [bad, none, , unknown] = s.metres, school = s.name ? written(l, s.name) : beside(l, s, W('name_here')), at = place(l, t, s), some = s.streets.slice(0, most), ramps = slopes(l, t, s, some, short > 1), paths = guides(l, t, s, some, short >= 1 && short), free = movable(l, s, t, short), worn = poor(l, t, s, some), stood = vehicles(l, t, s), marks = hinders(l, t, some, short > 4 ? -1 : short > 3 ? 0 : short > 2 ? MOST - 1 : MOST, worn.length);
  const body = [
    W('hello'), '', [W('about', { school, town: at }), s.next && W('next_letter', { town: t.name[l] })].filter(Boolean).join(' '), '',
    free?.ask, stood.length && W('ask_vehicles'), W('ask'), (ramps.length || paths.length) && W(!paths.length ? 'ask_ramps' : ramps.length ? 'ask_both' : 'ask_guide'), W('forward'), committee && W('committee'), '', // near the top, because an official reads the first lines and then decides who gets the letter
    [here(l, t, s), W(none === bad ? 'counted_none' : 'counted', { near, bad, w: number(l, t.limit) }), none !== bad && missing(W, s.metres), W(none === bad ? 'children_road' : 'children'), unknown && W('unread', { unknown })].filter(Boolean).join(' '), '',
    s.streets.length > most ? W('worst', { n: most }) : W('where'),
    ...some.map(([name, m, , w]) => `- ${name ? written(l, name) : W('street')} (${W('m', { n: m })}): ${t.widths[w][l]}`), '',
    ...s.sources.map(i => W('source', { source: `${source(l, t, i)}, ${t.sources[i].url}` })),
    t.drawn && W('drawn'), t.note?.[l], !s.same && t.since?.[l], W(t.usable ? 'changed' : 'total'), '',
    ...worn, ...(marks.length || !worn.length ? marks : [W('poor_sides', { near }), '']), ...(free ? free.lines : []), ...stood, ...spotted(l, t, s, some), ...ramps, ...paths, ...state(l, t, s, some), ...(own ? [t.finding[l] + (s.sources.some(i => t.sources[i].url === t.finding.url.split('#')[0]) ? '' : ` ${t.finding.url}`), ''] : []), W('letter_map', { url: link(town, s) }), '', W('bye'),
  ];
  return { asked: !!ramps.length + !!paths.length, subject: W('subject', { school, town: at }), body: body.filter(x => typeof x === 'string').join('\n') };
}

// ---- the picture
const WIDE = 1080, HIGH = 1350, SIDE = 56, TOP = 184, DISC = 610; // the map is a square as high and wide as DISC, on the left
function map(c, C, s) {
  const ground = s.ground.length ? s.ground : [0, 0], xs = ground.filter((_, i) => i % 2 === 0), ys = ground.filter((_, i) => i % 2);
  const left = Math.min(...xs) - near, right = Math.max(...xs) + near, low = Math.min(...ys) - near, high = Math.max(...ys) + near;
  const m = DISC / Math.max(right - left, high - low), at = (x, y) => [SIDE / 2 + DISC / 2 + (x - (left + right) / 2) * m, TOP + DISC / 2 - (y - (low + high) / 2) * m];
  const path = v => { c.beginPath(); for (let i = 0; i < v.length; i += 2) c[i ? 'lineTo' : 'moveTo'](...at(v[i], v[i + 1])); };
  c.lineCap = c.lineJoin = 'round';
  // how far the count goes: the grounds with a wide line around them
  c.strokeStyle = c.fillStyle = C.land; c.lineWidth = 2 * near * m;
  if (s.ground.length) { path(s.ground); c.closePath(); c.stroke(); c.fill(); } else { c.beginPath(); c.arc(...at(0, 0), near * m, 0, 7); c.fill(); }
  for (const state of ['foot', 'unknown', 'fine', 'narrow', 'none']) for (const [k, ...v] of s.lines) if (STATES[k] === state) { c.strokeStyle = C[COLOUR[state]]; c.lineWidth = ['narrow', 'none'].includes(state) ? 12 : 7; path(v); c.stroke(); }
  c.fillStyle = C.ink;
  if (s.ground.length) { path(s.ground); c.closePath(); c.fill(); } else { c.beginPath(); c.arc(...at(0, 0), 15, 0, 7); c.fill(); }
}
function draw(l, t, s) {
  const D = Picture.drawing, C = D.palette(), canvas = Object.assign(document.createElement('canvas'), { width: WIDE, height: HIGH }), c = canvas.getContext('2d'), width = WIDE - 2 * SIDE, W = words(l), w = number(l, t.limit), [bad, none, , unknown] = s.metres;
  c.fillStyle = C.sea; c.fillRect(0, 0, WIDE, HIGH);
  // the street of a stop stands in the line below, so its name is enough here
  let y = D.write(c, s.stop && !s.name ? W('unnamed') : called(l, s), SIDE, 24, { weight: 800, from: 54, to: 32, single: 46, width, most: 2, color: C.ink, gap: 1.06 });
  y = D.write(c, s.stop ? `${W('school')}, ${t.name[l]}` : s.next ? s.next[l] : `${t.name[l]}. ${W('around')}`, SIDE, y + 2, { from: 30, to: 24, width, color: C.ink });
  if (s.stop) D.write(c, here(l, t, s), SIDE, y, { from: 30, to: 19, width, color: C.ink });
  map(c, C, s);
  const beside = SIDE / 2 + DISC + 24, room = { width: WIDE - SIDE / 2 - beside, color: C.ink };
  y = D.write(c, W('m', { n: bad }), beside, TOP + 60, { ...room, weight: 800, from: 124, to: 80, color: C.w0, gap: 1.05 });
  y = D.write(c, W('say', { w }), beside, y + 8, { ...room, weight: 800, from: 38, to: 30, most: 7, gap: 1.14 });
  if (none) D.write(c, missing(W, s.metres), beside, y + 14, { ...room, from: 30, to: 24, most: 4, gap: 1.18 });
  y = TOP + DISC + 22;
  const shown = new Set(s.lines.map(([k]) => STATES[k])), keys = STATES.filter(k => shown.has(k));
  keys.forEach((k, i) => { const x = SIDE + (i % 2) * (width / 2 + 8), at = y + Math.floor(i / 2) * 32; c.fillStyle = C[COLOUR[k]]; c.fillRect(x, at + 12, 34, 10); D.write(c, W('key.' + k, { w }), x + 46, at, { from: 23, to: 17, width: width / 2 - 54, color: C.ink, gap: 1.3 }); });
  y += Math.ceil(keys.length / 2) * 32 + 14;
  for (const [name, m, , i] of s.streets.slice(0, ROWS)) {
    c.font = D.font(800, 32); const metres = W('m', { n: m }), long = c.measureText(metres).width, left = width - long - 24, cut = left * 0.56;
    c.fillStyle = C.w0; c.fillText(metres, WIDE - SIDE - long, y + 32);
    // the point of a street without a name is for the letter: here it would make the words too small to read
    D.write(c, name ? written(l, name).replace(/ \([\d., ]+\)$/, '') : W('street'), SIDE, y, { weight: 800, from: 32, to: 20, width: cut, color: C.ink, gap: 1.2 });
    D.write(c, t.widths[i][l], SIDE + cut + 14, y + 4, { from: 26, to: 16, width: left - cut - 14, color: C.ink, gap: 1.2 }); y += 46;
  }
  const small = { from: 21, to: 16, width, most: 4, color: C.ink, gap: 1.24, up: true };
  y = D.write(c, `${location.host}/${own}`, SIDE, HIGH - 18, { ...small, weight: 800, from: 30, to: 22, most: 1 });
  D.write(c, notes(l, t, s), SIDE, y - 2, small);
  return canvas;
}
const notes = (l, t, s) => { const W = words(l), unknown = s.metres[3]; return [s.next ? W('picture_next', { near, town: t.name[l] }) : W('picture_note', { near }), !t.usable && W('whole'), unknown && W('picture_more', { unknown }), t.drawn && W('drawn'), t.note?.[l], t.credit[l], W('osm')].filter(Boolean).map(x => x.replace(/([^.])$/, '$1.')).join(' '); };

// ---- the page
let turn = 0, last, failed = '';
async function build(focus) {
  const mine = ++turn, l = lang(), W = words(l), main = document.querySelector(`main[lang=${l}]`), box = main.querySelector('.tool'), h1 = main.querySelector('h1'), { town, at } = read();
  h1.dataset.first ||= h1.textContent;
  let t, s;
  if (town) try { t = await load(town); s = at && find(t, at); failed = at && !s ? 'missing' : ''; } catch (e) { console.error(e); failed = 'not_loaded'; }
  if (mine !== turn) return;
  h1.textContent = s ? called(l, s) : h1.dataset.first; document.title = s ? W('page_title', { school: whole(l, s), town: place(l, t, s) }) : h1.textContent; main.querySelector('.intro').hidden = !!s;
  for (const other of document.querySelectorAll('main .tool')) if (other !== box) other.innerHTML = ''; // the labels of the page in the other language would take the fields of this one
  box.innerHTML = (s ? '<div class="found"></div>' : '') + pick(l, town, t, s);
  const [one, two] = box.querySelectorAll('select'), go = hash => { history.pushState(null, '', `/${own}${hash}`); build(true); };
  const line = box.querySelector('[role=status]'), say = line.textContent, enter = () => { line.textContent = W('enter'); };
  if (say) { line.textContent = ''; setTimeout(() => { line.textContent = say; }, 100); } // a screen reader reads a message only when its place was there, empty, before it
  chosen(one, () => { if (one.value) { history.replaceState(null, '', `/${own}#${one.value}`); build().then(() => { const place = main.querySelector('#place:enabled'); (place ? fieldOf(place) : main.querySelector('#town'))?.focus(); }); } }, enter);
  chosen(two, () => two.value && go(`#${town}/${two.value}`), enter);
  if (t) typed(two, { W, l, own, places: t.places, titles: Object.values(towns[town]), go: at => go(`#${town}/${at}`) });
  const english = document.querySelector('a#lang'); // on a page in Greek only
  if (english) english.href = s ? link(town, s) : `/${own}`;
  if (!s) return;
  if (!location.pathname.startsWith('/el/')) history.replaceState(null, '', link(town, s));
  const drawn = result(box.querySelector('.found'), l, town, t, s, () => mine === turn); // the picture comes later, and the words are there at once
  // who comes from the choice on /schools or from the map starts at the name, as after a choice on this page. Somebody who went on with the keyboard stays there
  if (focus || document.activeElement === document.body) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); }
  if (focus) scrollTo(0, 0);
  await drawn;
}
function pick(l, town, t, s) {
  const W = words(l);
  return `<section class="pick">${s ? `<h2>${W('other')}</h2>` : ''}<p role="status">${failed ? W(failed) : ''}</p><label for="town">${W('town')}</label><select id="town">${townChoices(W, l, towns, town)}</select>
    <label for="place">${W('school')}</label><select id="place"${t ? '' : ' disabled'}>${placeChoices(W, l, t?.places || [])}</select></section>`;
}
/** The texts of ask-town that this page has too, by their whole name, for reminder.js. HTML in T, plain in the letter. */
const T = key => text[key.slice(9)][lang()];
const again = (l, town, s, subject) => { const W = words(l); return reminder((key, v) => W(key.slice(9), v), { subject, map: W('letter_map', { url: link(town, s) }), bye: W('bye') }); };
async function result(box, l, town, t, s, current) {
  const W = words(l), [bad, none, fine, unknown] = s.metres, w = number(l, t.limit), url = link(town, s), sources = `<details class="fold"><summary><h2>${W('sources')}</h2></summary><div><ul>${s.sources.map(i => `<li><a href="${esc(t.sources[i].url)}">${esc(source(l, t, i))}</a></li>`).join('')}</ul><p class="s">${esc([t.drawn && W('drawn'), t.note?.[l], !s.same && t.since?.[l], t.credit[l], W('osm')].filter(Boolean).join(' '))}</p></div></details>`;
  const whose = esc([place(l, t, s), side(l, t, s)].filter(Boolean).join('. '));
  const rest = fine || unknown ? `<p class="s">${W(!unknown ? 'rest_fine' : !fine ? 'rest_unknown' : 'rest', { near, fine, unknown })}</p>` : '';
  if (!s.streets.length) { box.innerHTML = `<p>${whose}</p><p>${W('nothing', { near })}</p>${rest}<div class="folds">${s.sources.length ? sources : ''}</div>`; return; }
  const say = [W('say', { w }), missing(W, s.metres)].filter(Boolean).join(' '), { subject, body } = letter('el', town, t, s), to = t.letter, where = to.email ? 'to' : to.page ? 'page' : 'no_address';
  const lead = text[where][l].replace(/\{(\w+)\}/g, (_, k) => ({ email: `<b>${esc(to.email)}</b>`, url: esc(to.page), day: to.seen && (l === 'el' ? to.seen.split('-').reverse().join('/') : new Date(to.seen).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })) })[k]);
  const english = l === 'en' && letter('en', town, t, s), second = again('el', town, s, subject);
  box.innerHTML = `<p>${whose}${s.stop ? `. ${esc(here(l, t, s))}` : ''}</p><p class="big">${W('m', { n: bad })}</p><p>${say}</p>${rest}<div class="pic"></div><div class="act"><button class="first send" hidden>${W('send')}</button><a class="save" hidden>${W('save')}</a><button class="link">${W('copy_link')}</button></div><p class="s said" role="status"></p>
    <h2>${W('letter')}</h2><p>${W('letter_intro')}</p><p class="address">${lead}</p><textarea id="body" lang="el" rows="14" aria-label="${W('body_label')}">${esc(body)}</textarea>
    <div class="act"><button class="first copy">${W('copy')}</button>${where === 'page' ? '' : `<a class="mail" href="mailto:">${W('mail')}</a>`}</div><p class="s copied" role="status"></p>${english ? `<details class="fold"><summary><h2>${W('in_english')}</h2></summary><div><p class="s english">${esc(english.body)}</p></div></details>` : ''}<details class="fold" id="again"><summary><h2>${W('again')}</h2></summary><div>${inside(T, { row: 'act', mail: where !== 'page', body: esc(second.body), english: english && esc(again('en', town, s, english.subject).body) })}</div></details>${text.who_else ? `<details class="fold" id="who-else"><summary><h2>${W('who_else')}</h2></summary><div><p>${text.who_schools[l]}</p><p>${W('who_rights')}</p></div></details>` : ''}<p class="s">${W('private')}</p>
    <div class="folds"><details class="fold streets"><summary><h2>${W('streets')}</h2></summary><div><ul class="rows">${s.streets.map(([name, m, , i, at]) => `<li><a href="/${l === 'el' ? 'el' : ''}#${esc(at)}">${esc(name ? written(l, name) : W('street'))}</a><br>${W('row', { n: m, widths: esc(t.widths[i][l]) })}</li>`).join('')}</ul></div></details>${sources}</div>`;
  const $ = q => box.querySelector(q), field = $('#body');
  const copy = async (what, line, by) => { try { await navigator.clipboard.writeText(what); line.textContent = W('copied'); } catch { by(line); } };
  $('.link').onclick = () => copy(url, $('.said'), line => (line.textContent = url));
  $('.copy').onclick = () => copy(field.value, $('.copied'), line => { field.focus(); field.select(); line.textContent = W('by_hand'); });
  // what the visitor changed goes along
  if ($('.mail')) $('.mail').onclick = e => { e.currentTarget.href = `mailto:${to.email || ''}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(field.value.replace(/\n/g, '\r\n'))}`; };
  buttons(box, 'again', T, { to: to.email, subject: second.subject });
  try {
    await Promise.all([600, 800].map(v => document.fonts.load(Picture.drawing.font(v, 40), 'Αα Aa').catch(() => 0)));
    const blob = await new Promise(done => draw(l, t, s).toBlob(done, 'image/png'));
    if (!current()) return; // the visitor chose another school
    const file = new File([blob], `${town}-${called(l, s).replace(/[^\p{L}\p{N}]+/gu, '-').slice(0, 60)}.png`, { type: 'image/png' });
    if (last) URL.revokeObjectURL(last);
    last = URL.createObjectURL(file);
    const spoken = [called(l, s), place(l, t, s), here(l, t, s), `${W('m', { n: bad })} ${say}`, ...s.streets.slice(0, ROWS).map(([name, m, , i]) => `${name ? written(l, name) : W('street')}: ${W('m', { n: m })}, ${t.widths[i][l]}`), notes(l, t, s)].filter(Boolean).join('. ').replace(/\.\./g, '.');
    $('.pic').innerHTML = `<img src="${last}" width="${WIDE}" height="${HIGH}" alt="${esc(spoken)}">`;
    Object.assign($('.save'), { href: last, download: file.name, hidden: false });
    const send = { files: [file], text: `${called(l, s)}, ${place(l, t, s)}: ${W('m', { n: bad })} ${say}\n${url}` };
    if (navigator.canShare?.(send)) { $('.send').hidden = false; $('.send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') $('.said').textContent = W('not_sent'); }); }
  } catch (e) { console.error(e); if (current()) $('.said').textContent = W('failed'); }
}

new MutationObserver(() => build()).observe(page, { attributeFilter: ['lang'] });
addEventListener('popstate', () => build());
// without a place the choice is on the page with the list, which has it on top
if (read().town) build();
else location.replace(`${lang() === 'el' ? '/el' : ''}/${list}`);
