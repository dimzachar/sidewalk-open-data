// {"on": ["town", "street"], "towns": ["athens"], "needs": "checked"}
/* "The city's own check, 2026 (draft)": what Athens noted on 1,145 sides of its streets for its accessibility plan, and where. The plan is a draft, and every place here says so.
   - Under "More" the map gets the city's own lines, on the sidewalk where the city draws them, in the colour of its answer on the free width. The whole city at once, also with one district open.
   - On the card of a street: each side with the rows of the table that lie along it (city_check_left and city_check_right in the dataset), with the part of the street that each is about.
   - "Over 1.50 m" is an answer for a whole part and no measurement, so nothing here says that a way is clear, and no colour, list, route or letter of the site uses the check.
   - The comment stays in the city's Greek. The English page first names what it speaks of.
   - The widths at the top of the card are from the survey of 2022. Where that class and the city's leave no width that fits both, the side says so, and not which of them is right.
   - The table has a few parts more than once. An entry that repeats another word for word is shown once, and of others the card says that all are shown.
   The data is data/checks/athens.json, made by scripts/read_athens_check.py, which says which rows are left out. tests/test_city_check.py works it out again. */
const LOOK = { under: ['w1', 5], part: ['w2', 5], over: ['w4', 3], unsaid: ['unknown', 3] }, SIDES = ['left', 'right']; // colour and thickness
const CITY = { none: [0, 0], '<1.50': [0, 1.5], '1.50-2.05': [1.5, 2.05], '>2.05': [2.05, 99] }, SURVEY = { none: [0, 0], '<1.0': [0, 1], '1.0-2.0': [1, 2], '>2.0': [2, 99] }; // metres, from and to
const apart = (a, b) => !!a && !!b && ((a[1] || b[1]) !== 0) && (a[1] <= b[0] || b[1] <= a[0]);
let stop = () => {};

const sources = (plan, T, esc) => `<p class="s">${T('city-check.source', { page: `<a href="${esc(plan.page)}">${T('city-check.page')}</a>`, lines: `<a href="${esc(plan.lines)}">${T('city-check.map')}</a>`, pages: esc(plan.pages) })}</p>`;

export default {
  async town(box, app) {
    stop();
    const { map, marks, thick, get, T, num, esc, town } = app, { plan, all, sides } = await get(`${TOWNS[town].file}-check.json`); if (!box.isConnected) return;
    const of = k => sides.filter(s => (s.free || 'unsaid') === k), kinds = Object.keys(LOOK).filter(k => of(k).length);
    box.innerHTML = `<div class="un">${T('city-check.draft')}</div><p style="margin-top:10px">${T('city-check.intro', { all: num(all), n: num(sides.length) })}</p>`
      + `<div class="keys">${kinds.map(k => `<div class="k" data-free="${k}"><i style="border-color:var(--${LOOK[k][0]});border-top-width:${LOOK[k][1]}px"></i><b>${T(`city-check.key.${k}`)}</b><b>${num(of(k).length)}</b></div>`).join('')}</div>`
      + `<p class="s">${T('city-check.answer')}</p><p>${T('city-check.press')}</p>${sources(plan, T, esc)}`;
    // the lines lie over the colours of the view, which stay as a grey shade
    if (!map.getPane('city-check')) Object.assign(map.createPane('city-check').style, { zIndex: 410, pointerEvents: 'none' });
    const renderer = (this.renderer ||= L.canvas({ pane: 'city-check', padding: 0.4 })), under = map.getPane('roads').style;
    const lines = [...kinds].reverse().map(k => ({ k, line: L.polyline(of(k).flatMap(s => s.lines.map(l => l.map(c => [c[1], c[0]]))), { renderer, pane: 'city-check', interactive: false, lineCap: 'butt', opacity: 1 }).addTo(marks) }));
    const dye = () => lines.forEach(({ k, line }) => line.setStyle({ color: getComputedStyle(box.querySelector(`[data-free=${k}] i`)).borderTopColor, weight: LOOK[k][1] * 0.8 * thick(map.getZoom()) }));
    const dark = matchMedia('(prefers-color-scheme:dark)'), end = () => { stop = () => {}; under.filter = ''; map.off('zoomend', dye); dark.removeEventListener('change', dye); marks.off('remove', end); };
    stop = end; under.filter = 'grayscale(1) opacity(.3)'; dye(); map.on('zoomend', dye); dark.addEventListener('change', dye); marks.on('remove', end);
  },

  async street(box, { street: p, get, T, num, esc, spell, town }) {
    const { plan, sides } = await get(`${TOWNS[town].file}-check.json`), by = new Map(sides.map(s => [s.row, s])), own = s => JSON.stringify({ ...s, row: 0, lines: 0 }), rows = d => (p[`city_check_${d}`] || '').split(';').filter(Boolean).map(n => by.get(+n)).filter((s, i, all) => all.findIndex(x => own(x) === own(s)) === i);
    const noted = d => [rows(d).some((s, i, all) => all.findIndex(x => x.part === s.part) !== i) && 'again', rows(d).some(s => apart(CITY[s.walk], SURVEY[p[`survey_sidewalk_${d}_class_m`]])) && 'differs'].filter(Boolean).map(k => `<p class="s" data-says="${k}" style="margin:8px 0 0">${T(`city-check.${k}`)}</p>`).join('');
    const line = (key, what) => (what ? `<dt>${T(`city-check.${key}`)}</dt><dd>${what}</dd>` : ''), word = (k, v) => v && T(`city-check.${k}.${v}`), greek = s => `<span lang="el">${esc(s)}</span>`;
    const count = (k, a, b) => (a || b ? [a && T('city-check.fine', { n: num(a) }), b && T('city-check.bad', { n: num(b) })].filter(Boolean).join(', ') : '');
    const row = s => `<p class="s" style="margin:8px 0 0">${T('city-check.part', { part: document.documentElement.lang === 'el' ? esc(s.part) : spell(s.part.replace(/\s+έως\s+/g, ' – ')) })}</p><dl style="margin-top:4px">${line('free', word('free', s.free))}${line('walk', word('walk', s.walk))}${line('floor', word('floor', s.floor))}${line('guide', word('guide', s.guide))}${line('high', s.high === 'yes' ? '' : word('high', s.high))}`
      + `${line('ramps', count('ramps', s.ramps_ok, s.ramps_bad))}${line('crossings', count('crossings', s.crossings_ok, s.crossings_bad))}${document.documentElement.lang === 'el' ? '' : line('names', s.names.map(k => T(`city-check.names.${k}`)).join(', '))}${line('note', s.note && `«${greek(s.note)}»`)}</dl>`;
    const same = p.city_check_left && p.city_check_left === p.city_check_right; // a pedestrian street has one answer for its whole width
    box.innerHTML = `<div class="un">${T('city-check.draft')}</div>${(same ? SIDES.slice(0, 1) : SIDES.filter(d => rows(d).length)).map(d => `${same ? '' : `<p style="margin-top:14px"><b>${T(`walk.${p[`${d}_side_is`]}`)}</b></p>`}${noted(d)}${rows(d).map(row).join('')}`).join('')}<p class="s">${T('city-check.answer')}</p>${sources(plan, T, esc)}`;
  },
};
