// {"on": ["town"], "towns": ["corinth"]}
/* "Ramps and guide paths": what the drawing of a town's traffic study marks as there today: a dot for each ramp for disabled people, and a line for each guide path for blind people.
   - The drawing says neither in what state they are nor that it has them all. So a corner without a dot is unknown, never "no ramp", and no route, list, letter or ranking uses the ramps.
   - The streets with a guide path say so on their card too, by the side it is on (survey_sidewalk_left_guide_path and _right_).
   The data is data/<town>-marks.geojson, made by scripts/build_corinth.py. tests/test_ramps_drawn.py checks it. */
const RAMP = '#377eb8', PATH = '#000', CLOSE = 15; // the colours, and the zoom from which the dots show in full size
let stop = () => {};

export default {
  async town(box, { town, rows, map, marks, thick, get, T, num, spell }) {
    stop();
    const all = await get(`${TOWNS[town].file}-marks.json`); if (!box.isConnected) return;
    const turn = c => [c[1], c[0]], ramps = all.filter(x => x.kind === 'ramp').map(x => turn(x.xy)), paths = all.filter(x => x.kind === 'guide_path'), lines = paths.map(x => x.xy.map(turn));
    const metres = lines.reduce((sum, l) => sum + l.reduce((m, c, i) => m + (i && map.distance(l[i - 1], c)), 0), 0), on = new Set(paths.flatMap(x => x.on));
    const names = [...new Set(rows.filter(p => on.has(p.id) && p.street_name).map(p => p.street_name))].sort((a, b) => a.localeCompare(b, 'el'));
    box.innerHTML = `<div class="un">${T('ramps-drawn.unknown')}</div><div class="keys"><div class="k"><i class="pt" style="border-color:${RAMP};background:${RAMP};box-shadow:0 0 0 1px #fff"></i><b>${T('ramps-drawn.ramps')}</b><b>${num(ramps.length)}</b></div>`
      + `<div class="k"><i style="border-color:${PATH};border-top-width:5px;box-shadow:0 0 0 1px #fff"></i><b>${T('ramps-drawn.paths')}</b><b>${T('km', { w: num(metres / 1000, 1) })}</b></div></div>`
      + `<p>${T('ramps-drawn.streets', { names: names.map(spell).join(', ') })}</p><p class="s">${T('ramps-drawn.source')}</p>`;
    // the marks lie over the colours of the view, which stay as a grey shade
    if (!map.getPane('ramps-drawn')) Object.assign(map.createPane('ramps-drawn').style, { zIndex: 410, pointerEvents: 'none' });
    const renderer = (this.renderer ||= L.canvas({ pane: 'ramps-drawn', padding: 0.4 })), look = { renderer, pane: 'ramps-drawn', interactive: false, opacity: 1 }, under = map.getPane('roads').style;
    const drawn = [true, false].map(edge => [L.polyline(lines, { ...look, lineCap: 'butt', color: edge ? '#fff' : PATH }).addTo(marks), f => ({ weight: 3 * f + (edge ? 2 : 0) })]);
    for (const c of ramps) drawn.push([L.circleMarker(c, { ...look, color: '#fff', fillColor: RAMP, fillOpacity: 1 }).addTo(marks), (f, z) => ({ radius: (z < CLOSE ? 1.8 : 3) * f, weight: f })]);
    const size = () => { const z = map.getZoom(), f = thick(z); for (const [l, s] of drawn) l.setStyle(s(f, z)); };
    const end = () => { stop = () => {}; under.filter = ''; map.off('zoomend', size); marks.off('remove', end); };
    stop = end; under.filter = 'grayscale(1) opacity(.3)'; size(); map.on('zoomend', size); marks.on('remove', end);
  },
};
