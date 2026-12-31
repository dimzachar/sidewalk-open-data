// {"on": ["problem"], "view": "walk", "towns": ["athens", "chania", "corinth", "dafni-ymittos", "irakleio", "larissa", "lykovrysi-pefki"]}
/* "Wide road, thin sidewalk": streets where the road is at least 8 m wide, and the sidewalk on each side is thin or missing.
   - Thin is under 1 m in Athens, which has no class that splits at 1.5 m, and under 1.5 m in the other towns. A class that ends at 1.5 m counts.
   - A stretch counts only when the source gives the road and both sides. Larissa gives both widths of some streets without saying which side has which: the wider one decides.
   - Chania gives the narrowest and the widest point of a sidewalk. The narrowest counts, as in the colours of the map.
   The figures for all of Athens are in the text wide-road.town, because the page has one district at a time. tests/test_wide_road.py checks them. */
import { city, choice } from '../city.js';
import { inClass } from './whole-street.js';

const WIDE = 8, THIN = ['none', '<1.0'], THIN_METRES = [...THIN, '<0.8', '0.8-1.5', '1.0-1.5'], FIRST = 12, MOST = 60;
const metres = rows => rows.reduce((sum, p) => sum + p.length_m, 0), longest = rows => rows.reduce((a, p) => (p.length_m > a.length_m ? p : a));
let all = false, place, shaded, weight;

const known = (p, sides) => (p.survey_sidewalk_wider_m == null ? sides(p) : [p.survey_sidewalk_narrower_m, p.survey_sidewalk_wider_m].map(inClass));

/** The wide streets that the source read, those of them with thin sidewalks, and the named ones by street with the longest first. */
function find({ town, rows, sides, onFoot }) {
  const thin = town === 'athens' ? THIN : THIN_METRES, read = rows.filter(p => !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class) && p.survey_road_width_m >= WIDE && known(p, sides).every(Boolean));
  const found = read.filter(p => known(p, sides).every(c => thin.includes(c))), by = new Map();
  for (const p of found) if (p.street_name) by.has(p.street_name) ? by.get(p.street_name).push(p) : by.set(p.street_name, [p]);
  return { read, found, streets: [...by].map(([name, on]) => ({ name, on, m: metres(on) })).sort((a, b) => b.m - a.m || a.name.localeCompare(b.name, 'el')) };
}

/** A street with what its row says: where the list opens it, and the narrowest road, the widest road and the metres without any sidewalk. */
const figures = ({ name, on, m }, sides) => {
  const w = on.map(p => p.survey_road_width_m);
  return { name, m, p: longest(on), figures: [Math.min(...w), Math.max(...w), metres(on.filter(p => known(p, sides).every(c => c === 'none')))] };
};

export default {
  count: app => find(app).streets.length,
  problem(box, app) {
    const { town, part, sides, open, map, marks, thick, keep, T, num, spell } = app;
    const athens = town === 'athens', whole = athens && city('wide-road');
    if (place !== (place = whole ? town : `${town} ${part}`)) all = false;
    const { read, found, streets: here } = find(app), streets = whole || here.map(o => figures(o, sides)), km = r => num(metres(r) / 1000, 1), m = v => T('m', { w: num(Math.round(v)) }), shown = streets.slice(0, all ? MOST : FIRST), sums = { km: km(found), all: km(read) };

    const row = ({ name, places, figures: [least, most, bare], m: long }, i) => {
      const text = T('wide-road.row', { w: least === most ? num(least) : `${num(least)}–${num(most)}` }) + (bare ? `<br><span class="s">${T('wide-road.bare', { n: num(Math.round(bare)) })}</span>` : '') + (places ? `<br><span class="s">${T('city.in', { n: places })}</span>` : '');
      return `<button class="go rk"><span>${i + 1}</span><span><b>${spell(name)}</b><br>${text}</span><span>${m(long)}</span></button>`;
    };
    const more = streets.length <= FIRST ? '' : all ? T('rank.first') : streets.length > MOST ? T('rank.more', { n: MOST, all: streets.length }) : T('rank.all', { n: streets.length });
    box.innerHTML = `<p>${athens ? T('wide-road.intro') : T('wide-road.intro_metres')}</p><p><i class="find-key"></i>${athens ? `${T('wide-road.count', sums)} ${T('wide-road.town')}` : T('wide-road.count_town', sums)}</p>${whole ? `<p class="s">${T('city.map')}</p>` : ''}`
      + shown.map(row).join('') + (more ? `<button class="more">${more}</button>` : '')
      + (athens ? ['wide-road.width', 'wide-road.unknown'] : [...(town === 'chania' ? ['wide-road.points'] : []), 'wide-road.width_metres', 'wide-road.unknown_metres']).map(k => `<p class="s">${T(k)}</p>`).join('');
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(shown[i].p, 1)));
    const button = box.querySelector('.more');
    if (button) button.onclick = () => { all = !all; marks.clearLayers(); this.problem(box, app); box.querySelector('.more').focus(); };
    if (button && all) keep(button, streets.length, 'wide-road', () => streets.map((o, i) => ({ name: o.name, p: o.p, html: row(o, i) })), whole);
    if (athens) choice(box, 'wide-road', app, () => { marks.clearLayers(); this.problem(box, app); });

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
