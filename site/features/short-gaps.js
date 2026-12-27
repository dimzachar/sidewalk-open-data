// {"on": ["problem"], "view": "walk"}
/* "Short gaps in a sidewalk": a piece of LEAST to MOST metres where the source says that one side has no sidewalk, while the same side has one before it and after it.
   - The side is followed from stretch to stretch along the street. Where the street forks, starts or ends, it is not known what comes next, so nothing is listed.
   - Only the source's own "none" is a gap. A side that could not be read ends the search, and is never taken for a gap or for a sidewalk.
   - The side of a divided road that faces the other carriageway is the middle of the road (whole-street.js), so it is no gap.
   - What a gap would join is the sidewalk on that side up to the next gap, unknown side, fork or end. Its width is not looked at.
   tests/test_short_gaps.py works the same out again from the data. */
import { middle, planar } from './whole-street.js';

const LEAST = 30, MOST = 100, FIRST = 12, LIMIT = 60; // metres of a gap; a shorter piece is often only the mouth of a side street. Rows
const key = c => c.map(v => v.toFixed(5)).join(), bare = c => c === 'none';
let all = false, place, shaded, weight;

/** The gaps of one street: [{m, joins, on: [[stretch, side]]}], side 0 for left and 1 for right. */
function gapsOf(rows, sides) {
  const line = rows.map(p => ({ p, ends: [key(p.xy[0]), key(p.xy.at(-1))], read: sides(p) })), at = new Map(), out = [], done = new Set();
  if (!line.some(s => s.read.some(bare)) || !line.some(s => s.read.some(c => c && !bare(c)))) return out;
  line.forEach((s, i) => s.ends.forEach((e, d) => at.has(e) ? at.get(e).push([i, d]) : at.set(e, [[i, d]])));
  const next = (i, d) => { const o = at.get(line[i].ends[d]).filter(x => x[0] !== i); return o.length === 1 && at.get(line[i].ends[d]).length === 2 ? o[0] : null; };
  // along one side, leaving stretch i by its end d, while wanted() holds: the stretches passed, and the class that stopped it
  const follow = (i, side, d, wanted) => {
    const seen = new Set([i]), on = [];
    for (;;) {
      const to = next(i, d); if (!to || seen.has(to[0])) return { on, then: null };
      if (to[1] === d) side = 1 - side; // the next stretch is drawn the other way round
      [i, d] = [to[0], 1 - to[1]]; seen.add(i);
      const c = line[i].read[side]; if (!c || !wanted(c)) return { on, then: c || null, i, side, d };
      on.push([i, side]);
    }
  };
  const metres = on => on.reduce((sum, [i]) => sum + line[i].p.length_m, 0);
  let flat;
  line.forEach((s, i) => s.read.forEach((c, side) => {
    if (!bare(c) || done.has(`${i} ${side}`)) return;
    const ways = [0, 1].map(d => follow(i, side, d, bare)), on = [[i, side], ...ways.flatMap(w => w.on)], m = metres(on);
    for (const x of on) done.add(x.join(' '));
    if (m < LEAST || m > MOST || !ways.every(w => w.then)) return;
    flat ||= planar(rows); if (on.some(([j, d]) => middle(flat[j], d, flat))) return;
    const joins = ways.reduce((sum, w) => sum + line[w.i].p.length_m + metres(follow(w.i, w.side, w.d, x => !bare(x)).on), 0);
    out.push({ m, joins, on: on.map(([j, d]) => [line[j].p, d]) });
  }));
  return out.sort((a, b) => b.joins - a.joins);
}

/** The streets with gaps, first the one whose gap joins the most sidewalk. The report of a town (report.js) lists them too. */
function find({ rows, sides, onFoot }) {
  const by = new Map();
  for (const p of rows) if (p.street_name && !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class)) by.has(p.street_name) ? by.get(p.street_name).push(p) : by.set(p.street_name, [p]);
  return [...by].map(([name, on]) => ({ name, gaps: gapsOf(on, sides) })).filter(o => o.gaps.length).sort((a, b) => b.gaps[0].joins - a.gaps[0].joins || a.name.localeCompare(b.name, 'el'));
}

/** The stretch and side that show a gap best. */
const longest = g => g.on.reduce((a, b) => (b[0].length_m > a[0].length_m ? b : a));

export default {
  find, longest,
  count: app => find(app).length,
  problem(box, app) {
    const { town, part, open, map, marks, thick, keep, T, num, spell } = app, streets = find(app), gaps = streets.flatMap(o => o.gaps);
    if (place !== (place = `${town} ${part}`)) all = false;
    const m = v => T('m', { w: num(Math.round(v)) }), shown = streets.slice(0, all ? LIMIT : FIRST);
    const row = ({ name, gaps: [g, ...rest] }, i) => {
      const [p, d] = longest(g);
      return `<button class="go rk"><span>${i + 1}</span><span><b>${spell(name)}</b><br>${T('short-gaps.row', { side: T('walk.'+(d ? p.right_side_is : p.left_side_is)), n: num(Math.round(g.joins)) })}`
        + `${rest.length ? `<br><span class="s">${T('short-gaps.more', { n: rest.length })}</span>` : ''}</span><span>${m(g.m)}</span></button>`;
    };
    const more = streets.length <= FIRST ? '' : all ? T('rank.first') : streets.length > LIMIT ? T('rank.more', { n: LIMIT, all: streets.length }) : T('rank.all', { n: streets.length });
    box.innerHTML = (gaps.length ? `<p>${T('short-gaps.intro')}</p><p><i class="find-key"></i>${T('short-gaps.count', { n: gaps.length, m: num(Math.round(gaps.reduce((sum, g) => sum + g.m, 0))) })}</p>` : `<div class="un">${T('short-gaps.nothing')}</div>`)
      + shown.map(row).join('') + (more ? `<button class="more">${more}</button>` : '') + ['short-gaps.unknown', 'short-gaps.clear'].map(k => `<p class="s">${T(k)}</p>`).join('');
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(longest(shown[i].gaps[0])[0], 2)));
    const button = box.querySelector('.more');
    if (button) button.onclick = () => { all = !all; marks.clearLayers(); this.problem(box, app); box.querySelector('.more').focus(); };
    if (button && all) keep(button, streets.length, 'short-gaps', () => streets.map((o, i) => ({ name: o.name, p: longest(o.gaps[0])[0], html: row(o, i) })));

    if (!map.getPane('short-gaps')) {
      map.createPane('short-gaps').style.zIndex = 390;
      shaded = L.svg({ pane: 'short-gaps', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 10 * thick(map.getZoom()) }));
    for (const [p, d] of gaps.flatMap(g => g.on)) L.polyline(((d ? p.xr : p.xl) || p.xy).map(c => [c[1], c[0]]), { renderer: shaded, pane: 'short-gaps', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
