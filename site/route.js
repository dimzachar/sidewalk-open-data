/* Walking routes inside one town: the shortest way, and a way that trades extra metres for recorded sidewalk and, where the source
   recorded ramps, for better crossings. Everything is worked out in the page: from the streets it has already loaded, footpaths.geojson or
   <town>-paths.json for the footpaths between them, and <town>-walk.json (scripts/build_walk.py) for crossings, or for a town that the page loads in parts.
   No route is ever called safe or accessible: clear passage, kerb heights and slope are not in the data, and steps may be missing from it. */
const Walk = (() => {
  // Metres on a flat plane, which is close enough inside one town.
  const flat = c => [111320 * Math.cos((Math.round(c[1] * 10) * Math.PI) / 1800), 110950];
  const apart = (a, b, [x, y]) => Math.hypot((a[0] - b[0]) * x, (a[1] - b[1]) * y);
  const IN_ORDER = new Intl.Collator('el'); // made once, because a comparison that names its language makes one each time
  const EXTRA = 3; // each metre without a recorded sidewalk or pedestrian street counts as this many
  const CROSS = 10; // crossing a street counts as this many metres, so that a route does not change sides for a few steps
  const DETOUR = { both_ends: 0, adequate: 0, level: 0, unknown: 75, one_end: 100, none: 150, not_adequate: 150 }; // metres added to a crossing when ramps matter
  const TINY = { narrow: 2e-7, between: 1e-7 }; // for each metre narrower than 1.5 m, and each that may be
  const JOIN = 1; // stretch ends closer than this are one junction that the source drew twice
  const SCHOOLS = 12; // so many schools near the start are offered
  const SHORT = 30; // metres: a piece of a street without a name that is shorter is only called "Unnamed street"
  const TWICE = 50; // two schools of one name closer than this are one that OpenStreetMap has twice
  const OFF = 20; // from so many metres on, the page says how far a place is from the street where its route starts or ends
  const REACH = 100; // a start or end further than this from every street is refused
  const ASIDE = 10; // metres: when a place lies on steps, and a street without them is this much further, the page says how far away the route starts or ends

  /** What the map knows about walking along a stretch. A side that could not be read never counts as "no sidewalk". */
  function kindOf(p) {
    if (p.link) return p.kind === 'pedestrian' ? 'ped' : 'unknown';
    if (p.footpath) return { path: 'path', steps: 'steps', pedestrian: 'ped' }[p.kind];
    if (p.road_class === 'steps') return 'steps';
    if (p.survey_pedestrian_street || p.road_class === 'pedestrian') return 'ped';
    if (p.need_state === 'ranked') return ['wide', 'mid', 'narrow', 'none'][p.need_level];
    const sides = ['left', 'right'].map(s => p[`existing_sidewalk_${s}_min_m`] ?? p[`survey_sidewalk_${s}_class_m`]);
    return sides.some(v => v && v !== 'none') ? 'part' : 'unknown';
  }

  /** The same for a town with other width classes: a kind for each side, from the rows of its legend and the class of each side.
      When nothing says how to cross (sided is false) a stretch counts by its better side. */
  function kindsOf(legend, read, sided) {
    const rows = legend.filter(([, , v]) => !['none', 'ped', '?'].includes(v[0])).map(([, name, v]) => ({ name, v }));
    return p => {
      if (p.footpath || p.link) return [kindOf(p), kindOf(p)];
      if (p.survey_steps || p.road_class === 'steps') return ['steps', 'steps'];
      if (p.survey_pedestrian_street || p.road_class === 'pedestrian') return ['ped', 'ped'];
      const at = read(p).map(v => (v === 'none' ? 'none' : rows.findIndex(r => r.v.includes(v)))), name = i => (i === 'none' ? i : rows[i]?.name || 'unknown');
      if (p.rebuilt) {
        // its widths are from before the works. Where the source does not say on which part they were, a stretch without a recorded sidewalk stays unknown: no detour leads there
        const k = !p.rebuilt_part || at.some(i => i >= 0) ? 'rebuilt' : 'unknown';
        return [k, k];
      }
      if (sided) return at.map(name);
      const best = Math.max(...at.filter(i => i !== 'none'));
      const k = best >= 0 ? name(best) : at.every(i => i === 'none') ? 'none' : 'unknown';
      return [k, k];
    };
  }

  /** What each kind of a town means, also for a round walk (round.js). 1.5 m is the line, as elsewhere on the map. A class that has 1.5 m inside it, such as 1 to 2 m, is "between".
      The kind "part" (one side read, the other not) is left "unknown" here, so that no round walk counts on it. */
  function levels(legend) {
    const is = { ped: 'good', none: 'none', steps: 'steps', path: 'unknown', rebuilt: 'unknown', unknown: 'unknown' };
    if (!legend) return { ...is, wide: 'good', mid: 'narrow', narrow: 'narrow', part: 'unknown' };
    for (const [, name, classes] of legend) {
      if (classes.some(c => ['none', 'ped', '?'].includes(c))) continue;
      const ends = classes.map(c => { const n = c.replace(/^[<>≤≥]=?/, '').split('-').map(Number); return /^[<≤]/.test(c) ? [0, n[0]] : /^[>≥]/.test(c) ? [n[0], Infinity] : n; });
      is[name] = ends.every(([from]) => from >= 1.5) ? 'good' : ends.every(([, to]) => to <= 1.5) ? 'narrow' : 'between';
    }
    return is;
  }

  /** The streets of a town that the page loads in parts, as build_walk.py packed them. */
  function unpack({ names, classes, rows }, town) {
    const points = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
    return rows.map(([id, district, name, left, right, foot, side, way, at, rebuilt]) => {
      const xy = [];
      for (let i = 0, x = 0, y = 0; i < at.length; i += 2) (x += at[i]), (y += at[i + 1]), xy.push([x / 1e6, y / 1e6]);
      return { id, settlement: town, district, street_name: names[name], survey_sidewalk_left_class_m: classes[left], survey_sidewalk_right_class_m: classes[right],
        survey_pedestrian_street: foot === 'p', survey_steps: foot === 's', in_way: [!!(way & 1), !!(way & 2)], rebuilt, rebuilt_part: rebuilt === 2, left_side_is: points[side], right_side_is: points[(side + 4) % 8], xy };
    });
  }

  /** A footpath may meet a street where the street has no drawn point (`joins`, see scripts/fetch_town_footpaths.py). Such a point is added to the street. */
  function meetInside(stretches, drawn, scale) {
    const nth = new Map(stretches.map((p, i) => [p.id, i]));
    stretches.forEach((p, i) => {
      for (const [id, k] of p.joins || []) {
        const c = drawn[i][k], line = drawn[nth.get(id)], off = [];
        if (!line || line.some(o => o[0] === c[0] && o[1] === c[1])) continue;
        for (let j = 1; j < line.length; j++) off.push(apart(line[j - 1], c, scale) + apart(c, line[j], scale) - apart(line[j - 1], line[j], scale)); // 0 on the line between the two
        line.splice(off.indexOf(Math.min(...off)) + 1, 0, c);
      }
    });
  }

  /** Streets as a network: they meet wherever they share a drawn point. With `ramps` (what is known about crossing each end of a stretch)
      a walker is on one side of a street, goes round corners freely, and changes sides only by crossing at a junction. */
  function network(stretches, { kinds = p => [kindOf(p), kindOf(p)], ramps = null } = {}) {
    const seen = new Map(), key = c => c.join();
    const drawn = stretches.map(p => [...p.xy]), scale = flat(drawn[0][0]); // read once, because a packed row makes its line each time
    meetInside(stretches, drawn, scale);
    for (const xy of drawn) xy.forEach((c, i) => seen.set(key(c), (seen.get(key(c)) || 0) + (i && i < xy.length - 1 ? 1 : 2)));
    const nodes = [], ids = new Map(), grid = new Map(), one = [], first = n => { while (one[n] !== n) n = one[n] = one[one[n]]; return n; };
    const node = c => {
      if (!ids.has(key(c))) {
        const x = Math.floor((c[0] * scale[0]) / JOIN), y = Math.floor((c[1] * scale[1]) / JOIN), n = nodes.push(c) - 1, k = `${x},${y}`;
        one.push(n);
        // every point this close is the same junction, also when three of them stand in a row and the outer two are further apart
        for (const i of [-1, 0, 1]) for (const j of [-1, 0, 1]) for (const o of grid.get(`${x + i},${y + j}`) || []) if (apart(nodes[o], c, scale) < JOIN) one[first(n)] = first(o);
        grid.has(k) ? grid.get(k).push(n) : grid.set(k, [n]);
        ids.set(key(c), n);
      }
      return ids.get(key(c));
    };
    const edges = [];
    for (const [n, p] of stretches.entries()) {
      const whole = drawn[n], last = whole.length - 1, both = kinds(p), known = ramps?.[p.id] || [];
      let from = 0;
      for (let i = 1; i <= last; i++) {
        if (i < last && seen.get(key(whole[i])) < 2) continue;
        const xy = whole.slice(from, i + 1), at = [0];
        for (let j = 1; j < xy.length; j++) at.push(at[j - 1] + apart(xy[j - 1], xy[j], scale));
        edges.push({ p, kinds: both, xy, at, m: at[at.length - 1], a: node(xy[0]), b: node(xy[xy.length - 1]), cross: [(!from && known[0]) || 'unknown', (i === last && known[1]) || 'unknown'], corners: [[], []] });
        from = i;
      }
    }
    for (const e of edges) (e.a = first(e.a)), (e.b = first(e.b));
    // streets that can be reached from each other are in one group, and in one `dry` group when no steps are needed for it
    const joined = some => {
      const head = nodes.map((_, i) => i), top = n => { while (head[n] !== n) n = head[n] = head[head[n]]; return n; };
      for (const e of some) head[top(e.a)] = top(e.b);
      return e => top(e.a);
    };
    const flatOnes = edges.filter(e => e.kinds[0] !== 'steps'), group = joined(edges), dry = joined(flatOnes);
    for (const e of edges) e.group = group(e);
    for (const e of flatOnes) e.dry = dry(e);
    // The corners of a junction lie between neighbouring streets. Without crossings the whole junction is one corner.
    const meet = nodes.map(() => []), links = [];
    for (const e of edges) {
      const n = e.xy.length, turn = (a, b) => Math.atan2((b[1] - a[1]) * scale[1], (b[0] - a[0]) * scale[0]);
      meet[e.a].push({ e, end: 0, turn: turn(e.xy[0], e.xy[1]) }), meet[e.b].push({ e, end: 1, turn: turn(e.xy[n - 1], e.xy[n - 2]) });
    }
    for (const at of meet) {
      const base = links.length;
      at.sort((a, b) => a.turn - b.turn);
      at.forEach(({ e, end }, i) => {
        const after = ramps ? base + i : base, before = ramps ? base + ((i || at.length) - 1) : base;
        e.corners[end] = end ? [before, after] : [after, before]; // the left and the right side of the street as it was drawn
      });
      for (let i = 0; i < (ramps ? at.length : 1); i++) links.push([]);
    }
    const sides = ramps ? [0, 1] : [0];
    for (const e of edges) {
      for (const side of sides) links[e.corners[0][side]].push({ e, side, from: 0, to: e.m, at: e.corners[1][side] }), links[e.corners[1][side]].push({ e, side, from: e.m, to: 0, at: e.corners[0][side] });
      for (const end of [0, 1]) {
        const [l, r] = e.corners[end];
        if (l !== r) links[l].push({ e, end, at: r }), links[r].push({ e, end, at: l });
      }
    }
    // the group with the most metres of street, see ends()
    const most = id => { const m = {}; for (const e of edges) if (id(e) !== undefined) m[id(e)] = (m[id(e)] || 0) + e.m; return +Object.keys(m).sort((a, b) => m[b] - m[a])[0]; };
    return { edges, links, sides, scale, main: { group: most(e => e.group), dry: most(e => e.dry) } };
  }

  const groupOf = (e, noSteps) => (noSteps ? e.dry : e.group);

  /** The nearest place on a street or footpath. A street that only links the measured ones is no place to start or end.
      With a group, only the streets of that group count (see groupOf). null when none is within reach. */
  function snap(net, c, noSteps, group, reach = REACH) {
    const [MX, MY] = net.scale;
    let best = null;
    for (const e of net.edges) {
      if (e.p.link || (noSteps && e.kinds[0] === 'steps') || (group !== undefined && groupOf(e, noSteps) !== group)) continue;
      for (let i = 1; i < e.xy.length; i++) {
        const [a, b] = [e.xy[i - 1], e.xy[i]], dx = (b[0] - a[0]) * MX, dy = (b[1] - a[1]) * MY;
        const t = Math.max(0, Math.min(1, ((c[0] - a[0]) * MX * dx + (c[1] - a[1]) * MY * dy) / (dx * dx + dy * dy || 1)));
        const q = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])], d = apart(c, q, net.scale);
        if (d <= reach && (!best || d < best.d)) best = { e, d, t: e.at[i - 1] + t * (e.at[i] - e.at[i - 1]), c: q };
      }
    }
    return best;
  }

  /** Whether this place lies on steps, which a route without steps leaves for a street further away: X, from snap. */
  function aside(net, c, X, noSteps) {
    const s = noSteps && snap(net, c);
    return !!s && s.e.kinds[0] === 'steps' && X.d - s.d > ASIDE;
  }

  function on(e, t) {
    const i = Math.max(1, e.at.findIndex(v => v >= t - 1e-9)), a = e.xy[i - 1], b = e.xy[i], s = (t - e.at[i - 1]) / (e.at[i] - e.at[i - 1] || 1);
    return [a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1])];
  }
  function slice({ e, from, to }) {
    const lo = Math.min(from, to), hi = Math.max(from, to);
    const xy = [on(e, lo), ...e.xy.filter((_, i) => e.at[i] > lo && e.at[i] < hi), on(e, hi)];
    return from > to ? xy.reverse() : xy;
  }

  /** A list that gives back what has the smallest cost first. */
  function queue() {
    const heap = [], less = (i, j) => heap[i][0] < heap[j][0], swap = (i, j) => ([heap[i], heap[j]] = [heap[j], heap[i]]);
    return {
      get size() { return heap.length; },
      put(cost, item) {
        let i = heap.push([cost, item]) - 1;
        for (let up; i && less(i, (up = (i - 1) >> 1)); i = up) swap(i, up);
      },
      next() {
        const top = heap[0], last = heap.pop();
        if (heap.length) {
          heap[0] = last;
          for (let i = 0, k; (k = 2 * i + 1) < heap.length; i = k) {
            if (k + 1 < heap.length && less(k + 1, k)) k++;
            if (!less(k, i)) break;
            swap(i, k);
          }
        }
        return top;
      },
    };
  }

  const foot = e => ['ped', 'steps', 'path'].includes(e.kinds[0]); // crossing one of these is not crossing traffic, and is not counted

  /** A route as the panel shows it, from its steps along streets and over crossings. */
  function told(steps) {
    const legs = [], crossed = [], by = {}, tally = {};
    for (const { e, side, from, to, end } of steps) {
      if (end !== undefined) {
        if (foot(e)) continue;
        const state = e.cross[end], near = Math.min(6, e.m / 2);
        crossed.push({ p: e.p, state, c: on(e, end ? e.m - near : near), leg: legs.length }), (tally[state] = (tally[state] || 0) + 1);
      } else if (Math.abs(to - from) > 0.01) {
        const l = { p: e.p, kind: e.kinds[side], side, back: from > to, m: Math.abs(to - from), xy: slice({ e, from, to }) };
        legs.push(l), (by[l.kind] = (by[l.kind] || 0) + l.m);
      }
    }
    return { legs, by, m: legs.reduce((s, l) => s + l.m, 0), crossed, over: tally };
  }

  /** The cheapest way from A to B (both from snap), or null when the mapped streets do not connect them. */
  function find(net, A, B, { sidewalk = false, avoidUnknown = true, noSteps = false, avoidRamps = false } = {}) {
    // between ways of the same length, the tiny amounts choose the one with more sidewalk, fewer crossings and, where the two sides of a street differ, the wider side
    const price = (e, side) => {
      const k = e.kinds[side], bad = k === 'none' || k === 'steps' || (avoidUnknown && k === 'unknown'); // a rebuilt sidewalk is one, so no way leads round it
      return noSteps && k === 'steps' ? Infinity : (sidewalk && bad ? EXTRA : 1) + (bad ? 1e-6 : TINY[net.levels?.[k]] || 0);
    };
    const over = ({ e, end }) => (foot(e) ? 0 : sidewalk ? CROSS + (avoidRamps ? DETOUR[e.cross[end]] : 0) : 1e-5);
    const cost = new Float64Array(net.links.length).fill(Infinity), via = [], heap = queue();
    const reach = (n, c, step, prev) => {
      if (!(c < cost[n])) return;
      (cost[n] = c), (via[n] = { step, prev });
      heap.put(c, n);
    };
    for (const side of net.sides) for (const end of [0, 1]) reach(A.e.corners[end][side], Math.abs(A.t - end * A.e.m) * price(A.e, side), { e: A.e, side, from: A.t, to: end * A.e.m });
    const last = new Map(net.sides.flatMap(side => [0, 1].map(end => [B.e.corners[end][side], Math.abs(B.t - end * B.e.m) * price(B.e, side)])));
    for (let best = Infinity; heap.size; ) {
      const [c, n] = heap.next();
      if (c > best) break; // nothing further out can lead to B for less
      if (c > cost[n]) continue;
      if (last.has(n)) best = Math.min(best, c + last.get(n));
      for (const s of net.links[n]) reach(s.at, c + (s.end === undefined ? s.e.m * price(s.e, s.side) : over(s)), s, n);
    }
    const ends = [];
    for (const side of net.sides) {
      for (const end of [0, 1]) {
        const n = B.e.corners[end][side], from = end * B.e.m;
        ends.push({ n, step: { e: B.e, side, from, to: B.t }, c: cost[n] + Math.abs(B.t - from) * price(B.e, side) });
      }
      if (A.e === B.e) ends.push({ step: { e: A.e, side, from: A.t, to: B.t }, c: Math.abs(A.t - B.t) * price(A.e, side) });
    }
    const end = ends.filter(o => o.c < Infinity).sort((a, b) => a.c - b.c)[0];
    if (!end) return null;
    const steps = [end.step];
    for (let n = end.n; n !== undefined; n = via[n].prev) steps.unshift(via[n].step);
    return told(steps);
  }

  /** The cheapest way, also where one end lies on a piece of street that nothing joins to the other end, or only steps, as in the middle of Syntagma Square. That end then moves to
      the nearest street within REACH that is joined to the other one, or both move to the town's main streets. null, or the two ends and which of them moved, also from steps that the place lies on (aside). school: whether the second one is a school. */
  function ends(net, from, to, o, school) {
    const at = (c, group) => snap(net, c, o.noSteps, group), id = s => groupOf(s.e, o.noSteps);
    const A = at(from), B = at(to);
    if (!A || !B) return null;
    const moved = (X, Y) => X && Y && { A: X, B: Y, from: X !== A || aside(net, from, X, o.noSteps), to: Y !== B || aside(net, to, Y, o.noSteps) }, extra = r => r.A.d - A.d + r.B.d - B.d;
    if (id(A) === id(B)) return moved(A, B);
    if (school) return moved(A, at(to, id(A))) || moved(at(from, id(B)), B); // nobody recorded where its gate is, so the route ends on the nearest street that it can reach
    const main = groupOf(net.main, o.noSteps);
    return [moved(at(from, id(B)), B), moved(A, at(to, id(A)))].filter(Boolean).sort((a, b) => extra(a) - extra(b))[0] || moved(at(from, main), at(to, main)) || null;
  }

  /** How many of these points lie on the route's own line. */
  function passed(route, points) {
    const scale = flat(route.legs[0].xy[0]), [MX, MY] = scale;
    return points.filter(c => route.legs.some(({ xy }) => xy.some((b, i) => {
      if (!i) return false;
      const a = xy[i - 1], dx = (b[0] - a[0]) * MX, dy = (b[1] - a[1]) * MY;
      const t = Math.max(0, Math.min(1, ((c[0] - a[0]) * MX * dx + (c[1] - a[1]) * MY * dy) / (dx * dx + dy * dy || 1)));
      return apart(c, [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])], scale) < 3;
    }))).length;
  }

  const KINDS = [['wide', 'w3'], ['mid', 'w2'], ['narrow', 'w1'], ['part', 'outline'], ['ped', 'ped'], ['path', 'osm'], ['steps', 'ink'], ['none', 'w0'], ['rebuilt', 'unknown'], ['unknown', 'unknown']]; // with their colours
  const OVER = [['both_ends', 'w4'], ['adequate', 'ped'], ['level', 'ped'], ['one_end', 'w2'], ['not_adequate', 'w1'], ['none', 'w0'], ['unknown', 'unknown']]; // what is known about a crossing
  const DASH = { steps: '2 3', path: '12 3', rebuilt: '6 5', unknown: '6 5' };

  /** The panel and the map layer. `roads(town)` gives the data of a town when it is first needed:
      {stretches, footpaths, places, crossings} for Agios Nikolaos and Elounda, {stretches, footpaths, legend, read, ramps} for the others, with plan where only planned widths are known,
      and between where the source covers only some streets (scripts/fetch_town_links.py).
      `words` has what follow.js writes with: {num, nice}. `open(p)` shows the card of a stretch, and `miss(kind)` counts what was not found (misses.js). `part()` is the open part of the town, and `way` the route of a link that the visitor followed:
      its two points as lat,lon,lat,lon, and the choices that are on.
      `finder()` gives what the search box looks through (towns.js), for route-places.js.
      `script(file)` loads a script, here round.js, and `spot()` is the street or neighbourhood that is open: {name, c}, or null.
      With six numbers in the link it is a round walk: its start and two junctions on the way (round.js), and its time is among the choices.
      `passes(parts)` draws the streets of these parts of the town as well, and says whether all of them loaded.
      For a walk to a school it is {school}, with the point of the school as lat,lon, or empty when the visitor has yet to choose one. */
  function panel({ map, miss, roads, words, town, part, way, passes, open, script, get, spot, esc, spell, written, plain, finder, fault, T }) {
    const $ = i => document.getElementById(i), nets = {}, group = L.layerGroup().addTo(map);
    const round = m => Math.round(m / 10) * 10, metres = m => (m && round(m) === 0 ? T('route.under') : T('m', { w: round(m) }));
    const CHOICES = ['unknown', 'steps', 'ramps'], ENDS = ['from', 'to'], at = {}, marks = {};
    let area = town, picking = null, routes = null, shown = 'more', names = new Map();
    for (const [n, z] of [['route', 450], ['pick', 660]]) map.createPane(n).style.zIndex = z;
    const lines = L.svg({ pane: 'route', padding: 0.4 });
    const cover = L.rectangle([[34, 19], [42, 30]], { pane: 'pick', renderer: L.svg({ pane: 'pick' }), stroke: false, fillOpacity: 0, bubblingMouseEvents: false, className: 'wk-pick' });
    let wheels = false, carried = false; // whether the visitor chose "Wheelchair, pram", and whether that is why steps are left out
    const turns = { from: 0, to: 0 }, asks = {}, offered = {}; // how often each end was changed, the lists to choose from under the fields, and the schools, hospitals and landmarks of each town
    let toOne = false; // whether the visitor came for a walk to a school, whose list otherwise waits for the start
    let linked = false; // whether the address of the page is that of a route
    const net = () => nets[area], on = k => (net()?.plan ? k === 'steps' : !$(`wk-${k}`).hidden && $(`wk-${k}`).getAttribute('aria-pressed') === 'true'); // with planned widths only, one of the two routes always leaves out steps
    let said = [];
    const say = (key, values, ...more) => ((said = [key, values, ...more]), ($('wk-msg').textContent = [key && T(key, values), ...more.map(([k, v]) => T(k, v))].filter(Boolean).join(' ')));
    let loop = false, time = 'thirty', walks = [], nth = 0, asked = 0; // whether a round walk is wanted, how long, those that were found, and which of them is shown
    const blocks = {}; // for each town its streets without a name, from nameless.js. Where only a point says where one is, it stays "Unnamed street": nobody walks by coordinates
    const block = p => { const b = !p.street_name && blocks[area]?.get(p.id); return b?.how ? b : null; }, lang = () => document.documentElement.lang;
    const street = p => p.street_name || block(p)?.spot || (p.footpath ? T('route.path_unnamed') : T('card.unnamed')); // tells the streets of a route apart
    const road = p => block(p)?.title(lang(), spell) || spell(street(p)); // and what the list calls one
    const paths = L.layerGroup(); // thin lines, so that a visitor sees where footpaths are
    const many = () => net().footpaths.length > 300; // these would slow a phone as a line each, and from far away they would cover the streets
    const showPaths = () => $('walk').open && net() && (many() && map.getZoom() < 15 ? paths.remove() : paths.addTo(map));
    map.on('zoomend', showPaths);

    /** The two points of the route, and the choices that are on, as a link says them. */
    const trip = () => [(loop ? [at.from.c, ...walks[nth].via] : ENDS.map(k => at[k].c)).flatMap(c => [c[1], c[0]]).map(v => +v.toFixed(6)).join(), [...CHOICES.filter(on), ...(loop ? [time] : shown === 'short' ? ['short'] : []), ...(used().some(k => at[k].known?.at && at[k].known.kind !== 'hood.area') ? ['place'] : [])].join('-')];
    const used = () => (loop ? ['from'] : ENDS); // "place" tells the page of who opens the link to look for the name of the school, hospital or landmark at an end
    function address() {
      const [points, chosen] = trip();
      return `${location.origin}/${area}?route=${points}&with=${chosen}${part() ? '&part=' + part() : ''}`;
    }
    const home = () => `#${area}${part() ? '-' + part() : ''}`;
    /** The link under the route. It changes with the route while it is open. */
    function offer() {
      if (!$('wk-way').hidden) Share.offer($('wk-way'), { T, esc }, address(), 'wk', T(loop ? 'round.link_field' : 'route.link_field'));
    }
    /** Shows the route of a link. A point of a street or place that the panel knows gets its name again. */
    function follow([points, chosen]) {
      const v = points.split(',').map(Number), now = chosen.split('-');
      if (!(net().plan ? [4] : [4, 6]).includes(v.length) || !v.every(Number.isFinite)) return pick('from');
      const known = c => [...names.values(), ...net().schools].find(o => apart(o.c, c, net().scale) < 0.5);
      kind(v.length === 6);
      for (const k of CHOICES) $(`wk-${k}`).setAttribute('aria-pressed', now.includes(k));
      linked = true, carried = false, explain();
      if (!net().plan && (!on('unknown') || on('steps') || on('ramps'))) $('wk-opts').open = true; // choices that are not the usual ones are in sight
      shown = now.includes('short') ? 'short' : 'more';
      const stops = v.flatMap((lat, i) => (i % 2 ? [] : [[v[i + 1], lat]]));
      if (loop) {
        length(/twenty|forty-five/.exec(chosen)?.[0] || 'thirty');
        $('walk').scrollIntoView();
        const o = known(stops[0]);
        if (put('from', o?.c || stops[0], o)) pick(null), tour(true, stops.slice(1)), now.includes('place') && again();
        else pick('from');
        return;
      }
      ENDS.forEach((k, i) => { const o = known(stops[i]); set(k, o?.c || stops[i], o); });
      if (!at.from || !at.to) pick(null), say(net().between.length && !net().plan ? 'route.too_far_measured' : 'route.too_far');
      $('walk').scrollIntoView();
      result();
      if (now.includes('place')) again();
    }
    /** The answer is under the choices, which on a phone is below the screen. */
    const result = () => routes && $('wk-sum').scrollIntoView({ block: 'nearest' });

    /** The network of a town, with the rows of its table. */
    function prepare({ plan = false, stretches, legend, read, ramps, footpaths = [], between = [], places = [], schools = [], crossings }) {
      const made = network([...stretches, ...footpaths, ...between], { ramps, kinds: legend && kindsOf(legend, read, !!ramps) });
      const row = (k, c) => [k, c, () => T('route.kind.'+(k === 'none' && ramps ? 'none_here' : k === 'unknown' && plan ? 'plan' : k))];
      const small = t => t[0].toLowerCase() + t.slice(1);
      const widths = legend?.filter(([, , v]) => !['none', 'ped', '?'].includes(v[0])).map(([c, k]) => [k, c, () => T('route.sidewalk', { w: small(T('key.walk.'+k)) })]).reverse();
      const rows = legend ? [...widths, ...KINDS.filter(([k]) => ['ped', 'path', 'steps', 'none', 'rebuilt', 'unknown'].includes(k)).map(([k, c]) => row(k, c))] : KINDS.map(([k, c]) => row(k, c));
      return { ...made, plan, levels: levels(legend), read, legend: !!legend, classes: legend, stretches, footpaths, between, places, schools: schools.map(([name, lon, lat, was = [], middle]) => ({ name, c: [lon, lat], middle, was, school: true })), crossings, ramps, rows, steps: made.edges.some(e => e.kinds[0] === 'steps') };
    }

    function pick(which) {
      picking = which;
      which ? cover.addTo(map) : cover.remove();
      for (const k of ENDS) $(`wk-pick-${k}`).setAttribute('aria-pressed', k === which);
      if (which) which === 'from' ? say('route.press_from') : say('route.press_to');
    }
    /** The walk to a school that a visitor chose on the page /schools, or is about to choose here. Only the start is missing. */
    function toSchool(point) {
      toOne = true, nearby();
      const c = point.split(',').map(Number).reverse(), s = point && net().schools.find(o => [o.c, ...o.was].some(p => apart(p, c, net().scale) < 5));
      if (s) meets(s), set('to', s.c, s), map.setView([s.c[1], s.c[0]], 16, { animate: false });
      pick('from'), say('route.school_start');
      $('walk').querySelector('.f').scrollIntoView(); // the fields matter here, not the lines above them
    }
    const called = s => (s.name ? (lang() !== 'el' && s.en) || written(s.name) : s.street ? T('route.school_near', { street: written(s.street) }) : T('route.school_unnamed'));
    const meets = (s, group) => { const to = snap(net(), s.c, false, group); if (to) s.street = to.e.p.street_name; return to; };
    /** The schools nearest to the start, in a straight line. Those that no street leads to from there are left out. Without a start the list says what to do first. */
    function nearby() {
      const box = $('wk-near'), { schools, scale } = net(), from = at.from?.c;
      $('wk-school').hidden = !schools.length || !(from || toOne); $('wk-clear').hidden = !from && !at.to;
      const close = [], group = from && snap(net(), from).e.group;
      for (const o of from ? schools.map(s => ({ s, d: apart(s.c, from, scale) })).sort((a, b) => a.d - b.d) : []) if (close.length < SCHOOLS && !close.some(x => o.s.name && x.s.name === o.s.name && apart(x.s.c, o.s.c, scale) < TWICE) && meets(o.s, group)) close.push(o);
      box.disabled = !close.length;
      box.innerHTML = `<option value="">${T(!from ? 'route.school_first' : close.length ? 'route.school_choose' : 'route.school_none')}</option>` + close.map(({ s, d }) => `<option value="${schools.indexOf(s)}"${at.to?.known === s ? ' selected' : ''}>${esc(called(s))}, ${metres(d)}</option>`).join('');
    }

    /** Puts an end of the route at a point. known is the street, place or school there, when the panel has its name. false when no street is near. */
    function put(which, c, known) {
      const s = snap(net(), c);
      turns[which]++, ask(which);
      if (!s) return say(net().between.length && !net().plan ? 'route.too_far_measured' : 'route.too_far'), false;
      const end = (at[which] = { c, known, label: () => (end.known && called(end.known)) || (s.e.p.street_name ? T('route.near', { street: written(s.e.p.street_name) }) : s.e.p.footpath ? T('route.near_path') : block(s.e.p) ? T('route.near_unnamed_at', { where: block(s.e.p).where(lang(), written) }) : T('route.near_unnamed')) });
      $(`wk-${which}`).value = at[which].label();
      marks[which]?.remove();
      marks[which] = L.marker([c[1], c[0]], { interactive: false, keyboard: false, icon: L.divIcon({ className: 'wk-mark', html: which === 'from' ? 'A' : 'B', iconSize: [28, 28] }) }).addTo(map);
      nearby();
      say();
      return true;
    }
    function set(which, c, known) {
      if (!net() || !put(which, c, known)) return;
      pick(at.from ? (at.to || loop ? null : 'to') : 'from');
      work(true);
      result();
    }
    cover.on('click', e => set(picking, [e.latlng.lng, e.latlng.lat]));

    /** Takes an end away, and the routes with it, because the field names another place now. Otherwise the old route would stand under a name that it does not lead to. */
    function drop(which) {
      if (!at[which]) return;
      delete at[which], marks[which]?.remove(), delete marks[which];
      nearby(), work(), pick(which);
      if (location.hash.includes('/route/')) history.replaceState(null, '', home());
    }
    /** Finds what was typed at one end. The whole name of a street or place of the routes is taken at once. For the rest route-places.js asks the search box. */
    async function named(which) {
      const field = $(`wk-${which}`), text = field.value.trim(), typed = plain(text);
      if (!net()) return; // start() looks again at what was typed before the streets were there
      if (at[which] && text === at[which].label()) return; // the end that is there already
      drop(which);
      if (typed.length < 3) return;
      // a name may be typed in Greek or in Latin letters, in either language of the page
      const a = area, forms = o => [plain(o.name), plain(latin(o.name)), plain(o.en || '')], same = o => forms(o).includes(typed), begin = () => [...names.values()].filter(o => forms(o).some(n => n.includes(typed)));
      const street = typed.replace(/[ ,]+\d{1,4} ?[a-zα-ω]?$/, ''); // the map has no house numbers
      const known = [...names.values()].find(same) || (street !== typed && [...names.values()].find(o => forms(o).includes(street))), more = (offered[a] || []).filter(same);
      // a bus stop called Νοσοκομείο is not what somebody means who types that, unless nothing else has the name
      if (known && !known.stop && !more.length) return set(which, known.c, known);
      const turn = ++turns[which], left = () => turn !== turns[which] || a !== area || !$('walk').open;
      say('route.loading');
      try {
        const [x, f] = await Promise.all([import('./route-places.js'), finder()]);
        if (left()) return;
        const found = await x.look({ typed: text, town: a, finder: f, script, named: n => names.get(plain(n)), same: n => same({ name: n }), here: (p, q) => apart(p, q, net().scale) });
        if (left()) return;
        say();
        if (found.centre && !known) return say(f.lacking ? 'street.some_missing' : 'street.no_centre'), miss('search');
        const begun = found.sure || found.choices ? [] : begin();
        // a name of the routes that the search does not have, or has only from another letter on
        if (begun.length) return known || begun.length === 1 ? go(which, known || begun[0]) : choices(which, begun.slice(0, 8), Math.max(0, begun.length - 8));
        if (found.sure) return go(which, found.sure);
        if (found.choices) return choices(which, found.choices, found.more);
        const { elsewhere: o, guesses } = found;
        if (guesses.length) choices(which, guesses, 0, () => Guess.lead(T));
        if (o) say(o.street ? 'route.elsewhere_street' : 'route.elsewhere', { name: called(o), town: o.next?.length ? o.next[+(lang() === 'el')] : T('area.'+o.town), here: T('area.'+a) });
        else if (!guesses.length) f.lacking ? say('street.some_missing') : (say('route.not_found'), miss('search'));
      } catch (e) {
        if (left()) return;
        fault(e, 'looking for a place of a route'), say('not_loaded');
        const begun = begin();
        if (begun.length) choices(which, begun.slice(0, 8), Math.max(0, begun.length - 8));
      }
    }
    /** Takes a place for an end of the route, or says how far the nearest street with routes is from it. */
    function go(which, o) {
      const c = door(net(), o);
      if (c) return set(which, c, end(o, c));
      ask(which), pick(which); // the end can still be pressed on the map
      say('route.outside', { name: called(o), far: Find.far(o.outside || snap(net(), o.at, false, undefined, Infinity).d, T), town: T('area.'+area) });
    }
    /** The place as this panel keeps it: a school is the one that the list under the fields has, where that has it. */
    const end = (o, c) => (o.at ? (o.school && net().schools.find(s => s.name === o.name && apart(s.c, c, net().scale) < TWICE)) || { ...o, c } : o);
    /** The list under a field, empty without places. lead() gives the line above it. */
    function ask(which, places, more, lead) {
      const box = asks[which], [line, list, rest] = box.children;
      box.show = places && (() => {
        line.textContent = lead();
        list.innerHTML = places.map(o => `<button>${esc(called(o))}<br><span class="s">${esc([T(o.kind || 'route.street'), o.next?.length ? o.next[+(lang() === 'el')] : o.part && T('town.district', { n: o.part }), o.outside && T('route.far', { far: Find.far(o.outside, T) })].filter(Boolean).join(', '))}</span></button>`).join('');
        rest.textContent = more ? T('route.more_places', { n: more }) : '';
        [...list.children].forEach((b, i) => (b.onclick = () => (go(which, places[i]), $(`wk-pick-${which}`).focus({ preventScroll: true }))));
      });
      box.show ? box.show() : (line.textContent = list.innerHTML = rest.textContent = '');
      list.hidden = !places;
    }
    function choices(which, places, more, lead = () => T('route.which')) {
      ask(which, places, more, lead), asks[which].scrollIntoView({ block: 'nearest' });
    }
    for (const k of ENDS) {
      asks[k] = document.createElement('div');
      asks[k].id = `wk-ask-${k}`, asks[k].className = 'wk-ask';
      asks[k].innerHTML = `<p class="s" role="status"></p><div class="b" role="group" aria-labelledby="wk-ask-${k}-line" hidden></div><p class="s"></p>`;
      asks[k].firstChild.id = `wk-ask-${k}-line`;
      $(`wk-${k}`).parentNode.after(asks[k]);
    }
    /** Adds the schools, hospitals and landmarks to the names offered while one types. They come when the visitor goes to a field. */
    async function widen() {
      const a = area;
      if (!net() || offered[a]?.whole) return;
      const [x, f] = await Promise.all([import('./route-places.js'), finder()]);
      if (offered[a]?.whole) return;
      offered[a] = Object.assign(x.all(f, a), { whole: !f.lacking }); // asked for again when something did not come
      if (a === area) suggest();
    }
    /** Names the ends of a route that somebody sent, where they are schools, hospitals or landmarks. */
    async function again() {
      const a = area, was = { ...turns };
      try { await widen(); } catch { return; } // the route is there, and its ends say which street is near
      if (a !== area) return;
      for (const k of used()) if (at[k] && !at[k].known && turns[k] === was[k]) {
        const { c } = at[k], near = offered[a].find(o => apart(o.at, c, net().scale) < 500 && apart(door(net(), o) || [0, 0], c, net().scale) < 1);
        if (near) (at[k].known = end(near, c)), ($(`wk-${k}`).value = at[k].label());
      }
      if (routes) loop ? draw() : route();
      linked && offer();
    }

    function work(fit) {
      if (loop) return tour(fit);
      route(fit);
      through();
    }
    function through() {
      // the parts of the town that either route goes through
      const parts = routes ? [...new Set([...routes.more.legs, ...routes.short.legs].map(l => l.p.district).filter(Boolean))] : [], now = routes;
      passes(parts).then(all => all || now !== routes || say('not_loaded'));
    }
    let guide = null; // the walk that is being followed, from follow.js
    function wipe() {
      guide?.stop(), (guide = null);
      group.clearLayers(), (routes = null);
      $('wk-out').hidden = true, ($('wk-sum').textContent = '');
      map.getPane('roads').style.opacity = '';
    }
    const frame = (...ways) => map.fitBounds(L.latLngBounds(ways.flatMap(r => r.legs).flatMap(l => l.xy.map(c => [c[1], c[0]]))).pad(0.15), { maxZoom: 18 });

    // ---- a round walk
    /** Switches between a route to another place and a round walk. */
    function kind(now) {
      loop = now, asked++;
      $('wk-there').setAttribute('aria-pressed', !now), $('wk-round').setAttribute('aria-pressed', now);
      $('wk-end').hidden = now, $('wk-long').hidden = !now, $('wk-how-round').hidden = !now, $('wk-how-routes').hidden = now;
    }
    function length(now) {
      time = now;
      for (const b of $('wk-long').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.time === now);
    }
    const wanted = () => ({ noSteps: on('steps'), avoidUnknown: on('unknown'), avoidRamps: on('ramps') });
    /** Looks for round walks from the start, or for the one of a link that goes by the junctions `via`. */
    async function tour(fit, via) {
      wipe(), (walks = []), (nth = 0);
      const mine = ++asked;
      if (!at.from || !net()) return;
      say('round.looking');
      try {
        await script('round.js');
      } catch (e) {
        fault(e, 'loading the round walks');
        return mine === asked && say('not_loaded');
      }
      await new Promise(done => setTimeout(done, 30)); // so that the line above is seen first
      if (mine !== asked) return;
      const o = wanted(), A = snap(net(), at.from.c, o.noSteps), minutes = Round.MINUTES[time];
      if (!A) return say('route.no_way_steps');
      const is = net().levels;
      if (via) {
        const walk = Round.again(net(), is, A, via, minutes, o);
        if (!walk) return say('round.gone');
        walks = [walk];
      } else {
        const found = Round.suggest(net(), is, A, minutes, o);
        walks = found.walks;
        if (!walks.length) return found.best === null ? say('round.none', { n: minutes }) : say('round.none_good', { n: minutes, p: Math.floor(100 * found.best) });
      }
      stroll(fit, A, begun(A)), result();
    }
    /** Says so when a round walk without steps, from a place on steps, starts on another street, and returns whether it does. */
    const begun = A => {
      const moved = aside(net(), at.from.c, A, on('steps'));
      moved ? say(null, null, ['route.moved_from', { m: metres(A.d) }]) : say();
      return moved;
    };
    function stroll(fit, A, said) {
      const walk = walks[nth];
      routes = { more: walk, short: walk, same: true, ends: { from: { ...A, said } }, avoidRamps: on('ramps'), noSteps: on('steps') };
      draw(), through();
      if (fit) frame(walk);
    }
    /** The next suggestion. The one of a link came alone, so the others are looked for now. */
    function another() {
      const o = wanted(), first = walks[nth];
      if (walks.length === 1) walks = [first, ...Round.suggest(net(), net().levels, snap(net(), at.from.c, o.noSteps), Round.MINUTES[time], o).walks.filter(w => !Round.same(w, first))];
      if (walks.length === 1) return say('round.no_other');
      nth = (nth + 1) % walks.length;
      const A = snap(net(), at.from.c, o.noSteps);
      stroll(true, A, begun(A));
    }
    /** What the round walk consists of, in one paragraph. */
    function tale({ m, levels: v, by: { rebuilt = 0 } }) {
      const part = (key, n) => n >= 5 && T(key, { n: metres(n) });
      return [T('round.sum', { m: metres(m), n: Math.round(m / Round.PACE) }), T('round.good', { n: metres(v.good), p: Math.round((100 * v.good) / m) }), T('round.narrow', { n: metres(v.narrow + v.none) }), part('round.between', v.between), part('round.steps', v.steps), part('route.sum.rebuilt', rebuilt), T('route.sum.dark', { n: metres(v.unknown - rebuilt) })].filter(Boolean).join(' ');
    }

    /** The metres in a straight line from a school, hospital, station or square to the street where the route starts or ends, which the route does not count. 0 where they are few,
        and where the message above the routes has them (said). A neighbourhood has no such point: where its name stands on the map says little. */
    function off(which) {
      const { c, d, said } = (routes[shown].ends || routes.ends)[which], o = at[which].known, point = o && o.kind !== 'hood.area' && (o.at || o.middle || ((o.school || o.kind) && o.c)), m = point ? apart(point, c, net().scale) : 0;
      return round(m) < OFF || (said && Math.abs(d - m) < 10) ? 0 : m;
    }

    function route(fit) {
      wipe();
      if (!at.from || !at.to || !net()) return;
      if (net().plan) return stepless(fit);
      const noSteps = on('steps'), avoidUnknown = on('unknown'), avoidRamps = on('ramps');
      const o = { noSteps, avoidUnknown }, school = !!(at.to.known?.school || at.to.known?.gate), both = ends(net(), at.from.c, at.to.c, o, school), { A, B } = both || {};
      const short = both && find(net(), A, B, o);
      const noWay = noSteps ? 'route.no_way_steps' : 'route.no_way';
      if (!short) return miss('route'), say(noWay);
      if (short.m < 1) return say('route.same_place');
      const moved = [both.from && ['route.moved_from', { m: metres(A.d) }], both.to && !school && ['route.moved_to', { m: metres(B.d) }]].filter(Boolean);
      moved.length ? say(noWay, {}, ...moved) : say();
      const more = find(net(), A, B, { ...o, sidewalk: true, avoidRamps });
      const alike = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])].every(k => Math.abs((a[k] || 0) - (b[k] || 0)) < 1);
      routes = { more, short, avoidRamps, noSteps, ends: { from: { ...A, said: both.from }, to: { ...B, said: both.to && !school } }, same: more.m - short.m < 1 && (!net().ramps || (alike(more.by, short.by) && alike(more.over, short.over))) };
      draw();
      if (fit) frame(more, short);
    }

    /** The two routes of a town of which only planned widths are known: the shortest one, and one without the steps that the data marks. A place on steps moves
        the ends of the second one only (moved), so that the first still tells of the steps there. stuck: every way has steps, so only the shortest is shown. */
    function stepless(fit) {
      const way = o => { const e = ends(net(), from.c, to.c, o), r = e && find(net(), e.A, e.B, o); return r && { ...r, ends: { from: { ...e.A, said: e.from }, to: { ...e.B, said: e.to } } }; }, { from, to } = at;
      const short = way({ avoidUnknown: false }), flat = way({ noSteps: true, avoidUnknown: false });
      if (!short) return miss('route'), say('route.no_way');
      if (short.m < 1) return say('route.same_place');
      const moved = flat && ENDS.some(k => flat.ends[k].said), stuck = !!short.by.steps && (!flat || (moved && flat.m < 10)); // both ends moved to one place: there is no walk left
      const same = stuck || !short.by.steps, more = same ? short : flat;
      say(null, null, ...ENDS.flatMap(k => (more.ends[k].said ? [['route.moved_'+k, { m: metres(more.ends[k].d) }]] : [])));
      routes = { more, short, stuck, same, moved: moved && !same, noSteps: true, ends: more.ends };
      draw();
      if (fit) frame(more, short);
    }
    /** Whether the route that is shown leaves out steps. */
    const spared = () => on('steps') && !routes.stuck && !(net().plan && shown === 'short' && !routes.same);
    /** What the two routes of such a town differ in, in one paragraph. */
    function apartBy({ more, short, same, stuck, moved }) {
      const n = metres(short.by.steps || 0), longer = round(more.m) - round(short.m);
      return stuck ? T('route.plan.stuck', { m: metres(short.m), n }) : same ? T('route.plan.same', { m: metres(short.m) }) : moved ? T('route.plan.moved', { m: metres(more.m), m2: metres(short.m), n }) : longer > 0 ? T('route.plan.longer', { m: metres(longer), n }) : T('route.plan.equal', { n });
    }

    const good = s => ['both_ends', 'adequate', 'level'].includes(s), bad = x => x.crossed.filter(c => !good(c.state) && c.state !== 'unknown'); // crossings where a ramp is missing
    /** Draws a route on the map, and the other one thinly. */
    function paint(r, other) {
      const color = k => net().rows.find(v => v[0] === k)[1];
      group.clearLayers();
      map.getPane('roads').style.opacity = 0.35;
      const line = (xy, cls, weight, dashArray) => L.polyline(xy.map(c => [c[1], c[0]]), { renderer: lines, pane: 'route', interactive: false, weight, dashArray, lineCap: 'butt', className: `wk-line wk-${cls}` }).addTo(group);
      if (other) for (const l of other.legs) line(l.xy, 'ink', 3, '3 5');
      for (const l of r.legs) line(l.xy, 'ink', 11);
      for (const l of r.legs) DASH[l.kind] ? (line(l.xy, 'land', 7), line(l.xy, color(l.kind), 7, DASH[l.kind])) : line(l.xy, color(l.kind), 7);
      for (const { c, state } of bad(r)) L.circleMarker([c[1], c[0]], { renderer: lines, pane: 'route', interactive: false, radius: 6, weight: 3, className: `wk-dot wk-${OVER.find(o => o[0] === state)[1]}` }).addTo(group);
    }

    /** "Guide me": follow.js follows the route that is shown. What it needs from here is its data, and another route when the visitor left this one. */
    async function walkAlong() {
      const route = routes[shown], n = net(), named = new Map();
      say('route.loading');
      try {
        await Promise.all([script('follow.js'), script('finds.js')]);
      } catch (e) {
        fault(e, 'loading the guide');
        return route === routes?.[shown] && say('not_loaded');
      }
      if (route !== routes?.[shown] || n !== net()) return; // another route was chosen meanwhile
      say();
      for (const p of n.stretches) if (p.street_name) named.has(p.street_name) ? named.get(p.street_name).push(p) : named.set(p.street_name, [p]);
      const o = { noSteps: spared(), avoidUnknown: on('unknown') }, best = !n.plan && (loop || shown === 'more') ? { ...o, sidewalk: true, avoidRamps: on('ramps') } : o, to = loop ? at.from : at.to;
      guide = Follow.start({
        ...words, map, T, spell, written, fault, net: n, route, loop, paint, crossings: on('ramps'), sides: n.read,
        middle: (p, side) => !!p.street_name && Finds.divided(p, side, named.get(p.street_name) || []),
        // the point stays in the page: it is no start of the panel, so that no address and no link holds it
        again(c) {
          const A = snap(n, c, o.noSteps), B = A && snap(n, to.c, o.noSteps, groupOf(A.e, o.noSteps)), way = B && find(n, A, B, best);
          return way?.legs.length ? way : null;
        },
        done() { (guide = null), draw(), $('wk-go').scrollIntoView({ block: 'center' }), $('wk-go').focus({ preventScroll: true }); },
      });
    }

    function draw() {
      const { more, short, same, avoidRamps, noSteps } = routes, r = routes[shown], other = shown === 'more' ? short : more, { rows, ramps, crossings, steps } = net();
      paint(r, same ? null : other);
      const cols = same ? [short] : [more, short], none = x => (x.by.none || 0) + (x.by.steps || 0), dark = x => x.by.unknown || 0, works = x => x.by.rebuilt || 0, walk = x => x.m - none(x) - dark(x) - works(x) - (x.by.path || 0), hindered = r.legs.reduce((n, l) => n + (l.p.in_way?.[l.side] && !l.p.rebuilt ? l.m : 0), 0), longer = round(more.m) - round(short.m);
      const name = avoidRamps ? T('route.name.chosen') : T('route.name.more');
      // two figures that read the same are said once: "0 m instead of 0 m" tells nobody anything
      const both = f => { const [n, n2] = [metres(f(more)), metres(f(short))]; return same ? n2 : T(n === n2 ? 'route.sum.both' : 'route.sum.instead', { n, n2 }); };
      // how much of the sidewalk is narrow, and the footpaths, are said where there are any: "sidewalk: 800 m" alone would hide them
      const level = l => x => Object.entries(x.by).reduce((m, [k, v]) => m + ((k === 'part' ? 'between' : net().levels[k]) === l ? v : 0), 0), tight = level('narrow'), maybe = level('between');
      const some = (key, f) => cols.some(x => f(x) >= 5) && T(key, { n: both(f) });
      const sum = loop ? tale(short) : net().plan ? apartBy(routes) : [same ? T('route.sum.same', { m: metres(short.m) }) : longer > 0 ? T('route.sum.longer', { name, m: metres(longer) }) : T('route.sum.equal', { name }), T('route.sum.walk', { n: both(walk) }), some('route.sum.narrow', tight), some('route.sum.between', maybe), T('route.sum.bare', { n: both(none) }), some('route.sum.path', x => x.by.path || 0), some('route.sum.rebuilt', works), T('route.sum.dark', { n: both(dark) })].filter(Boolean).join(' ');
      $('wk-sum').textContent = sum.replace(/\.\.(?= |$)/g, '.'); // the Greek for metres ends in a full stop
      const head = net().plan ? T('route.plan.flat') : avoidRamps ? T('route.chosen') : T('route.more');
      $('wk-more').textContent = head;
      $('wk-share').textContent = T(loop ? 'round.share' : 'route.link');
      $('wk-another').hidden = !loop;
      $('wk-go').hidden = $('wk-go-note').hidden = !navigator.geolocation || !matchMedia('(any-pointer:coarse)').matches; // for what one carries while walking
      const middle = ENDS.some(k => at[k]?.known?.typed), school = !loop && at.to.known?.school;
      const away = k => { const o = at[k].known, m = off(k); return m && T(!loop && (o.gate || (o.school && k === 'to')) ? 'route.off' : k === 'to' ? 'route.off_to' : 'route.off_from', { name: esc(called(o)), m: metres(m) }); }; // the sentence before has the name already
      $('wk-note').innerHTML = [loop && short.twice * short.m >= 20 && T('round.twice', { n: metres(short.twice * short.m) }), !loop && at.from.known?.gate && T('route.entrance_from', { name: esc(called(at.from.known)) }), away('from'), school && T('route.school_gate'), !loop && !school && at.to.known?.gate && T('route.entrance_to', { name: esc(called(at.to.known)) }), !loop && away('to'), middle && T('route.middle'), noSteps && spared() && T('route.left_out'), !steps && !wheels && T('route.no_steps_marked'), ramps && T('route.over.'+area, { all: r.crossed.length, bad: bad(r).length, level: r.over.level || 0, dark: r.over.unknown || 0 }),
        hindered >= 5 && T('route.way.'+area, { n: metres(hindered) }),
        !net().plan && dark(r) * 2 >= r.m && `<b>${T('route.mostly_unknown')}</b>`,
        !net().plan && dark(r) >= 5 && T('route.gap', { n: Math.max(1, Math.round((100 * dark(r)) / r.m)) })].filter(Boolean).map(t => `<span>${t}</span>`).join(' ');
      const count = (key, c, label, f) => `<tr class="cr"><th scope="row">${key}${label}</th>${cols.map(x => `<td>${f(x)}</td>`).join('')}</tr>`;
      const over = ramps ? OVER.filter(([k]) => cols.some(x => x.over[k])).map(([k, c]) => count(`<i class="dot" style="background:var(--${c})"></i>`, c, T('route.cross.'+k), x => x.over[k] || 0)).join('')
        : crossings ? count('', '', T('route.crossings'), x => passed(x, crossings) || T('route.none_recorded')) : '';
      $('wk-tab').innerHTML = `<thead><tr><th scope="col">${T('route.along')}</th>${same ? '' : `<th scope="col">${head}</th>`}<th scope="col">${T(loop ? 'round.column' : 'route.short')}</th></tr></thead><tbody>${rows.filter(([k]) => cols.some(x => x.by[k])).map(([k, c, label]) => `<tr><th scope="row"><i class="wk-key${['unknown', 'rebuilt', 'path'].includes(k) ? ' un-key' : k === 'steps' ? ' st-key' : ''}" style="--c:var(--${c})"></i>${label()}</th>${cols.map(x => `<td>${metres(x.by[k] || 0)}</td>`).join('')}</tr>`).join('')}<tr class="sum"><th scope="row">${T(loop ? 'round.whole' : 'route.whole')}</th>${cols.map(x => `<td>${metres(x.m)}</td>`).join('')}</tr>${over}</tbody>`;
      $('wk-which').hidden = same;
      for (const k of ['more', 'short']) $(`wk-${k}`).setAttribute('aria-pressed', k === shown);
      // one entry for each street, or for each side of it where the route changes sides
      const legs = [], turns = r.crossed.filter(c => c.p.street_name || block(c.p));
      r.legs.forEach((l, i) => {
        const last = legs.at(-1), name = l.p.kind === 'gap' ? last?.name || street(r.legs[1]?.p || l.p) : street(l.p), // a gap belongs to the street it leads from
           across = last?.name === name && turns.some(c => c.leg === i && street(c.p) === name);
        if (last?.name !== name || across) legs.push({ name, m: 0, by: {}, top: l, first: i });
        const s = legs.at(-1);
        s.m += l.m, (s.by[l.kind] = (s.by[l.kind] || 0) + l.m), (s.last = i);
        if (l.m > s.top.m || s.top.p.kind === 'gap') s.top = l;
      });
      // short pieces of streets without a name, such as those inside a large junction, are one line without saying where: that takes longer to read than to walk
      const list = legs.reduce((all, s) => {
        const last = all.at(-1);
        s.short = !!block(s.top.p) && s.m < SHORT;
        if (!s.short || !last?.short) return [...all, s];
        last.m += s.m, (last.last = s.last);
        for (const [k, m] of Object.entries(s.by)) last.by[k] = (last.by[k] || 0) + m;
        if (s.top.m > last.top.m) last.top = s.top;
        return all;
      }, []);
      const tell = s => {
        const p = s.top.p, here = bad(r).filter(c => c.leg > s.first - (s.first === 0) && c.leg <= s.last + 1).length;
        const kinds = rows.filter(([k]) => s.by[k]).map(([k, , label]) => (Object.keys(s.by).length > 1 ? `${label()}: ${metres(s.by[k])}` : label()));
        return [ramps && !['ped', 'steps', 'path'].includes(s.top.kind) && T('route.side.'+p[s.top.side ? 'right_side_is' : 'left_side_is']), ...kinds, p.rebuilt && s.by.unknown && T('route.works_somewhere'), here && T('route.here.'+area, { n: here })].filter(Boolean).join('. ').replace(/\.\.(?= |$)/g, '.');
      };
      const osm = s => s.top.p.footpath || s.top.p.link; // these have no card
      $('wk-list').innerHTML = list.map((s, i) => `<li>${osm(s) ? '<div class="go">' : `<button class="go" data-i="${i}">`}<b>${s.short ? T('card.unnamed') : road(s.top.p)}</b>, ${metres(s.m)}<br><span class="s">${tell(s)}${osm(s) ? `. <a href="https://www.openstreetmap.org/${esc(s.top.p.id.replace(/-\d+$/, ''))}">OpenStreetMap</a>, ${esc(s.top.p.date)}` : ''}</span>${osm(s) ? '</div>' : '</button>'}</li>`).join('');
      $('wk-list').querySelectorAll('button').forEach(b => (b.onclick = () => open(list[b.dataset.i].top.p)));
      $('wk-out').hidden = false;
      offer();
      if (linked) history.replaceState(null, '', `${home()}/route/${trip().join('/')}`);
    }

    function clear() {
      for (const k of ENDS) turns[k]++, ask(k), delete at[k], marks[k]?.remove(), delete marks[k], ($(`wk-${k}`).value = '');
      net() ? nearby() : ($('wk-school').hidden = $('wk-clear').hidden = true); // the streets of another town are still to come
      shown = 'more', (walks = []), pick(null), say(), work();
      toOne = false, linked = false, ($('wk-way').hidden = true), $('wk-share').setAttribute('aria-expanded', 'false');
      if (location.hash.includes('/route/')) history.replaceState(null, '', home());
    }
    function list() {
      const { stretches, footpaths, places, scale } = net();
      names = new Map();
      for (const o of places) if (!/^(Bus stop|School or|Health or)/.test(o.name) && snap(net(), o.xy) && !names.has(plain(o.name))) names.set(plain(o.name), { name: o.name, c: o.xy, kind: 'place.'+o.kind, stop: o.kind === 'bus_stop', gate: ['school', 'health'].includes(o.kind) });
      for (const [k, o] of middles(stretches, scale, plain)) names.set(k, { ...o, typed: true });
      paths.clearLayers();
      const thin = footpaths.map(p => p.xy.map(c => [c[1], c[0]]));
      for (const line of many() ? [thin] : thin) L.polyline(line, {
        renderer: lines, pane: 'route', interactive: false, weight: 2, dashArray: '4 3', className: 'wk-line wk-osm' }).addTo(paths);
      showPaths();
      suggest();
    }
    /** The names offered while one types, as the page writes them. Two that are spelled alike in Latin letters are one. */
    const suggest = () => ($('wk-names').innerHTML = [...new Set([...names.values(), ...(offered[area] || [])].map(called))].sort(IN_ORDER.compare).map(n => `<option value="${esc(n)}">`).join(''));
    /** What the panel offers and explains depends on what the town's data holds. */
    function dress() {
      const { plan, ramps, steps, footpaths, between, legend } = net(), put = (i, show, key) => (($(i).hidden = !show), show && key && (($(i).dataset.t = key), ($(i).innerHTML = T(key))));
      if (plan) kind(false); // nothing says how good a round walk would be, so there is none
      for (const i of ['wk-kind', 'wk-opts']) $(i).hidden = plan;
      for (const [i, key] of [['intro', 'intro'], ['limits', 'limits'], ['how-routes', 'method']]) put('wk-'+i, true, plan ? 'route.plan.'+key : 'route.'+key);
      put('wk-steps', steps), put('wk-ramps', !!ramps, 'route.avoid_ramps.'+area), put('wk-dashed', footpaths.length, many() ? 'route.dashed_near' : 'route.dashed');
      put('wk-how', !plan, ramps ? 'route.method.'+area : legend ? 'route.method_better' : 'route.method_paths');
      put('wk-only', legend || plan, footpaths.length ? 'route.method_osm' : 'route.method_mapped'), put('wk-links', between.length, plan ? 'route.plan.links' : 'route.method_links');
    }
    /** "Wheelchair, pram" beside the views (features/who-fits.js) also leaves out steps, until the visitor presses the button here or chooses another view.
        A route link that is followed keeps its own choices. */
    function carry() {
      const now = 'wheels' in $('walk').dataset;
      if (now !== wheels) {
        wheels = now;
        const pressed = $('wk-steps').getAttribute('aria-pressed') === 'true';
        if (now ? !pressed : carried) $('wk-steps').setAttribute('aria-pressed', now), work();
        carried = now && !pressed;
      }
      explain();
    }
    /** Says why steps are left out and how to change it, or that this town's data cannot tell. */
    function explain() {
      const key = wheels && net() && !net().plan && (net().steps ? carried && 'route.wheels' : 'route.no_steps_marked');
      $('wk-wheels').hidden = !key;
      if (key) $('wk-opts').open = true; // the button that it names is in there
      if (key) ($('wk-wheels').dataset.t = key), ($('wk-wheels').innerHTML = T(key));
    }
    /** Runs when the panel opens and when the town changes while it is open. */
    async function start() {
      const a = area;
      if (!nets[a]) {
        say('route.loading');
        try {
          const [data, unnamed] = await Promise.all([roads(a), import('./nameless.js').then(f => f.places(a)).catch(() => null)]); // without it the routes work, and say only "Unnamed street"
          (blocks[a] = unnamed), (nets[a] = prepare(data));
        } catch (e) {
          fault(e, 'loading the routes of ' + a);
          if (a === area) say('not_loaded');
          return;
        }
        if (a !== area || !$('walk').open) return;
        say();
      }
      dress(), carry(), list(), nearby();
      if (way) {
        const link = way;
        way = null;
        return link.school === undefined ? follow(link) : toSchool(link.school);
      }
      for (const k of loop ? ['from'] : ENDS) if (!at[k]) named(k);
      at.from || pick('from');
    }

    for (const k of ENDS) {
      // a name counts once, when the visitor is done with it. The engine of iPhones sends no change for Enter while it offers names from the list
      let typed = false;
      const done = () => { if (typed) (typed = false), named(k); };
      $(`wk-${k}`).oninput = () => ((typed = true), turns[k]++, ask(k));
      $(`wk-${k}`).addEventListener('focus', () => widen().catch(() => {})); // without them the names of the streets are offered
      $(`wk-${k}`).onchange = done;
      $(`wk-${k}`).onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) setTimeout(done); }; // after a name that Enter takes from the list
      $(`wk-pick-${k}`).onclick = () => (pick(picking === k ? null : k), picking || say());
    }
    $('wk-near').onchange = e => {
      const s = net().schools[e.target.value];
      if (e.target.value && s) set('to', s.c, s);
    };
    for (const k of CHOICES) $(`wk-${k}`).onclick = e => (e.currentTarget.setAttribute('aria-pressed', e.currentTarget.getAttribute('aria-pressed') !== 'true'), k === 'steps' && ((carried = false), explain()), work());
    for (const [k, now] of [['there', false], ['round', true]]) $(`wk-${k}`).onclick = () => {
      if (loop === now) return;
      kind(now);
      const here = now && !at.from && net() && spot();
      if (here && snap(net(), here.c)) return set('from', here.c, here);
      say(), work(true);
      pick(!at.from ? 'from' : now || at.to ? null : 'to');
    };
    for (const b of $('wk-long').querySelectorAll('button')) b.onclick = () => (length(b.dataset.time), work(true));
    $('wk-another').onclick = another;
    $('wk-go').onclick = walkAlong;
    for (const k of ['more', 'short']) $(`wk-${k}`).onclick = () => ((shown = k), draw());
    $('wk-share').onclick = () => (($('wk-way').hidden = !$('wk-way').hidden), $('wk-share').setAttribute('aria-expanded', !$('wk-way').hidden), offer());
    $('wk-clear').onclick = () => (clear(), pick('from'), $('wk-pick-from').focus({ preventScroll: true }));
    $('walk').addEventListener('wheels', () => $('walk').open && carry());
    $('walk').ontoggle = () => ($('walk').open ? start() : (paths.remove(), clear()));
    return {
      /** The keyboard picks the point in the middle of the map. false when no point is being picked. */
      middle() {
        const c = map.getCenter();
        return !!picking && (set(picking, [c.lng, c.lat]), true);
      },
      relabel() {
        suggest(), net() && nearby();
        for (const k of ENDS) asks[k].show?.();
        for (const k of ENDS) if (at[k]) $(`wk-${k}`).value = at[k].label();
        say(...said);
        if (routes && !guide) draw();
        guide?.relabel();
      },
      town(a) {
        if (a === area) return;
        area = a;
        if ($('walk').open) paths.remove(), clear(), start();
      },
    };
  }
  /** Where a route can end for a place (from route-places.js): its own point, or when that lies far inside its grounds the nearest point of the street beside them. null when no street is near. */
  function door(net, o) {
    if (!o.at) return o.c;
    if (snap(net, o.at)) return o.at;
    const beside = o.outside ? null : net.edges.filter(e => e.p.id === o.id);
    return beside?.length ? snap({ edges: beside, scale: net.scale }, o.at, false, undefined, Infinity).c : null;
  }
  /** Each street by its plain name, {name, c}: c is the point of the street nearest its middle. */
  function middles(stretches, scale, plain) {
    const streets = new Map();
    for (const p of stretches) if (p.street_name) streets.has(p.street_name) ? streets.get(p.street_name).push(p) : streets.set(p.street_name, [p]);
    return new Map([...streets].map(([name, v]) => {
      const pts = v.flatMap(p => p.xy), mid = [0, 1].map(i => pts.reduce((s, c) => s + c[i], 0) / pts.length);
      return [plain(name), { name, c: pts.reduce((a, c) => (apart(c, mid, scale) < apart(a, mid, scale) ? c : a)) }];
    }));
  }
  return { kindOf, kindsOf, levels, unpack, network, snap, door, middles, slice, find, ends, aside, queue, told, passed, apart, EXTRA, CROSS, DETOUR, foot, panel };
})();
