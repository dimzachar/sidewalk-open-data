// {"on": ["street"], "view": "walk", "needs": "narrow", "act": true}
/* "A wider sidewalk close by": other streets that run along the stretch in the card and have a sidewalk of at least 1.5 m, or are pedestrian streets.
   - A street runs along it when its wide pieces, at most NEAR metres away and at most TURN degrees off, lie beside at least half of the stretch.
   - A class counts only when all of it is 1.5 m or wider. Athens' "1.0-2.0" does not. Unknown is never wide, and one wide side is enough.
   - Where no street runs along it, the nearest wide one in any direction is named, up to FAR metres away.
   - Athens is open one district at a time. The wide streets of the other districts near its edge come from a file of their own (wide_beside() in scripts/city_streets.py).
     When that does not load, the text says that only the open district was looked at.
   - Distances are straight lines between the middles of the streets. Nothing here says that a street can be reached, or that it is easy to pass.
   tests/test_wider_nearby.py works the same out again from the data. */
import { inClass } from './whole-street.js';

const LIMIT = 1.5, NEAR = 150, TURN = 30, FAR = 500; // metres of width, metres, degrees, metres
const from = c => (/^[\d>≥]/.test(c) ? parseFloat(c.replace(/^[>≥]/, '')) : 0); // where a class begins. "none", "<" and "≤" begin at nothing
const wide = c => !!c && from(c) >= LIMIT;
const TO = { north: 'wider-nearby.to.north', 'north-east': 'wider-nearby.to.north-east', east: 'wider-nearby.to.east', 'south-east': 'wider-nearby.to.south-east', south: 'wider-nearby.to.south', 'south-west': 'wider-nearby.to.south-west', west: 'wider-nearby.to.west', 'north-west': 'wider-nearby.to.north-west' };
const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const beside = {}; // by district
let shaded, weight;

function toLine(p, a, b) {
  const x = b[0] - a[0], y = b[1] - a[1], long = x * x + y * y, t = long ? Math.max(0, Math.min(1, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / long)) : 0;
  return far(p, [a[0] + t * x, a[1] + t * y]);
}
const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
const meet = (a, b, c, d) => cross(a, b, c) * cross(a, b, d) < 0 && cross(c, d, a) * cross(c, d, b) < 0;
const pairs = at => at.slice(1).map((b, i) => [at[i], b]);
const between = (s, o) => Math.min(...pairs(s).flatMap(([a, b]) => pairs(o).map(([c, d]) => (meet(a, b, c, d) ? 0 : Math.min(toLine(a, c, d), toLine(b, c, d), toLine(c, a, b), toLine(d, a, b))))));

/** What is wide on a stretch: [[compass or null, class]], 'foot' for a pedestrian street, or null. */
function good(p, { sides, onFoot }) {
  if (p.survey_steps || p.road_class === 'steps') return null;
  if (onFoot(p) || p.road_class === 'pedestrian') return 'foot';
  const read = sides(p);
  // two widths of which the source does not say which is on which side
  const all = !read.some(Boolean) && p.survey_sidewalk_narrower_m != null ? [p.survey_sidewalk_narrower_m, p.survey_sidewalk_wider_m].map(w => [null, inClass(w)]) : read.map((c, i) => [i ? p.right_side_is : p.left_side_is, c]);
  const found = all.filter(([, c]) => wide(c));
  return found.length ? found : null;
}

/** {along: [{p, off, left, has, on}] with the nearest street first, nearest: {p, off, has} or null} */
function find(p, rows, tools) {
  const east = 111320 * Math.cos((p.xy[0][1] * Math.PI) / 180), flat = o => o.xy.map(c => [c[0] * east, c[1] * 110950]);
  const at = flat(p), a = at[0], b = at.at(-1), long = far(a, b), u = [(b[0] - a[0]) / long, (b[1] - a[1]) / long], turn = Math.cos((TURN * Math.PI) / 180);
  const box = [0, 1].map(i => [Math.min(...at.map(c => c[i])) - FAR, Math.max(...at.map(c => c[i])) + FAR]);
  const others = [];
  for (const o of rows) {
    if (!o.street_name || o.street_name === p.street_name) continue;
    const has = good(o, tools); if (!has) continue;
    const line = flat(o); if ([0, 1].every(i => line.some(c => c[i] >= box[i][0]) && line.some(c => c[i] <= box[i][1]))) others.push({ p: o, line, has });
  }
  const by = new Map();
  if (long) for (const o of others) for (const [c, d] of pairs(o.line)) {
    const m = far(c, d); if (!m || Math.abs((d[0] - c[0]) * u[0] + (d[1] - c[1]) * u[1]) / m < turn) continue;
    // both ends as metres along the stretch, and away from it to its left
    const [s, t] = [c, d].map(q => [(q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1], (q[1] - a[1]) * u[0] - (q[0] - a[0]) * u[1]]).sort((x, y) => x[0] - y[0]);
    const start = Math.max(0, s[0]), end = Math.min(long, t[0]); if (end <= start) continue;
    const off = s[1] + ((t[1] - s[1]) * ((start + end) / 2 - s[0])) / (t[0] - s[0]); if (Math.abs(off) > NEAR) continue;
    const name = o.p.street_name; by.has(name) || by.set(name, []); by.get(name).push({ o, start, end, off });
  }
  const along = [];
  for (const parts of by.values()) {
    let end = 0, beside = 0;
    for (const x of parts.sort((x, y) => x.start - y.start)) { beside += Math.max(0, x.end - Math.max(x.start, end)); end = Math.max(end, x.end); }
    if (beside < long / 2) continue;
    // the stretch that lies beside the most of this one is the one that opens
    const most = parts.reduce((x, y) => (y.end - y.start > x.end - x.start ? y : x));
    along.push({ p: most.o.p, has: most.o.has, off: Math.abs(most.off), left: most.off > 0, on: [...new Set(parts.map(x => x.o.p))] });
  }
  along.sort((x, y) => x.off - y.off);
  let nearest = null;
  if (!along.length) for (const o of others) { const off = between(at, o.line); if (off <= FAR && off < (nearest?.off ?? Infinity)) nearest = { p: o.p, has: o.has, off, on: [o.p] }; }
  return { along, nearest };
}

export default {
  async street(box, app) {
    const { street: p, part, get, fault, open, map, marks, thick, T, num, spell, nice } = app;
    const here = good(p, app);
    if (here) { box.innerHTML = `<p>${T('wider-nearby.here')}</p>`; return; }
    let rows = app.rows, only = part;
    if (part) {
      box.innerHTML = `<div>${T('loading')}</div>`;
      try {
        // a street of another district is opened as one of the lists for the whole town is: far
        beside[part] ||= Data.unpack(await get(`${TOWNS[p.settlement].file}-${part}-wide.json`)).map(o => Object.assign(o, { far: true }));
        rows = [...rows, ...beside[part]]; only = null;
      } catch (e) { fault(e, 'the wide streets of the next districts'); }
      if (!box.isConnected) return; // another street was chosen meanwhile
    }
    const { along, nearest } = find(p, rows, app), shown = along.length ? along : nearest ? [nearest] : [];
    const has = o => (o === 'foot' ? T('wider-nearby.foot') : o.map(([side, c]) => `${side ? T('walk.'+side) : T('wider-nearby.one')}: ${nice(c)}`).join('<br>'));
    const where = o => (o.left === undefined ? '' : `${T(TO[o.left ? p.left_side_is : p.right_side_is])}<br>`);
    const row = (o, i) => `<button class="go rk"><span>${i + 1}</span><span><b>${spell(o.p.street_name)}</b><br>${where(o)}${has(o.has)}</span><span>${o.off < 1 ? T('wider-nearby.touches') : T('m', { w: num(Math.round(o.off)) })}</span></button>`;
    box.innerHTML = `<p>${along.length ? T('wider-nearby.along') : nearest ? T('wider-nearby.nearest') : T('wider-nearby.nothing')}</p>` + shown.map(row).join('')
      + [T('wider-nearby.method'), only && T('wider-nearby.district')].filter(Boolean).map(t => `<p class="s" style="margin-top:8px">${t}</p>`).join('');
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(shown[i].p, 2)));

    if (!map.getPane('wider-nearby')) {
      map.createPane('wider-nearby').style.zIndex = 390;
      shaded = L.svg({ pane: 'wider-nearby', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const s of shown.flatMap(o => o.on)) L.polyline(s.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'wider-nearby', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
