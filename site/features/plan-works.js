// {"on": ["town"], "towns": ["irakleio"]}
/* "Sidewalk works that the town's plan proposes": the new and rebuilt sidewalks and the ramps of the final proposal of Irakleio's accessibility plan, March 2023.
   - They are proposals, never today's state, and nothing here says that one was built or was not: no source found says so.
   - The lines follow the street, because the plan promises a work "on at least one side". The lengths are the plan's own sums, and the colours those of its maps.
   - No letter, question, list, colour of a view or file of the open dataset uses them.
   The data is data/works/irakleio.json, made by scripts/read_irakleio_works.py. tests/test_plan_works.py checks it. proposed.js draws the works of Xanthi, which come from maps of another kind. */
const LOOK = { new: ['#ff7f00', 5], rebuild: ['#e31a1c', 5], ramp: ['#377eb8', 0], ramp_improve: ['#000000', 0] }, CLOSE = 15; // colour and thickness, and the zoom from which the points show in full size
let stop = () => {};

export default {
  async town(box, { town, map, marks, thick, get, T, num, spell, esc }) {
    stop();
    const { plan, parts, lines, points } = await get(`${TOWNS[town].file}-works.json`); if (!box.isConnected) return;
    const kinds = Object.keys(LOOK), said = k => (points[k] ? num(points[k].length) : T('m', { w: num(plan.metres[k]) }));
    const key = k => `<div class="k" data-kind="${k}">${points[k] ? `<i class="pt" style="border-color:${LOOK[k][0]};background:${k === 'ramp' ? LOOK[k][0] : '#fff'};box-shadow:0 0 0 1px #fff"></i>` : `<i style="border-color:${LOOK[k][0]};border-top-width:${LOOK[k][1]}px;box-shadow:0 0 0 1px #fff"></i>`}<b>${T(`plan-works.${k}`)}</b><b>${said(k)}</b></div>`;
    const row = p => `<li>${spell(p.street)}: ${p.to ? T('plan-works.between', { a: spell(p.from), b: spell(p.to) }) : T('plan-works.at', { a: spell(p.from) })}</li>`;
    box.innerHTML = `<div class="un">${T('plan-works.not_today')}</div><p style="margin-top:10px">${T('plan-works.intro')}</p><div class="keys">${kinds.map(key).join('')}</div>`
      + `<details class="rest"><summary>${T('plan-works.streets')}</summary>${['new', 'rebuild'].map(k => `<p><b>${T(`plan-works.${k}`)}</b></p><ul>${parts.filter(p => p.k === k).map(row).join('')}</ul>`).join('')}</details>`
      + `<details class="rest"><summary>${T('plan-works.how')}</summary><p class="s">${T('plan-works.source', { page: `<a href="${esc(plan.page)}">${T('plan-works.page')}</a>`, pages: esc(plan.pages) })}</p><p class="s">${T('plan-works.limits')}</p></details>`;
    // the works lie over the colours of the view, which stay as a grey shade
    if (!map.getPane('plan-works')) Object.assign(map.createPane('plan-works').style, { zIndex: 410, pointerEvents: 'none' });
    const renderer = (this.renderer ||= L.canvas({ pane: 'plan-works', padding: 0.4 })), look = { renderer, pane: 'plan-works', interactive: false }, under = map.getPane('roads').style, turn = c => [c[1], c[0]], drawn = [];
    for (const edge of [true, false]) for (const k of ['rebuild', 'new']) drawn.push([L.polyline(lines.filter(l => l.k === k).map(l => l.xy.map(turn)), { ...look, lineCap: 'butt', color: edge ? '#fff' : LOOK[k][0], opacity: 1 }).addTo(marks), f => ({ weight: LOOK[k][1] * f + (edge ? 2 : 0) })]);
    for (const k of ['ramp', 'ramp_improve']) for (const c of points[k]) drawn.push([L.circleMarker(turn(c), { ...look, color: k === 'ramp' ? '#fff' : LOOK[k][0], fillColor: k === 'ramp' ? LOOK[k][0] : '#fff', opacity: 1, fillOpacity: 1 }).addTo(marks), (f, z) => ({ radius: (z < CLOSE ? 1.6 : 2.8) * f, weight: f })]);
    const size = () => { const z = map.getZoom(), f = thick(z); for (const [l, s] of drawn) l.setStyle(s(f, z)); };
    const end = () => { stop = () => {}; under.filter = ''; map.off('zoomend', size); marks.off('remove', end); };
    stop = end; under.filter = 'grayscale(1) opacity(.3)'; size(); map.on('zoomend', size); marks.on('remove', end);
  },
};
