// {"on": ["problem"], "view": "walk", "towns": ["lamia"]}
/* "Promised, not built": the streets where a plan of the municipality widens the sidewalk, and the time it gave itself is over.
   - Only a street that somebody responsible called too narrow after that time is listed as not built. The widths of the map never prove it: they are as old as the plan.
   - The other streets of the plan are in a fold, as "not checked", or as nearly done where the municipality says so.
   The data is data/promised/<town>.json, made smaller by scripts/build_promised.py. tests/test_promised.py works the lists out again. */
let shaded, weight;
const file = town => `${town}-promised.json`;
const still = d => d.streets.filter(s => s.is === 'narrow');

export default {
  count: async ({ town, get }) => still(await get(file(town))).length,
  async problem(box, app) {
    const { town, rows, sides, tight, open, map, marks, thick, get, T, num, spell, esc } = app, lang = document.documentElement.lang;
    const d = await get(file(town)), { plan, approved, later } = d;
    const day = s => new Date(`${s}T12:00Z`).toLocaleDateString(lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    const of = name => rows.filter(p => p.street_name === name), long = on => on.reduce((a, p) => (p.length_m > a.length_m ? p : a));
    // the stretch to open: the longest with a narrow or missing sidewalk, or else the longest
    const best = name => { const on = of(name), bad = on.filter(p => sides(p).some(c => c && tight(c))); return long(bad.length ? bad : on); };
    const wide = ({ m: [a, b] }) => T('promised.plan', { w: a === b ? num(a) : `${num(a)}–${num(b)}` });
    const groups = [still(d), d.streets.filter(s => s.is === 'nearly'), d.streets.filter(s => !s.is)], [narrow, nearly, unknown] = groups;
    const row = (s, i, n, says, end) => `<button class="go rk" data-n="${esc(s.name)}"><span>${n ? i + 1 : ''}</span><span><b>${spell(s.name)}</b><br>${wide(s)}${says ? `<br><span class="s">${says}</span>` : ''}</span><span>${end}</span></button>`;
    const link = (url, text) => `<a href="${esc(url)}">${text}</a>`;

    box.innerHTML = `<p>${T('promised.intro', { n: d.streets.length, years: plan.years, approved: approved.year, due: approved.year + plan.years })}</p>`
      + `<p><i class="find-key"></i>${T('promised.count', { n: narrow.length, day: day(later.published) })}</p>`
      + narrow.map((s, i) => row(s, i, true, esc(s.between[lang]), T('promised.cm', { a: s.cm[0], b: s.cm[1] }))).join('')
      + `<p class="s">${T('promised.said', { day: day(later.published), link: link(later.url, T('promised.interview')) })}</p>`
      + `<details class="rest"><summary>${T('promised.others', { n: unknown.length + nearly.length })}</summary><p>${T('promised.unknown')}</p>`
      + nearly.map((s, i) => row(s, i, false, '', T('promised.nearly', { n: s.percent }))).join('') + unknown.map((s, i) => row(s, i, false, '', T('promised.not_checked'))).join('') + '</details>'
      + `<details class="rest"><summary>${T('promised.how')}</summary><p class="s">${T('promised.sources', { plan: link(plan.url, esc(lang === 'el' ? plan.title_el : plan.title)), from: plan.pages[0], to: plan.pages[1], page: plan.deadline_page, years: plan.years })}</p>`
      + `<p class="s">${T('promised.approval', { link: link(approved.url, T('promised.article')), day: day(approved.published), year: approved.year })}</p><p class="s">${T('promised.limits')}</p></details>`;
    box.querySelectorAll('.rk').forEach(b => (b.onclick = () => open(best(b.dataset.n), 1)));

    // the streets are shaded from below, so that the colours of the sidewalks stay as they are
    if (!map.getPane('promised')) {
      map.createPane('promised').style.zIndex = 390;
      shaded = L.svg({ pane: 'promised', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const p of narrow.flatMap(s => of(s.name))) L.polyline(p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'promised', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
