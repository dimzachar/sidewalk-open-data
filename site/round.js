/* A round walk of about 20, 30 or 45 minutes from one point, for the walking routes (route.js), which fetch this file when a visitor asks for one.
   - From the start, the ways out to all junctions around it are worked out once, each metre priced by its sidewalk (PRICE).
     Two junctions in different directions make a triangle: out to the first, across to the second, and back. A street walked before costs more, so the way back is another one.
   - The dozens of walks found so are compared by their sidewalks, their length, how much of them is walked twice, and how round they are.
   - A walk is shown only when at least half of it is known to be good, little of it is walked twice and its length is right (HALF, TWICE, OFF). Otherwise the page says what is missing.
   - A walk is known by its start, the two junctions, its time and the choices. A link holds these, and again() finds the same walk from them.
   All figures here are this map's own choices. Like the routes, no walk is ever called safe or accessible. */
const Round = (() => {
  const MINUTES = { twenty: 20, thirty: 30, 'forty-five': 45 }, PACE = 72; // metres a minute, 1.2 m a second: what pedestrian signals in the USA were typically timed for (Federal Highway Administration, FHWA-HRT-04-103, 2004). Not a measured average
  const PRICE = { good: 1, between: 1.4, narrow: 2, unknown: 3, none: 3, steps: 3 };
  const AGAIN = 4; // a metre on a street that the walk already used costs this much more
  const HALF = 0.5, TWICE = 0.15, OFF = 0.15; // the shares of the walk's length that decide whether it is shown
  const FAR = 0.45; // no junction further than this share of the walk is tried
  const TRIES = 36; // so many triangles are walked through
  const NEAR = 12, APART = 40, STEP = 10; // metres: a point is walked twice when another part of the walk comes this near. Points this close along the walk do not count

  /** What each kind of a town means for a walk. 1.5 m is the line, as elsewhere on the map. A class that has 1.5 m inside it, such as 1 to 2 m, is "between". */
  function levels(legend) {
    const is = { ped: 'good', none: 'none', steps: 'steps', path: 'unknown', unknown: 'unknown' };
    if (!legend) return { ...is, wide: 'good', mid: 'narrow', narrow: 'narrow', part: 'unknown' };
    for (const [, name, classes] of legend) {
      if (classes.some(c => ['none', 'ped', '?'].includes(c))) continue;
      const ends = classes.map(c => { const n = c.replace(/^[<>≤≥]=?/, '').split('-').map(Number); return /^[<≤]/.test(c) ? [0, n[0]] : /^[>≥]/.test(c) ? [n[0], Infinity] : n; });
      is[name] = ends.every(([from]) => from >= 1.5) ? 'good' : ends.every(([, to]) => to <= 1.5) ? 'narrow' : 'between';
    }
    return is;
  }

  /** The junctions of a network: where each lies and which corners it has. */
  const known = new WeakMap();
  function junctions(net) {
    if (known.has(net)) return known.get(net);
    const at = [], corners = [], of = new Int32Array(net.links.length);
    for (const e of net.edges) for (const end of [0, 1]) {
      const n = end ? e.b : e.a;
      at[n] ||= e.xy[end ? e.xy.length - 1 : 0];
      corners[n] ||= new Set();
      for (const c of e.corners[end]) corners[n].add(c), (of[c] = n);
    }
    const made = { at, of, corners: corners.map(c => [...c]) };
    known.set(net, made);
    return made;
  }

  function prices(net, is, { noSteps, avoidUnknown, avoidRamps }) {
    return {
      metre(e, side) {
        const l = is[e.kinds[side]] || 'unknown';
        if (l === 'steps' && noSteps) return Infinity;
        return e.kinds[side] === 'path' || (l === 'unknown' && !avoidUnknown) ? PRICE.between : PRICE[l];
      },
      over: ({ e, end }) => (Walk.foot(e) ? 0 : Walk.CROSS + (avoidRamps ? Walk.DETOUR[e.cross[end]] : 0)),
    };
  }

  /** The ways out from the start, as far as `far` metres, or until all the junctions in `until` are reached. */
  function out(net, A, price, far, until) {
    const cost = new Map(), via = new Map(), gone = new Map(), done = new Set(), heap = Walk.queue();
    const reach = (n, c, m, step, prev) => { if (c < (cost.get(n) ?? Infinity) && m <= far) cost.set(n, c), gone.set(n, m), via.set(n, { step, prev }), heap.put(c, n); };
    for (const side of net.sides) for (const end of [0, 1]) { const m = Math.abs(A.t - end * A.e.m); reach(A.e.corners[end][side], m * price.metre(A.e, side), m, { e: A.e, side, from: A.t, to: end * A.e.m }); }
    const left = until && new Set(until);
    while (heap.size) {
      const [c, n] = heap.next();
      if (done.has(n)) continue;
      done.add(n);
      if (left) { left.delete(n); if (!left.size) break; }
      for (const s of net.links[n]) s.end === undefined ? reach(s.at, c + s.e.m * price.metre(s.e, s.side), gone.get(n) + s.e.m, s, n) : reach(s.at, c + price.over(s), gone.get(n), s, n);
    }
    const way = n => { const steps = []; for (; n !== undefined; n = via.get(n).prev) steps.unshift(via.get(n).step); return steps; };
    return { cost, gone, way };
  }

  /** The way across from one corner to another, away from the streets in `used`. null when it costs more than `most`. */
  function across(net, from, to, price, used, most) {
    const { at, of } = junctions(net), aim = at[of[to]], ahead = n => Walk.apart(at[of[n]], aim, net.scale);
    const cost = new Map([[from, 0]]), via = new Map(), done = new Set(), heap = Walk.queue();
    heap.put(ahead(from), from);
    while (heap.size) {
      const [f, n] = heap.next();
      if (f > most) return null;
      if (n === to) break;
      if (done.has(n)) continue;
      done.add(n);
      const c = cost.get(n);
      for (const s of net.links[n]) {
        const now = c + (s.end === undefined ? s.e.m * (price.metre(s.e, s.side) + (used.has(s.e) ? AGAIN : 0)) : price.over(s));
        if (now < (cost.get(s.at) ?? Infinity)) cost.set(s.at, now), via.set(s.at, { s, n }), heap.put(now + ahead(s.at), s.at);
      }
    }
    if (!cost.has(to)) return null;
    const steps = [];
    for (let n = to; n !== from; n = via.get(n).n) steps.unshift(via.get(n).s);
    return steps;
  }

  const back = steps => steps.map(s => (s.end === undefined ? { ...s, from: s.to, to: s.from } : s)).reverse();
  /** Without the short ways into a street and straight back out of it. */
  function trim(steps) {
    const kept = [];
    for (const s of steps) {
      const l = kept.at(-1);
      if (l && l.e === s.e && l.side === s.side && l.end === s.end && (s.end !== undefined || (l.to === s.from && l.from === s.to))) kept.pop();
      else kept.push(s);
    }
    return kept;
  }

  /** The corner of a junction that the ways out reach for the least. */
  const nearest = (net, tree, n) => junctions(net).corners[n].reduce((a, c) => ((tree.cost.get(c) ?? Infinity) < (tree.cost.get(a) ?? Infinity) ? c : a));

  function triangle(net, tree, P, Q, price, most) {
    const there = tree.way(P), home = tree.way(Q), used = new Set([...there, ...home].filter(s => s.end === undefined).map(s => s.e));
    const middle = across(net, P, Q, price, used, most);
    return middle && trim([...there, ...middle, ...back(home)]);
  }

  /** A point every few metres of the walk. */
  function points(walk, [x, y]) {
    const all = [];
    let left = 0;
    for (const { xy } of walk.legs) for (let i = 1; i < xy.length; i++) {
      const a = [xy[i - 1][0] * x, xy[i - 1][1] * y], b = [xy[i][0] * x, xy[i][1] * y], m = Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (; left < m; left += STEP) all.push([a[0] + ((b[0] - a[0]) * left) / m, a[1] + ((b[1] - a[1]) * left) / m]);
      left -= m;
    }
    return all;
  }
  const close = (a, b) => Math.abs(a[0] - b[0]) < NEAR && Math.abs(a[1] - b[1]) < NEAR && Math.hypot(a[0] - b[0], a[1] - b[1]) < NEAR;
  /** The share of the walk that is also walked at another time, in the same street or right beside it. */
  function twice(dots) {
    const n = dots.length, gap = Math.ceil(APART / STEP);
    return dots.filter((a, i) => { for (let j = i + gap; j <= i + n - gap; j++) if (close(a, dots[j % n])) return true; return false; }).length / (n || 1);
  }
  /** Whether most of one walk is also in the other. */
  const same = (a, b) => a.dots.filter(p => b.dots.some(q => close(p, q))).length > 0.6 * a.dots.length;

  /** Metres of the walk by what they mean: good, between, narrow, none, steps, unknown. */
  function sums(walk, is) {
    const by = { good: 0, between: 0, narrow: 0, none: 0, steps: 0, unknown: 0 };
    for (const [k, m] of Object.entries(walk.by)) by[is[k] || 'unknown'] += m;
    return by;
  }

  function judged(net, steps, is, metres, via) {
    const walk = Walk.told(steps), dots = points(walk, net.scale), by = sums(walk, is), n = dots.length;
    const area = Math.abs(dots.reduce((s, a, i) => { const b = dots[(i + 1) % n]; return s + (a[0] - dots[0][0]) * (b[1] - dots[0][1]) - (b[0] - dots[0][0]) * (a[1] - dots[0][1]); }, 0)) / 2;
    const round = Math.min(1, (4 * Math.PI * area) / walk.m ** 2 / 0.4), again = twice(dots), off = Math.abs(walk.m - metres) / metres;
    const price = Object.entries(by).reduce((s, [k, m]) => s + m * PRICE[k], 0) / (walk.m || 1);
    return { ...walk, levels: by, dots, via, twice: again, off, good: by.good / (walk.m || 1), score: price + 3 * again + off + 0.4 * (1 - round) + (0.02 * walk.crossed.length * 1000) / (walk.m || 1) };
  }

  /** Round walks from A, the best first, each mostly another one than those before it. Only good ones; `best` is the share of the best sidewalks that was reached when there is none. */
  function suggest(net, is, A, minutes, choices) {
    const metres = minutes * PACE, price = prices(net, is, choices), tree = out(net, A, price, metres * FAR), { at, of } = junctions(net), [x, y] = net.scale;
    // the junctions that are reached over the best streets, some near and some far, in every direction
    const cells = new Map();
    for (const [c, m] of tree.gone) {
      if (m < metres * 0.18) continue;
      const n = of[c], turn = Math.atan2((at[n][1] - A.c[1]) * y, (at[n][0] - A.c[0]) * x), cell = `${Math.floor((turn / Math.PI) * 8)},${Math.floor((m / metres) * 11)}`, worth = tree.cost.get(c) / m;
      if (!cells.has(cell) || worth < cells.get(cell).worth) cells.set(cell, { n, m, turn, worth });
    }
    const ends = [...cells.values()].map(o => ({ ...o, corner: nearest(net, tree, o.n) })), pairs = [];
    for (const [i, P] of ends.entries()) for (const Q of ends.slice(i + 1)) {
      const between = Math.abs(P.turn - Q.turn), open = Math.min(between, 2 * Math.PI - between), length = P.m + Q.m + 1.25 * Walk.apart(at[P.n], at[Q.n], net.scale);
      if (open > 0.5 && Math.abs(length - metres) < metres * 0.2) pairs.push({ P, Q, guess: (P.worth * P.m + Q.worth * Q.m) / (P.m + Q.m) + Math.abs(length - metres) / metres + (open < 1 ? 0.2 : 0) });
    }
    const found = [];
    for (const { P, Q } of pairs.sort((a, b) => a.guess - b.guess).slice(0, TRIES)) {
      const steps = triangle(net, tree, P.corner, Q.corner, price, metres * PRICE.none);
      if (steps) found.push(judged(net, steps, is, metres, [at[P.n], at[Q.n]]));
    }
    found.sort((a, b) => a.score - b.score);
    const right = found.filter(w => w.off <= OFF && w.twice <= TWICE), walks = [];
    for (const w of right) if (w.good >= HALF && walks.length < 3 && !walks.some(o => same(w, o))) walks.push(w);
    return { walks, best: right.length ? Math.max(...right.map(w => w.good)) : null };
  }

  /** The walk of a link: from A by the junctions at these two points. null when the streets are no longer there. */
  function again(net, is, A, via, minutes, choices) {
    const { at } = junctions(net), price = prices(net, is, choices);
    const ns = via.map(c => { let n = -1, d = 1; at.forEach((o, i) => { const m = Walk.apart(o, c, net.scale); if (m < d) (d = m), (n = i); }); return n; }); // the nearest one within a metre
    if (ns.includes(-1)) return null;
    // the time it was made for decides how far the ways out go
    const metres = minutes * PACE, tree = out(net, A, price, metres * FAR, ns.flatMap(n => junctions(net).corners[n])), [P, Q] = ns.map(n => nearest(net, tree, n));
    const steps = [P, Q].every(c => tree.cost.has(c)) && triangle(net, tree, P, Q, price, metres * PRICE.none);
    return steps ? judged(net, steps, is, metres, via) : null;
  }

  return { MINUTES, PACE, HALF, TWICE, OFF, levels, suggest, again, same };
})();
