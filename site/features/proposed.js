// {"on": ["town"], "view": "plan", "towns": ["xanthi"], "first": true}
/* "Works that the town's plan proposes": the lines and points of the municipality's own public maps of its accessibility plan, on this map.
   - They are proposals, never today's state, and nothing here says that one was built or was not: no source found says so. The letter about a street asks (ask-town.js).
   - Each line and point lies where the source draws it, in the source's colour, on both sides of a street where it does. Its terms allow no altered version. A white edge keeps black in sight on the dark page.
   - The list has the streets that the works run along. The lines have no names, so scripts/read_xanthi_plan.py tells by place, and leaves out what is not clear.
   The data is data/proposed/<town>.json, with the figures and the letters of scripts/build_proposed.py. tests/test_proposed.py works them out again. */
const WIDE = { new: 5, improve: 2.5, shared: 3.5, surface: 3.5, nothing: 1.5 }, FIRST = 10, CLOSE = 14; // the thickness of each kind, rows of the list, and the zoom from which the points show: further out they would hide the lines
let all = false, stop = () => {};

export default {
  async town(box, app) {
    stop();
    const { town, rows, open, map, marks, thick, get, T, num, spell, esc } = app, lang = document.documentElement.lang, at = TOWNS[town];
    const d = await get(`${at.file}-proposed.json`), { plan, kinds, lines, points } = d; if (!box.isConnected) return;
    const day = s => new Date(`${s}T12:00Z`).toLocaleDateString(lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    const link = (url, key) => `<a href="${esc(url)}">${T(key)}</a>`, ring = k => k.startsWith('crossing');
    const key = k => `<div class="k" data-kind="${k}">${points[k] ? `<i class="pt" style="border-color:${kinds[k].colour};background:${ring(k) ? '#fff' : kinds[k].colour};box-shadow:0 0 0 1px #fff"></i>` : `<i style="border-color:${kinds[k].colour};border-top-width:${WIDE[k]}px;box-shadow:0 0 0 1px #fff"></i>`}<b>${T(`proposed.${k}`)}</b><b>${points[k] ? num(kinds[k].n) : T('km', { w: num(kinds[k].n, 1) })}</b></div>`;
    const streets = d.streets.slice().sort((a, b) => b.kinds.includes('new') - a.kinds.includes('new') || b.ramps - a.ramps || a.name.localeCompare(b.name, 'el')), shown = streets.slice(0, all ? undefined : FIRST);
    const row = (s, i) => `<button class="go rk" data-n="${esc(s.name)}"><span>${i + 1}</span><span><b>${spell(s.name)}</b>${s.kinds.length ? `<br>${s.kinds.map(k => T(`proposed.short.${k}`)).join(', ')}` : ''}</span><span>${s.ramps ? T(s.ramps > 1 ? 'proposed.new_ramps' : 'proposed.new_ramp', { n: s.ramps }) : ''}</span></button>`;

    box.innerHTML = `<div class="un">${T('proposed.not_today')}</div><p style="margin-top:10px">${T('proposed.intro', { day: day(plan.approved), due: day(plan.due) })}</p>`
      + `<div class="keys">${Object.keys(kinds).map(key).join('')}</div><button class="more" data-show>${T('proposed.show')}</button><p role="status" style="position:absolute;width:1px;height:1px;margin:0;overflow:hidden;clip-path:inset(50%)"></p><p>${T('proposed.press')}</p>`
      + shown.map(row).join('') + `<button class="more" data-all>${all ? T('rank.first') : T('rank.all', { n: streets.length })}</button>`
      + `<details class="rest"><summary>${T('proposed.how')}</summary><p class="s">${T('proposed.sources', { lines: link(plan.lines, 'proposed.map_lines'), points: link(plan.points, 'proposed.map_points'), page: link(plan.page, 'proposed.page'), approval: link(plan.url, 'proposed.approval'), decision: esc(plan.decision), shown: day(plan.shown) })}</p><p class="s">${T('proposed.limits')}</p></details>`;
    box.querySelectorAll('.rk').forEach(b => (b.onclick = () => open(rows.filter(p => p.street_name === b.dataset.n).reduce((a, p) => (p.length_m > a.length_m ? p : a)), 1)));
    box.querySelector('[data-all]').onclick = () => { all = !all; marks.clearLayers(); this.town(box, app).then(() => box.querySelector('[data-all]')?.focus()); };

    // the works lie over the colours of the planned widths, which stay as a grey shade, so that a chosen street can still be seen
    if (!map.getPane('proposed')) Object.assign(map.createPane('proposed').style, { zIndex: 410, pointerEvents: 'none' });
    const renderer = (this.renderer ||= L.canvas({ pane: 'proposed', padding: 0.4 })), look = { renderer, pane: 'proposed', interactive: false }, under = map.getPane('roads').style, turn = c => [c[1], c[0]];
    const paths = k => lines.filter(l => l.k === k).map(l => l.xy.map(turn)), ways = ['nothing', 'surface', 'shared', 'improve', 'new'].map(k => [k, paths(k)]), drawn = [];
    for (const edge of [true, false]) for (const [k, xy] of ways) drawn.push([L.polyline(xy, { ...look, lineCap: 'butt', color: edge ? '#fff' : kinds[k].colour, opacity: 1 }).addTo(marks), f => ({ weight: WIDE[k] * f + (edge ? 2 : 0) })]);
    for (const k of Object.keys(points)) for (const c of points[k]) drawn.push([L.circleMarker(turn(c), { ...look, color: ring(k) ? kinds[k].colour : '#fff', fillColor: ring(k) ? '#fff' : kinds[k].colour }).addTo(marks), (f, z) => ({ radius: 2.6 * f, weight: f, opacity: +(z >= CLOSE), fillOpacity: +(z >= CLOSE) })]);
    const size = () => { const z = map.getZoom(), f = thick(z); for (const [l, s] of drawn) l.setStyle(s(f, z)); };
    // some of the works are in villages around the city, beyond the edge of the town's map
    const bounds = L.latLngBounds(at.bounds), wide = L.latLngBounds(at.bounds); for (const [, xy] of ways) for (const l of xy) wide.extend(L.latLngBounds(l).pad(0.1));
    const end = () => { stop = () => {}; under.filter = ''; map.off('zoomend', size); marks.off('remove', end); if (map.options.maxBounds === wide) map.setMaxBounds(bounds); };
    stop = end; under.filter = 'grayscale(1) opacity(.3)'; map.setMaxBounds(wide); size(); map.on('zoomend', size); marks.on('remove', end);
    // the map says nothing to a screen reader, so the button does
    box.querySelector('[data-show]').onclick = () => { box.querySelector('[role=status]').innerHTML = T('proposed.shown', { w: num(kinds.new.n, 1), streets: streets.filter(s => s.kinds.includes('new')).map(s => spell(s.name)).join(', ') }); map.fitBounds(L.latLngBounds(ways.at(-1)[1].flat()), { padding: [20, 20] }); };
  },
};
