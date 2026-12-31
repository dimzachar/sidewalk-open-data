/* "Fix first" for the towns with a file of their own: how little sidewalk each stretch has, and what is near it.
   Agios Nikolaos and Elounda have both in their dataset (scripts/add_priority.py). Here they are worked out when the view is
   opened, from the widths already on the map and <town>-places.json (scripts/fetch_town_places.py), so a new town needs nothing here. */
const Priority = (() => {
  const NEAR = 150, MAIN = ['trunk', 'primary', 'secondary', 'tertiary'], KINDS = ['school', 'health', 'bus_stop'];
  // the points a class is sure to deserve: "<1.5" may be under 1.0 m and "1.0-2.0" may be under 1.5 m, but the source does not say so
  function level(c) {
    if (c === 'none') return 3;
    const top = c[0] === '<' || c[0] === '≤' ? +c.slice(1) : c[0] === '>' || c[0] === '≥' ? Infinity : +c.split('-')[1];
    return top <= 1 ? 2 : top > 1.5 ? 0 : c[0] === '<' ? 1 : +c.split('-')[0] < 1.5 ? 1 : 0;
  }
  // a pedestrian needs one good side, so the better one counts; with one side unknown, only a side that is wide enough settles it
  function need(sides) {
    const known = sides.filter(Boolean).map(level);
    if (known.includes(0)) return 0;
    return known.length === 2 ? Math.min(...known) : null;
  }

  /* The rows of the key, made from the town's own width classes, so a survey with other classes needs nothing here: each has
     a colour, a text and its value, then what the key says and what the list says about n metres of it. */
  function keys(classes, { T, nice }) {
    const at = (n) => classes.filter((c) => level(c) === n), wide = at(0).map((c) => parseFloat(c.replace(/[<>≤≥]/, '')));
    const row = (n, colour, width) => [colour, String(n), [String(n)], '', () => T('key.fix.side', { w: width() }), (m) => T('rank.side', { w: width(), n: m })];
    return [
      ...(at(3).length ? [['w0', '3', ['3']]] : []),
      ...[2, 1].filter((n) => at(n).length).map((n) => row(n, 'w' + (3 - n), () => at(n).map(nice).join(', '))),
      row(0, 'w3', () => nice('≥' + Math.min(...wide))),
      ['ped', 'na', ['na']], ['unknown', 'unknown', ['?']],
    ];
  }

  // metres, on a plane that touches the earth at the town
  const flat = (lat) => { const f = lat * Math.PI / 180, y = 111132.95 - 559.85 * Math.cos(2 * f), x = 111412.88 * Math.cos(f) - 93.5 * Math.cos(3 * f); return ([lon, lt]) => [lon * x, lt * y]; };
  function toLine(p, line) {
    let best = Infinity;
    for (let i = 0; i < line.length; i++) {
      const a = line[i], b = line[i + 1] || a, dx = b[0] - a[0], dy = b[1] - a[1], n = dx * dx + dy * dy;
      const t = n ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) : 0;
      best = Math.min(best, Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy));
    }
    return best;
  }
  function inside(p, ring) {
    let odd = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [x, y] = ring[i], [u, v] = ring[j];
      if (y > p[1] !== v > p[1] && p[0] < (u - x) * (p[1] - y) / (v - y) + x) odd = !odd;
    }
    return odd;
  }
  const apart = (a, b) => a.length > 2 && inside(b[0], a) ? 0 : Math.min(...a.map((p) => toLine(p, b)), ...b.map((p) => toLine(p, a)));
  const box = (l) => { const x = l.map((p) => p[0]), y = l.map((p) => p[1]); return [Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)]; };

  /* Fills in what the ranking reads: need_state, need_level, main_road, near_*. sides(p) gives the class of each side, onFoot(p) says
     whether it is a pedestrian street or steps. places is null when nobody looked them up. Returns what the page says about it. */
  function prepare(rows, places, { sides, onFoot }) {
    const m = flat(rows[0].xy[0][1]);
    const all = (places?.places || []).map((o) => { const line = (o.outline || [o.xy]).map(m); return { o, line, box: box(line), used: false }; });
    let judged = 0;
    for (const p of rows) {
      const foot = onFoot(p) || ['pedestrian', 'steps'].includes(p.road_class), n = foot || p.rebuilt ? null : need(sides(p)); // rebuilt after the recording: what it needs today is unknown
      p.need_state = foot ? 'not applicable' : n === null ? 'unknown' : 'ranked';
      if (n !== null) { p.need_level = n; judged += p.length_m; }
      p.main_road = MAIN.includes(p.road_class);
      const line = p.xy.map(m), b = box(line), least = {};
      for (const a of all) {
        if (a.box[0] > b[2] + NEAR || a.box[2] < b[0] - NEAR || a.box[1] > b[3] + NEAR || a.box[3] < b[1] - NEAR) continue;
        const d = apart(a.line, line), k = a.o.kind;
        if (d > NEAR) continue;
        if (n !== null) a.used = true;
        if (!(least[k]?.d <= d)) least[k] = { d, a };
      }
      for (const k in least) { p['near_' + k] = least[k].a.o.name || PLAIN[k]; p[`near_${k}_m`] = Math.round(least[k].d); }
    }
    const used = all.filter((a) => a.used).map((a) => a.o), count = Object.fromEntries(KINDS.map((k) => [k, used.filter((o) => o.kind === k).length]));
    // a rule of thumb: Greek towns on this map have 3 schools or more for each 10 km of streets, so under 1 means a gap in OpenStreetMap
    return { spots: used.map((o) => ({ ...o, name: o.name || PLAIN[o.kind] })), count, read_on: places?.read_on, km: judged / 1000, thin: !!places && count.school < judged / 10000, main: rows.some((p) => p.main_road) };
  }
  const PLAIN = { school: 'School or kindergarten', health: 'Health service', bus_stop: 'Bus stop' }; // for a place without a name

  const day = (iso) => new Date(iso).toLocaleDateString(document.documentElement.lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

  /** Says that schools are probably missing from the list. It stands above notes(), and never in a fold. */
  const thin = (info, { T, num }) => (info.thin ? `<div class="un">${T('fix.thin', { n: info.count.school, km: num(info.km, 0) })}</div>` : '');
  // The paragraphs under the list, in a fold on the page. Agios Nikolaos and Elounda have their own. paper: the report names no street with 0 points, and says of all of them that no width shows the rule met.
  function notes(info, classes, { T, nice, part, paper }) {
    const said = [T('fix.points', { list: [3, 2, 1].flatMap((n) => classes.filter((c) => level(c) === n).map((c) => `${nice(c)}: ${n}`)).join(', ') })];
    const vague = classes.find((c) => /^\d/.test(c) && level(c) === 0 && +c.split('-')[0] < 1.5);
    if (!classes.includes('none')) said.push(T('fix.none_missing'));
    if (vague) said.push(T('fix.vague', { w: nice(vague) }));
    if (classes.includes('<1.5')) said.push(T('fix.least', { w: nice('<1.5') }));
    if (part) said.push(T('fix.part'));
    if (!info.main) said.push(T('fix.no_main'));
    const c = info.count, places = info.read_on ? T('fix.places', { school: c.school, health: c.health, bus_stop: c.bus_stop, date: day(info.read_on) }) : T('fix.no_places');
    return `<p class="s">${places}</p><p class="s">${said.join(' ')} ${T('fix.rules')}${paper ? '' : ' ' + T('fix.zero')}</p>`;
  }
  return { prepare, thin, notes, keys, level, need };
})();
