/* Lists of streets that the widths on the map point at, such as where the sidewalk ends. Each kind of list is a file of its own,
   which hands itself in with Finds.add(). Here is what they share: the fold-out under the map, the list and the marks.
   Everything is worked out in the page from the town that is open. */
const Finds = (() => {
  const kinds = [], JOIN = 1; // stretch ends closer than this many metres are one point, as for the walking routes
  /** {id, needs, title(T), find(streets, tools)}. needs: "none" when the source must say where a sidewalk is missing.
      find gives {html, list, notes}. A row of the list is {p, name, text, value, marks}, with marks as [longitude, latitude]. */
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

  /** The named streets, each with its stretches as {p, xy, sides, m}. Pedestrian streets and steps need no sidewalk and are left out. */
  function streets(rows, { sides, onFoot }) {
    const by = new Map();
    for (const p of rows) {
      if (!p.street_name || onFoot(p) || ['pedestrian', 'steps'].includes(p.road_class)) continue;
      if (!by.has(p.street_name)) by.set(p.street_name, []);
      by.get(p.street_name).push({ p, sides: sides(p), m: p.length_m, get xy() { return (this.line ||= p.xy); } });
    }
    return [...by];
  }

  function panel({ map, T, num, esc, nice, sides, onFoot, open }) {
    const box = document.getElementById('finds'), FIRST = 12, MOST = 60;
    map.createPane('finds').style.zIndex = 445;
    const drawing = L.svg({ pane: 'finds', padding: 0.4 }), tools = { T, num, nice };
    let now = null;
    box.innerHTML = kinds.map(k => `<details class="find" id="find-${k.id}"><summary></summary><div></div></details>`).join('');
    const parts = kinds.map(kind => ({ kind, e: document.getElementById('find-' + kind.id), marks: L.layerGroup().addTo(map), full: false }));

    function fill(part) {
      const { kind, e, marks } = part, body = e.lastElementChild;
      marks.clearLayers();
      e.firstElementChild.innerHTML = kind.title(T);
      if (!e.open || !now) return (body.innerHTML = '');
      if (kind.needs && !now.classes.includes(kind.needs)) return (body.innerHTML = `<div class="un">${T('finds.no_none')}</div>`);
      const { html, list, notes } = kind.find((now.streets ||= streets(now.rows, { sides, onFoot })), tools), shown = list.slice(0, part.full ? MOST : FIRST);
      const more = list.length <= FIRST ? '' : part.full ? T('rank.first') : list.length > MOST ? T('rank.more', { n: MOST, all: list.length }) : T('rank.all', { n: list.length });
      body.innerHTML = html + shown.map((o, i) => `<button class="go rk"><span>${i + 1}</span><span><b>${esc(o.name)}</b><br>${o.text}</span><span>${o.value}</span></button>`).join('')
        + (more ? `<button class="more">${more}</button>` : '') + [...notes, ...(now.part ? [T('fix.part')] : [])].map(t => `<p class="s">${t}</p>`).join('');
      const go = (o, at) => { open(o.p); if (at) map.setView([at[1], at[0]], Math.max(map.getZoom(), 18)); };
      body.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => go(shown[i], shown[i].marks[0])));
      const button = body.querySelector('.more');
      if (button) button.onclick = () => { part.full = !part.full; fill(part); };
      for (const o of list) for (const at of o.marks) L.circleMarker([at[1], at[0]], { renderer: drawing, pane: 'finds', radius: 7, weight: 2, fillOpacity: 1, className: 'find-mark' })
        .bindTooltip(esc(o.name)).on('click', () => go(o)).addTo(marks);
    }
    for (const part of parts) part.e.ontoggle = () => fill(part);
    return {
      /** The town that is open now: its stretches, the classes its source uses, and the part of it. Without sidewalk widths there is nothing to list. */
      town(rows, classes, part, hidden) { now = hidden ? null : { rows, classes, part }; box.hidden = hidden; for (const p of parts) { p.full = false; fill(p); } },
      relabel() { parts.forEach(fill); },
    };
  }
  return { add, follows, streets, panel };
})();
