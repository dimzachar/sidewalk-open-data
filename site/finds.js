/* Lists of streets that the widths on the map point at, such as where the sidewalk ends. Each kind of list is a file of its own,
   which hands itself in with Finds.add(), and has a line in index.html, <details id="find-…"> under "Problems on this map" (problems.js). The page fetches
   all of it, with the texts (lists.json), when a visitor opens that group. Here is what they share: the fold-out under the map, the list and the marks.
   Everything is worked out in the page from the town that is open. */
const Finds = (() => {
  const kinds = [], JOIN = 1; // stretch ends closer than this many metres are one point, as for the walking routes
  const APART = 50; // the two carriageways of a divided road are at most this many metres apart
  /** {id, find(streets, tools)}. A list that needs a source which says where a sidewalk is missing has data-needs="none" in index.html.
      tools.all has every stretch, also those without a name, and tools.classes the width classes of the source.
      find gives {html, list, notes}, and bands: lines to shade under the streets. A row of the list is {p, name, text, value, marks},
      with marks as [longitude, latitude]. A row without marks opens the whole street. */
  const add = kind => kinds.push(kind);

  /** Whether stretch b goes on from stretch a, and where. Two lines that leave the point in the same direction do not follow each other. */
  function follows(a, b) {
    const k = Math.cos((a.xy[0][1] * Math.PI) / 180), east = 111320 * k, north = 110950;
    const ends = xy => [[xy[0], xy[1]], [xy.at(-1), xy.at(-2)]];
    for (const [p, q] of ends(a.xy)) for (const [r, s] of ends(b.xy)) {
      if (Math.hypot((p[0] - r[0]) * east, (p[1] - r[1]) * north) > JOIN) continue;
      if ((q[0] - p[0]) * (s[0] - r[0]) * k * k + (q[1] - p[1]) * (s[1] - r[1]) < 0) return p;
    }
    return null;
  }

  /** Whether the other carriageway of a divided road lies on this side of stretch s, 0 for left and 1 for right. That side is then the
      middle of the road, not a missing or unread sidewalk. It is a line of the same street, beside the middle of s and nearly parallel. */
  function divided(s, side, street) {
    if (['both', side ? 'right' : 'left'].includes((s.p || s).road_middle)) return true; // the other one is in the next district (scripts/city_streets.py)
    const xy = s.xy, east = 111320 * Math.cos((xy[0][1] * Math.PI) / 180), at = xy.map(c => [c[0] * east, c[1] * 110950]);
    let rest = at.slice(1).reduce((sum, b, i) => sum + Math.hypot(b[0] - at[i][0], b[1] - at[i][1]), 0) / 2, i = 0, long;
    while ((long = Math.hypot(at[i + 1][0] - at[i][0], at[i + 1][1] - at[i][1])) < rest && i < at.length - 2) rest -= long, i++;
    if (!long) return false;
    const u = (at[i + 1][0] - at[i][0]) / long, v = (at[i + 1][1] - at[i][1]) / long, x = at[i][0] + u * rest, y = at[i][1] + v * rest;
    return street.some(o => {
      if (o === s) return false;
      let a; // along s and away from it, in metres
      for (const c of o.xy) {
        const dx = c[0] * east - x, dy = c[1] * 110950 - y, b = [dx * u + dy * v, (dy * u - dx * v) * (side ? -1 : 1)];
        if (a && a[0] !== b[0] && a[0] * b[0] <= 0 && Math.abs(b[0] - a[0]) > Math.abs(b[1] - a[1])) {
          const away = a[1] - ((b[1] - a[1]) * a[0]) / (b[0] - a[0]);
          if (away > 2 && away <= APART) return true;
        }
        a = b;
      }
      return false;
    });
  }

  /** The stretches as {p, xy, sides, m}. Pedestrian streets and steps need no sidewalk and are left out. */
  const stretches = (rows, { sides, onFoot }) => rows.filter(p => !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class))
    .map(p => ({ p, sides: sides(p), m: p.length_m, get xy() { return (this.line ||= p.xy); } }));

  /** The stretches by street, for the streets that have a name. */
  function streets(all) {
    const by = new Map();
    for (const s of all) if (s.p.street_name) by.has(s.p.street_name) ? by.get(s.p.street_name).push(s) : by.set(s.p.street_name, [s]);
    return [...by];
  }

  const metres = all => all.reduce((sum, s) => sum + s.m, 0);
  /** "north side 240 m, east side 60 m", the longest first and no more than three by name. side(s) says which side of a stretch is meant, 0 for left and 1 for right. */
  function compass(all, side, { T, num }) {
    const by = {};
    for (const s of all) { const d = s.p[(side(s) ? 'right' : 'left') + '_side_is']; by[d] = (by[d] || 0) + s.m; }
    const order = Object.keys(by).sort((a, b) => by[b] - by[a]), few = order.length > 4 ? order.slice(0, 3) : order;
    if (few !== order) by.other = order.slice(3).reduce((sum, d) => sum + by[d], 0), few.push('other');
    return few.map(d => `${T('finds.side.'+d)} ${T('m', { w: num(Math.round(by[d])) }).replace(' ', '\u00a0')}`).join(', ');
  }

  function panel({ map, T, num, spell, keep, nice, sides, onFoot, thick, open }) {
    const FIRST = 12, MOST = 60;
    for (const [n, z] of [['finds', 445], ['bands', 390]]) map.createPane(n).style.zIndex = z; // the bands lie under the streets
    const drawing = L.svg({ pane: 'finds', padding: 0.4 }), shading = L.svg({ pane: 'bands', padding: 0.4 }), tools = { T, num, nice };
    let now = null;
    const band = () => 8 * thick(map.getZoom()); // as wide as the zoom makes the streets
    map.on('zoomend', () => parts.forEach(p => p.marks.eachLayer(l => l.options.pane === 'bands' && l.setStyle({ weight: band() }))));
    const parts = kinds.map(kind => ({ kind, e: document.getElementById('find-' + kind.id), marks: L.layerGroup().addTo(map), full: false }));

    // what a list says about the town that is open: worked out once, for its count and for the list itself
    function found(kind) {
      now.all ||= stretches(now.rows, { sides, onFoot });
      return (now.found[kind.id] ||= kind.find((now.streets ||= streets(now.all)), { ...tools, all: now.all, classes: now.classes }));
    }
    function fill(part) {
      const { kind, e, marks } = part, body = e.lastElementChild;
      marks.clearLayers();
      if (!e.open || e.hidden || !now) return (body.innerHTML = '');
      const { html, list, notes, bands = [] } = found(kind), shown = list.slice(0, part.full ? MOST : FIRST);
      const more = list.length <= FIRST ? '' : part.full ? T('rank.first') : list.length > MOST ? T('rank.more', { n: MOST, all: list.length }) : T('rank.all', { n: list.length });
      const row = (o, i) => `<button class="go rk"><span>${i + 1}</span><span><b>${spell(o.name)}</b><br>${o.text}</span><span>${o.value}</span></button>`;
      body.innerHTML = html + shown.map(row).join('')
        + (more ? `<button class="more">${more}</button>` : '') + [...notes, ...(now.part ? [T('fix.part')] : [])].map(t => `<p class="s">${t}</p>`).join('');
      const go = (o, at) => { open(o.p, !o.marks); if (at) map.setView([at[1], at[0]], Math.max(map.getZoom(), 18)); };
      body.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => go(shown[i], shown[i].marks?.[0])));
      const button = body.querySelector('.more');
      if (button) button.onclick = () => { part.full = !part.full; fill(part); body.querySelector('.more').focus({ preventScroll: true }); };
      if (part.full && button) keep(button, list.length, kind.id, () => list.map((o, i) => ({ name: o.name, p: o.p, html: row(o, i) })));
      for (const o of list) for (const at of o.marks || []) L.circleMarker([at[1], at[0]], { renderer: drawing, pane: 'finds', radius: 7, weight: 2, fillOpacity: 1, className: 'find-mark' })
        .bindTooltip(() => spell(o.name)).on('click', () => go(o)).addTo(marks);
      for (const line of bands) L.polyline(line.map(c => [c[1], c[0]]), { renderer: shading, pane: 'bands', interactive: false, weight: band(), lineCap: 'butt', className: 'find-band' }).addTo(marks);
    }
    for (const part of parts) part.e.ontoggle = () => fill(part);
    return {
      /** The town that is open now: its stretches, the classes its source uses, and the part of it. */
      town(rows, classes, part) { now = { rows, classes, part, found: {} }; for (const p of parts) { p.full = false; fill(p); } },
      relabel() { if (now) now.found = {}; parts.forEach(fill); },
      /** How many streets a list has. null when it only has some without a name, which it shows on the map. */
      count(id) { const { list, bands = [] } = found(kinds.find(k => k.id === id)); return list.length || (bands.length ? null : 0); },
    };
  }
  /** What a list says about any stretches, for the report of a town (report.js). */
  const look = (id, rows, tools, classes) => { const all = stretches(rows, tools); return kinds.find(k => k.id === id).find(streets(all), { ...tools, all, classes }); };
  return { add, look, follows, divided, metres, compass, panel };
})();
