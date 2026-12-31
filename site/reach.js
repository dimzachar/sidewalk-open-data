/* "How far in 10 minutes", in the tool "Wheelchair, pram" (features/who-fits.js), which fetches this file when a visitor presses its button.
   From one point it shows what somebody on foot reaches by any mapped street, and what is left of it on sidewalks that are wide enough for the visitor's choice.
   - Both move at the same speed, so the difference comes from the sidewalks alone. PACE is the speed that crossing signals in the USA were typically timed for in 2004 (who-fits.reach.method has the source).
   - Each stretch counts by who-fits.js: wide enough, wide enough with something marked in the way, too narrow or unknown. Pedestrian streets are taken as usable, and the page says so. Unknown is never taken as wide enough:
     it has a colour and a figure of its own, for how far one gets if all of it were wide enough. So have the streets with something in the way. Footpaths, and the streets that only link measured ones, are unknown.
   - Steps are for people on foot only, also for two side by side when they would have to leave the sidewalk: `steps` says whether the choice may take them.
   - Changing sides at a junction or along a street costs nothing, and slope, ramps and obstacles that no source marks are not counted. So the real reach is smaller, and the page says that.
   - The network is that of the walking routes (route.js), with footpaths. All is worked out in the browser, and the point is neither sent nor kept.
   tests/test_reach.py works it out again. */
const PACE = 1.2, MINUTES = 10, FAR = PACE * 60 * MINUTES; // metres a second, minutes, metres
const LOOK = { foot: ['w1', 3, 'who-fits.reach.is.foot'], maybe: ['unknown', 4, 'who-fits.reach.is.maybe'], past: ['w2', 4, 'who-fits.reach.is.past'], sure: ['w4', 5, 'who-fits.reach.is.sure'] }; // colour, thickness and text, the last on top
const nets = {};
let pane, renderer;

/** The network of a town. It is made once, because Athens takes a moment. */
function network(town, roads) {
  return (nets[town] ||= roads(town).then(({ stretches, footpaths = [], between = [] }) => Walk.network([...stretches, ...footpaths, ...between])).catch(e => { delete nets[town]; throw e; }));
}

/** What a stretch is for the visitor's choice: fits, hindered, narrow, unknown, ped or steps. */
function kindOf(p, judge) {
  const kind = Walk.kindOf(p);
  if (p.survey_steps || kind === 'steps') return 'steps';
  if (kind === 'ped') return 'ped';
  return p.footpath || p.link ? 'unknown' : judge(p);
}

/** How far one gets from a place on a street (from Walk.snap) within `far` metres, on the streets that may be used: [{e, from, to}] in metres along each. */
export function spread(net, at, may, far = FAR) {
  if (!may(at.e)) return [];
  const best = new Map(), open = new Map(), done = new Set();
  const reach = (n, d) => { if (d <= far && !(best.get(n) <= d)) best.set(n, d), open.set(n, d); };
  const corner = (e, end) => e.corners[end][0]; // without ramps a junction is one corner
  reach(corner(at.e, 0), at.t); reach(corner(at.e, 1), at.e.m - at.t);
  const seen = new Set([at.e]);
  while (open.size) {
    let n, d = Infinity; // only some hundred junctions are open at a time, so the nearest is looked up
    for (const [k, v] of open) if (v < d) (n = k), (d = v);
    open.delete(n); done.add(n);
    for (const { e, side, at: next } of net.links[n]) {
      if (side === undefined || !may(e)) continue;
      seen.add(e);
      if (!done.has(next)) reach(next, d + e.m);
    }
  }
  const out = [];
  for (const e of seen) {
    const spans = [], left = end => far - (best.get(corner(e, end)) ?? Infinity);
    if (left(0) > 0) spans.push([0, Math.min(e.m, left(0))]);
    if (left(1) > 0) spans.push([Math.max(0, e.m - left(1)), e.m]);
    if (e === at.e) spans.push([Math.max(0, at.t - far), Math.min(e.m, at.t + far)]);
    spans.sort((a, b) => a[0] - b[0]);
    for (const [from, to] of spans) {
      const last = out.at(-1);
      if (last?.e === e && from <= last.to) last.to = Math.max(last.to, to);
      else out.push({ e, from, to });
    }
  }
  return out;
}

/** The four reaches from a point, each within the next: sure, with the streets that have something in the way, with what is unknown, and on foot. null when no street is near. */
export function from(net, point, judge, steps) {
  const at = Walk.snap(net, point);
  if (!at) return null;
  const kinds = new Map(), kind = e => kinds.get(e.p) || (kinds.set(e.p, kindOf(e.p, judge)), kinds.get(e.p));
  const ways = { sure: ['fits', 'ped'], past: ['fits', 'ped', 'hindered'], maybe: ['fits', 'ped', 'hindered', 'unknown'] }, extra = steps ? ['steps'] : [];
  const parts = { foot: spread(net, at, () => true), ...Object.fromEntries(Object.entries(ways).map(([k, v]) => [k, spread(net, at, e => [...v, ...extra].includes(kind(e)))])) };
  return { at, start: kind(at.e), parts, m: Object.fromEntries(Object.entries(parts).map(([k, v]) => [k, v.reduce((sum, { from, to }) => sum + to - from, 0)])) };
}

/** Lets the visitor press the map, or press Enter there for its middle, as the walking routes do. Gives a function that ends it. */
function ask(map, marks, then) {
  if (!map.getPane('reach-pick')) map.createPane('reach-pick').style.zIndex = 660;
  const cover = L.rectangle([[34, 19], [42, 30]], { pane: 'reach-pick', renderer: L.svg({ pane: 'reach-pick' }), stroke: false, fillOpacity: 0, bubblingMouseEvents: false, className: 'wk-pick' }).addTo(marks);
  const holder = map.getContainer(), take = c => then([c.lng, c.lat].map(v => +v.toFixed(5))); // about a metre, so that a link gives the very same answer
  const key = e => { if (e.key === 'Enter' && e.target === holder) e.stopImmediatePropagation(), take(map.getCenter()); };
  cover.on('click', e => take(e.latlng));
  holder.addEventListener('keydown', key, true);
  cover.on('remove', () => holder.removeEventListener('keydown', key, true));
}

/** Fills the box and the map. `state` is {at}, the point once there is one. again(focus) and back() draw the box anew. */
export async function show(box, app, { state, tell, judge, steps, who, need, again, back }) {
  const { map, marks, T, num, esc, written, roads, town, thick } = app;
  box.innerHTML = '<p data-reach="says"></p><div></div>'; // a screen reader hears the first from tell(), because this one is made anew each time
  const [says, rest] = box.children;
  const buttons = () => `<div class="b" style="margin:12px 0">${state.at ? `<button data-reach="again">${T('who-fits.reach.again')}</button>` : ''}<button data-reach="back">${T('who-fits.reach.back')}</button></div>`;
  const wire = () => {
    rest.querySelector('[data-reach=back]').onclick = back;
    const b = rest.querySelector('[data-reach=again]'); if (b) b.onclick = () => { state.at = null; again('[data-reach=back]'); };
  };
  const press = said => {
    says.innerHTML = `${said ? `${T(said)} ` : ''}${T('who-fits.reach.press')}`; tell(says.innerHTML); rest.innerHTML = buttons(); wire();
    ask(map, marks, c => { state.at = c; state.place = null; again(); });
    const field = document.createElement('div'); rest.prepend(field);
    import('./reach-start.js').then(x => x.field(field, app, () => network(town, roads), (c, o) => { state.at = c.map(v => +v.toFixed(5)); state.place = o; again('[data-reach=again]'); })).catch(e => app.fault(e, 'the field for where 10 minutes start')); // the map can still be pressed
  };
  // the visitor can press the map while the streets of the town are still on their way
  if (!state.at) return void (press(), network(town, roads).catch(() => {}));
  says.textContent = T('loading'); tell(T('loading'));
  const net = await network(town, roads);
  if (!box.isConnected) return;
  const r = from(net, state.at, judge, steps);
  if (!r) { state.at = null; return press('who-fits.reach.too_far'); }

  const { m, parts, at, start } = r, share = k => Math.round((100 * m[k]) / m.foot), km = v => T('km', { w: num(v / 1000, 1) });
  const p = at.e.p, name = p.street_name, block = !name && !p.footpath && !p.link && (await import('./nameless.js').then(f => f.places(town)).catch(() => null))?.get(p.id);
  if (!box.isConnected) return;
  // the point was pressed on the map, so a street that only a point describes needs no more words
  const street = name ? esc(written(name)) : p.footpath ? T('who-fits.reach.path') : block?.how ? T('who-fits.reach.unnamed_at', { where: block.where(document.documentElement.lang, n => esc(written(n))) }) : T('who-fits.reach.unnamed');
  const unsure = m.maybe - m.past, past = m.past - m.sure, dark = unsure > m.foot / 2; // then a small share says something about the data and not about the sidewalks
  const head = start === 'narrow' ? 'who-fits.reach.start_narrow' : start === 'steps' && !steps ? 'who-fits.reach.start_steps' : start === 'unknown' ? 'who-fits.reach.start_unknown' : start === 'hindered' ? 'who-fits.reach.start_hindered' : dark ? 'who-fits.reach.dark' : 'who-fits.reach.share';
  const row = (k, v) => `<div class="k" data-reach="${k}"><i style="border-color:var(--${LOOK[k][0]});border-top-width:${LOOK[k][1]}px"></i><b>${T(LOOK[k][2])}</b><b>${km(v)}</b></div>`;
  says.innerHTML = `<b>${T(head, { n: share('sure') })}</b> ${T('who-fits.reach.from', { street, all: km(m.foot) })}${past >= 50 ? ` ${T('who-fits.reach.with', { n: share('past') })}` : ''}${unsure >= 50 ? ` ${T('who-fits.reach.most', { n: share('maybe') })}` : ''}`; tell(says.innerHTML);
  const { place } = state, called = place?.at && (document.documentElement.lang === 'el' ? place.name : place.en || latin(place.name)), off = called ? Walk.apart(place.at, at.c, net.scale) : 0;
  rest.innerHTML = `${called ? `<p class="s">${T(place.gate ? 'who-fits.reach.gate' : 'who-fits.reach.place', { name: esc(called) })}${off >= 20 ? ` ${T('who-fits.reach.off', { far: Find.far(off, T) })}` : ''}</p>` : ''}${row('sure', m.sure)}${past ? row('past', past) : ''}${row('maybe', unsure)}${row('foot', m.foot - m.maybe)}`
    + `<div class="un">${T('who-fits.reach.clear')}</div>${buttons()}<button class="share" data-reach="share" aria-expanded="false">${T('who-fits.reach.share_it')}</button><div hidden></div><details class="rest"><summary>${T('who-fits.reach.how')}</summary><div><p class="s">${T('who-fits.reach.method')}</p><p class="s">${T('who-fits.reach.kinds')}</p></div></details>`;
  wire();
  const open = rest.querySelector('[data-reach=share]'), sheet = open.nextElementSibling, known = head === 'who-fits.reach.share' || start === 'narrow';
  open.onclick = async () => {
    sheet.hidden = !sheet.hidden; open.ariaExpanded = String(!sheet.hidden);
    if (sheet.hidden) return;
    try { await (await import('./reach-picture.js')).share(sheet, app, { at: state.at, who, need, m, name: name && written(name), known }); } catch (e) { app.fault(e, 'sharing how far one gets'); sheet.textContent = T('not_loaded'); }
  };

  if (!pane) Object.assign((pane = map.createPane('reach')).style, { zIndex: 411, pointerEvents: 'none' }), (renderer = L.canvas({ pane: 'reach', padding: 0.4 }));
  const colour = k => getComputedStyle(box.querySelector(`.k[data-reach=${k}] i`)).borderTopColor;
  const lines = Object.keys(LOOK).filter(k => k !== 'past' || past).map(k => [k, L.polyline(parts[k].map(({ e, from, to }) => Walk.slice({ e, from, to }).map(c => [c[1], c[0]])), { renderer, pane: 'reach', interactive: false, lineCap: 'butt' }).addTo(marks)]);
  const dye = () => lines.forEach(([k, l]) => l.setStyle({ color: colour(k), weight: LOOK[k][1] * thick(map.getZoom()), opacity: 1 }));
  dye(); map.on('zoomend', dye); lines[0][1].on('remove', () => map.off('zoomend', dye));
  L.marker([at.c[1], at.c[0]], { interactive: false, keyboard: false, icon: L.divIcon({ className: 'wk-mark', html: 'A', iconSize: [28, 28] }) }).addTo(marks);
  if (state.at !== state.seen) state.seen = state.at, map.fitBounds(lines[0][1].getBounds().pad(0.05), { maxZoom: 17 });
}
