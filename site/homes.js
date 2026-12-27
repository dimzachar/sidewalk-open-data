/* The page /homes: the sidewalks around two homes, side by side. scripts/build_homes.py makes the page and the files in homes/ that this reads, and says how they are laid out.
   - Everything is worked out here. What is typed and the two places never leave the browser: the address keeps them after #, and the server only sees which towns are fetched.
   - What is counted around a place is what site/features/around-here.js counts around a neighbourhood: the same circle, and a share only where enough was read.
   - Two shares stand side by side only when they mean the same, see together(). There is no overall score, and unknown is never taken for narrow.
   tests/test_homes.py works the figures out again from the data. */
const Homes = (() => {
  const RADIUS = 400, SURE = 2000, HALF = 0.5; // as in around-here.js: metres around a place, metres of street sides that must be read, and their share of all sides
  const MARGIN = 5, LIMITS = [1.5, 1.0], OPEN = 0.01; // as in scripts/build_compare.py: points that are no difference, limits for "narrow", and how much a class may leave open at a limit
  const REACH = 2000, OFF = 100, TRIES = 25; // metres: how far a school may be, how far it may lie from a street, and how many are tried
  const TOUCH = 10, LONG = 150; // metres between two flights of steps that are one place, and how long a street is before a visitor is asked where on it
  const SIDES = ['a', 'b'], KINDS = ['school', 'health'], SHOWN = 12;
  const { towns, text } = JSON.parse(document.getElementById('known').textContent);

  const lang = () => document.documentElement.lang, num = (v, d) => { const s = d == null ? String(v) : v.toFixed(d); return lang() === 'el' ? s.replace('.', ',') : s; };
  const W = (key, v = {}) => text[key][lang()].replace(/\{(\w+)\}/g, (_, k) => v[k]);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt()};`);
  const width = w => num(w, Number.isInteger(w * 10) ? 1 : 2), ten = m => Math.round(m / 10) * 10;

  const files = {};
  const get = name => (files[name] ||= fetch('/' + name).then(r => { if (!r.ok) throw Error(name); return r.json(); }).catch(e => { delete files[name]; throw e; }));

  // ---- the data of a town
  const line = (d, from = 0) => { const xy = []; for (let i = from, x = 0, y = 0; i < d.length; i += 2) (x += d[i]), (y += d[i + 1]), xy.push([x / 1e6, y / 1e6]); return xy; };
  const ready = {};
  const load = town => (ready[town] ||= Promise.all([get(`homes/${town}.json`), get(`homes/${town}-near.json`), towns[town].names ? get(towns[town].names) : {}]).then(([t, near, names]) => ({
    ...t, near, town,
    rows: t.rows.map(([id, name, part, long, left, right, foot, at]) => ({ id, name: names[id] ?? t.names[name], part, long, sides: [left, right], foot, xy: line(at) })),
    extra: [...near.paths.map(([id, kind, joins, at]) => ({ id, kind, joins: joins || undefined, footpath: true, xy: line(at) })), ...near.links.map(([id, kind, joins, at]) => ({ id, kind, joins: joins || undefined, link: true, xy: line(at) }))],
    stairs: near.stairs.map(d => line(d)),
  })).catch(e => { delete ready[town]; throw e; }));

  /** What a width says about a limit: none, narrow, wide, open when its class lies across the limit, or null where nothing is known. */
  function judge(w, limit) {
    if (!w) return null;
    const [figure, least, most] = w;
    if (figure === 'none') return 'none';
    if (figure !== 'class') return least < limit ? 'narrow' : 'wide'; // a sidewalk in metres counts by its narrowest point
    return most !== null && most <= limit ? 'narrow' : least !== null && least >= limit ? 'wide' : 'open';
  }
  const states = (t, limit) => t.widths.map(w => judge(w, limit));

  /** How much of a line lies in the circle around a point, from 0 to 1, as in around-here.js. */
  function inside(xy, [lon, lat]) {
    const east = 111320 * Math.cos((lat * Math.PI) / 180), flat = xy.map(c => [(c[0] - lon) * east, (c[1] - lat) * 110950]);
    let all = 0, within = 0;
    for (let i = 1; i < flat.length; i++) {
      const [x, y] = flat[i - 1], dx = flat[i][0] - x, dy = flat[i][1] - y, long = Math.hypot(dx, dy);
      if (!long) continue;
      const half = -(x * dx + y * dy) / long, off = half * half - (x * x + y * y - RADIUS * RADIUS);
      all += long;
      if (off > 0) within += Math.max(0, Math.min(long, half + Math.sqrt(off)) - Math.max(0, half - Math.sqrt(off)));
    }
    return all ? within / all : 0;
  }
  const near = ([lon, lat], [x, y], metres) => Math.abs(y - lat) * 110950 < metres && Math.abs(x - lon) * 111320 * Math.cos((lat * Math.PI) / 180) < metres;
  const apart = (a, b) => Find.away(a, [b]);

  /** Metres of street sides around a place: all, read, and narrow or missing. */
  function count(t, at, limit) {
    const says = states(t, limit), sum = { all: 0, read: 0, bad: 0 };
    for (const p of t.rows) {
      const long = p.foot || !near(at, p.xy[0], RADIUS + 1000) ? 0 : p.long * inside(p.xy, at);
      if (long) for (const w of p.sides) {
        sum.all += long;
        if (w) sum.read += long;
        if (says[w] === 'none' || says[w] === 'narrow') sum.bad += long;
      }
    }
    return { ...sum, enough: sum.read >= SURE && sum.read >= HALF * sum.all, share: (100 * sum.bad) / sum.read };
  }
  /** Whether the classes of a whole town split at a limit. */
  function splits(t, limit) {
    const says = states(t, limit); let read = 0, open = 0;
    for (const p of t.rows) for (const w of p.sides) if (w) (read += p.long), says[w] === 'open' && (open += p.long);
    return open < OPEN * read;
  }

  /** Whether the shares of two places mean the same: {limit}, or {why}, the reasons as [key, side]. A reason that is about one side alone (own) leaves the other its share. */
  function together(t, sums) {
    const alone = SIDES.flatMap((_, i) => (!t[i].how ? [['unmeasured', i]] : !sums[i].enough ? [['few', i]] : []));
    if (alone.length) return { why: alone, own: true };
    if (t[0].town === t[1].town) return { limit: t[0].limit };
    const of = (key, is) => t.flatMap((x, i) => (is(x) ? [[key, i]] : [])), why = [...of('own', x => x.own), ...of('drawing', x => x.how === 'drawing')];
    if (why.length) return { why };
    if (t[0].marks !== t[1].marks) return { why: of('marks', x => !x.marks) };
    const limit = [...(t[0].limit === t[1].limit ? [t[0].limit] : []), ...LIMITS].find(l => t.every(x => splits(x, l)));
    return limit ? { limit } : { why: [['limit', 0]] };
  }

  // ---- the way to a school or a health service
  function network(t, at, limit) {
    const says = states(t, limit);
    const kind = p => {
      if (p.link) return p.kind === 'pedestrian' ? 'ped' : 'unknown';
      if (p.footpath) return { path: 'path', steps: 'steps', pedestrian: 'ped' }[p.kind];
      if (p.foot) return p.foot === 2 ? 'steps' : 'ped';
      const both = p.sides.map(w => says[w]);
      return both.includes('wide') ? 'wide' : both.every(s => s === 'none' || s === 'narrow') ? 'bad' : 'unknown';
    };
    return Walk.network([...t.rows, ...t.extra].filter(p => near(at, p.xy[0], REACH + 500)), { kinds: p => { const k = kind(p); return [k, k]; } });
  }
  /** The nearest one along the streets, {place, route}. Without a way to any of them {place, straight}, and {none} when there is none near. */
  function nearest(t, net, at, kind) {
    const all = t.near.places.filter(p => p[0] === kind).map(p => ({ name: p[1], at: [p[2], p[3]], d: apart(at, [p[2], p[3]]) })).sort((a, b) => a.d - b.d), close = all.filter(p => p.d <= REACH);
    if (!close.length) return { none: all.length ? 'far' : 'no_places' };
    let from = Walk.snap(net, at), best = null;
    if (!from) { // the point of a neighbourhood may lie away from the streets
      const [c] = t.rows.filter(p => near(at, p.xy[0], REACH)).flatMap(p => p.xy).map(c => ({ c, d: apart(at, c) })).sort((a, b) => a.d - b.d);
      from = c && Walk.snap(net, c.c);
    }
    if (from) for (const place of close.slice(0, TRIES)) {
      if (best && place.d - from.d - OFF >= best.route.m) break; // no way there can be shorter
      const to = Walk.snap(net, place.at, false, from.e.group), route = to && Walk.find(net, from, to, { avoidUnknown: false });
      if (route && !(best && best.route.m <= route.m)) best = { place, route };
    }
    return best || { place: close[0], straight: close[0].d };
  }
  /** The places with steps around a point. Flights that nearly touch are one place. */
  function steps(t, at) {
    const lines = [...t.rows.filter(p => p.foot === 2), ...t.extra.filter(p => p.footpath && p.kind === 'steps')].map(p => p.xy).concat(t.stairs).filter(xy => near(at, xy[0], RADIUS + 1000) && Find.away(at, xy) <= RADIUS);
    const touch = (a, b) => a.some(c => Find.away(c, b) < TOUCH) || b.some(c => Find.away(c, a) < TOUCH);
    let n = 0;
    for (const left = [...lines]; left.length; n++) for (const group = [left.pop()]; group.length; ) { const one = group.pop(); for (let i = left.length - 1; i >= 0; i--) if (touch(one, left[i])) group.push(...left.splice(i, 1)); }
    return n;
  }

  // ---- the two places
  const chosen = { a: null, b: null }; // {town, kind: "s" for a street or "n" for a neighbourhood, name, en, part, at, and for a street all its points and which one is chosen}
  const middle = xy => {
    const long = xy.slice(1).map((c, i) => apart(xy[i], c)); let left = long.reduce((s, m) => s + m, 0) / 2, i = 0;
    while (i < long.length - 1 && left > long[i]) left -= long[i++];
    const k = long[i] ? left / long[i] : 0, [a, b] = [xy[i], xy[i + 1]];
    return [0, 1].map(j => +(a[j] + k * (b[j] - a[j])).toFixed(5));
  };
  /** The middles of the stretches of a street, from one end to the other. */
  function along(t, name, part) {
    const all = t.rows.filter(p => p.name === name && (!part || p.part === part)).map(p => middle(p.xy)), far = c => all.reduce((a, b) => (apart(c, b) > apart(c, a) ? b : a));
    const [a, b] = [far(all[0]), far(far(all[0]))].sort((p, q) => p[0] - q[0]), k = Math.cos((a[1] * Math.PI) / 180) ** 2, where = c => (c[0] - a[0]) * (b[0] - a[0]) * k + (c[1] - a[1]) * (b[1] - a[1]);
    return { points: all.sort((p, q) => where(p) - where(q)), long: apart(a, b) };
  }
  const street = (t, name, part, at) => {
    const { points, long } = along(t, name, part), nth = at ? points.reduce((best, c, i) => (apart(at, c) < apart(at, points[best]) ? i : best), 0) : points.length >> 1;
    return { town: t.town, kind: 's', name, part, points, long, nth, at: points[nth] };
  };
  async function take(o) {
    if (o.area) return { town: o.town, kind: 'n', name: o.area, en: o.en, part: +o.part || 0, at: o.at };
    return street(await load(o.town), o.street, +o.part || 0);
  }
  const code = o => [o.town, o.kind, o.at[1], o.at[0]].join();
  /** The place that a link means, or null. */
  async function read(said) {
    const [town, kind, lat, lon] = (said || '').split(','), at = [+lon, +lat];
    if (!towns[town] || !lat || !at.every(Number.isFinite)) return null;
    if (kind === 'n') {
      const o = Find.areaAt(await get('neighbourhoods.json'), town, [at[1], at[0]]);
      if (o) return take(o);
    }
    const t = await load(town), [best] = t.rows.filter(p => p.name && near(at, p.xy[0], 1000)).map(p => ({ p, d: apart(at, middle(p.xy)) })).sort((a, b) => a.d - b.d);
    return best && best.d < 300 ? street(t, best.p.name, best.p.part, at) : null;
  }
  const called = o => (lang() === 'el' ? o.name : o.en || latin(o.name)), named = o => esc(called(o));
  const town = o => esc(towns[o.town].name[lang()] + (o.part && !(o.area || o.kind === 'n') && towns[o.town].parts ? ', ' + towns[o.town].parts[o.part][lang()] : ''));

  // ---- what is shown
  const COLOUR = { none: 'w0', narrow: 'w1', wide: 'w3' };
  function chart(t, o, limit, id) {
    const says = states(t, limit), size = RADIUS * 1.05, east = 111320 * Math.cos((o.at[1] * Math.PI) / 180), by = { unknown: '', ped: '', w3: '', w1: '', w0: '' };
    const place = c => [(c[0] - o.at[0]) * east, -(c[1] - o.at[1]) * 110950];
    const beside = (xy, off) => 'M' + xy.map((c, i) => { const [a, b] = [xy[Math.max(0, i - 1)], xy[Math.min(xy.length - 1, i + 1)]], dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1; return `${Math.round(c[0] - (dy / n) * off)} ${Math.round(c[1] + (dx / n) * off)}`; }).join('L');
    for (const p of t.rows) {
      if (!near(o.at, p.xy[0], RADIUS * 2) && Find.away(o.at, p.xy) > size * 1.5) continue;
      const xy = p.xy.map(place), look = p.sides.map(w => COLOUR[says[w]]);
      if (p.foot || !look.some(Boolean)) by[p.foot ? 'ped' : 'unknown'] += beside(xy, 0);
      else look.forEach((c, i) => (by[c || 'unknown'] += beside(xy, i ? 5 : -5))); // y grows downwards, so the left side is on the minus side
    }
    const lines = Object.entries(by).filter(([, d]) => d).map(([c, d]) => `<path d="${d}" stroke="var(--${c})" stroke-width="${c === 'unknown' ? 3 : 7}"/>`).join('');
    return `<svg class="chart" viewBox="${-size} ${-size} ${2 * size} ${2 * size}" role="img" aria-label="${esc(W('map', { r: RADIUS, name: called(o) }))}"><clipPath id="round-${id}"><circle r="${RADIUS}"/></clipPath><g opacity=".22">${lines}</g><g clip-path="url(#round-${id})">${lines}</g><circle r="${RADIUS}" fill="none" stroke="var(--ink)" stroke-width="3" stroke-dasharray="12 9"/><circle r="13" fill="var(--ink)" stroke="var(--land)" stroke-width="5"/></svg>`;
  }
  const share = s => (s.bad && s.share < 1 ? W('under_1') : `${Math.round(s.share)}%`);
  const WAY = [['wide', 'w3', ['wide']], ['bad', 'w1', ['bad']], ['foot', 'ped', ['ped', 'path']], ['steps', 'ink', ['steps']], ['unknown', 'unknown', ['unknown']]];
  function way(found, kind, limit, reach) {
    if (found.none) return `<p>${W(found.none, { km: num(REACH / 1000) })}</p>`;
    const name = found.place.name ? esc(lang() === 'el' ? found.place.name : latin(found.place.name)) : W(`${kind}.unnamed`);
    if (!found.route) return `<b class="big">${W('straight', { m: ten(found.straight) })}</b><p>${name}</p><p class="s">${W('no_way')}</p>`;
    const { by, m } = found.route;
    if (m < 10) return `<b class="big">${W('beside')}</b><p>${name}</p>`;
    const parts = WAY.map(([k, c, of]) => [k, c, of.reduce((s, x) => s + (by[x] || 0), 0)]).filter(p => p[2] >= 5);
    return `<b class="big">${W('walk', { m: ten(m) })}</b><p>${name}</p><div class="bar" aria-hidden="true">${parts.map(([, c, l]) => `<i style="width:${(100 * l) / m}%;background:var(--${c})"></i>`).join('')}</div><ul class="way">${parts.map(([k, c, l]) => `<li><i style="background:var(--${c})"></i>${W(`way.${k === 'wide' && reach === 'up_to' ? 'wide_over' : k}`, { m: Math.max(10, ten(l)), w: width(limit) })}</li>`).join('')}</ul>`;
  }
  const row = (key, title, cells) => `<section class="row" data-row="${key}"><h3>${title}</h3><div class="two">${cells.map((c, i) => `<div data-home="${SIDES[i]}">${c}</div>`).join('')}</div></section>`;
  const link = o => {
    const at = `${o.at[1]},${o.at[0]}`, part = o.part ? `-${o.part}` : '';
    if (o.kind === 'n') return `#${o.town}${part}/area/${at}`;
    return `#${o.town}${part}/${encodeURIComponent(o.id)}/${at}`;
  };

  /** Everything that is known about the two homes: what the page shows, in figures. */
  async function compare(two) {
    const t = await Promise.all(two.map(o => load(o.town))), own = two.map((o, i) => count(t[i], o.at, t[i].limit)), same = together(t, own);
    const limits = t.map(x => same.limit || x.limit), sums = two.map((o, i) => (limits[i] === t[i].limit ? own[i] : count(t[i], o.at, limits[i])));
    const nets = two.map((o, i) => network(t[i], o.at, limits[i]));
    return { t, two, same, limits, sums, steps: two.map((o, i) => steps(t[i], o.at)), found: KINDS.map((_, k) => two.map((o, i) => nearest(t[i], nets[i], o.at, k))) };
  }
  /** The sentence at the top: which has the smaller share, that they are about the same, or why it cannot be said. */
  function answer({ t, two, same, limits, sums }) {
    const names = two.map(o => (called(two[0]) === called(two[1]) ? `${named(o)} (${town(o)})` : named(o)));
    if (same.why) return `<p>${W('cannot')}</p>${same.why.map(([k, i]) => `<p class="s">${k === 'own' ? `${town({ town: two[i].town })}: ${esc(t[i].own[lang()])}` : W(`why.${k}`, { town: town({ town: two[i].town }), name: names[i] })}</p>`).join('')}`;
    const w = W(`${t.every(x => x.marks) ? 'bad' : 'only'}.${wording(t)}`, { w: width(limits[0]) }), [x, y] = sums, first = x.share <= y.share ? 0 : 1, other = 1 - first;
    if (Math.abs(x.share - y.share) <= MARGIN) return `<p>${W('alike', { a: names[0], b: names[1], n: share(x), m: share(y), w })}</p>`;
    return `<p>${W('fewer', { a: names[first], b: names[other], n: share(sums[first]), m: share(sums[other]), w })}</p>`;
  }
  const wording = t => ['up_to', 'usually'].find(r => t.some(x => x.reach === r)) || 'under';

  function results(c) {
    const { t, two, same, limits, sums } = c, km = m => num(m / 2000, 1);
    const cell = i => {
      const s = sums[i], shown = t[i].how && s.enough && (same.limit || same.own), key = `${t[i].marks ? 'bad' : 'only'}.${same.limit ? wording(t) : t[i].reach}`;
      return `<b class="big">${shown ? share(s) : W('no_share')}</b>${shown ? `<p>${W(key, { w: width(limits[i]) })}</p>` : ''}<p class="s">${W('known', { read: km(s.read), all: km(s.all) })}</p>${chart(t[i], two[i], limits[i], SIDES[i])}`;
    };
    const narrow = [...new Set(t.map((x, i) => (x.how ? W((same.limit ? wording(t) : x.reach) === 'up_to' ? 'key.narrow_to' : 'key.narrow', { w: width(limits[i]) }) : '')).filter(Boolean))].join(' / ');
    const keys = [...(t.some(x => x.marks) ? [['w0', W('key.none')]] : []), ...(narrow ? [['w1', narrow], ['w3', W('key.wide')]] : []), ['ped', W('key.foot')], ['unknown', W('key.open')]];
    const flights = i => `<b class="big">${c.steps[i]}</b><p class="s">${W(c.steps[i] ? 'steps.some' : 'steps.none')}${t[i].near.looked ? '' : ' ' + W('steps.streets')}</p>`;
    const sources = [...new Map(t.map((x, i) => [x.town, `<p><b>${town({ town: two[i].town })}</b>${x.sources.length ? `, ${/^\d{4}/.test(x.year || '') ? x.year.slice(0, 4) : W('undated')}: ${x.sources.map(s => `<a href="${esc(s.url)}">${esc(lang() === 'el' ? s.title_el || s.title : s.title)}</a>`).join(', ')}` : ''}. <span class="s">${esc(x.credit[lang()])}</span></p>`])).values()];
    return `<div class="heads two">${two.map(o => `<h2>${named(o)}<br><span class="s">${town(o)}</span></h2>`).join('')}</div>
      ${row('walks', W('walks', { r: RADIUS }), [cell(0), cell(1)]).replace('</section>', `<p class="s key">${keys.map(([k, l]) => `<span><i style="background:var(--${k})"></i>${l}</span>`).join('')}</p></section>`)}
      ${KINDS.map((k, n) => row(k, W(k), c.found[n].map((f, i) => way(f, k, limits[i], same.limit ? wording(t) : t[i].reach)))).join('')}
      ${row('steps', W('steps', { r: RADIUS }), [flights(0), flights(1)])}
      ${row('open', W('open'), two.map((o, i) => `<a href="${lang() === 'el' ? '/el' : '/'}${esc(link({ ...o, id: o.kind === 's' && t[i].rows.find(p => p.name === o.name && String(middle(p.xy)) === String(o.at)).id }))}">${named(o)}</a>`))}
      <p class="end"><button id="copy">${W('share')}</button> <span id="copied" class="s" role="status"></span></p><details class="fold"><summary><h3>${W('sources')}</h3></summary><div>${sources.join('')}<p class="s">${W('osm')}</p></div></details>`;
  }

  // ---- the page
  const tool = document.createElement('div'), $ = q => tool.querySelector(q);
  tool.innerHTML = '<div class="pick two"></div><div class="say" role="status"></div><div class="out"></div>';
  let turn = 0;
  const address = () => '#' + SIDES.filter(k => chosen[k]).map(k => `${k}=${code(chosen[k])}`).join('&');
  function keep() {
    if (location.hash !== address()) history.replaceState(null, '', location.pathname + address());
    const other = document.querySelector('a#lang'); // the Greek edition is a page of its own
    if (other) other.href = other.pathname + address();
  }
  async function update() {
    const mine = ++turn, two = SIDES.map(k => chosen[k]);
    if (!two[0] && !two[1]) return;
    keep(); document.querySelectorAll('[id^=example-]').forEach(e => (e.hidden = true));
    if (!two[0] || !two[1]) return ($('.say').textContent = ''), ($('.out').innerHTML = '');
    if (two[0].town === two[1].town && apart(two[0].at, two[1].at) < 50) return ($('.say').textContent = W('same')), ($('.out').innerHTML = '');
    if (!$('.out').innerHTML) $('.say').textContent = W('loading');
    try {
      const c = await compare(two);
      if (mine !== turn) return;
      const open = !!$('.out details')?.open;
      $('.say').innerHTML = answer(c); $('.out').innerHTML = results(c); $('.out details').open = open;
      $('#copy').onclick = async () => { try { await navigator.clipboard.writeText(location.href); $('#copied').textContent = W('copied'); } catch { $('#copied').textContent = W('by_hand'); } };
    } catch (e) {
      if (mine === turn) ($('.say').textContent = W('not_loaded')), ($('.out').innerHTML = '');
      console.error(e);
    }
  }

  const { plain, sound, words } = Towns, titles = a => Object.values(towns[a].name);
  const names = Find.names({ get, plain, sound, words });
  /** One field: a search box as on the map (towns.js), and for a long street where on it. */
  function field(k) {
    const box = document.createElement('div'), id = `home-${k}`; box.id = `pick-${k}`;
    box.innerHTML = `<label for="${id}">${W(k === 'a' ? 'first' : 'second')}<br><span class="s">${W('field')}</span></label><div class="box"><input id="${id}" type="text" role="combobox" autocomplete="off" spellcheck="false" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-list"><ul id="${id}-list" role="listbox" aria-label="${W(k === 'a' ? 'first' : 'second')}" hidden></ul></div><p class="msg s" role="status"></p><div class="along" hidden><label for="${id}-at">${W('along')}</label><input id="${id}-at" type="range" min="0" step="1"><p class="s"></p></div>`;
    const input = box.querySelector('input'), list = box.querySelector('ul'), msg = box.querySelector('.msg'), line = box.querySelector('.along'), at = line.querySelector('input');
    let found = [], active = -1, wait;
    const shut = () => { list.hidden = true; active = -1; input.ariaExpanded = 'false'; input.removeAttribute('aria-activedescendant'); };
    const mark = i => {
      active = i; [...list.children].forEach((e, n) => (e.ariaSelected = String(n === i)));
      if (i < 0) return input.removeAttribute('aria-activedescendant');
      input.setAttribute('aria-activedescendant', list.children[i].id); list.children[i].scrollIntoView({ block: 'nearest' });
    };
    const label = () => { const o = chosen[k]; input.value = o ? `${called(o)}, ${towns[o.town].name[lang()]}` : ''; };
    async function where() {
      const o = chosen[k]; line.hidden = !(o?.points?.length > 1 && o.long > LONG);
      if (line.hidden) return;
      at.max = o.points.length - 1; at.value = o.nth;
      const t = await load(o.town), [best] = t.rows.filter(p => p.name && p.name !== o.name && near(o.at, p.xy[0], 300)).map(p => ({ p, d: Find.away(o.at, p.xy) })).sort((a, b) => a.d - b.d);
      if (o !== chosen[k]) return;
      const says = best && best.d < 150 ? W('near', { street: called(best.p) }) : W('middle', { n: o.nth + 1, all: o.points.length });
      line.querySelector('p').textContent = says; at.setAttribute('aria-valuetext', says);
    }
    async function choose(o) {
      if (o.missing) return location.assign(`${lang() === 'el' ? '/el' : ''}/coverage#${o.missing.id}`);
      shut(); input.blur(); msg.textContent = W('loading');
      try { chosen[k] = await take(o); msg.textContent = ''; label(); where(); update(); } catch (e) { msg.textContent = W('not_loaded'); console.error(e); }
    }
    async function offer() {
      const typed = input.value.trim(); shut(); msg.textContent = '';
      if (typed.length < 2) return;
      if (!names.ready()) { msg.textContent = W('loading'); try { await names.load(); } catch (e) { console.error(e); msg.textContent = W('not_loaded'); return; } if (input.value.trim() !== typed) return; }
      const here = chosen[k === 'a' ? 'b' : 'a']?.town ?? null, hits = names.search(typed, here, titles).streets, about = typed.length > 2 ? names.around(typed, here, titles) : [], whole = about.filter(o => o.whole);
      const full = hits.filter(s => s.full), first = [...whole.slice(0, 5), ...full.slice(0, 5)], rest = [...hits.filter(s => !first.includes(s)), ...about.filter(o => !o.whole).slice(0, 3)];
      const lost = typed.length > 2 && names.missing(typed, !hits.length && !about.length); // a town that is not on the map comes first, because streets are named after it
      found = [...(lost ? [{ missing: lost }] : []), ...first, ...rest].slice(0, SHOWN);
      list.innerHTML = found.map((o, i) => o.missing ? `<li role="option" id="${id}-${i}" aria-selected="false" data-missing="${lost.id}">${W('missing', { town: esc(lost.names[+(lang() === 'el')]) })}<span class="s"><u>${W('missing_why')}</u></span></li>` : `<li role="option" id="${id}-${i}" aria-selected="false" data-town="${o.town}" data-part="${o.part || ''}" data-name="${esc(o.area || o.street)}">${lang() === 'el' ? esc(o.area || o.street) : esc(o.en || latin(o.area || o.street))}<span class="s">${o.area ? W('hood') + ', ' : ''}${town({ ...o, part: +o.part || 0 })}</span></li>`).join('');
      list.hidden = !found.length; input.ariaExpanded = String(!!found.length);
      const only = Object.keys(towns).some(a => Towns.matches(typed, titles(a)));
      msg.textContent = found.length ? '' : W(only ? 'only_town' : 'none');
      mark(found.length ? 0 : -1);
    }
    input.oninput = offer; input.onfocus = () => input.select(); input.onblur = () => { shut(); if (chosen[k]) label(), (msg.textContent = ''); };
    input.onkeydown = e => {
      if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !list.hidden) e.preventDefault(), mark((active + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length);
      else if (e.key === 'Enter' && active >= 0) e.preventDefault(), choose(found[active]);
      else if (e.key === 'Escape' && !list.hidden) e.preventDefault(), shut();
    };
    list.onmousedown = e => e.preventDefault(); // the field keeps the focus, so the list is still there for the click
    list.onclick = e => { const o = e.target.closest('li'); if (o) choose(found[[...list.children].indexOf(o)]); };
    at.oninput = () => { const o = chosen[k], nth = +at.value; chosen[k] = { ...o, nth, at: o.points[nth] }; where(); clearTimeout(wait); wait = setTimeout(update, 150); };
    label(); where();
    return box;
  }

  function build() {
    const main = document.querySelector('main:not([hidden])');
    main.querySelector('.tool').append(tool); $('.pick').replaceChildren(...SIDES.map(field)); $('.out').innerHTML = ''; $('.say').textContent = '';
    update();
  }
  async function follow() {
    const q = new URLSearchParams(location.hash.slice(1));
    if (!q.has('a') && !q.has('b')) return build();
    if (location.hash === address()) return;
    build(); $('.say').textContent = W('loading');
    try {
      const two = await Promise.all(SIDES.map(k => read(q.get(k)))); SIDES.forEach((k, i) => (chosen[k] = two[i])); build();
    } catch (e) { $('.say').textContent = W('not_loaded'); console.error(e); }
  }
  new MutationObserver(build).observe(document.documentElement, { attributeFilter: ['lang'] });
  addEventListener('hashchange', follow); follow();
  return { count, compare, load, read, judge, together, steps };
})();
