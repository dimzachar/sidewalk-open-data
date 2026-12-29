// {"on": ["street"], "needs": "doubt", "act": true}
/* "Write to the municipality": a text about the whole street of the card, to copy or to open in the visitor's own mail program.
   - It says only what the source says: the metres without a sidewalk, those where it is 1.5 m wide or less, those not read, and where the worst parts are.
     The side of a divided road that faces the other carriageway is the middle of the road and is in none of them (whole() in whole-street.js).
   - Where no missing or narrow sidewalk is known, but some width is not, the text says only that, and leaves a place for what stops the writer. It makes no claim
     about the sidewalks. In a town with planned widths only it adds what the plan gives the whole street, and that it may not be built that way.
   - Where the source marks what hinders a wheelchair (Athens), the text names it for each part and side, with what the source leaves open: where along the part it is, and what
     width is left. Such a street gets a text also where every sidewalk is wide.
   - Where the source marks no guide path for blind people on a wide sidewalk, or one on only a part of a side, the text says for how many metres, and where (Fit.guide in fit.js).
     Such a street gets a text too.
   - Where the source marks exact places (Chania, site/spots.js), the text says at how many metres from which street each kind is.
   - Where the source also rates the sidewalks, or counts trees and vehicles parked illegally ("state" in data/towns/<town>.json), the text says so, for the whole street and for
     its worst parts, and what that count leaves open. A street where a sidewalk is not in good condition or such vehicles stood gets a text also where every sidewalk is wide.
   - It names the source, its date or that it has none, and says when the widths were worked out from a drawing.
   - Where a plan promised this street a wider sidewalk and it is still too narrow (site/features/promised.js), the text says so, with the page of the plan and what was said since.
     scripts/build_promised.py writes that part.
   - From 10 presses on it also says how often "I can't pass here" was pressed for the street, and what that number is (site/cant-pass.js).
   - It is in Greek, because the municipality reads it. The English page has a translation.
   - Once the text is copied or opened, a link for the neighbours is offered, because several letters weigh more than one.
   - Nothing is sent from here. The address is the one on the municipality's own website, with a link to it ("letter" in data/towns/<town>.json). Where none is known, the page says so.
   tests/test_ask_town.py works the figures out again from the data. */
import { whole, classes, unread } from './whole-street.js';
import { plan } from './whole-plan.js';

const WORST = 3; // how many parts are named, so that the letter is read to its end: the totals are of the whole street
const SIDES = ['left', 'right'];
const POINTS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];

/** T in a language of its own, because the text is Greek on the English page too. */
const words = l => {
  const t = (key, v = {}) => TEXT[key][l].replace(/<[^>]+>/g, '').replace(/\{(\w+)\}/g, (_, k) => v[k]);
  const width = c => {
    if (c === 'none') return t('ask-town.none');
    const [a, b] = c.replace(/^[<>≤≥]/, '').split('-').map(x => (l === 'el' ? x.replace('.', ',') : x));
    return b ? t('ask-town.between', { a, b }) : t(c[0] === '<' ? 'ask-town.under' : c[0] === '≤' ? 'ask-town.up_to' : 'ask-town.from', { a });
  };
  return { t, width };
};

/** Where the widths of these stretches come from, as lines of the text. */
function origin(l, stretches, town, sources) {
  const { t } = words(l), at = TOWNS[town], has = test => stretches.some(p => SIDES.some(d => test(p, d))), lines = [];
  const name = (s, date) => `${s[l === 'el' ? 'title_el' : 'title']} (${date}), ${s.url}`;
  const studied = (p, d) => p[`existing_sidewalk_${d}_min_m`] != null, drawn = at.walk_classes === 'outline';
  if (stretches.some(p => !SIDES.some(d => studied(p, d)))) {
    const mark = !drawn ? `survey.${at.surveyed}${at.views.includes('obstacles') ? '.blocks' : at.walk_classes ? '.' + at.walk_classes : TEXT[`survey.${at.surveyed}.${town}`] ? '.' + town : ''}`
      : TEXT['edges.' + town] ? 'edges.' + town : has((p, d) => p[`basemap_sidewalk_${d}_m`]) ? 'basemap' : 'edges';
    const s = sources[at.source] || { title: TEXT['edges.source'].en, title_el: TEXT['edges.source'].el, url: at.layer };
    lines.push(t('ask-town.source', { source: name(s, t(mark)) }));
  }
  for (const id of new Set(stretches.filter(p => SIDES.some(d => studied(p, d))).map(p => p.existing_source))) {
    const date = stretches.find(p => p.existing_source === id).existing_date.split('-').reverse().join('/');
    lines.push(t(lines.length ? 'ask-town.source_part' : 'ask-town.source', { source: name(sources[id], date) }));
  }
  if (drawn) lines.push(t('ask-town.drawn'));
  if (has((p, d) => ['existing', 'survey'].some(k => p[`${k}_sidewalk_${d}_min_m`] < p[`${k}_sidewalk_${d}_max_m`]))) lines.push(t('ask-town.narrowest'));
  if (stretches.some(p => ['unchecked', 'contradicted'].includes(p.side_check))) lines.push(t('ask-town.swapped'));
  return [...lines, t('ask-town.total')];
}

/** What is said of the sides of a part, as [[compass, what]]. The same on both sides is said once. */
const bySide = (t, sides, sep = '. ') => (sides.length > 1 && sides.every(x => x[1] === sides[0][1]) ? `${t('ask-town.both')}: ${sides[0][1]}` : sides.map(([d, what]) => `${t(`walk.${d}`)}: ${what}`).join(sep));

/** The parts of the street where the source marks something, as read(stretch, side) gives it, null for nothing: [{o, m, sides: [[compass, values]]}], with the metres of both sides added up.
    A part here has the same marks from end to end, so that a long street says at which block each is. */
function marked(p, rows, app, read) {
  const marks = s => SIDES.map(d => read(s, d)); if (!rows.some(s => s.street_name === p.street_name && marks(s).some(Boolean))) return [];
  const { parts } = whole(p, rows, app, marks);
  const turn = (a, b) => { const n = Math.abs(POINTS.indexOf(a) - POINTS.indexOf(b)); return Math.min(n, 8 - n); };
  return parts.filter(o => !o.foot && o.sides).map(o => {
    const found = o.sides.map(() => new Set()), metres = {}; let m = 0;
    for (const s of o.on) for (const d of SIDES) {
      // stretches of one part can be drawn in opposite directions, so a side is known by where it lies
      const kinds = read(s.p, d), [a, b] = o.sides.map(x => turn(x[0], s.p[`${d}_side_is`])), i = a <= b ? 0 : 1;
      if (!kinds || o.sides[i][2]) continue;
      m += s.m; for (const k of kinds) { found[i].add(k); metres[k] = (metres[k] || 0) + s.m; }
    }
    return { o, m, metres, sides: o.sides.map((x, i) => [x[0], [...found[i]]]).filter(x => x[1].length) };
  }).filter(x => x.m).sort((a, b) => b.m - a.m);
}
const hindering = (s, d) => { const v = s[`survey_obstacles_${d}`]; return v && v !== 'none' ? v.split(';') : null; };
const guiding = (s, d) => { const v = Fit.guide(s, d); return v && [v]; };
/** The same as lines of the text, or none. again: the text has already named this source. */
function obstacles(l, all, town, sources, again) {
  const { t } = words(l), s = sources[TOWNS[town].source]; if (!all.length) return [];
  return [
    t(again ? 'ask-town.marked_again' : 'ask-town.marked', { source: s[l === 'el' ? 'title_el' : 'title'], year: TOWNS[town].surveyed, n: Math.round(all.reduce((sum, x) => sum + x.m, 0)) }),
    t(all.length > WORST ? 'ask-town.marked_worst' : 'ask-town.parts'),
    ...all.slice(0, WORST).map(({ o, sides }) => `- ${place(l, o)} (${Math.round(o.m)} ${l === 'el' ? 'μ.' : 'm'}): ${bySide(t, sides.map(([d, kinds]) => [d, kinds.map(k => t(`way.${k}.${town}`)).join(', ')]))}`), '',
  ];
}
/** Where the guide path for blind people is missing or stops, as lines of the text. Nothing where it does neither. */
function guides(l, all, town, sources, again) {
  const { t } = words(l), unit = l === 'el' ? 'μ.' : 'm', s = sources[TOWNS[town].source], lacks = all.filter(x => x.sides.some(([, [v]]) => v !== 'whole')); if (!lacks.length) return [];
  const sum = v => Math.round(all.reduce((n, x) => n + (x.metres[v] || 0), 0)), weight = x => x.m - (x.metres.whole || 0), worst = lacks.sort((a, b) => weight(b) - weight(a));
  return [
    t(again ? 'ask-town.guide_again' : 'ask-town.guide', { source: s[l === 'el' ? 'title_el' : 'title'], year: TOWNS[town].surveyed }),
    ...[['none', 'ask-town.guide_none'], ['part', 'ask-town.guide_part'], ['whole', 'ask-town.guide_whole']].filter(([v]) => sum(v)).map(([v, key]) => `- ${t(key, { n: sum(v) })}`), '',
    t(worst.length > WORST ? 'ask-town.guide_worst' : 'ask-town.parts'),
    ...worst.slice(0, WORST).map(({ o, sides }) => `- ${place(l, o)} (${Math.round(o.m)} ${unit}): ${bySide(t, sides.map(([d, v]) => [d, v.map(k => t(`way.guide_${k}.${town}`)).join(', ')]))}`), '',
  ];
}
/** The same where the source marks exact places: every kind of each stretch, with its distance from the street that is named first. */
function exact(l, spots, town) {
  const { t } = words(l); if (!spots?.on.length) return [];
  const where = ({ p, start: o }) => `${o.street ? place(l, { from: o.street, to: o.other }) : `${t('ask-town.part')}, ${t('ask-town.spots_end', { end: t(`way.end.${o.point}.${town}`) })}`} (${Math.round(p.length_m)} ${l === 'el' ? 'μ.' : 'm'})`;
  return [
    t('ask-town.spots', { source: t(`way.source.${town}`), all: spots.all.map(x => Spots.name(x, town, t)).join(', ') }),
    t(spots.on.length > WORST ? 'ask-town.spots_worst' : 'ask-town.spots_where'),
    ...spots.on.slice(0, WORST).map(o => `- ${where(o)}. ${o.sides.map(([d, marks]) => `${t(`walk.${d}`)}: ${marks.map(x => `${Spots.name(x, town, t)} (${Spots.span(x.at, t, town)})`).join(', ')}`).join('. ')}`), '',
  ].map(x => x.replace(/\.\./g, '.')); // a Greek metre has a full stop of its own
}
/** What a source with "state" says about the sidewalks beside their widths: the parts where one is not good or vehicles stood illegally, the worst first. */
function noted(p, rows, app) {
  if (!TOWNS[p.settlement].state) return null;
  const bad = c => c && c !== 'good', all = whole(p, rows, app, s => s.id).parts.filter(o => !o.foot).map(o => {
    const s = o.on[0].p, sides = ['narrower', 'wider', ...SIDES].map(d => ({ d, at: s[`${d}_side_is`], c: s[`survey_sidewalk_${d}_condition`], trees: s[`survey_trees_${d}`] || 0, parked: s[`survey_illegal_parking_${d}`] || 0 })).filter(x => x.c || x.trees || x.parked);
    return { o, sides, rank: ['poor', 'worn'].map(c => sides.filter(x => x.c === c).length * o.m).reduce((a, b) => a + b), parked: sides.reduce((n, x) => n + x.parked, 0), bad: sides.filter(x => bad(x.c)).length * o.m };
  });
  const worst = all.filter(x => x.bad || x.parked).sort((a, b) => b.rank - a.rank || b.parked - a.parked || b.bad - a.bad); if (!worst.length) return null;
  const sides = all.flatMap(x => x.sides.map(s => ({ ...s, m: x.o.m }))), sum = (f, on = sides) => Math.round(on.reduce((n, s) => n + f(s), 0));
  return { worst, metres: ['poor', 'worn', 'fair', 'good_obstacles'].map(c => [c, sum(s => s.m, sides.filter(s => s.c === c))]).filter(x => x[1]), parked: sum(s => s.parked), trees: sum(s => s.trees) };
}
/** The same as lines of the text, or none. */
function state(l, found, town) {
  if (!found) return [];
  const { t } = words(l), unit = l === 'el' ? 'μ.' : 'm', counted = TOWNS[town].state === 'counted', { worst, metres, parked, trees } = found;
  const said = x => [x.c && t(`condition.${x.c}`), x.trees && t('state.trees', { n: x.trees }), x.parked && t('state.parked', { n: x.parked })].filter(Boolean).join(', ');
  return [
    t(counted ? 'ask-town.state_counted' : 'ask-town.state_rated'),
    ...metres.map(([c, n]) => `- ${t(`condition.${c}`)}: ${n} ${unit}`), ...(parked ? [`- ${t('ask-town.state_parked', { n: parked })}`] : []), ...(trees ? [`- ${t('state.trees', { n: trees })}`] : []), '',
    t(worst.length <= WORST ? 'ask-town.parts' : counted ? 'ask-town.state_worst' : 'ask-town.state_worst_rated'),
    ...worst.slice(0, WORST).map(({ o, sides }) => `- ${place(l, o)} (${Math.round(o.m)} ${unit}): ${sides.map(x => `${x.at ? t(`walk.${x.at}`) : t(x.d === 'wider' ? 'ask-town.wider' : 'ask-town.narrower')}: ${said(x)}`).join('. ')}`), '',
  ];
}
/** Where a part of the street is. */
function place(l, { from: a, to: b }) {
  const { t } = words(l);
  if (a && a === b) return t('ask-town.at', { a });
  return a && b ? t('ask-town.between_streets', { a, b }) : a || b ? t('ask-town.near', { a: a || b }) : t('ask-town.part');
}

function letter(l, { p, part, parts, hinders, paths, spots, told, sources, url, tight, pressed, promise }) {
  const { t, width } = words(l), bad = c => c && tight(c), unit = l === 'el' ? 'μ.' : 'm';
  const sum = test => Math.round(parts.reduce((s, o) => s + (o.pair || (o.sides || []).filter(x => !x[2]).map(x => x[1])).filter(test).length * o.m, 0));
  const town = t('area.' + p.settlement), street = p.street_name;
  const said = o => (o.pair ? o.pair.map(width) : [bySide(t, o.sides.filter(x => !x[2] && bad(x[1])).map(([d, c]) => [d, width(c)]), ', ')]).join(', ');
  const weight = o => o.m * classes(o).filter(bad).length, worst = parts.filter(weight).sort((a, b) => weight(b) - weight(a));
  const surveyed = parts.some(o => o.on.some(s => !unknown(s.p) && !SIDES.some(d => s.p[`existing_sidewalk_${d}_min_m`] != null))); // then origin() names the survey
  const path = guides(l, paths, p.settlement, sources, surveyed);
  const totals = [[sum(c => c === 'none'), 'ask-town.missing'], [sum(c => c !== 'none' && bad(c)), 'ask-town.thin'], [sum(c => !c), 'ask-town.unread']];
  const body = [
    t('ask-town.hello'), '',
    t('ask-town.about', { street, town: town + (part ? `, ${t('ask-town.district')} ${t(`part.${p.settlement}.${part}`)}` : '') }),
    ...totals.filter(([n]) => n).map(([n, key]) => `- ${t(key, { n })}`), '',
    t(worst.length > WORST ? 'ask-town.worst' : 'ask-town.parts'),
    ...worst.slice(0, WORST).map(o => `- ${place(l, o)} (${Math.round(o.m)} ${unit}): ${said(o)}`), '',
    ...(pressed[l] ? [pressed[l], ''] : []),
    ...origin(l, parts.flatMap(o => o.on.map(s => s.p)).filter(o => !unknown(o)), p.settlement, sources), '',
    ...obstacles(l, hinders, p.settlement, sources, surveyed), ...exact(l, spots, p.settlement),
    ...path,
    ...state(l, told, p.settlement),
    ...(promise ? [promise[l], ''] : []),
    t('ask-town.map', { url }), '',
    t('ask-town.ask'), ...(path.length ? [t('ask-town.ask_guide')] : []), '', t('ask-town.bye'),
  ];
  return { subject: t('ask-town.subject', { street, town }), body: body.join('\n').replace(/\n{3,}/g, '\n\n') };
}
/** The text for a street of which no missing or narrow sidewalk is known, but not every width either, or something that hinders a wheelchair, or a guide path that is missing or stops. */
function doubt(l, { p, part, parts, hinders, paths, spots, told, sources, planned, url, pressed }) {
  const { t } = words(l), town = t('area.' + p.settlement), street = p.street_name, sum = all => Math.round(all.reduce((s, o) => s + o.m, 0)), walked = parts.filter(o => !o.foot);
  const hinder = obstacles(l, hinders, p.settlement, sources), exactly = exact(l, spots, p.settlement), s = sources[TOWNS[p.settlement].source], more = state(l, told, p.settlement), path = guides(l, paths, p.settlement, sources, hinder.length > 0), source = () => t('ask-town.marked_source', { source: `${s[l === 'el' ? 'title_el' : 'title']}, ${s.url}` });
  const metres = w => w.toFixed(1).replace('.', l === 'el' ? ',' : '.');
  const body = [
    t('ask-town.hello'), '',
    t('ask-town.about_unknown', { street, town: town + (part ? `, ${t('ask-town.district')} ${t(`part.${p.settlement}.${part}`)}` : '') }), '',
    t('ask-town.trouble'), '',
    ...(hinder.length ? [...hinder.slice(0, -1), source(), ''] : exactly),
    ...(more.length ? [...more.slice(0, -1), source(), ''] : []),
    ...(path.length ? [...path.slice(0, -1), ...(hinder.length ? [] : [source()]), ''] : []),
    ...(!walked.some(unread) ? [] : [walked.some(o => classes(o).length) ? t('ask-town.blank_part', { n: sum(walked.filter(unread)), all: sum(walked) }) : t('ask-town.blank_all', { n: sum(walked) })]),
    ...(sum(parts) > sum(walked) ? [t('ask-town.on_foot', { n: sum(parts.filter(o => o.foot)) })] : []),
    ...(planned ? [t('ask-town.plan', { w: [...new Set([planned.least, planned.most].map(metres))].join('–') }), t('ask-town.plan_source', { source: `${planned.source[l === 'el' ? 'title_el' : 'title']}, ${planned.source.url}` })] : []), '',
    ...(pressed[l] ? [pressed[l], ''] : []),
    t('ask-town.map', { url }), '',
    ...(more.length || hinder.length || exactly.length || !path.length || walked.some(unread) ? [t(more.length ? 'ask-town.ask_state' : hinder.length || exactly.length ? 'ask-town.ask_marked' : 'ask-town.ask_unknown')] : []),
    ...(path.length ? [t('ask-town.ask_guide')] : []), '', t('ask-town.bye'),
  ];
  return { subject: t('ask-town.subject', { street, town }), body: body.join('\n').replace(/\n{3,}/g, '\n\n') };
}
/** What the plan gives the whole street: {least, most, source}, only where the town has planned widths and none of today, and null where the plan gives this street none. */
function fromPlan(p, rows, onFoot, documents) {
  const at = TOWNS[p.settlement]; if (!at.views.includes('plan') || at.views.includes('walk') || at.property_lines) return null;
  const w = plan(p, rows, onFoot).parts.flatMap(o => o.plan || []), source = documents[at.source];
  return w.length && source ? { least: Math.min(...w), most: Math.max(...w), source } : null;
}
/** A stretch without any width says nothing about where the widths come from. */
const unknown = p => p.survey_sidewalk_narrower_m == null && !SIDES.some(d => [`existing_sidewalk_${d}_min_m`, `survey_sidewalk_${d}_class_m`, `survey_sidewalk_${d}_min_m`, `outline_sidewalk_${d}_width_m`, `basemap_sidewalk_${d}_m`].some(k => p[k] != null));

export default {
  async street(box, app) {
    const { street: p, part, rows, get, tight, T, esc } = app, { parts } = whole(p, rows, app);
    const known = parts.some(o => classes(o).some(tight));
    const gaps = parts.some(unread), hinders = marked(p, rows, app, hindering), paths = marked(p, rows, app, guiding), told = noted(p, rows, app), spots = self.Spots?.street(parts.flatMap(o => o.on.map(s => s.p)), rows);
    if (!known && !gaps && !hinders.length && !told && !spots?.on.length && !paths.some(x => x.sides.some(([, v]) => v[0] !== 'whole'))) { box.innerHTML = `<div class="un">${T('ask-town.nothing')}</div>`; return; }
    const { sources, undated } = await get('published_widths.json'), letters = known ? letter : doubt;
    // the feature names its towns, so only these are asked for a file
    const promise = TOWNS[p.settlement].only?.includes('promised') && (await get(`${TOWNS[p.settlement].file}-promised.json`)).streets.find(s => s.name === p.street_name)?.letter;
    const about = { p, promise, part, parts, hinders, paths, spots, told, tight, sources, planned: known ? null : fromPlan(p, rows, app.onFoot, { ...sources, ...undated }), url: Share.link(p, part), pressed: { el: await self.CantPass?.said(p, 'el'), en: await self.CantPass?.said(p, 'en') } }, { subject, body } = letters('el', about);
    const to = (await get('letter-to.json').catch(() => ({})))[p.settlement] || {}, where = to.email ? 'ask-town.to' : to.page ? 'ask-town.page' : 'ask-town.no_address'; // the letter is of use without it too
    box.innerHTML = `<p>${T('ask-town.intro')}${known ? '' : ` ${T(gaps ? 'ask-town.own_words' : 'ask-town.own_words_marked')}`}</p><p id="ask-to" style="overflow-wrap:anywhere">${T(where, { email: `<b>${esc(to.email)}</b>`, url: esc(to.page), day: esc(to.seen?.split('-').reverse().join('/')) })}</p><textarea id="ask-body" lang="el" rows="12" aria-label="${T('ask-town.body_label')}">${esc(body)}</textarea>
      <div class="b" style="margin-top:12px"><button id="ask-copy">${T('ask-town.copy')}</button>${where === 'ask-town.page' ? '' : `<a class="bt" id="ask-mail" href="mailto:">${T('ask-town.mail')}</a>`}</div><p id="ask-msg" class="s" role="status"></p><div id="ask-more" style="margin-top:12px" hidden><p>${T('ask-town.more')}</p><button id="ask-neighbour">${T('ask-town.neighbour')}</button><p class="s" role="status"></p></div>
      ${document.documentElement.lang === 'en' ? `<details><summary>${T('ask-town.in_english')}</summary><p id="ask-english" class="s" style="white-space:pre-line;overflow-wrap:anywhere">${esc(letters('en', about).body)}</p></details>` : ''}
      <p class="s">${T('ask-town.private')}</p>`;
    const at = id => box.querySelector(id), text = at('#ask-body'), say = key => (at('#ask-msg').textContent = T(key)), more = () => (at('#ask-more').hidden = !self.CantPass);
    at('#ask-neighbour').onclick = () => self.CantPass.invite(p, at('#ask-more').lastElementChild, 'write', 'ask-town.message');
    at('#ask-copy').onclick = async () => {
      try { await navigator.clipboard.writeText(text.value); say('ask-town.copied'); } catch { text.focus(); text.select(); say('ask-town.by_hand'); }
      more();
    };
    // what the visitor changed goes along
    if (at('#ask-mail')) at('#ask-mail').onclick = e => { e.currentTarget.href = `mailto:${to.email || ''}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text.value.replace(/\n/g, '\r\n'))}`; more(); };
  },
};
