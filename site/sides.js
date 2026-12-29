/* Which sidewalk is which: a street that is open has a 1 and a 2 beside it on the map, and its card and the report form have the same numbers beside
   "North sidewalk" and the like. A visitor chooses a side by pressing its number, by pressing the street on that side, or in the form.
   1 is the left side of the stretch as it is drawn, as in the columns "left" and "right". The numbers are there only while the card shows something about a side.
   The page fetches this file when the first street is opened. */
self.Sides = (() => { // not const: index.html asks for self.Sides, which a const never sets
  const NAMES = ['left', 'right'], OFF = 3.4, NEAR = 4; // metres from the middle of the street to a sidewalk line, as in scripts/build_site.py; pixels within which a press is on neither side
  const card = document.getElementById('card'), form = () => card.querySelector('.rep form');
  let map, street, chosen = {}, opened, marks = [];
  const side = () => { const p = street(); return p && chosen.id === p.id ? chosen.side : null; };

  /** The line on the screen, in pixels of the present zoom. */
  const line = p => p.xy.map(c => map.project([c[1], c[0]]));
  /** The middle of the line, and the way to its left as a length of 1. */
  function middle(v) {
    const long = v.slice(1).map((b, i) => v[i].distanceTo(b));
    let rest = long.reduce((s, d) => s + d, 0) / 2, i = 0;
    while (i < long.length - 1 && rest > long[i]) rest -= long[i++];
    const d = v[i + 1].subtract(v[i]).divideBy(long[i] || 1);
    return { at: v[i].add(d.multiplyBy(rest)), left: L.point(d.y, -d.x) };
  }
  /** The side of stretch p that was pressed, or null for its middle. */
  function at(p, latlng) {
    const q = map.project(latlng), v = line(p);
    let best = Infinity, off = 0;
    for (let i = 1; i < v.length; i++) {
      const near = L.LineUtil.closestPointOnSegment(q, v[i - 1], v[i]), far = near.distanceTo(q), d = v[i].subtract(v[i - 1]), e = q.subtract(v[i - 1]);
      if (far < best) best = far, off = Math.sign(d.x * e.y - d.y * e.x) * far;
    }
    return Math.abs(off) < NEAR ? null : NAMES[off > 0 ? 1 : 0];
  }

  function place() {
    const p = street();
    if (!p || !marks.length) return;
    const { at, left } = middle(line(p)), metre = 2 ** map.getZoom() * 256 / (40075017 * Math.cos((p.xy[0][1] * Math.PI) / 180));
    marks.forEach((m, i) => m.setLatLng(map.unproject(at.add(left.multiplyBy((i ? -1 : 1) * (OFF * metre + 23))))));
  }
  function draw() {
    const p = street(), on = side(), f = form();
    if (f && on) f.part.value = on;
    card.dataset.side = on || '';
    for (const m of marks) m.remove();
    marks = p && [...card.querySelectorAll('.sd')].some(e => e.checkVisibility()) ? NAMES.map(n => L.marker([p.xy[0][1], p.xy[0][0]], {
      keyboard: false, icon: L.divIcon({ className: 'side', iconSize: [36, 36], html: `<b class="sd${n === on ? ' on' : ''}" data-side="${n}" aria-hidden="true"></b>` }), // the form has the same choice for the keyboard
    }).on('click', () => choose(n))) : [];
    place();
    for (const m of marks) m.addTo(map);
  }
  function choose(n) { chosen = { id: street().id, side: n }; draw(); }

  return {
    /** street() gives the stretch that is open. touched is the stretch that was pressed before this file was there, and the place. */
    start(m, open, touched) {
      if (map) return;
      map = m; street = open;
      if (touched && touched[0] === street()) this.press(...touched);
      map.on('zoomend', place);
      new MutationObserver(draw).observe(card, { childList: true });
      card.addEventListener('change', e => { if (e.target.name === 'part') choose(NAMES.includes(e.target.value) ? e.target.value : null); });
      const toggled = open => {
        draw();
        const p = street();
        if (!p) return;
        const before = opened; opened = open ? p.id : null;
        // both sides have to be far enough apart to be pressed. The form of the same street that is only written again leaves the map as it is
        if (!opened || opened === before || !form()) return;
        const near = () => p === street() && map.setView(map.unproject(middle(line(p)).at), Math.max(18, map.getZoom()));
        if (map._animatingZoom) map.once('zoomend', near); else near(); // Leaflet ignores a new view while it still zooms to the street
      };
      card.addEventListener('toggle', e => (e.target.matches('.rep') ? toggled(e.target.open) : draw()), true);
      if (form()?.parentNode.open) toggled(true); // the form was opened before this file was there
      draw();
    },
    /** The street p was pressed at this place. true when its form is open and only waits for the side. */
    press(p, latlng) {
      const n = at(p, latlng), same = p.id === street()?.id;
      if (n) chosen = { id: p.id, side: n };
      if (!same || !n || !form()?.parentNode.open) return false;
      draw(); return true;
    },
  };
})();
