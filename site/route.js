/* Walking routes inside one town: the shortest way, and a way that trades extra metres for recorded sidewalk.
   Everything is worked out in the page from segments.json, and footpaths.geojson for the footpaths between them. No route is ever called safe or accessible:
   clear passage, kerbs and slope are not in the data. */
const Walk = (() => {
  // Metres on a flat plane; both towns are small enough for that.
  const MX = 111320 * Math.cos((35.22 * Math.PI) / 180), MY = 110950;
  const apart = (a, b) => Math.hypot((a[0] - b[0]) * MX, (a[1] - b[1]) * MY);
  const EXTRA = 3; // each metre without a recorded sidewalk or pedestrian street counts as this many
  const JOIN = 1; // stretch ends closer than this are one junction that the source drew twice
  const REACH = 100; // a start or end further than this from every street is refused

  /** What the map knows about walking along a stretch. A side that could not be read never counts as "no sidewalk". */
  function kindOf(p) {
    if (p.footpath) return { path: 'path', steps: 'steps', pedestrian: 'ped' }[p.kind];
    if (p.road_class === 'steps') return 'steps';
    if (p.survey_pedestrian_street || p.road_class === 'pedestrian') return 'ped';
    if (p.need_state === 'ranked') return ['wide', 'mid', 'narrow', 'none'][p.need_level];
    const sides = ['left', 'right'].map(s => p[`existing_sidewalk_${s}_min_m`] ?? p[`survey_sidewalk_${s}_class_m`]);
    return sides.some(v => v && v !== 'none') ? 'part' : 'unknown';
  }

  /** Streets as a network: they meet wherever they share a drawn point. */
  function network(stretches) {
    const seen = new Map(), key = c => c.join();
    for (const p of stretches) p.xy.forEach((c, i) => seen.set(key(c), (seen.get(key(c)) || 0) + (i && i < p.xy.length - 1 ? 1 : 2)));
    const nodes = [], ids = new Map();
    const node = c => {
      if (!ids.has(key(c))) {
        let n = nodes.findIndex(o => apart(o, c) < JOIN);
        if (n < 0) n = nodes.push(c) - 1;
        ids.set(key(c), n);
      }
      return ids.get(key(c));
    };
    const edges = [];
    for (const p of stretches) {
      let from = 0;
      for (let i = 1; i < p.xy.length; i++) {
        if (i < p.xy.length - 1 && seen.get(key(p.xy[i])) < 2) continue;
        const xy = p.xy.slice(from, i + 1), at = [0];
        for (let j = 1; j < xy.length; j++) at.push(at[j - 1] + apart(xy[j - 1], xy[j]));
        edges.push({ p, kind: kindOf(p), xy, at, m: at[at.length - 1], a: node(xy[0]), b: node(xy[xy.length - 1]) });
        from = i;
      }
    }
    const links = nodes.map(() => []);
    for (const e of edges) links[e.a].push(e), links[e.b].push(e);
    return { edges, links };
  }

  /** The closest place on a street, or null when none is within reach. */
  function snap(net, c, noSteps) {
    let best = null;
    for (const e of net.edges) {
      if (noSteps && e.kind === 'steps') continue;
      for (let i = 1; i < e.xy.length; i++) {
        const [a, b] = [e.xy[i - 1], e.xy[i]], dx = (b[0] - a[0]) * MX, dy = (b[1] - a[1]) * MY;
        const t = Math.max(0, Math.min(1, ((c[0] - a[0]) * MX * dx + (c[1] - a[1]) * MY * dy) / (dx * dx + dy * dy || 1)));
        const q = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])], d = apart(c, q);
        if (d <= REACH && (!best || d < best.d)) best = { e, d, t: e.at[i - 1] + t * (e.at[i] - e.at[i - 1]), c: q };
      }
    }
    return best;
  }

  function slice({ e, from, to }) {
    const lo = Math.min(from, to), hi = Math.max(from, to);
    const on = t => {
      const i = Math.max(1, e.at.findIndex(v => v >= t - 1e-9)), a = e.xy[i - 1], b = e.xy[i], s = (t - e.at[i - 1]) / (e.at[i] - e.at[i - 1] || 1);
      return [a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1])];
    };
    const xy = [on(lo), ...e.xy.filter((_, i) => e.at[i] > lo && e.at[i] < hi), on(hi)];
    return from > to ? xy.reverse() : xy;
  }

  /** The cheapest way from A to B (both from snap), or null when the mapped streets do not connect them. */
  function find(net, A, B, { sidewalk = false, avoidUnknown = true, noSteps = false } = {}) {
    const price = e => (noSteps && e.kind === 'steps' ? Infinity : sidewalk && (e.kind === 'none' || e.kind === 'steps' || (avoidUnknown && e.kind === 'unknown')) ? EXTRA : 1);
    const cost = new Map(), via = new Map(), done = new Set(), open = new Set();
    const reach = (n, c, leg, prev) => {
      if (c < (cost.get(n) ?? Infinity)) cost.set(n, c), via.set(n, { leg, prev }), open.add(n);
    };
    reach(A.e.a, A.t * price(A.e), { e: A.e, from: A.t, to: 0 });
    reach(A.e.b, (A.e.m - A.t) * price(A.e), { e: A.e, from: A.t, to: A.e.m });
    while (open.size) {
      let n;
      for (const o of open) if (n === undefined || cost.get(o) < cost.get(n)) n = o;
      open.delete(n), done.add(n);
      for (const e of net.links[n]) {
        const fwd = e.a === n, to = fwd ? e.b : e.a;
        if (!done.has(to)) reach(to, cost.get(n) + e.m * price(e), { e, from: fwd ? 0 : e.m, to: fwd ? e.m : 0 }, n);
      }
    }
    const ends = [[B.e.a, 0], [B.e.b, B.e.m]].filter(([n]) => cost.has(n)).map(([n, from]) => ({ n, leg: { e: B.e, from, to: B.t }, c: cost.get(n) + Math.abs(B.t - from) * price(B.e) }));
    if (A.e === B.e) ends.push({ leg: { e: A.e, from: A.t, to: B.t }, c: Math.abs(A.t - B.t) * price(A.e) });
    const end = ends.filter(o => o.c < Infinity).sort((a, b) => a.c - b.c)[0];
    if (!end) return null;
    const legs = [end.leg];
    for (let n = end.n; n !== undefined; n = via.get(n).prev) legs.unshift(via.get(n).leg);
    const by = {};
    const walked = legs.map(l => ({ p: l.e.p, kind: l.e.kind, m: Math.abs(l.to - l.from), xy: slice(l) })).filter(l => l.m > 0.01);
    for (const l of walked) by[l.kind] = (by[l.kind] || 0) + l.m;
    return { legs: walked, by, m: walked.reduce((s, l) => s + l.m, 0) };
  }

  /** How many of these points lie on the route's own line. */
  function passed(route, points) {
    return points.filter(c => route.legs.some(({ xy }) => xy.some((b, i) => {
      if (!i) return false;
      const a = xy[i - 1], dx = (b[0] - a[0]) * MX, dy = (b[1] - a[1]) * MY;
      const t = Math.max(0, Math.min(1, ((c[0] - a[0]) * MX * dx + (c[1] - a[1]) * MY * dy) / (dx * dx + dy * dy || 1)));
      return apart(c, [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]) < 3;
    }))).length;
  }

  const KINDS = [['wide', 'w3'], ['mid', 'w2'], ['narrow', 'w1'], ['part', 'outline'], ['ped', 'ped'], ['path', 'osm'], ['steps', 'ink'], ['none', 'w0'], ['unknown', 'unknown']]; // with their colours

  /** The panel and the map layer. `open(p)` shows the card of a stretch. */
  function panel({ map, stretches, footpaths, places, crossings, town, open, esc, plain, T }) {
    const $ = i => document.getElementById(i), nets = {}, group = L.layerGroup().addTo(map);
    const round = m => Math.round(m / 10) * 10, metres = m => (m && round(m) === 0 ? T('route.under') : T('m', { w: round(m) }));
    const ENDS = ['from', 'to'], at = {}, marks = {};
    let area = town, picking = null, routes = null, shown = 'more', names = new Map();
    for (const [n, z] of [['route', 450], ['pick', 660]]) map.createPane(n).style.zIndex = z;
    const lines = L.svg({ pane: 'route', padding: 0.4 });
    const cover = L.rectangle([[34, 24], [37, 27]], { pane: 'pick', renderer: L.svg({ pane: 'pick' }), stroke: false, fillOpacity: 0, bubblingMouseEvents: false, className: 'wk-pick' });
    const net = () => (nets[area] ||= network([...stretches, ...footpaths].filter(p => p.settlement === area)));
    let said = null;
    const say = key => ((said = key), ($('wk-msg').textContent = key ? T(key) : ''));
    const kind = k => T('route.kind.'+k), road = p => p.street_name || (p.footpath ? T('route.path_unnamed') : T('card.unnamed'));
    const paths = L.layerGroup(); // thin lines, so that a visitor sees where footpaths are

    function pick(which) {
      picking = which;
      which ? cover.addTo(map) : cover.remove();
      for (const k of ENDS) $(`wk-pick-${k}`).setAttribute('aria-pressed', k === which);
      if (which) which === 'from' ? say('route.press_from') : say('route.press_to');
    }
    function set(which, c, label) {
      const s = snap(net(), c);
      if (!s) return say('route.too_far');
      at[which] = { c, label: () => label || (s.e.p.street_name ? T('route.near', { street: s.e.p.street_name }) : s.e.p.footpath ? T('route.near_path') : T('route.near_unnamed')) };
      $(`wk-${which}`).value = at[which].label();
      marks[which]?.remove();
      marks[which] = L.marker([c[1], c[0]], { interactive: false, keyboard: false, icon: L.divIcon({ className: 'wk-mark', html: which === 'from' ? 'A' : 'B', iconSize: [28, 28] }) }).addTo(map);
      say();
      pick(at.from ? (at.to ? null : 'to') : 'from');
      work(true);
    }
    cover.on('click', e => set(picking, [e.latlng.lng, e.latlng.lat]));

    function named(which) {
      const q = plain($(`wk-${which}`).value.trim());
      if (q.length < 3) return;
      if (!names.size) list(); // a name typed before the panel has finished opening
      const hit = names.get(q) || [...names].find(([n]) => n.includes(q))?.[1];
      hit ? set(which, hit.c, hit.name) : say('route.not_found');
    }

    function work(fit) {
      group.clearLayers(), (routes = null);
      $('wk-out').hidden = true;
      map.getPane('roads').style.opacity = '';
      if (!at.from || !at.to) return;
      const noSteps = $('wk-steps').getAttribute('aria-pressed') === 'true', avoidUnknown = $('wk-unknown').getAttribute('aria-pressed') === 'true';
      const [A, B] = ENDS.map(k => snap(net(), at[k].c, noSteps)), o = { noSteps, avoidUnknown };
      const short = A && B && find(net(), A, B, o);
      if (!short) return noSteps ? say('route.no_way_steps') : say('route.no_way');
      if (short.m < 1) return say('route.same_place');
      say();
      const more = find(net(), A, B, { ...o, sidewalk: true });
      routes = { more, short, same: more.m - short.m < 1 };
      draw();
      if (fit) map.fitBounds(L.latLngBounds([...more.legs, ...short.legs].flatMap(l => l.xy.map(c => [c[1], c[0]]))).pad(0.15), { maxZoom: 18 });
    }

    function draw() {
      const { more, short, same } = routes, r = routes[shown], other = shown === 'more' ? short : more;
      group.clearLayers();
      map.getPane('roads').style.opacity = 0.35;
      const line = (xy, cls, weight, dashArray) => L.polyline(xy.map(c => [c[1], c[0]]), { renderer: lines, pane: 'route', interactive: false, weight, dashArray, lineCap: 'butt', className: `wk-line wk-${cls}` }).addTo(group);
      if (!same) for (const l of other.legs) line(l.xy, 'ink', 3, '3 5');
      for (const l of r.legs) line(l.xy, 'ink', 11);
      for (const l of r.legs) ['unknown', 'steps', 'path'].includes(l.kind) ? (line(l.xy, 'land', 7), line(l.xy, KINDS.find(k => k[0] === l.kind)[1], 7, { steps: '2 3', path: '12 3', unknown: '6 5' }[l.kind])) : line(l.xy, KINDS.find(k => k[0] === l.kind)[1], 7);
      const cols = same ? [short] : [more, short], none = x => (x.by.none || 0) + (x.by.steps || 0), dark = x => x.by.unknown || 0, longer = round(more.m) - round(short.m);
      const parts = { bare: metres(none(more)), bare2: metres(none(short)), dark: metres(dark(more)), dark2: metres(dark(short)) };
      const sum = same ? T('route.sum.same', { ...parts, m: metres(short.m) }) : longer > 0 ? T('route.sum.longer', { ...parts, m: metres(longer) }) : T('route.sum.equal', parts);
      $('wk-sum').textContent = sum.replace(/\.\.(?= |$)/g, '.'); // the Greek for metres ends in a full stop
      $('wk-tab').innerHTML = `<thead><tr><th scope="col">${T('route.along')}</th>${same ? '' : `<th scope="col">${T('route.more')}</th>`}<th scope="col">${T('route.short')}</th></tr></thead><tbody>${KINDS.filter(([k]) => cols.some(x => x.by[k])).map(([k, c]) => `<tr><th scope="row"><i class="wk-key${k === 'unknown' || k === 'path' ? ' un-key' : k === 'steps' ? ' st-key' : ''}" style="--c:var(--${c})"></i>${kind(k)}</th>${cols.map(x => `<td>${metres(x.by[k] || 0)}</td>`).join('')}</tr>`).join('')}<tr class="sum"><th scope="row">${T('route.whole')}</th>${cols.map(x => `<td>${metres(x.m)}</td>`).join('')}</tr><tr class="cr"><th scope="row">${T('route.crossings')}</th>${cols.map(x => `<td>${passed(x, crossings) || T('route.none_recorded')}</td>`).join('')}</tr></tbody>`;
      $('wk-which').hidden = same;
      for (const k of ['more', 'short']) $(`wk-${k}`).setAttribute('aria-pressed', k === shown);
      const list = [];
      for (const l of r.legs) {
        const name = road(l.p);
        if (list.at(-1)?.name !== name) list.push({ name, m: 0, by: {}, top: l });
        const s = list.at(-1);
        s.m += l.m, (s.by[l.kind] = (s.by[l.kind] || 0) + l.m);
        if (l.m > s.top.m) s.top = l;
      }
      $('wk-list').innerHTML = list.map((s, i) => `<li>${s.top.p.footpath ? '<div class="go">' : `<button class="go" data-i="${i}">`}<b>${esc(s.name)}</b>, ${metres(s.m)}<br><span class="s">${KINDS.filter(([k]) => s.by[k]).map(([k]) => (Object.keys(s.by).length > 1 ? `${kind(k)}: ${metres(s.by[k])}` : kind(k))).join('. ')}${s.top.p.footpath ? `. <a href="https://www.openstreetmap.org/${esc(s.top.p.id)}">OpenStreetMap</a>, ${esc(s.top.p.date)}` : ''}</span>${s.top.p.footpath ? '</div>' : '</button>'}</li>`).join('');
      $('wk-list').querySelectorAll('button').forEach(b => (b.onclick = () => open(list[b.dataset.i].top.p)));
      $('wk-out').hidden = false;
    }

    function clear() {
      for (const k of ENDS) delete at[k], marks[k]?.remove(), delete marks[k], ($(`wk-${k}`).value = '');
      shown = 'more', pick(null), say(), work();
    }
    function list() {
      const streets = new Map();
      for (const p of stretches) if (p.settlement === area && p.street_name) streets.has(p.street_name) ? streets.get(p.street_name).push(p) : streets.set(p.street_name, [p]);
      names = new Map();
      for (const o of places) if (!/^(Bus stop|School or|Health or)/.test(o.name) && snap(net(), o.xy) && !names.has(plain(o.name))) names.set(plain(o.name), { name: o.name, c: o.xy });
      for (const [name, v] of streets) { // the point of the street nearest its middle
        const pts = v.flatMap(p => p.xy), mid = [0, 1].map(i => pts.reduce((s, c) => s + c[i], 0) / pts.length);
        names.set(plain(name), { name, c: pts.reduce((a, c) => (apart(c, mid) < apart(a, mid) ? c : a)) });
      }
      paths.clearLayers();
      for (const p of footpaths) if (p.settlement === area) L.polyline(p.xy.map(c => [c[1], c[0]]), { renderer: lines, pane: 'route', interactive: false, weight: 2, dashArray: '4 3', className: 'wk-line wk-osm' }).addTo(paths);
      paths.addTo(map);
      $('wk-names').innerHTML = [...names.values()].map(o => o.name).sort((a, b) => a.localeCompare(b, 'el')).map(n => `<option value="${esc(n)}">`).join('');
    }

    for (const k of ENDS) {
      $(`wk-${k}`).onchange = () => named(k);
      $(`wk-pick-${k}`).onclick = () => (pick(picking === k ? null : k), picking || say());
    }
    for (const k of ['steps', 'unknown']) $(`wk-${k}`).onclick = e => (e.currentTarget.setAttribute('aria-pressed', e.currentTarget.getAttribute('aria-pressed') !== 'true'), work());
    for (const k of ['more', 'short']) $(`wk-${k}`).onclick = () => ((shown = k), draw());
    $('wk-clear').onclick = () => (clear(), pick('from'));
    $('walk').ontoggle = () => {
      if (!$('walk').open) return paths.remove(), clear();
      list(), at.from || pick('from');
    };
    return {
      relabel() {
        for (const k of ENDS) if (at[k]) $(`wk-${k}`).value = at[k].label();
        say(said);
        if (routes) draw();
      },
      town(a) {
        if (a === area) return;
        area = a;
        if ($('walk').open) clear(), list(), pick('from');
      },
    };
  }
  return { kindOf, network, snap, find, passed, panel };
})();
