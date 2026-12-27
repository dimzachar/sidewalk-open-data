// {"on": ["problem"], "view": "walk", "towns": ["athens"]}
/* "Wide road, thin sidewalk": streets where the road is at least 8 m wide from kerb to kerb, and the sidewalk on each side is under 1 m or missing.
   A stretch counts only when the source read the road and both sides. Athens has no class that splits at 1.5 m, so nothing is said about that limit.
   The whole town's figures are in the text wide-road.town, because the page has one district at a time. tests/test_wide_road.py checks them. */
const WIDE = 8, THIN = ['none', '<1.0'], FIRST = 12, MOST = 60;
const metres = rows => rows.reduce((sum, p) => sum + p.length_m, 0), longest = rows => rows.reduce((a, p) => (p.length_m > a.length_m ? p : a));
let all = false, place, shaded, weight;

/** The wide streets that the source read, those of them with thin sidewalks, and the named ones by street with the longest first. */
function find({ rows, sides, onFoot }) {
  const read = rows.filter(p => !onFoot(p) && p.survey_road_width_m >= WIDE && sides(p).every(Boolean)), found = read.filter(p => sides(p).every(c => THIN.includes(c))), by = new Map();
  for (const p of found) if (p.street_name) by.has(p.street_name) ? by.get(p.street_name).push(p) : by.set(p.street_name, [p]);
  return { read, found, streets: [...by].map(([name, on]) => ({ name, on, m: metres(on) })).sort((a, b) => b.m - a.m || a.name.localeCompare(b.name, 'el')) };
}

export default {
  count: app => find(app).streets.length,
  problem(box, app) {
    const { town, part, sides, open, map, marks, thick, keep, T, num, spell } = app;
    if (place !== (place = `${town} ${part}`)) all = false;
    const { read, found, streets } = find(app), km = r => num(metres(r) / 1000, 1), m = v => T('m', { w: num(Math.round(v)) }), shown = streets.slice(0, all ? MOST : FIRST);

    const row = ({ name, on, m: long }, i) => {
      const w = on.map(p => p.survey_road_width_m), least = Math.min(...w), most = Math.max(...w), bare = metres(on.filter(p => sides(p).every(c => c === 'none')));
      const text = T('wide-road.row', { w: least === most ? num(least) : `${num(least)}–${num(most)}` }) + (bare ? `<br><span class="s">${T('wide-road.bare', { n: num(Math.round(bare)) })}</span>` : '');
      return `<button class="go rk"><span>${i + 1}</span><span><b>${spell(name)}</b><br>${text}</span><span>${m(long)}</span></button>`;
    };
    const more = streets.length <= FIRST ? '' : all ? T('rank.first') : streets.length > MOST ? T('rank.more', { n: MOST, all: streets.length }) : T('rank.all', { n: streets.length });
    box.innerHTML = `<p>${T('wide-road.intro')}</p><p><i class="find-key"></i>${T('wide-road.count', { km: km(found), all: km(read) })} ${T('wide-road.town')}</p>`
      + shown.map(row).join('') + (more ? `<button class="more">${more}</button>` : '')
      + ['wide-road.width', 'wide-road.unknown'].map(k => `<p class="s">${T(k)}</p>`).join('');
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(longest(shown[i].on), 1)));
    const button = box.querySelector('.more');
    if (button) button.onclick = () => { all = !all; marks.clearLayers(); this.problem(box, app); box.querySelector('.more').focus(); };
    if (button && all) keep(button, streets.length, 'wide-road', () => streets.map((o, i) => ({ name: o.name, p: longest(o.on), html: row(o, i) })));

    // the streets are shaded from below, so that the colours of the sidewalks stay as they are
    if (!map.getPane('wide-road')) {
      map.createPane('wide-road').style.zIndex = 390;
      shaded = L.svg({ pane: 'wide-road', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const p of found) L.polyline(p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'wide-road', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
