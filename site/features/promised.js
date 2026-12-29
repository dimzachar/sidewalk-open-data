// {"on": ["problem"], "view": "walk", "towns": ["lamia", "rafina"]}
/* "Promised, not built": the streets where a plan of the municipality widens the sidewalk, and the time it gave itself is over.
   - Only a street that somebody responsible called too narrow, or still a study, after that time is listed as not built. The widths of the map never prove it: they are as old as the plan.
   - The other streets of the plan are in a fold, as "not checked", or as built or nearly done where the municipality says so.
   - A text that is not the same in every town has the name of the town at its end, as in "promised.intro.rafina" (data/towns/<town>.json).
   The data is data/promised/<town>.json, made smaller by scripts/build_promised.py. tests/test_promised.py works the lists out again. */
let shaded, weight;
const file = town => `${town}-promised.json`;
const still = d => d.streets.filter(s => s.is === 'narrow' || s.is === 'study');

export default {
  count: async ({ town, get }) => still(await get(file(town))).length,
  async problem(box, app) {
    const { town, rows, sides, tight, open, map, marks, thick, get, num, spell, esc } = app, lang = document.documentElement.lang;
    const T = (key, v) => app.T(TEXT[`${key}.${town}`] ? `${key}.${town}` : key, v);
    const d = await get(file(town)), { plan, approved, later } = d;
    const day = s => new Date(`${s}T12:00Z`).toLocaleDateString(lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    // a street of which the plan means one part, or whose name the town has twice, brings the numbers of its ways in OpenStreetMap
    const of = s => rows.filter(p => p.street_name === s.name && (!s.ways || s.ways.includes(+p.id.split('-')[1]))), long = on => on.reduce((a, p) => (p.length_m > a.length_m ? p : a));
    // the stretch to open: the longest with a narrow or missing sidewalk, or else the longest
    const best = s => { const on = of(s), bad = on.filter(p => sides(p).some(c => c && tight(c))); return long(bad.length ? bad : on); };
    const wide = ({ m: [a, b] }) => T('promised.plan', { w: a === b ? num(a) : `${num(a)}–${num(b)}` });
    const narrow = still(d), done = d.streets.filter(s => s.is === 'nearly' || s.is === 'built'), unknown = d.streets.filter(s => !s.is), built = done.find(s => s.url);
    const row = (s, i, n, says, end) => `<button class="go rk" data-n="${esc(s.name)}"><span>${n ? i + 1 : ''}</span><span><b>${spell(s.name)}</b><br>${wide(s)}${says ? `<br><span class="s">${says}</span>` : ''}</span><span>${end}</span></button>`;
    const link = (url, text) => `<a href="${esc(url)}">${text}</a>`;

    box.innerHTML = `<p>${T('promised.intro', { n: d.streets.length, years: plan.years, approved: approved.year, day: day(approved.published), due: approved.year + plan.years })}</p>`
      + `<p><i class="find-key"></i>${T('promised.count', { n: narrow.length, day: day(later.published) })}</p>`
      + narrow.map((s, i) => row(s, i, true, esc(s.between[lang]), s.cm ? T('promised.cm', { a: s.cm[0], b: s.cm[1] }) : T('promised.study'))).join('')
      + `<p class="s">${T('promised.said', { day: day(later.published), link: link(later.url, T('promised.interview')), study: later.study && link(later.study, T('promised.the_study')) })}</p>`
      + `<details class="rest"><summary>${T('promised.others', { n: unknown.length + done.length })}</summary><p>${T('promised.unknown', built && { day: day(built.published), link: link(built.url, T('promised.interview')) })}</p>`
      + done.map((s, i) => row(s, i, false, '', s.is === 'built' ? T('promised.built') : T('promised.nearly', { n: s.percent }))).join('') + unknown.map((s, i) => row(s, i, false, '', T('promised.not_checked'))).join('') + '</details>'
      + `<details class="rest"><summary>${T('promised.how')}</summary><p class="s">${T('promised.sources', { plan: link(plan.url, esc(lang === 'el' ? plan.title_el : plan.title)), from: plan.pages[0], to: plan.pages[1], page: plan.deadline_page, years: plan.years })}</p>`
      + `<p class="s">${T('promised.approval', { link: link(approved.url, T('promised.article')), day: day(approved.published), year: approved.year })}</p><p class="s">${T('promised.limits')}</p></details>`;
    box.querySelectorAll('.rk').forEach(b => (b.onclick = () => open(best(d.streets.find(s => s.name === b.dataset.n)), 1)));

    // the streets are shaded from below, so that the colours of the sidewalks stay as they are
    if (!map.getPane('promised')) {
      map.createPane('promised').style.zIndex = 390;
      shaded = L.svg({ pane: 'promised', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const p of narrow.flatMap(of)) L.polyline(p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'promised', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
