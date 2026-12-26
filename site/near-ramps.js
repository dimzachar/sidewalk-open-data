/* The list under "Crossings, ramps" of the schools with no recorded ramp nearby. scripts/near_ramps.py works it out with every build, in
   <town>-near-ramps.json, because a school at the edge of a district also needs the crossings of the next one. It is fetched with the view, and so are this script and its texts, which come in the same file. */
const NearRamps = (() => {
  const STATES = { none: 'near-ramps.none', blank: 'near-ramps.blank', no_crossing: 'near-ramps.no_crossing' }, files = {};
  let at, now, marks, chosen, pane;

  function panel({ map, T, esc, get, fault }) {
    const box = document.getElementById('near-ramps');
    const clear = () => { marks?.remove(); marks = null; };
    const title = (o) => esc(o.name || T('near-ramps.unnamed'));
    const osm = (id) => `<a href="https://www.openstreetmap.org/${esc(id)}">OpenStreetMap</a>`;

    // each listed school as a dot, and the chosen one with its grounds and the line 100 m around them. The colours follow the page's own by themselves
    function draw(rows) {
      clear();
      if (!pane) { map.createPane('near').style.zIndex = 450; pane = L.svg({ pane: 'near', padding: 0.4 }); }
      marks = L.featureGroup().addTo(map);
      const ll = (c) => [c[1], c[0]], add = (l, css) => { marks.addLayer(l); Object.assign(l.getElement().style, css); return l; };
      const line = { pane: 'near', renderer: pane, interactive: false };
      if (chosen) {
        add(L.polygon(chosen.reach.map(ll), { ...line, fill: false, weight: 3, dashArray: '8 7' }), { stroke: 'var(--ink)' });
        if (chosen.outline) add(L.polygon(chosen.outline.map(ll), { ...line, weight: 2, fillOpacity: 0.18 }), { stroke: 'var(--ink)', fill: 'var(--ink)' });
      }
      for (const o of rows) {
        const dot = add(L.circleMarker(ll(o.xy), { pane: 'near', renderer: pane, radius: o === chosen ? 10 : 7, weight: 2, fillOpacity: 1 }), { stroke: 'var(--land)', fill: 'var(--ink)' });
        dot.bindTooltip(() => title(o)).on('click', () => { choose(o); box.querySelector('[aria-pressed=true]').scrollIntoView({ block: 'center' }); });
      }
    }
    function choose(o) {
      chosen = o === chosen ? null : o; show();
      if (chosen) map.fitBounds(L.latLngBounds(o.reach.map((c) => [c[1], c[0]])).pad(0.05));
    }
    function row(o, i) {
      const n = o.crossings, said = n ? T(n === 1 ? 'near-ramps.crossing' : 'near-ramps.crossings', { n }) + (o.blank ? T('near-ramps.of_them_blank', { n: o.blank }) : '') : '';
      return `<button class="go" data-i="${i}" aria-pressed="${o === chosen}"><b>${title(o)}</b><br><span class="s">${[T('near-ramps.street', { street: esc(o.street) }), said].filter(Boolean).join('. ')}</span></button>`
        + (o === chosen ? `<p class="s" style="margin-top:8px">${o.edge ? T('near-ramps.edge') + ' ' : ''}${T('near-ramps.source')} ${o.osm.map(osm).join(', ')}</p>` : '');
    }
    function show() {
      const { file, part } = now, d = files[file], rows = d.places.filter((o) => o.part === part), sum = (c, of) => of.reduce((s, k) => s + (c[k] || 0), 0);
      const here = d.count.school[part] || {}, all = Object.values(d.count.school), every = [...Object.keys(STATES), 'ramp'], bare = ['none', 'blank'], total = (of) => all.reduce((s, c) => s + sum(c, of), 0);
      box.innerHTML = `<h2>${T('near-ramps.title')}</h2><p>${T('near-ramps.lead', { part, n: sum(here, bare), all: sum(here, every), town: total(bare), of: total(every) })}</p>`
        + Object.keys(STATES).map((s) => { const v = rows.filter((o) => o.state === s); return v.length ? `<h3 style="font-size:17px;margin:18px 0 0">${T(STATES[s])} (${v.length})</h3>${v.map((o) => row(o, rows.indexOf(o))).join('')}` : ''; }).join('')
        + `<p class="s" style="margin-top:12px">${T('near-ramps.unknown')}</p><p class="s">${T('near-ramps.method', { date: d.read_on })}</p>`;
      for (const b of box.querySelectorAll('.go')) b.onclick = () => { choose(rows[b.dataset.i]); box.querySelector(`[data-i="${b.dataset.i}"]`).focus({ preventScroll: true }); };
      draw(rows);
    }
    // the page calls this whenever the view, the town, the district or the language changes. file is null where there is no such list
    return async (file, part) => {
      const key = file && `${file} ${part}`; if (key !== at) { chosen = null; clear(); box.innerHTML = ''; }
      at = key; box.hidden = !file; if (!file) return;
      if (!files[file]) {
        try { const d = await get(`${file}-near-ramps.json`); Object.assign(TEXT, d.text); files[file] = d; } catch (e) { fault(e, 'loading near ramps'); if (at === key) box.innerHTML = `<p class="s">${T('not_loaded')}</p>`; return; }
        if (at !== key) return;
      }
      now = { file, part }; show();
    };
  }
  return { panel };
})();
