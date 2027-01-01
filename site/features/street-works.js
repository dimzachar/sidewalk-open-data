// {"on": ["town"], "view": "plan", "towns": ["papagou-cholargos"]}
/* "Street works that the town's plan proposes": the lines of the municipality's own map layer of its accessibility plan, 38 parts of streets with what the plan wants there.
   - They are proposals, never today's state, and nothing here says that one was built or was not: no source found says so.
   - Each line lies where the source draws it, one for a street and not for each side. A line with several works has the colour of the largest, and its row names them all.
   - No letter, question, colour of a view or file of the open dataset uses them.
   The data is data/works/papagou-cholargos.json, made by scripts/read_papagou_works.py. tests/test_street_works.py checks it. proposed.js and plan-works.js draw the works of Xanthi and Irakleio, which come from sources of another kind. */
const COLOUR = { widen: '#c2410c', renew: '#7c3aed', clear: '#0369a1', pedestrian: '#be185d', other: '#15803d' }, KINDS = Object.keys(COLOUR), FIRST = 10, WIDE = 5;
let all = false, stop = () => {};

export default {
  async town(box, app) {
    stop();
    const { town, rows, open, map, marks, thick, get, T, num, spell, esc } = app, lang = document.documentElement.lang;
    const { plan, lines } = await get(`${TOWNS[town].file}-works.json`); if (!box.isConnected) return;
    const day = new Date(`${plan.read}T12:00Z`).toLocaleDateString(lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    const km = list => T('km', { w: num(list.reduce((a, l) => a + l.m, 0) / 1000, 1) });
    const key = k => `<div class="k" data-kind="${k}"><i style="border-color:${COLOUR[k]};border-top-width:${WIDE}px;box-shadow:0 0 0 1px #fff"></i><b>${T(`street-works.kind.${k}`)}</b><b>${km(lines.filter(l => l.k === k))}</b></div>`;
    const sorted = lines.slice().sort((a, b) => KINDS.indexOf(a.k) - KINDS.indexOf(b.k) || b.m - a.m), shown = sorted.slice(0, all ? undefined : FIRST);
    const row = (l, i) => `<button class="go rk" data-n="${l.n}"><span>${i + 1}</span><span><b>${spell(l.street)}</b>${l.from ? ` ${T('street-works.between', { a: spell(l.from), b: spell(l.to) })}` : ''}${l.service ? ` ${T('street-works.service')}` : ''}<br>${l.works.map(w => T(`street-works.work.${w}`)).join(', ')}</span><span></span></button>`;

    box.innerHTML = `<div class="un">${T('street-works.not_today')}</div><p style="margin-top:10px">${T('street-works.intro', { n: lines.length, km: km(lines), ramps: lines.filter(l => l.works.some(w => w.startsWith('ramps'))).length })}</p>`
      + `<div class="keys">${KINDS.map(key).join('')}</div>${shown.map(row).join('')}<button class="more" data-all>${all ? T('rank.first') : T('rank.all', { n: lines.length })}</button>`
      + `<details class="rest"><summary>${T('street-works.how')}</summary><p class="s">${T('street-works.source', { layer: `<a href="${esc(plan.page)}">${T('street-works.layer')}</a>`, day, licence: esc(plan.licence) })}</p><p class="s">${T('street-works.limits')}</p></details>`;
    box.querySelectorAll('.rk').forEach(b => (b.onclick = () => open(rows.find(p => p.id === lines.find(l => l.n === +b.dataset.n).at), 1)));
    box.querySelector('[data-all]').onclick = () => { all = !all; marks.clearLayers(); this.town(box, app).then(() => box.querySelector('[data-all]')?.focus()); };

    // the works lie over the colours of the planned widths, which stay as a grey shade
    if (!map.getPane('street-works')) Object.assign(map.createPane('street-works').style, { zIndex: 410, pointerEvents: 'none' });
    const renderer = (this.renderer ||= L.canvas({ pane: 'street-works', padding: 0.4 })), look = { renderer, pane: 'street-works', interactive: false, opacity: 1 }, under = map.getPane('roads').style, drawn = [];
    for (const edge of [true, false]) for (const k of KINDS.slice().reverse()) drawn.push([L.polyline(lines.filter(l => l.k === k).flatMap(l => l.xy.map(part => part.map(c => [c[1], c[0]]))), { ...look, color: edge ? '#fff' : COLOUR[k] }).addTo(marks), f => ({ weight: WIDE * f + (edge ? 2 : 0) })]);
    const size = () => { const f = thick(map.getZoom()); for (const [l, s] of drawn) l.setStyle(s(f)); };
    const end = () => { stop = () => {}; under.filter = ''; map.off('zoomend', size); marks.off('remove', end); };
    stop = end; under.filter = 'grayscale(1) opacity(.3)'; size(); map.on('zoomend', size); marks.on('remove', end);
  },
};
