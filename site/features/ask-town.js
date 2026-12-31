// {"on": ["street"], "needs": "doubt", "act": true}
/* "Write to the municipality": a text about the whole street of the card, to copy or to open in the visitor's own mail program.
   - It says only what the source says: the metres without a sidewalk, those where it is 1.5 m wide or less, those not read, and where the worst parts are.
     The side of a divided road that faces the other carriageway is the middle of the road and is in none of them (whole() in whole-street.js).
   - Where no missing or narrow sidewalk is known, but some width is not, the text says only that, and leaves a place for what stops the writer. It makes no claim
     about the sidewalks. In a town with planned widths only it adds what the plan gives the whole street, and that it may not be built that way.
   - Where the source marks what hinders a wheelchair (Athens), the text names it for each part and side, with what the source leaves open: where along the part it is, and what
     width is left. Such a street gets a text also where every sidewalk is wide.
     Where that is something that can be moved, such as shop stands, and the sidewalk itself has the widest class (Fit.loose in fit.js), the text asks first to clear it and says where.
   - Where the same source rates the average condition of a side poor (Athens), the text says for how many of the rated metres, by what that is judged, and which sides of the named
     parts. "Serious damage" is then not named again for that side, because the rating is about that (hindering). Such a street gets a text too.
   - Where the source marks no guide path for blind people on a wide sidewalk, or one on only a part of a side, the text says for how many metres, and where (Fit.guide in fit.js).
     Such a street gets a text too.
   - Where the source marks exact places (Chania, site/spots.js), the text says at how many metres from which street each kind is.
   - Where the source counted vehicles parked illegally on the sidewalk itself (Chania, onSidewalk), the text says how many and where, with the date of the count, and asks to stop it.
     Such a street gets a text also where every sidewalk is wide.
   - Where the source records ramps, the text says at how many places to cross this street it found none at either end, or one at one end only, at which streets, and how
     many ramps there it found in poor condition (Athens), or how many ramps beside it are rated not adequate (Chania). They are the records of the view "Crossings, ramps", from the same file. A crossing without a ramp record, most of them level with the
     street, is never counted, and neither is a footbridge. They alone bring no text, because the page does not have them before the visitor opens this.
   - Where the source measured the width left at the narrowest obstacle of each side of a block (Piraeus), the text says on how many sides nothing is left, or less than a wheelchair needs,
     names the worst with the page of the plan, and asks to free first those where the sidewalk itself is wide enough. Such a street gets a text also where every sidewalk is wide.
   - Where the text of a plan says, for a whole part of the street, what the narrowest obstacle leaves, how the paving is, and how many trees and poles stand there (Chalandri), the text counts those parts, names the
     worst with the side, where the plan gives it, and the page, and asks to free first those where the sidewalk itself is wide enough. Such a street gets a text also where every sidewalk is wide.
   - Where the source also rates the sidewalks, or counts trees and vehicles parked illegally ("state" in data/towns/<town>.json), the text says so, for the whole street and for
     its worst parts, and what that count leaves open. A street where a sidewalk is not in good condition or such vehicles stood gets a text also where every sidewalk is wide.
   - It names the source, its date or that it has none, and says when the widths were worked out from a drawing.
   - Where a plan promised this street a wider sidewalk and it is still too narrow (site/features/promised.js), the text says so, with the page of the plan and what was said since.
     scripts/build_promised.py writes that part.
   - Where sidewalks were built after the survey and their widths are not known (since.<town> in data/towns/<town>.json, Paionia), the text says so, but not for a street in another town of the municipality.
   - Where the municipality's own plan has a finding about its sidewalks (finding in data/towns/<town>.json), the text quotes it with its page, only where it fits without leaving anything out.
   - Where the city checked this street itself for the draft of its plan (Athens, city-check.js), the text says that instead, on how many of the checked sides, also where other details have to go for it.
   - A street without a name is called by where it is, with its point on the map (nameless.js).
   - From 10 presses on it also says how often "I can't pass here" was pressed for the street, and what that number is (site/cant-pass.js).
   - It is in Greek, because the municipality reads it. The English page has a translation, with the names in Latin letters.
   - Once the text is copied or opened, a link for the neighbours is offered, because several letters weigh more than one.
   - Where the street lies in the municipality next door (fetch_next_towns.py), the text names that one and goes there, and says nothing of this town's plans.
   - Under it, folded, is a second letter for somebody who got no answer, with the days that the law gives a municipality (again).
   - Nothing is sent from here. The address is the one on the municipality's own website, with a link to it ("letter" in data/towns/<town>.json). Where none is known, the page says so.
   tests/test_ask_town.py works the figures out again from the data. */
import { whole, classes, unread } from './whole-street.js';
import { plan } from './whole-plan.js';

const FEWER = 2, WORST = 3; // how many parts are named, so that the letter is read to its end: the totals are of the whole street. FEWER of them where it would be too long
const WORDS = 425; // the text is kept to about so many, or nobody reads it: a longer one leaves out the least serious details first (shorter)
const CORNER = 20; // metres: a crossing this near to the end of a stretch belongs to the junction there, as for the walking routes (NEAR in scripts/build_walk.py)
const SIDES = ['left', 'right'], NEED = 0.9; // metres that one wheelchair needs, as in who-fits.js, which has the source
const POINTS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];

/** A day in words in English, because 07/12 is another day to some readers. Some sources give only the month, and then no day is said. */
const day = (iso, l) => (l === 'el' ? iso.split('-').reverse().join('/') : new Date(iso).toLocaleDateString('en-GB', { ...(iso.length > 7 && { day: 'numeric' }), month: 'long', year: 'numeric', timeZone: 'UTC' }));
/** T in a language of its own, because the text is Greek on the English page too. */
const words = l => {
  const t = (key, v = {}) => put(TEXT[key][l].replace(/<[^>]+>/g, ''), l, v);
  const width = c => {
    if (c === 'none') return t('ask-town.none');
    const [a, b] = c.replace(/^[<>≤≥]/, '').split('-').map(x => (l === 'el' ? x.replace('.', ',') : x));
    return b ? t('ask-town.between', { a, b }) : t(c[0] === '<' ? 'ask-town.under' : c[0] === '≤' ? 'ask-town.up_to' : 'ask-town.from', { a });
  };
  return { t, width };
};

/** The key of the text that names the survey of a town and its date, as on the page. */
const surveyKey = town => { const at = TOWNS[town]; return `survey.${at.surveyed}${at.views.includes('obstacles') ? '.blocks' : at.walk_classes ? '.' + at.walk_classes : TEXT[`survey.${at.surveyed}.${town}`] ? '.' + town : ''}`; };

/** Whether since.<town> is about this stretch. Where the towns of a municipality lie far apart, it is only about those that say "built" (map.apart). */
const builtSince = p => !!TEXT['since.'+p.settlement] && Summary.nearest(TOWNS[p.settlement].apart || [{ built: true }], Summary.middle(p.xy)).built === true;

/** Where the widths of these stretches come from, as lines of the text. */
function origin(l, stretches, town, sources) {
  const { t } = words(l), at = TOWNS[town], has = test => stretches.some(p => SIDES.some(d => test(p, d))), lines = [];
  const name = (s, date) => `${s[l === 'el' ? 'title_el' : 'title']} (${date}), ${s.url}`;
  const studied = (p, d) => p[`existing_sidewalk_${d}_min_m`] != null, outlines = stretches.some(p => SIDES.some(d => p[`outline_sidewalk_${d}_width_m`] != null)), drawn = at.walk_classes === 'outline';
  const visits = stretches.filter(p => SIDES.some(d => p[`visit_sidewalk_${d}_min_m`] != null)), both = at.walk_classes === 'halves' && (outlines || visits.length > 0), read = has((p, d) => p[`survey_sidewalk_${d}_class_m`]); // Chalandri: the map of the plan, its text for the streets that were visited, and the municipality's outlines for a few blocks
  if (stretches.some(p => !SIDES.some(d => studied(p, d))) && (!both || read)) {
    const mark = !drawn ? surveyKey(town)
      : TEXT['edges.' + town] ? 'edges.' + town : has((p, d) => p[`basemap_sidewalk_${d}_m`]) ? 'basemap' : 'edges';
    const s = sources[at.source] || { title: TEXT['edges.source'].en, title_el: TEXT['edges.source'].el, url: at.layer };
    lines.push(t('ask-town.source', { source: name(s, t(mark)) }));
  }
  if (visits.length) {
    const pages = [...new Set(visits.flatMap(p => SIDES.map(d => p[`visit_page_${d}`]).filter(Boolean)))].sort((a, b) => a - b).join(', ');
    lines.push(t(lines.length ? 'ask-town.source_part' : 'ask-town.source', { source: name(sources[at.visits], t('visits.dated', { pages })) }));
  }
  if (both && outlines) lines.push(t(lines.length ? 'ask-town.source_part' : 'ask-town.source', { source: name({ title: TEXT['edges.source'].en, title_el: TEXT['edges.source'].el, url: at.layer }, t('edges')) }));
  for (const id of new Set(stretches.filter(p => SIDES.some(d => studied(p, d))).map(p => p.existing_source))) {
    const date = day(stretches.find(p => p.existing_source === id).existing_date, l);
    lines.push(t(lines.length ? 'ask-town.source_part' : 'ask-town.source', { source: name(sources[id], date) }));
  }
  if (drawn || (both && outlines)) lines.push(t(!both || (!read && !visits.length) ? 'ask-town.drawn' : visits.length ? 'visits.drawn' : 'ask-town.drawn_part'));
  if (visits.some(p => SIDES.some(d => p[`visit_sidewalk_${d}_min_m`] < p[`visit_sidewalk_${d}_max_m`]))) lines.push(t('visits.range'));
  if (has((p, d) => ['existing', 'survey'].some(k => p[`${k}_sidewalk_${d}_min_m`] < p[`${k}_sidewalk_${d}_max_m`]))) lines.push(t('ask-town.narrowest'));
  if (stretches.some(p => ['unchecked', 'contradicted'].includes(p.side_check))) lines.push(t('ask-town.swapped'));
  if (stretches.some(builtSince)) lines.push(t('since.' + town));
  return [...lines, t('ask-town.total')];
}

/** What is said of the sides of a part, as [[compass, what]]. The same on both sides is said once. name: "walk" for a sidewalk, "ask-town.side" where there may be none, or nobody understands "north sidewalk: no sidewalk". */
const bySide = (t, sides, sep = '. ', name = 'walk') => (sides.length > 1 && sides.every(x => x[1] === sides[0][1]) ? `${t('ask-town.both')}: ${sides[0][1]}` : sides.map(([d, what]) => `${t(`${name}.${d}`)}: ${what}`).join(sep));

/** The parts of the street where the source marks something, as read(stretch, side) gives it, null for nothing: [{o, m, sides: [[compass, values]]}], with the metres of both sides added up.
    A part here has the same marks from end to end, so that a long street says at which block each is. */
function marked(p, rows, app, read) {
  const marks = s => SIDES.map(d => read(s, d)); if (!rows.some(s => s.street_name === p.street_name && marks(s).some(Boolean))) return [];
  const { parts } = whole(p, rows, app, marks);
  const turn = (a, b) => { const n = Math.abs(POINTS.indexOf(a) - POINTS.indexOf(b)); return Math.min(n, 8 - n); };
  return parts.filter(o => !o.foot && o.sides).map(o => {
    const found = o.sides.map(() => new Set()), metres = {}; let m = 0, way = 0;
    for (const s of o.on) for (const d of SIDES) {
      // stretches of one part can be drawn in opposite directions, so a side is known by where it lies
      const kinds = read(s.p, d), [a, b] = o.sides.map(x => turn(x[0], s.p[`${d}_side_is`])), i = a <= b ? 0 : 1;
      if (!kinds || o.sides[i][2]) continue;
      m += s.m; if (kinds.some(k => k !== 'poor')) way += s.m; for (const k of kinds) { found[i].add(k); metres[k] = (metres[k] || 0) + s.m; }
    }
    return { o, m, way, metres, sides: o.sides.map((x, i) => [x[0], [...found[i]]]).filter(x => x[1].length) };
  }).filter(x => x.m).sort((a, b) => b.m - a.m);
}
/** The condition of a side by the survey that also marks what is in the way, null without one. A town with "state" has its own sentences (noted). */
const rating = (s, d) => { const c = s[`survey_sidewalk_${d}_condition`]; return ['poor', 'fair', 'good'].includes(c) && !TOWNS[s.settlement].state ? [c] : null; };
/** What is wrong with a side: "poor", where it is rated so, and then what hinders a wheelchair there. Serious damage is what makes it poor, so it is not a second fact there. */
const hindering = (s, d) => {
  const v = s[`survey_obstacles_${d}`], poor = rating(s, d)?.[0] === 'poor', kinds = v && v !== 'none' ? v.split(';').filter(k => !poor || k !== 'damage') : [];
  return poor || kinds.length ? [...(poor ? ['poor'] : []), ...kinds] : null;
};
const movable = (s, d) => { const v = Fit.loose(s, d); return v.length ? v : null; };
const guiding = (s, d) => { const v = Fit.guide(s, d); return v && [v]; };
/** The kinds of obstacle with the most metres. */
const most = all => { const n = {}; for (const x of all) for (const k in x.metres) if (k !== 'poor') n[k] = (n[k] || 0) + x.metres[k]; return Object.keys(n).sort((a, b) => n[b] - n[a]).slice(0, WORST); };
/** The same as lines of the text, or none. again: the text has already named this source. rated: how many metres have a condition. */
function obstacles(l, all, town, sources, again, cut, rated) {
  const { t } = words(l), s = sources[TOWNS[town].source]; if (!all.length) return [];
  const sum = f => Math.round(all.reduce((n, x) => n + (f(x) || 0), 0)), poor = sum(x => x.metres.poor), way = sum(x => x.way), from = { source: s[l === 'el' ? 'title_el' : 'title'], year: TOWNS[town].surveyed };
  return [
    [poor && t(again ? 'ask-town.poor_again' : 'ask-town.poor', { ...from, n: poor, all: rated }), way && t(poor ? 'ask-town.marked_also' : again ? 'ask-town.marked_again' : 'ask-town.marked', { ...from, n: way })].filter(Boolean).join(' '),
    ...(cut > 6 && way ? [] : cut > 3 && way ? [t('ask-town.marked_kinds', { kinds: most(all).map(k => t(`way.${k}.${town}`)).join(', ') })] : [
      t(cut > 1 && all.length > FEWER ? 'ask-town.marked_two' : all.length > WORST ? 'ask-town.marked_worst' : 'ask-town.parts'),
      ...all.slice(0, cut > 1 ? FEWER : WORST).map(({ o, sides }) => `- ${place(l, o)} (${figure(Math.round(o.m), l)} ${l === 'el' ? 'μ.' : 'm'}): ${bySide(t, sides.map(([d, kinds]) => [d, kinds.map(k => t(k === 'poor' ? 'condition.poor' : `way.${k}.${town}`)).join(', ')]))}`),
    ]), '',
  ];
}
/** What can be moved out of a wheelchair's way where the sidewalk itself is wide, as {ask, lines}: the request, and where, as lines of the text after obstacles(). The request of a longer text names the worst part, and only the metres follow. */
function movables(l, all, town, cut) {
  if (!all.length) return { ask: [], lines: [] };
  const { t } = words(l), n = Math.round(all.reduce((m, x) => m + x.m, 0)), [{ o, sides }] = all, kinds = most(all).map(k => t(`way.${k}.${town}`)).join(', ');
  const at = `${all.length > 1 ? `${t('ask-town.loose_most_at')} ` : ''}${place(l, o)}, ${sides.length > 1 ? t('ask-town.both') : t(`walk.${sides[0][0]}`)}`;
  if (cut) return { ask: [['ask-town.ask_loose_at', { kinds, at }]], lines: [t('ask-town.loose_short', { n }), ''] };
  return { ask: [['ask-town.ask_loose', { kinds }]], lines: [
    `${t('ask-town.loose', { n })}${all.length > WORST ? ` ${t('ask-town.loose_most', { n: WORST })}` : ''}`,
    ...all.slice(0, WORST).map(x => `- ${place(l, x.o)} (${figure(Math.round(x.o.m), l)} ${l === 'el' ? 'μ.' : 'm'}): ${bySide(t, x.sides.map(([d, some]) => [d, some.map(k => t(`way.${k}.${town}`)).join(', ')]))}`), '',
  ] };
}
/** Where the guide path for blind people is missing or stops, as lines of the text. Nothing where it does neither. */
function guides(l, all, town, sources, again, cut) {
  const { t } = words(l), unit = l === 'el' ? 'μ.' : 'm', s = sources[TOWNS[town].source], lacks = all.filter(x => x.sides.some(([, [v]]) => v !== 'whole')); if (!lacks.length) return [];
  const sum = v => Math.round(all.reduce((n, x) => n + (x.metres[v] || 0), 0)), weight = x => x.m - (x.metres.whole || 0), worst = lacks.sort((a, b) => weight(b) - weight(a));
  return [
    t(again ? 'ask-town.guide_again' : 'ask-town.guide', { source: s[l === 'el' ? 'title_el' : 'title'], year: TOWNS[town].surveyed }),
    ...[['none', 'ask-town.guide_none'], ['part', 'ask-town.guide_part'], ['whole', 'ask-town.guide_whole']].filter(([v]) => sum(v) && !(cut > 4 && v === 'whole') && !(cut > 6 && v === 'part' && sum('none'))).map(([v, key]) => `- ${t(key, { n: sum(v) })}`), '',
    ...(cut > 0 ? [] : [t(worst.length > WORST ? 'ask-town.guide_worst' : 'ask-town.parts'),
      ...worst.slice(0, WORST).map(({ o, sides }) => `- ${place(l, o)} (${figure(Math.round(o.m), l)} ${unit}): ${bySide(t, sides.map(([d, v]) => [d, v.map(k => t(`ask-town.path_${k}`)).join(', ')]), ', ', 'ask-town.side')}`), '']),
  ];
}
/** The same where the source marks exact places: every kind of each stretch, with its distance from the street that is named first. */
function exact(l, spots, town, cut) {
  const { t } = words(l); if (!spots?.on.length) return [];
  const where = ({ p, start: o }) => `${o.street ? place(l, { from: o.street, to: o.other }) : `${t('ask-town.part', { at: point(p) })}, ${t('ask-town.spots_end', { end: t(`way.end.${o.point}.${town}`) })}`} (${figure(Math.round(p.length_m), l)} ${l === 'el' ? 'μ.' : 'm'})`;
  return [
    t('ask-town.spots', { year: TOWNS[town].surveyed, source: t(`way.source.${town}`), all: spots.all.map(x => Spots.name(x, town, t)).join(', ') }),
    cut < 6 && t(cut > 4 && spots.on.length > 1 ? 'ask-town.spots_one' : cut > 1 && spots.on.length > FEWER ? 'ask-town.spots_two' : spots.on.length > WORST ? 'ask-town.spots_worst' : 'ask-town.spots_where'),
    ...spots.on.slice(0, cut > 5 ? 0 : cut > 4 ? 1 : cut > 1 ? FEWER : WORST).map(o => `- ${where(o)}. ${o.sides.map(([d, marks]) => `${t(`walk.${d}`)}: ${marks.map(x => `${Spots.name(x, town, t)} (${Spots.span(x.at, t, town)})`).join(', ')}`).join('. ')}`), '',
  ].filter(x => x !== false).map(x => x.replace(/\.\./g, '.')); // a Greek metre has a full stop of its own
}
/** The vehicles that the source counted on the sidewalks: {n, on: [{o, d, n}]}, the most first, null without any. A count is of the whole side of a block, which can be drawn as several stretches, so it counts once. */
function onSidewalk(p, rows, app) {
  const found = new Map();
  for (const { o, sides } of marked(p, rows, app, (s, d) => (s[`survey_parked_on_sidewalk_${d}`] ? [`${s[`survey_parked_block_${d}`]}:${s[`survey_parked_on_sidewalk_${d}`]}`] : null)))
    for (const [d, all] of sides) for (const x of all) { const [block, n] = x.split(':').map(Number); if (!found.has(block)) found.set(block, { o, d, n }); }
  const on = [...found.values()].sort((a, b) => b.n - a.n); return on.length ? { n: on.reduce((sum, x) => sum + x.n, 0), on } : null;
}
/** The same as lines of the text, or none. */
function vehicles(l, found, town, cut) {
  if (!found) return [];
  const { t } = words(l), most = cut > 3 ? 1 : cut > 1 ? FEWER : WORST;
  return [`${t('ask-town.vehicles', { n: found.n, source: t(`way.parked_source.${town}`) })} ${t(found.on.length <= most ? 'ask-town.vehicles_where' : most > 1 ? 'ask-town.vehicles_most' : 'ask-town.vehicles_top', { n: most })}`,
    ...found.on.slice(0, most).map(x => `- ${place(l, x.o)}. ${t(`walk.${x.d}`)}: ${x.n}`.replace(/\.\./g, '.')), '']; // a shortened name has a full stop of its own
}
/** What the source measured at the narrowest obstacle of each side of a block: {all, none, little, on: those with too little left for a wheelchair}, first those where the sidewalk itself is wide enough. null without any.
    A reading holds for the whole block, and a block can be drawn as several stretches, so it counts once. Where the source says that the sidewalk itself ends (`ends` in the town's file), nothing can be cleared. */
function squeezed(parts) {
  const found = new Map();
  for (const p of parts.filter(o => !o.foot).flatMap(o => o.on.map(s => s.p))) for (const d of SIDES) {
    const left = Fit.atObstacle(p, d), at = p[`${d}_side_is`], block = p[`survey_block_${d}`];
    if (left != null) found.set(`${block}|${at}`, { block, at, left, tight: Fit.cramped(p, d), least: p[`survey_sidewalk_${d}_min_m`], most: p[`survey_sidewalk_${d}_max_m`], page: p[`survey_page_${d}`], room: Fit.wide(p, NEED).includes(d) && !TOWNS[p.settlement].ends?.some(e => e[0] === p.street_name && e[1] === block && e[2] === at) });
  }
  const all = [...found.values()], on = all.filter(x => x.tight).sort((a, b) => b.room - a.room || a.left - b.left || b.least - a.least); if (!on.length) return null;
  return { all: all.length, none: on.filter(x => !x.left).length, little: on.filter(x => x.left).length, room: on.some(x => x.room), on };
}
/** The same as lines of the text, or none. */
function squeezes(l, found, cut) {
  if (!found) return [];
  const { t } = words(l), { all, none, little, on } = found, num = v => figure(v, l), most = cut > 1 ? FEWER : WORST, w = num(NEED);
  const wide = x => t('ask-town.left_total', { w: x.least === x.most ? num(x.least) : `${num(x.least)}–${num(x.most)}` });
  return [
    t('ask-town.left', { all }), ...[['ask-town.left_none', none], ['ask-town.left_little', little]].filter(x => x[1]).map(([key, n]) => `- ${t(key, { n, w })}`), '',
    t(on.length > most ? (cut > 1 ? 'ask-town.left_two' : 'ask-town.left_worst') : 'ask-town.parts'),
    ...on.slice(0, most).map(x => `- ${x.block}, ${t(`walk.${x.at}`)}: ${wide(x)}, ${x.left ? t('ask-town.left_some', { w: num(x.left) }) : t('ask-town.left_nothing')} (${t('ask-town.left_page', { page: x.page })})`), '',
  ];
}
/** What the text of a plan says of the parts of the street after its visits: {all, some: those with a figure, none, little, on: the figures too small for a wheelchair, the worst of each part, trees, poles, and on how many the worst word for the paving is poor or fair, room}. null without any.
    A figure and a count are of the whole part, which is drawn as several stretches, so each counts once. */
function described(parts) {
  const found = new Map();
  for (const p of parts.filter(o => !o.foot).flatMap(o => o.on.map(s => s.p))) for (const d of SIDES) {
    const name = p[`visit_part_${d}`]; if (!name) continue;
    if (!found.has(name)) found.set(name, { name, page: p[`visit_part_page_${d}`], trees: p[`visit_trees_${d}`] || 0, poles: p[`visit_poles_${d}`] || 0, worst: null, read: new Map(), widths: new Map() });
    const x = found.get(name), said = p[`visit_obstacles_${d}`], at = said === 'part' ? 'part' : p[`${d}_side_is`], w = [p[`visit_sidewalk_${d}_min_m`], p[`visit_sidewalk_${d}_max_m`]];
    const paved = (p[`visit_state_${d}`] || '').split('-').pop(); if (paved === 'poor' || (paved === 'fair' && x.worst !== 'poor')) x.worst = paved;
    if (w[0] != null) x.widths.set(at, [...(x.widths.get(at) || []), ...w]);
    if (said === 'side' || said === 'part') x.read.set(at, p[`visit_at_obstacles_${d}_m`]);
  }
  const all = [...found.values()]; if (!all.length) return null;
  const some = all.filter(x => x.read.size).map(x => { const [at, left] = [...x.read].reduce((a, b) => (b[1] < a[1] ? b : a)), w = x.widths.get(at) || []; return { ...x, at, left, least: w.length ? Math.min(...w) : null, most: Math.max(...w) }; });
  const on = some.filter(x => x.left < NEED).sort((a, b) => a.left - b.left || (b.least ?? 0) - (a.least ?? 0)), sum = k => all.reduce((n, x) => n + x[k], 0);
  return { all: all.length, some: some.length, none: on.filter(x => !x.left).length, little: on.filter(x => x.left).length, on, trees: sum('trees'), poles: sum('poles'), poor: all.filter(x => x.worst === 'poor').length, fair: all.filter(x => x.worst === 'fair').length, room: on.some(x => x.least >= NEED) };
}
/** The same as lines of the text, or none. */
function describes(l, found, cut) {
  if (!found) return [];
  const { t } = words(l), { all, some, none, little, on } = found, num = v => figure(v, l), w = num(NEED), most = cut > 3 ? 1 : cut > 1 ? FEWER : WORST;
  const line = x => `- ${x.name}, ${x.at === 'part' ? t('visits.letter_no_side') : t(`ask-town.side.${x.at}`)}: ${x.least == null ? '' : `${t('ask-town.left_total', { w: x.least === x.most ? num(x.least) : `${num(x.least)}–${num(x.most)}` })}, `}${x.left ? t('ask-town.left_some', { w: num(x.left) }) : t('ask-town.left_nothing')} (${t('ask-town.left_page', { page: x.page })})`;
  const counted = ['trees', 'poles'].filter(k => found[k]).map(k => t(`visits.letter_${k}`, { n: found[k] })), and = ([a, b]) => (b ? t('visits.letter_and', { a, b }) : a), what = and(counted);
  const paving = and(['poor', 'fair'].filter(k => found[k]).map(k => t(`visits.letter_${k}${all > 1 ? '' : '_one'}`, { n: found[k] })));
  return [
    t(!some ? 'visits.letter_plain' : some > 1 ? 'visits.letter' : 'visits.letter_one', { n: some }),
    ...(some > 1 ? [['visits.letter_none', none], ['visits.letter_little', little], ['visits.letter_enough', some - none - little]].filter(x => x[1]).map(([key, n]) => `- ${t(key, { n, w })}`) : []),
    ...(on.length ? [...(some > 1 ? ['', on.length > most && most > 1 ? t('visits.letter_worst', { n: most }) : t('ask-town.parts')] : []), ...on.slice(0, most).map(line)] : []),
    [what && t(all > 1 ? 'visits.letter_counted' : 'visits.letter_counted_one', { n: all, what }), paving && t('visits.letter_paving', { paving })].filter(Boolean).join(' '), '',
  ].filter((x, i, a) => x || i === a.length - 1 || a[i + 1]);
}
/** describes() with its source, unless origin() has named it for the widths of these parts. */
function cited(l, seen, cut, parts, town, sources) {
  const lines = describes(l, seen, cut); if (!lines.length || parts?.some(o => o.on.some(s => SIDES.some(d => s.p[`visit_sidewalk_${d}_min_m`] != null)))) return lines;
  const s = sources[TOWNS[town].visits]; return [...lines.slice(0, -1), words(l).t('ask-town.marked_source', { source: `${s[l === 'el' ? 'title_el' : 'title']}, ${s.url}` }), ''];
}
/** The records of the view "Crossings, ramps" for a part of a town, or for all of it. At the border of two parts a crossing can cross a street of the one and be counted to the other, so a part has a second file with those. */
async function recorded(get, town, part) {
  const { file, access, parts } = TOWNS[town]; if (!file || !access) return [];
  return (await Promise.all((part ? [`-${part}`, `-${part}-border`] : parts ? Object.keys(parts).map(n => `-${n}`) : ['']).map(n => get(`${file}${n}-access.json`)))).flat();
}
/** The records of the view "Crossings, ramps" on these stretches (a Set of ids), sorted by what is a reason to write: crossings with no ramp or one at one end only, all crossings with a ramp record (here), ramps in poor
    condition and all ramps there (built), and ramps rated not adequate and all that are rated. The report of a town (report.js) counts with it too, and scripts/in_the_way.py counts the same for the other texts. */
function sorted(on, records) {
  const mine = records.filter(o => o.stretches.some(i => on.has(i))), here = mine.filter(o => o.ramps && o.place !== 'footbridge'), rated = mine.filter(o => o.rating), built = mine.filter(o => o.condition);
  return { here, rated, built, none: here.filter(o => o.ramps === 'none'), one: here.filter(o => o.ramps === 'one_end'), bad: rated.filter(o => o.rating === 'not_adequate'), poor: built.filter(o => o.condition === 'poor') };
}
/** What the source records of the ramps where one crosses these parts of the street: {none, one, all} for its crossings and {poor, built} for the ramps there, and {bad, rated} for ramps that it rates, and in `at` the streets where
    the worst are, more: not all of them. null where there is nothing to report. records: what the view "Crossings, ramps" draws. */
function ramps(p, parts, rows, records) {
  const on = new Map(parts.filter(o => !o.foot).flatMap(o => o.on.map(s => [s.p.id, s.p]))), { here, rated, built, none, one, bad, poor } = sorted(on, records), worst = [none, one, bad, poor].find(x => x.length);
  if (!worst) return null;
  const key = c => c.map(v => v.toFixed(5)).join(), names = new Map(), n = new Map(), east = 111320 * Math.cos((p.xy[0][1] * Math.PI) / 180);
  for (const o of rows) if (o.street_name && o.street_name !== p.street_name) for (const c of [o.xy[0], o.xy.at(-1)]) names.has(key(c)) || names.set(key(c), o.street_name);
  for (const o of worst) {
    const [a, b] = Array.isArray(o.xy[0]) ? [o.xy[0], o.xy.at(-1)] : [o.xy, o.xy], far = c => Math.hypot(((a[0] + b[0]) / 2 - c[0]) * east, ((a[1] + b[1]) / 2 - c[1]) * 110950);
    const [end, m] = o.stretches.filter(i => on.has(i)).flatMap(i => [on.get(i).xy[0], on.get(i).xy.at(-1)]).map(c => [c, far(c)]).reduce((x, y) => (y[1] < x[1] ? y : x)), name = m < CORNER && names.get(key(end));
    if (name) n.set(name, (n.get(name) || 0) + 1);
  }
  const top = [...n].sort((x, y) => y[1] - x[1]).slice(0, WORST);
  return { none: none.length, one: one.length, bad: bad.length, all: here.length, rated: rated.length, poor: poor.length, built: built.length, at: top.map(x => x[0]), more: top.reduce((sum, x) => sum + x[1], 0) < worst.length };
}
/** The same as lines of the text, or none. */
function rampLines(l, found, town, cut) {
  if (!found) return [];
  const { t } = words(l), { none, one, bad, all, rated, poor, built, at, more } = found, year = TOWNS[town].surveyed, where = at.length && !(cut > 2) ? ` ${t(more ? 'ask-town.ramps_most' : 'ask-town.ramps_at', { at: at.join(', ') })}` : '';
  const listed = some => some.filter(x => x[1]).map(([key, n, of], i) => `- ${t(key, { n, all: of })}${i ? '' : where}`), rampsFrom = () => t(`ramps.source.${town}`), crossingsFrom = () => t(`ramps.crossings.${town}`);
  if (TOWNS[town].crossings) { // a plan that draws its crossings apart from the ramps that it rates
    if (!none && !one) return [`${t('ask-town.ramps_rated', { bad, all: rated, year, source: rampsFrom() })}${where}`, ''];
    return [bad ? t('ask-town.crossings_rated', { year, crossings: crossingsFrom(), source: rampsFrom() }) : t('ask-town.crossings', { year, source: crossingsFrom() }), ...listed([['ask-town.plan_none', none, all], ['ask-town.plan_one', one, all], ['ask-town.plan_bad', bad, rated]]), ''];
  }
  return [t('ask-town.ramps', { year }), ...listed([['ask-town.ramps_none', none, all], ['ask-town.ramps_one', one, all], ['ask-town.ramps_poor', poor, built]]), ''];
}
const STEPS = ['c', 'ramps', 'path', 'obstacles', 'quality'], alike = (a, b) => STEPS.every(k => a[k] === b[k]) && ![a, b].some(x => x.trees || x.parked || x.beside.length); // the source says the same of two sides
const WORST_OF = ['both_not_good', 'both_very_low', 'very_low', 'paving_poor', 'poor_quality']; // the lowest step of each plan (../fit.js)
/** What a source with "state" says about the sidewalks beside their widths: the parts where one is not good, vehicles stood illegally, proper ramps or a guide path are missing, or obstacles stand, the worst first. Of two parts with a low quality, the lower one comes first. same: it says one thing of both sides from end to end, so no part has to be named. */
function noted(p, rows, app) {
  if (!TOWNS[p.settlement].state) return null;
  const bad = c => c && c !== 'good', { parts } = whole(p, rows, app, s => s.id), all = parts.filter(o => !o.foot).map(o => {
    const s = o.on[0].p, sides = ['narrower', 'wider', ...SIDES].map(d => ({ d, at: s[`${d}_side_is`], c: s[`survey_sidewalk_${d}_condition`], trees: s[`survey_trees_${d}`] || 0, parked: s[`survey_illegal_parking_${d}`] || 0, beside: (s[`survey_beside_${d}`] || '').split(';').filter(Boolean), ...Fit.extras(s, d), lacks: Fit.lacks(s, d) })).filter(x => x.c || x.trees || x.parked || x.beside.length || x.ramps || x.path || x.obstacles || x.quality);
    return { o, sides, rank: sides.filter(x => ['poor', 'worn'].includes(x.c) || ['many', 'over_7'].includes(x.obstacles) || WORST_OF.includes(x.quality)).length * o.m, next: sides.filter(x => ['both_low', 'low'].includes(x.quality)).length * o.m, parked: sides.reduce((n, x) => n + x.parked, 0), bad: sides.filter(x => bad(x.c)).length * o.m, lack: sides.filter(x => x.lacks).length * o.m };
  });
  const worst = all.filter(x => x.bad || x.parked || x.lack).sort((a, b) => b.rank - a.rank || b.next - a.next || b.parked - a.parked || b.bad - a.bad || b.lack - a.lack); if (!worst.length) return null;
  const sides = all.flatMap(x => x.sides.map(s => ({ ...s, m: x.o.m }))), sum = (f, on = sides) => Math.round(on.reduce((n, s) => n + f(s), 0));
  return { worst: worst.slice(0, WORST), all: worst.length, same: all.length === parts.length && all.every(x => x.sides.length === 2 && x.sides.every(s => alike(s, all[0].sides[0]))), bad: worst.some(x => x.bad), metres: ['poor', 'worn', 'fair', 'good_obstacles'].map(c => [c, sum(s => s.m, sides.filter(s => s.c === c))]).filter(x => x[1]), parked: sum(s => s.parked), trees: sum(s => s.trees), beside: ['bins', 'kiosk'].map(k => [k, sides.filter(s => s.beside.includes(k)).length]).filter(x => x[1]), path: sides.some(s => s.path === 'present'),
    lacking: [['ramps', 'none'], ['ramps', 'not_to_standard'], ['path', 'none'], ...['many', 'some', 'over_7', 'up_to_4', 'under_1.5', 'furniture'].map(k => ['obstacles', k]), ...Fit.POOR.map(k => ['quality', k])].map(([k, v]) => [k, v, sum(s => s.m, sides.filter(s => s[k] === v))]).filter(x => x[2]) };
}
/** The same as lines of the text, or none. */
function state(l, found, town) {
  if (!found) return [];
  const { t } = words(l), unit = l === 'el' ? 'μ.' : 'm', kind = TOWNS[town].state, counted = kind === 'counted', { worst, all, bad, metres, parked, trees, lacking, beside, path, same } = found;
  const said = x => [x.c && t(`condition.${x.c}`), x.trees && t('state.trees', { n: x.trees }), x.parked && t('state.parked', { n: x.parked }), ...x.beside.map(k => t(`state.${k}`)), x.ramps && t(`state.ramps_${x.ramps}`), x.path && t(`state.path_${x.path}`), x.obstacles && t(`state.obstacles_${x.obstacles}`), x.quality && t(`state.quality_${x.quality}`)].filter(Boolean).join(', ');
  return [
    t({ counted: 'ask-town.state_counted', rated: 'ask-town.state_rated', surveyed: 'ask-town.state_surveyed', obstacles: 'ask-town.state_obstacles', quality: `ask-town.state_quality.${town}` }[kind]),
    ...metres.map(([c, n]) => `- ${t(`condition.${c}`)}: ${figure(n, l)} ${unit}`), ...lacking.map(([k, v, n]) => `- ${t(`state.${k}_${v}`)}: ${figure(n, l)} ${unit}`), ...(parked ? [`- ${t('ask-town.state_parked', { n: parked })}`] : []), ...(trees ? [`- ${t('state.trees', { n: trees })}`] : []), ...beside.map(([k, n]) => `- ${t(k === 'bins' ? 'ask-town.state_bins' : 'ask-town.state_kiosk', { n })}`), ...(counted && (beside.length || path) ? [t('ask-town.state_beside')] : []),
    ...(same ? [t('ask-town.state_same')] : ['', t(all <= WORST ? 'ask-town.parts' : kind === 'surveyed' ? 'ask-town.state_worst_surveyed' : kind === 'obstacles' ? 'ask-town.state_worst_obstacles' : kind === 'quality' ? 'ask-town.state_worst_rated' : !bad ? 'ask-town.state_worst_parked' : counted ? 'ask-town.state_worst' : 'ask-town.state_worst_rated'),
    ...worst.map(({ o, sides }) => `- ${place(l, o)} (${figure(Math.round(o.m), l)} ${unit}): ${sides.length > 1 && alike(...sides) ? `${t('ask-town.both')}: ${said(sides[0])}` : sides.map(x => `${x.at ? t(`walk.${x.at}`) : t(x.d === 'wider' ? 'ask-town.wider' : 'ask-town.narrower')}: ${said(x)}`).join('. ')}`)]), '',
  ];
}
/** Whether a source with "state" found something to ask about ramps, the guide path, obstacles or the condition. */
const lacking = (found, k) => !!found?.lacking.some(x => x[0] === k);
/** The middle of a stretch, as an engineer types it in any map. */
const point = p => { const [x, y] = p.xy[p.xy.length >> 1], [a, b] = p.xy.length > 2 ? [x, y] : [0, 1].map(i => (p.xy[0][i] + p.xy[1][i]) / 2); return `${b.toFixed(5)}, ${a.toFixed(5)}`; };
/** Where a part of the street is: between two streets, from one, or a point of its longest stretch where no crossing street has a name. */
function place(l, { from: a, to: b, on }) {
  const { t } = words(l);
  if (a && a === b) return t('ask-town.at', { a });
  return a && b ? t('ask-town.between_streets', { a, b }) : a || b ? t('ask-town.near', { a: a || b }) : t('ask-town.part', { at: point(on.reduce((x, s) => (s.m > x.m ? s : x)).p) });
}

/** What the municipality is asked, all in one place near the top, because an official reads the first lines and then decides who gets the letter. */
const asks = (t, first, ramps, path) => [...first, ...(ramps && path ? ['ask-town.ask_both'] : ramps ? ['ask-town.ask_ramps'] : path ? ['ask-town.ask_guide'] : []), 'ask-town.forward'].map(key => t(...[key].flat())).join('\n');

/** What the city's own check finds on these stretches (city-check.js, Athens), {el, en, url}: on how many of the sides that it checked too little is free of obstacles, and on how many the surface is unsuitable. null where it finds neither. */
async function check(on, get) {
  const rows = new Set(on.flatMap(s => SIDES.flatMap(d => (s.p[`city_check_${d}`] || '').split(';').filter(Boolean).map(Number)))); if (!rows.size) return null;
  const { plan: from, sides } = await get(`${TOWNS[on[0].p.settlement].file}-check.json`), here = sides.filter(s => rows.has(s.row)), free = here.filter(s => s.free === 'under').length, floor = here.filter(s => s.floor === 'poor').length;
  if (!free && !floor) return null;
  const said = l => { const { t } = words(l); return t('ask-town.check', { all: here.length, found: [free && t('ask-town.check_free', { n: free }), floor && t('ask-town.check_floor', { n: floor })].filter(Boolean).join(t('ask-town.check_and')) }); };
  return { el: said('el'), en: said('en'), url: from.page };
}
const OWN = '{own}';
/** The lines as one text. What the municipality's own plan finds gets the address of the plan only where the text has not given it already, as the source of the widths. */
function joined(l, lines, own) {
  const text = lines.join('\n').replace(/\n{3,}/g, '\n\n');
  return own ? text.replace(OWN, () => own[l] + (text.includes(own.url.split('#')[0]) ? '' : ` ${own.url}`)) : text;
}

function letter(l, { cut, p, part, parts, squeeze, seen, hinders, loose, rated, slopes, paths, spots, stood, told, sources, url, tight, pressed, promise, own }) {
  const { t, width } = words(l), bad = c => c && tight(c), unit = l === 'el' ? 'μ.' : 'm';
  const sum = test => Math.round(parts.reduce((s, o) => s + (o.pair || (o.sides || []).filter(x => !x[2]).map(x => x[1])).filter(test).length * o.m, 0));
  const town = Share.place(p, l, t), street = p.street_name || p.block.street(l);
  const said = o => (!o.pair ? bySide(t, o.sides.filter(x => !x[2] && bad(x[1])).map(([d, c]) => [d, width(c)]), ', ', 'ask-town.side') : o.pair[0] === o.pair[1] ? `${t('ask-town.both')}: ${width(o.pair[0])}` : t('ask-town.pair', { a: width(o.pair[0]), b: width(o.pair[1]) }));
  const weight = o => o.m * classes(o).filter(bad).length, worst = parts.filter(weight).sort((a, b) => weight(b) - weight(a));
  const surveyed = parts.some(o => o.on.some(s => !unknown(s.p) && !SIDES.some(d => s.p[`existing_sidewalk_${d}_min_m`] != null))); // then origin() names the survey
  const path = guides(l, paths, p.settlement, sources, surveyed, cut), named = cut > 4 ? FEWER : WORST, free = movables(l, loose, p.settlement, cut);
  const totals = [[sum(c => c === 'none'), 'ask-town.missing'], [sum(c => c !== 'none' && bad(c)), 'ask-town.thin'], [sum(c => !c), 'ask-town.unread']];
  const body = [
    t('ask-town.hello'), '',
    t('ask-town.about', { street, town: town + (part && !p.next_town ? `, ${t('ask-town.district')} ${t(`part.${p.settlement}.${part}`)}` : '') }), ...(p.block ? [p.block.point(l)] : []), '',
    asks(t, [...free.ask, ...(squeeze?.room || seen?.room ? ['ask-town.ask_clear'] : []), ...(stood ? ['ask-town.ask_vehicles'] : []), 'ask-town.ask'], slopes || lacking(told, 'ramps'), path.length || lacking(told, 'path')), '',
    t('ask-town.widths'),
    ...totals.filter(([n]) => n).map(([n, key]) => `- ${t(key, { n })}`), '',
    t(worst.length > named ? (named < WORST ? 'ask-town.worst_two' : 'ask-town.worst') : 'ask-town.parts'),
    ...worst.slice(0, named).map(o => `- ${place(l, o)} (${figure(Math.round(o.m), l)} ${unit}): ${said(o)}`), '',
    ...(pressed[l] ? [pressed[l], ''] : []),
    ...origin(l, parts.flatMap(o => o.on.map(s => s.p)).filter(o => !unknown(o)), p.settlement, sources), '',
    ...cited(l, seen, cut, parts, p.settlement, sources), ...squeezes(l, squeeze, cut), ...obstacles(l, hinders, p.settlement, sources, surveyed, cut, rated), ...free.lines, ...vehicles(l, stood, p.settlement, cut), ...exact(l, spots, p.settlement, cut),
    ...rampLines(l, slopes, p.settlement, cut), ...path,
    ...state(l, told, p.settlement),
    ...(promise ? [promise[l], ''] : []),
    ...(own ? [OWN, ''] : []),
    t('ask-town.map', { url }), '', t('ask-town.bye'),
  ];
  return { subject: t('ask-town.subject', { street, town }), body: joined(l, body, own) };
}
/** The text for a street of which no missing or narrow sidewalk is known, but not every width either, or something that hinders a wheelchair, a sidewalk in poor condition, or a guide path that is missing or stops. */
function doubt(l, { cut, p, part, parts, squeeze, seen, hinders, loose, rated, slopes, paths, spots, stood, told, sources, planned, url, pressed, own, access }) {
  const { t } = words(l), town = Share.place(p, l, t), street = p.street_name || p.block.street(l), sum = all => Math.round(all.reduce((s, o) => s + o.m, 0)), walked = parts.filter(o => !o.foot);
  const hinder = obstacles(l, hinders, p.settlement, sources, false, cut, rated), poor = hinders.some(x => x.metres.poor), exactly = exact(l, spots, p.settlement, cut), s = sources[TOWNS[p.settlement].source], more = state(l, told, p.settlement), path = guides(l, paths, p.settlement, sources, hinder.length > 0, cut), ramp = rampLines(l, slopes, p.settlement, cut), source = date => t('ask-town.marked_source', { source: `${s[l === 'el' ? 'title_el' : 'title']}${date ? ` (${date})` : ''}, ${s.url}` }); // date: where the lines above do not give it
  const slope = ramp.length > 0 || lacking(told, 'ramps'), way = path.length > 0 || lacking(told, 'path'), worse = !!told && (told.bad || told.parked > 0 || lacking(told, 'obstacles') || lacking(told, 'quality'));
  const free = movables(l, loose, p.settlement, cut), metres = w => figure(w, l, 1);
  const body = [
    t('ask-town.hello'), '',
    t('ask-town.about', { street, town: town + (part && !p.next_town ? `, ${t('ask-town.district')} ${t(`part.${p.settlement}.${part}`)}` : '') }), ...(p.block ? [p.block.point(l)] : []), '',
    t('ask-town.trouble'), '',
    asks(t, [...free.ask, ...(stood ? ['ask-town.ask_vehicles'] : []), ...(squeeze || seen?.room ? ['ask-town.ask_clear', ...(walked.some(unread) ? ['ask-town.ask_unknown'] : [])] : worse || hinder.length || exactly.length || !(way || slope || stood) || walked.some(unread) ? [worse || poor ? 'ask-town.ask_state' : hinder.length || exactly.length ? 'ask-town.ask_marked' : 'ask-town.ask_unknown'] : []), ...(access ? [access.ask] : [])], slope, way), '',
    ...vehicles(l, stood, p.settlement, cut),
    ...cited(l, seen, cut, null, p.settlement, sources),
    ...(squeeze ? [...squeezes(l, squeeze, cut).slice(0, -1), source(), ''] : []),
    ...(hinder.length ? [...[...hinder, ...free.lines].slice(0, -1), source(), ''] : exactly),
    ...(more.length ? [...more.slice(0, -1), source(t(surveyKey(p.settlement))), ''] : []),
    ...(ramp.length ? [...ramp.slice(0, -1), ...(hinder.length || TOWNS[p.settlement].crossings ? [] : [source()]), ''] : []),
    ...(path.length ? [...path.slice(0, -1), ...(hinder.length || ramp.length ? [] : [source()]), ''] : []),
    ...(!walked.some(unread) ? [] : [walked.every(unread) && walked.some(o => classes(o).length) ? t('ask-town.blank_side') : walked.some(o => classes(o).length) ? t('ask-town.blank_part', { n: sum(walked.filter(unread)), all: sum(walked) }) : t('ask-town.blank_all', { n: sum(walked) })]),
    ...(sum(parts) > sum(walked) ? [t('ask-town.on_foot', { n: sum(parts.filter(o => o.foot)) })] : []),
    ...(planned ? [t('ask-town.plan', { w: [...new Set([planned.least, planned.most].map(metres))].join('–') }), t('ask-town.plan_source', { source: `${planned.source[l === 'el' ? 'title_el' : 'title']}, ${planned.source.url}` })] : []), '',
    ...(access?.known ? [`${access.known[l]} ${t('ask-town.marked_source', { source: access.known.url })}`, ''] : []),
    ...(access?.works ? [access.works[l], ''] : []),
    ...(pressed[l] ? [pressed[l], ''] : []),
    ...(builtSince(p) ? [t('since.' + p.settlement), ''] : []),
    ...(own ? [OWN, ''] : []),
    t('ask-town.map', { url }), '', t('ask-town.bye'),
  ];
  return { subject: t('ask-town.subject', { street, town }), body: joined(l, body, own) };
}
/** The Greek text with as much as fits. The totals and the parts with the narrowest sidewalks always stay. Left out are first where the things that can be moved are, but for the part with the most, and the parts without a guide path, then the third part with something in the way, then the streets where a ramp is missing, and then where in the street each obstacle is. Only a text that also says what can be moved may go on to name two of the narrowest parts instead of three, and to leave out where the guide path is complete. What the municipality's own plan finds comes last, and only where nothing has to go for it, but what the city noted of this very street itself stays as the widths do: details go for it first, up to the kinds of obstacle, of which the metres stay, and the metres with a guide path on a part of the side. One that also counts vehicles on the sidewalk, or in a town whose plan gives both crossings and ramps, names two of them too, and only the part with the most obstacles or, last, none. */
function shorter(letters, about) {
  const fits = more => ['el', 'en'].every(l => letters(l, { ...about, ...more }).body.split(/\s+/).length <= WORDS);
  const last = about.stood || TOWNS[about.p.settlement].crossings ? 6 : about.loose.length ? 5 : 4, done = more => ({ ...letters('el', { ...about, ...more }), ...more });
  for (let cut = 0; about.mine && cut <= 7; cut++) if (fits({ cut, own: about.mine })) return done({ cut, own: about.mine });
  for (let cut = 0; ; cut++) if (cut === last || fits({ cut, own: null })) return done({ cut, own: about.own && fits({ cut }) ? about.own : null });
}
/** The second letter, for somebody who got no answer to the first. The day and the protocol number of that one are gaps, because nothing about it is kept.
    The days are those of article 4 of the Code of Administrative Procedure (docs/no-answer.md). */
function again(l, p, url) {
  const { t } = words(l), street = p.street_name || p.block.street(l), town = Share.place(p, l, t);
  return { subject: t('ask-town.again_subject', { street, town }), body: [t('ask-town.hello'), '', t('ask-town.again_about', { street, town }), ...(p.block ? [p.block.point(l)] : []), '', t('ask-town.again_law'), '', t('ask-town.again_ask'), '', t('ask-town.map', { url }), '', t('ask-town.bye')].join('\n') };
}
/** What the plan gives the whole street: {least, most, source}, only where the town has planned widths and none of today, and null where the plan gives this street none. */
function fromPlan(p, rows, onFoot, documents) {
  const at = TOWNS[p.settlement]; if (!at.views.includes('plan') || at.views.includes('walk') || at.property_lines) return null;
  const w = plan(p, rows, onFoot).parts.flatMap(o => o.plan || []), source = documents[at.source];
  return w.length && source ? { least: Math.min(...w), most: Math.max(...w), source } : null;
}
/** What is known of the municipality's accessibility plan and what to ask about it, only where no source here gives a width of today's sidewalks. Where nothing is known, the letter asks whether there is such a plan. null in the
    other towns, and where the file did not arrive: then nobody can tell what is known.
    works: what the plan's own maps propose along the street (proposed.js), {el, en}. The letter then asks which of that is done. */
function accessPlan(town, plans, works) {
  if (!plans || TOWNS[town].views.some(v => v === 'walk' || v === 'obstacles')) return null;
  const known = plans[town]; return { known, works, ask: works ? 'ask-town.plan_proposed' : !known ? 'ask-town.plan_any' : !known.approved ? 'ask-town.plan_approved' : known.report ? 'ask-town.plan_reported' : 'ask-town.plan_works' };
}
/** A stretch without any width says nothing about where the widths come from. */
const unknown = p => p.survey_sidewalk_narrower_m == null && !SIDES.some(d => [`existing_sidewalk_${d}_min_m`, `survey_sidewalk_${d}_class_m`, `survey_sidewalk_${d}_min_m`, `outline_sidewalk_${d}_width_m`, `basemap_sidewalk_${d}_m`, `visit_sidewalk_${d}_min_m`].some(k => p[k] != null));

export default {
  recorded, sorted,
  async street(box, app) {
    // a street that goes on in the next municipality is two streets here, because the letter goes to one of them
    const { street: p, part, get, tight, T, esc } = app, next = Share.next(p), rows = app.rows.filter(q => q.next_town === p.next_town && !q.rebuilt), { parts } = whole(p, rows, app);
    const known = parts.some(o => classes(o).some(tight));
    const gaps = parts.some(unread), squeeze = squeezed(parts), seen = described(parts), hinders = marked(p, rows, app, hindering), loose = marked(p, rows, app, movable), rated = Math.round(marked(p, rows, app, rating).reduce((n, x) => n + x.m, 0)), paths = marked(p, rows, app, guiding), told = noted(p, rows, app), stood = onSidewalk(p, rows, app), spots = self.Spots?.street(parts.flatMap(o => o.on.map(s => s.p)), rows);
    if (!known && !gaps && !squeeze && !seen?.on.length && !hinders.length && !told && !stood && !spots?.on.length && !paths.some(x => x.sides.some(([, v]) => v[0] !== 'whole'))) { box.innerHTML = `<div class="un">${T('ask-town.nothing')}</div>`; return; }
    const { sources, undated } = await get('published_widths.json'), letters = known ? letter : doubt;
    // the feature names its towns, so only these are asked for a file
    const slopes = ramps(p, parts, rows, await recorded(get, p.settlement, part).catch(() => [])); // the letter is of use without them too
    const promise = !next && TOWNS[p.settlement].only?.includes('promised') && (await get(`${TOWNS[p.settlement].file}-promised.json`)).streets.find(s => s.name === p.street_name)?.letter;
    const works = !next && TOWNS[p.settlement].only?.includes('proposed') && (await get(`${TOWNS[p.settlement].file}-proposed.json`).catch(() => null))?.streets.find(s => s.name === p.street_name)?.letter; // the letter is of use without it too
    const mine = !next && (await check(parts.flatMap(o => o.on), get).catch(() => null)); // the letter is of use without it too
    const finding = !next && (await get('findings.json').catch(() => ({})))[p.settlement];
    const about = { p, promise, mine, own: finding, access: next ? null : accessPlan(p.settlement, await get('access-plans.json').catch(() => null), works), part, parts, squeeze, seen, hinders, loose, rated, slopes, paths, spots, stood, told, tight, sources, planned: known ? null : fromPlan(p, rows, app.onFoot, { ...sources, ...undated }), url: Share.link(p, part), pressed: { el: await self.CantPass?.said(p, 'el'), en: await self.CantPass?.said(p, 'en') } }, { cut, own, subject, body } = shorter(letters, about);
    const to = (await get('letter-to.json').catch(() => ({})))[next ? next.town : p.settlement] || {}, where = to.email ? 'ask-town.to' : to.page ? 'ask-town.page' : 'ask-town.no_address'; // the letter is of use without it too
    const second = again('el', p, about.url);
    box.innerHTML = `<p>${T('ask-town.intro')}${known ? '' : ` ${T(gaps ? 'ask-town.own_words' : 'ask-town.own_words_marked')}`}</p><p id="ask-to" style="overflow-wrap:anywhere">${T(where, { email: `<b>${esc(to.email)}</b>`, url: esc(to.page), day: to.seen && day(to.seen, document.documentElement.lang) })}</p><textarea id="ask-body" lang="el" rows="12" aria-label="${T('ask-town.body_label')}">${esc(body)}</textarea>
      <div class="b" style="margin-top:12px"><button id="ask-copy">${T('ask-town.copy')}</button>${where === 'ask-town.page' ? '' : `<a class="bt" id="ask-mail" href="mailto:">${T('ask-town.mail')}</a>`}</div><p id="ask-msg" class="s" role="status"></p><div id="ask-more" style="margin-top:12px" hidden><p>${T('ask-town.more')}</p><button id="ask-neighbour">${T('ask-town.neighbour')}</button><p class="s" role="status"></p></div>
      ${document.documentElement.lang === 'en' ? `<details id="ask-translated"><summary>${T('ask-town.in_english')}</summary><p id="ask-english" class="s" style="white-space:pre-line;overflow-wrap:anywhere">${esc(latin(letters('en', { ...about, cut, own }).body))}</p></details>` : ''}
      <details id="ask-again"><summary>${T('ask-town.again')}</summary><p>${T('ask-town.again_when')}</p><textarea id="again-body" lang="el" rows="10" aria-label="${T('ask-town.again_label')}">${esc(second.body)}</textarea>
        <div class="b" style="margin-top:12px"><button id="again-copy">${T('ask-town.copy')}</button>${where === 'ask-town.page' ? '' : `<a class="bt" id="again-mail" href="mailto:">${T('ask-town.mail')}</a>`}</div><p id="again-msg" class="s" role="status"></p>
        ${document.documentElement.lang === 'en' ? `<p id="again-english" class="s" style="white-space:pre-line;overflow-wrap:anywhere">${T('ask-town.in_english')}:\n\n${esc(latin(again('en', p, about.url).body))}</p>` : ''}</details>
      <p class="s">${T('ask-town.private')}</p>`;
    const at = id => box.querySelector(id), more = () => (at('#ask-more').hidden = !self.CantPass);
    at('#ask-neighbour').onclick = () => self.CantPass.invite(p, at('#ask-more').lastElementChild, 'write', 'ask-town.message');
    /** The buttons under one of the two letters. What the visitor changed goes along. */
    const buttons = (name, subject, then) => {
      const text = at(`#${name}-body`), mail = at(`#${name}-mail`), say = key => (at(`#${name}-msg`).textContent = T(key));
      at(`#${name}-copy`).onclick = async () => {
        try { await navigator.clipboard.writeText(text.value); say('ask-town.copied'); } catch { text.focus(); text.select(); say('ask-town.by_hand'); }
        then();
      };
      if (mail) mail.onclick = () => { mail.href = `mailto:${to.email || ''}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text.value.replace(/\n/g, '\r\n'))}`; then(); };
    };
    buttons('ask', subject, more); buttons('again', second.subject, () => {});
  },
};
