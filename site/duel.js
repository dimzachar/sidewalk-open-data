/* The page /duel: "My street is worse than yours". Two streets meet, and the one with the worse sidewalks wins the crown. scripts/build_duel.py makes the page, the small pages behind
   its links and their pictures. The widths are those of the files in homes/, which scripts/build_homes.py describes.
   - Everything is worked out here. The link holds the streets, so nothing is stored: #mine= is the visitor's own street, #a= the one that a friend sent, and #a=&b= is a game.
   - Two streets meet only when their widths mean the same, see fair(). Unknown is never taken for narrow, and a street that is mostly unknown does not play.
   - A street is what features/whole-street.js calls one: pieces of one name that lie close together, without the middle of a divided road.
   tests/test_duel.py works the results out again from the data. */
import { whole } from './features/whole-street.js';

const { towns, text, levels } = JSON.parse(document.getElementById('known').textContent);
const MARGIN = 5, TENTH = 0.1; // points that are no difference, as on /homes and /compare, and the part of the longer one by which metres must differ
const HALF = 0.5, SURE = 100; // the share and the metres of a street's sides that must be measured
const LIMITS = [1.5, 1.0], OPEN = 0.01; // as in homes.js: limits for "narrow" when two towns meet, and how much a class may leave open at one
const MISSING = 0; // the limit when only missing sidewalks count
const FOUND = 300, HERE = 1.5; // metres: how far the street may have moved from where a link says it is, and how near its own middle must be to be sure of it

const lang = () => document.documentElement.lang, num = (v, d) => { const s = d == null ? String(v) : v.toFixed(d); return lang() === 'el' ? s.replace('.', ',') : s; };
const W = (key, v = {}) => text[key][lang()].replace(/\{(\w+)\}/g, (_, k) => v[k]);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt()};`);
const width = w => num(w, Number.isInteger(w * 10) ? 1 : 2);

const files = {};
const get = name => (files[name] ||= fetch('/' + name).then(r => { if (!r.ok) throw Error(name); return r.json(); }).catch(e => { delete files[name]; throw e; }));

// ---- the streets
const ready = {};
/** A town, with its rows as whole-street.js reads them. */
const load = town => (ready[town] ||= Promise.all([get(`homes/${town}.json`), towns[town].names ? get(towns[town].names) : {}]).then(([t, names]) => ({
  ...t, town, rows: t.rows.map(([id, name, part, long, left, right, foot, at]) => ({ id, street_name: names[id] ?? t.names[name], part, length_m: long, sides: [left, right], foot, xy: Pick.line(at) })),
})).catch(e => { delete ready[town]; throw e; }));

const middle = xy => { const [a, b] = xy.length > 2 ? [xy[(xy.length - 1) >> 1], xy[((xy.length - 1) >> 1) + 1]] : xy; return [0, 1].map(i => +((a[i] + b[i]) / 2).toFixed(5)); };
/** Halfway along a line, which is where the card of a street on the map says that it is (Summary.middle). */
const halfway = xy => {
  const long = xy.slice(1).map((c, i) => Find.away(c, [xy[i]])); let left = long.reduce((s, m) => s + m, 0) / 2, i = 0;
  while (i < long.length - 1 && left > long[i]) left -= long[i++];
  const k = long[i] ? left / long[i] : 0; return [0, 1].map(j => xy[i][j] + k * (xy[i + 1][j] - xy[i][j]));
};
const tools = t => ({ onFoot: p => p.foot, sides: p => p.sides.map(w => (!w ? null : t.widths[w][0] === 'none' ? 'none' : String(w))) });

/** All streets of a town that share a name, the longest first. Each is {t, town, name, part, parts, rows, long, at}. */
function streets(t, name) {
  const all = t.rows.filter(p => p.street_name === name), left = new Set(all), out = [];
  for (const p of all) if (left.has(p)) {
    const { parts } = whole(p, all, tools(t)), rows = parts.flatMap(o => o.on.map(s => s.p));
    for (const r of rows) left.delete(r);
    const longest = rows.reduce((a, b) => (b.length_m > a.length_m ? b : a)), one = rows.every(r => r.part === rows[0].part); // a street in several districts is of the whole town
    out.push({ t, town: t.town, name, part: one ? rows[0].part : 0, parts, rows, long: rows.reduce((s, r) => s + r.length_m, 0), at: middle(longest.xy) });
  }
  return out.sort((a, b) => b.long - a.long);
}
const code = o => [o.town, o.at[1], o.at[0]].join();
/** The street that a link means, or null. */
async function read(said) {
  const [town, lat, lon] = (said || '').split(','), at = [+lon, +lat];
  if (!towns[town] || !lat || !at.every(Number.isFinite)) return null;
  if (!towns[town].how) return { town, unmeasured: true };
  const t = await load(town); let best = null, d = FOUND, sure = HERE;
  for (const p of t.rows) if (p.street_name && Math.abs(p.xy[0][1] - at[1]) < 0.05) { const m = Find.away(at, p.xy); if (m < d) (best = p), (d = m); }
  // where another street crosses at that very point, the one whose middle it is was meant
  for (const p of t.rows) if (p.street_name && Math.abs(p.xy[0][1] - at[1]) < 0.05 && Find.away(at, p.xy) < HERE) for (const c of [middle(p.xy), halfway(p.xy)]) { const m = Find.away(at, [c]); if (m < sure) (best = p), (sure = m); }
  return best && streets(t, best.street_name).find(o => o.rows.includes(best));
}

/** Metres of a street's sides: all, read, under or up to a limit or missing (bad), missing (none), and in a class that lies across the limit (open). */
function weigh(o, limit) {
  const says = o.t.widths.map(w => Pick.judge(w, limit)), sum = { all: 0, read: 0, bad: 0, none: 0, open: 0 };
  for (const part of o.parts) for (const [, c, mid] of part.sides || []) {
    if (mid) continue;
    const say = c === 'none' ? 'none' : c && says[+c];
    sum.all += part.m;
    if (!c) continue;
    sum.read += part.m;
    if (say === 'none') sum.none += part.m;
    if (say === 'none' || (limit !== MISSING && say === 'narrow')) sum.bad += part.m;
    if (say === 'open') sum.open += part.m;
  }
  return { ...sum, share: (100 * sum.bad) / sum.read, gone: (100 * sum.none) / sum.read };
}
/** Why a street cannot play at all, as the key of a text, or null. */
function barred(o) {
  if (o.unmeasured) return 'unmeasured';
  const s = weigh(o, o.t.limit);
  if (!s.all) return 'foot';
  return s.read < SURE || s.read < HALF * s.all ? 'few' : null;
}
/** Whether two streets can meet: {limit}, or {why}, the reasons as [key, street]. */
function fair(a, b) {
  if (a.town === b.town) return { limit: a.t.limit };
  const two = [a, b], of = (key, is) => two.filter(o => is(o.t)).map(o => [key, o]);
  const why = [...of('own', t => t.own), ...of('drawing', t => t.how === 'drawing')];
  if (!why.length && a.t.marks !== b.t.marks) why.push(...of('marks', t => !t.marks));
  if (why.length) return { why };
  const limits = [...(a.t.limit === b.t.limit ? [a.t.limit] : []), ...LIMITS];
  return { limit: limits.find(l => two.every(o => { const s = weigh(o, l); return s.open < OPEN * s.read; })) ?? MISSING };
}
/** A game: {why}, or {limit, sums, rounds, winner}. winner is 0, 1, "draw" or "fine", when neither street has a bad sidewalk. */
function play(a, b) {
  const { why, limit } = fair(a, b);
  if (why) return { why };
  const sums = [a, b].map(o => weigh(o, limit)), rounds = [], marks = a.t.marks && b.t.marks;
  const round = (key, figures, even) => { const [x, y] = figures, won = even(x, y) ? null : x > y ? 0 : 1; rounds.push({ key, figures, won }); return won; };
  if (sums.every(s => !s.bad)) return { limit, sums, rounds, winner: 'fine' };
  const near = (x, y) => Math.abs(x - y) <= MARGIN;
  const winner = (limit !== MISSING ? round('bad', sums.map(s => s.share), near) : null) ?? (marks ? round('none', sums.map(s => s.gone), near) : null)
    ?? round(limit === MISSING ? 'long_none' : 'long', sums.map(s => s.bad), (x, y) => Math.abs(x - y) <= TENTH * Math.max(x, y));
  return { limit, sums, rounds, winner: winner ?? 'draw' };
}

// ---- the words and the drawing
const called = o => (lang() === 'el' ? o.name : latin(o.name)), named = o => esc(called(o));
/** The names of two streets, with their towns when they are alike. */
const apart = two => two.map(o => (called(two[0]) === called(two[1]) && two[0].town !== two[1].town ? `${named(o)} (${esc(city(o))})` : named(o)));
const city = o => towns[o.town].name[lang()], place = o => esc(city(o) + (o.part && towns[o.town].parts ? ', ' + towns[o.town].parts[o.part][lang()] : ''));
const percent = v => (v > 0 && v < 1 ? '<1%' : `${Math.round(v)}%`), metres = m => W('m', { m: Math.round(m) });
const reach = all => ['up_to', 'usually'].find(r => all.some(o => o.t.reach === r)) || 'under';
const words = (all, limit) => W(`${all.every(o => o.t.marks) ? 'bad' : 'only'}.${reach(all)}`, { w: width(limit) });
const CROWN = '<svg class="crown" viewBox="0 0 44 30" aria-hidden="true"><path d="M2 4 12 15 22 1 32 15 42 4 38 24H6ZM6 26H38V30H6Z"/></svg>';

/** The street from above, with a line for each sidewalk. */
function chart(o, limit) {
  const WIDE = 340, HIGH = 170, EDGE = 14, says = o.t.widths.map(w => Pick.judge(w, limit)), k = Math.cos((o.at[1] * Math.PI) / 180), all = o.rows.flatMap(r => r.xy.map(c => [c[0] * k, -c[1]]));
  const [x, y] = [0, 1].map(i => { const v = all.map(c => c[i]); return [Math.min(...v), Math.max(...v)]; });
  const m = Math.min((WIDE - 2 * EDGE) / (x[1] - x[0] || 1e-9), (HIGH - 2 * EDGE) / (y[1] - y[0] || 1e-9)), at = c => [(c[0] * k - (x[0] + x[1]) / 2) * m + WIDE / 2, (-c[1] - (y[0] + y[1]) / 2) * m + HIGH / 2];
  const beside = (line, off) => 'M' + line.map((c, i) => { const [a, b] = [line[Math.max(0, i - 1)], line[Math.min(line.length - 1, i + 1)]], dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1; return `${(c[0] - (dy / n) * off).toFixed(1)} ${(c[1] + (dx / n) * off).toFixed(1)}`; }).join('L');
  const by = { ped: '', unknown: '', w3: '', w1: '', w0: '' };
  for (const r of o.rows) {
    const line = r.xy.map(at);
    if (r.foot) by.ped += beside(line, 0);
    else r.sides.forEach((w, i) => (by[{ none: 'w0', narrow: 'w1', wide: 'w3' }[says[w]] || 'unknown'] += beside(line, i ? 4 : -4))); // y grows downwards, so the left side is on the minus side
  }
  return `<svg class="chart" viewBox="0 0 ${WIDE} ${HIGH}" role="img" aria-label="${esc(W('map', { name: called(o) }))}">${Object.entries(by).filter(([, d]) => d).map(([c, d]) => `<path d="${d}" stroke="var(--${c})" stroke-width="5"/>`).join('')}</svg>`;
}
function card(o, limit = o.t.limit, crown = null) {
  const s = weigh(o, limit), unread = Math.round(100 * (1 - s.read / s.all));
  const say = limit === MISSING ? '' : `<b class="figure">${percent(s.share)}</b><p>${W('of', { w: words([o], limit) })}</p>`;
  return `<section class="card">${crown === null ? '' : CROWN.replace('"crown"', crown ? '"crown"' : '"crown no"')}<h2>${named(o)}<span class="s">${place(o)}</span></h2>${say}${chart(o, limit === MISSING ? o.t.limit : limit)}
    <p class="s">${W('length', { m: Math.round(o.long) })}${unread ? `<br>${W('unread', { n: unread })}` : ''}</p></section>`;
}
const key = () => `<p class="s key">${[['w0', 'none'], ['w1', 'narrow'], ['w3', 'wide'], ['unknown', 'unknown']].map(([c, k]) => `<span><i style="background:var(--${c})"></i>${W(`key.${k}`)}</span>`).join('')}</p>`;
const reason = ([k, o]) => `<p>${k === 'own' ? `${esc(city(o))}: ${esc(o.t.own[lang()])}` : W(`why.${k}`, { town: esc(city(o)), name: o.name ? named(o) : '' })}</p>`;
const sources = all => `<details class="fold"><summary><h2>${W('sources')}</h2></summary><div>${[...new Map(all.map(({ t }) => [t.town, `<p><b>${esc(towns[t.town].name[lang()])}</b>, ${/^\d{4}/.test(t.year || '') ? t.year.slice(0, 4) : W('undated')}: ${t.sources.map(s => `<a href="${esc(s.url)}">${esc(lang() === 'el' ? s.title_el || s.title : s.title)}</a>`).join(', ')}. <span class="s">${esc(t.credit[lang()])}</span></p>`])).values()].join('')}</div></details>`;

// ---- the links
/** Which preview fits a street: the first of the levels in build_duel.py that is true of it. The figure counts as on the card, with the limit of its own town. */
function level(o) {
  const s = weigh(o, o.t.limit), sure = Math.floor(s.share + 1e-9);
  return s.gone >= levels.none ? 'none' : levels.shares.find(n => sure >= n) ?? 'any';
}
const dare = o => ({
  url: `${location.origin}/duel/${o.town}-${level(o)}?a=${code(o)}`,
  text: W(weigh(o, o.t.limit).share >= levels.shares.at(-1) ? 'text.high' : 'text.low', { name: called(o), town: city(o), n: percent(weigh(o, o.t.limit).share), w: words([o], o.t.limit) }),
});
function outcome(a, b, { winner }) {
  const [x, y] = winner === 1 ? [b, a] : [a, b];
  return { url: `${location.origin}/duel/result?a=${code(a)}&b=${code(b)}`, text: W(winner === 'draw' ? 'text.draw' : 'text.won', { name: called(x), town: city(x), other: called(y), town2: city(y) }) };
}

// ---- the page
const tool = document.createElement('div'), $ = q => tool.querySelector(q), names = Pick.names(get, towns);
tool.innerHTML = '<div class="say" role="status"></div><div class="out"></div><div class="pick"></div><div class="more"></div>';
const now = { mine: null, a: null, b: null }; // the streets, see the start
let turn = 0, tried = null; // tried: a street that was picked and cannot play

const address = () => '#' + ['mine', 'a', 'b'].filter(k => now[k]).map(k => `${k}=${code(now[k])}`).join('&');
function keep() {
  const to = now.mine || now.a ? address() : '';
  if (location.hash !== to) history.replaceState(null, '', location.pathname + to);
  const other = document.querySelector('a#lang'); // the Greek edition is a page of its own
  if (other) other.href = other.pathname + to;
}
/** A button that hands a link to the visitor's own apps, or copies it where the browser cannot. */
function sender(id, { text, url }) {
  $(`#${id}`).onclick = async () => {
    const line = $('.sent'); line.textContent = '';
    if (navigator.share) { try { return await navigator.share({ text, url }); } catch (e) { if (e.name === 'AbortError') return; } }
    try { await navigator.clipboard.writeText(`${text}\n${url}`); line.textContent = W('copied'); } catch {
      line.innerHTML = `<label>${W('by_hand')} <input class="hand" readonly value="${esc(url)}"></label>`; line.querySelector('input').select();
    }
  };
}
const buttons = list => `<div class="do">${list.map(([id, label], i) => `<button id="${id}"${i ? '' : ' class="main"'}>${label}</button>`).join('')}</div><p class="s sent" role="status"></p>`;

/** For a name that several streets of a town have: which one this is, and a way to the next. */
function twins(o, k) {
  const all = streets(o.t, o.name).filter(x => !barred(x)), i = all.findIndex(x => x.rows.includes(o.rows[0]));
  if (all.length < 2) return;
  const { parts } = whole(o.rows[0], o.t.rows, tools(o.t)), from = parts.map(p => p.from).find(Boolean), to = parts.map(p => p.to).findLast(Boolean), spell = s => (lang() === 'el' ? s : latin(s));
  $('.twins').innerHTML = `${from && to && from !== to ? `${esc(W('between', { a: spell(from), b: spell(to) }))} ` : ''}<button class="again s">${W('again', { n: all.length, name: named(o) })}</button>`;
  $('.again').onclick = () => { now[k] = all[(i + 1) % all.length]; tried = null; show(); $('.again')?.focus(); };
}

function show() {
  turn++;
  const { mine, a, b } = now, first = mine || a, say = $('.say'), out = $('.out'), more = $('.more'); say.innerHTML = out.innerHTML = more.innerHTML = '';
  document.querySelectorAll('main').forEach(e => e.classList.toggle('playing', !!first));
  keep();
  if (tried) say.innerHTML = reason(tried);
  else if (mine) say.innerHTML = `<p class="big">${W('ready')}</p>`;
  else if (a && !b) say.innerHTML = `<p class="big">${W('dared')}</p>`;
  if (first && !b) {
    out.innerHTML = card(first) + (mine ? `<p class="s twins"></p>${buttons([['send', W('send')]])}` : '') + key();
    if (mine) { twins(mine, 'mine'); sender('send', dare(mine)); }
    more.innerHTML = sources([first]);
  } else if (b) result(a, b);
  const box = Pick.box({
    id: 'street', label: W(mine || b ? 'other' : 'yours'), name: W('yours'), W, lang, towns, names, areas: false, near: () => first?.town ?? null, where: place, shown: () => '',
    async choose(o) {
      const mineNow = turn, got = await pick(o);
      if (mineNow !== turn) return;
      const why = barred(got); tried = why && [why, got];
      if (!why) now[now.a ? 'b' : 'mine'] = got;
      show(); tool.scrollIntoView({ block: 'start' });
    },
  });
  // whoever is challenged picks first and reads later
  $('.pick').replaceChildren(box.box); if (a && !b) $('.say').after($('.pick')); else $('.out').after($('.pick'));
}
async function pick(o) {
  if (!towns[o.town].how) return { town: o.town, unmeasured: true };
  const t = await load(o.town), all = streets(t, o.street);
  const here = +o.part ? all.filter(x => x.rows.some(r => r.part === +o.part)) : all; // the longest one that can play
  return here.find(x => !barred(x)) || here[0] || all[0];
}

function result(a, b) {
  const say = $('.say'), out = $('.out'), more = $('.more');
  if (a.rows.includes(b.rows[0])) { say.innerHTML = `<p class="big">${W('same')}</p>`; return; }
  const g = play(a, b);
  if (g.why) {
    say.innerHTML = `<p class="big">${W('cannot')}</p>${g.why.map(reason).join('')}<p>${W('cannot.then')}</p>`;
    out.innerHTML = `<div class="ring">${card(b)}</div>${buttons([['next', W('next', { name: named(b) })]])}`;
    sender('next', dare(b)); more.innerHTML = sources([a, b]); return;
  }
  const { winner, limit, rounds } = g, best = [a, b][winner], both = apart([a, b]), cell = (r, i) => (r.key.startsWith('long') ? metres(r.figures[i]) : percent(r.figures[i]));
  if (!tried) say.innerHTML = `<p class="big">${winner === 'fine' ? W('fine') : winner === 'draw' ? W('draw') : W('wins', { name: both[winner] })}</p>`;
  const lines = rounds.map((r, n) => `<tr><th scope="row">${W(`round.${r.key}`)}<span class="s">${r.won !== null ? W('decides') : n < rounds.length - 1 ? W('even') : ''}</span></th>${[0, 1].map(i => `<td${r.won === i ? ' class="won"' : ''}>${cell(r, i)}</td>`).join('')}</tr>`).join('');
  const table = rounds.length > 1 || (lines && limit === MISSING) ? `<table class="rounds"><thead><tr><td></td>${both.map(n => `<th scope="col">${n}</th>`).join('')}</tr></thead><tbody>${lines}</tbody></table>` : ''; // one round alone says what the cards say
  const go = winner === 'fine' ? [['next', W('next', { name: named(b) })]] : [['next', W('next', { name: named(best || b) })], ['result', W('result')]];
  out.innerHTML = `<div class="ring two">${[a, b].map((o, i) => card(o, limit, winner === i || winner === 'draw')).join('')}</div>${limit === MISSING ? `<p class="s">${W('only_missing')}</p>` : ''}
    ${buttons(go)}<p class="s twins"></p>${table}${key()}${winner === 'fine' ? '' : act(best || a)}`;
  sender('next', dare(best || b)); if (winner !== 'fine') sender('result', outcome(a, b, g));
  twins(b, 'b'); more.innerHTML = sources([a, b]);
}
/** The way to the text for the municipality: the card of the worst stretch on the map. */
function act(o) {
  const says = o.t.widths.map(w => Pick.judge(w, o.t.limit)), bad = r => (r.foot ? 0 : r.sides.filter(w => ['none', 'narrow'].includes(says[w])).length * r.length_m), r = o.rows.reduce((x, y) => (bad(y) > bad(x) ? y : x));
  const to = `${lang() === 'el' ? '/el' : '/'}#${o.town}${r.part ? `-${r.part}` : ''}/${encodeURIComponent(r.id)}/${middle(r.xy).reverse().join()}/write`;
  return `<section class="act"><h2>${W('act')}</h2><p>${W('act.text', { name: named(o) })}</p><a href="${esc(to)}">${W('act.link')}</a></section>`;
}

async function follow() {
  const q = new URLSearchParams(location.hash.slice(1));
  if (q.size && location.hash === address()) return;
  const mine = ++turn; $('.say').textContent = q.size ? W('loading') : '';
  try {
    const got = await Promise.all(['mine', 'a', 'b'].map(k => read(q.get(k))));
    if (mine !== turn) return;
    tried = null; const no = got.find(o => o && barred(o)); if (no) tried = [barred(no), no];
    [now.mine, now.a, now.b] = got.map(o => (o && !barred(o) ? o : null));
    if (now.mine) now.a = now.b = null;
    if (now.b && !now.a) (now.a = now.b), (now.b = null);
    show();
  } catch (e) { $('.say').textContent = W('not_loaded'); console.error(e); }
}
function build() {
  document.querySelector('main:not([hidden]) .tool').append(tool); show();
}
new MutationObserver(build).observe(document.documentElement, { attributeFilter: ['lang'] });
addEventListener('hashchange', follow); document.querySelector('main:not([hidden]) .tool').append(tool); if (location.hash.length > 1) follow(); else show();
window.Duel = { read, play, barred, level, dare, weigh }; // for the tests
