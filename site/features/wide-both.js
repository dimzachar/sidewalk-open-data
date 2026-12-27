// {"on": ["town"], "view": "walk", "first": true}
/* "Wide sidewalk on both sides": streets where the source gives at least 1.5 m on each side, with the longest unbroken piece first.
   - A class counts only when all of it is 1.5 m or wider. Athens' "1.0-2.0" does not. A side that is unknown leaves the stretch out.
   - A piece is unbroken while its stretches touch and carry the same name. What lies across a junction is not looked at.
   - It is the total width, never the clear passage: nothing here says that a street is easy to pass.
   tests/test_wide_both.py works the same out again from the data. */
const LIMIT = 1.5, FIRST = 12, MOST = 60, LEAST = 50; // metres of width, rows, and metres of a piece that is long enough for the list
const metres = rows => rows.reduce((sum, p) => sum + p.length_m, 0), longest = rows => rows.reduce((a, p) => (p.length_m > a.length_m ? p : a));
const from = c => (/^[\d>≥]/.test(c) ? parseFloat(c.replace(/^[>≥]/, '')) : 0); // where a class begins. "none", "<" and "≤" begin at nothing
const key = c => c.map(v => v.toFixed(5)).join();
let all = false, place, shaded, weight;

/** The stretches of one street as pieces that hang together, the longest first. */
function pieces(rows) {
  const left = new Set(rows), ends = new Map(rows.map(p => [p, [key(p.xy[0]), key(p.xy.at(-1))]])), out = [];
  for (const first of rows) {
    if (!left.delete(first)) continue;
    const piece = [first];
    for (const a of piece) for (const b of left) if (ends.get(a).some(e => ends.get(b).includes(e))) { piece.push(b); left.delete(b); }
    out.push(piece);
  }
  return out.sort((a, b) => metres(b) - metres(a));
}

export default {
  town(box, app) {
    const { town, part, rows, sides, onFoot, open, map, marks, thick, keep, T, num, spell, nice } = app;
    if (place !== (place = `${town} ${part}`)) all = false;
    // some sources give both widths of a street without saying which side has which
    const two = p => p.survey_sidewalk_narrower_m != null, known = p => two(p) || sides(p).every(Boolean);
    const least = p => (two(p) ? p.survey_sidewalk_narrower_m : Math.min(...sides(p).map(from)));
    const read = rows.filter(p => !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class) && known(p)), found = read.filter(p => least(p) >= LIMIT);
    const by = new Map(), km = r => num(metres(r) / 1000, 1), m = v => T('m', { w: num(Math.round(v)) });
    for (const p of found) if (p.street_name) by.has(p.street_name) ? by.get(p.street_name).push(p) : by.set(p.street_name, [p]);
    const streets = [...by].map(([name, on]) => { const [piece] = pieces(on); return { name, piece, m: metres(piece), rest: metres(on) - metres(piece) }; })
      .filter(o => o.m >= LEAST).sort((a, b) => b.m - a.m || a.name.localeCompare(b.name, 'el')), shown = streets.slice(0, all ? MOST : FIRST);

    const row = ({ name, piece, m: long, rest }, i) => {
      const p = piece.reduce((a, b) => (least(b) < least(a) ? b : a)), narrowest = two(p) ? T('m', { w: num(least(p)) }) : nice(sides(p).reduce((a, b) => (from(b) < from(a) ? b : a)));
      return `<button class="go rk"><span>${i + 1}</span><span><b>${spell(name)}</b><br>${T('wide-both.row', { w: narrowest })}${rest >= 1 ? `<br><span class="s">${T('wide-both.rest', { n: num(Math.round(rest)) })}</span>` : ''}</span><span>${m(long)}</span></button>`;
    };
    const more = streets.length <= FIRST ? '' : all ? T('rank.first') : streets.length > MOST ? T('rank.more', { n: MOST, all: streets.length }) : T('rank.all', { n: streets.length });
    box.innerHTML = `<p>${T('wide-both.intro')}</p>` + (found.length ? `<p><i class="find-key"></i>${T('wide-both.count', { km: km(found), all: km(read) })}</p>` : `<div class="un">${T('wide-both.nothing')}</div>`)
      + shown.map(row).join('') + (more ? `<button class="more">${more}</button>` : '')
      + ['wide-both.clear', 'wide-both.unknown'].map(k => `<p class="s">${T(k)}</p>`).join('');
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(longest(shown[i].piece), 1)));
    const button = box.querySelector('.more');
    if (button) button.onclick = () => { all = !all; marks.clearLayers(); this.town(box, app); box.querySelector('.more').focus(); };
    if (button && all) keep(button, streets.length, 'wide-both', () => streets.map((o, i) => ({ name: o.name, p: longest(o.piece), html: row(o, i) })));

    // shaded from below, so that the colours of the sidewalks stay as they are
    if (!map.getPane('wide-both')) {
      map.createPane('wide-both').style.zIndex = 390;
      shaded = L.svg({ pane: 'wide-both', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const p of found) L.polyline(p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'wide-both', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
