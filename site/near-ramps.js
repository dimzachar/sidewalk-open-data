/* Two lists under "Problems on this map": the schools and the bus stops with no recorded ramp nearby (Athens), or
   where every ramp marked nearby is rated not adequate (Chania). scripts/near_ramps.py works them out with every build, in
   <town>-near-ramps.json, because a place at the edge of a district also needs the crossings of the next one. It is fetched with the first of them, and so are this script and its texts, which come in the same file. */
const NearRamps = (() => {
  const STATES = { none: 'near-ramps.none', blank: 'near-ramps.blank', no_crossing: 'near-ramps.no_crossing' }, files = {};
  // the texts that differ between the two lists
  const SAID = {
    school: { lead: 'near-ramps.lead', unnamed: 'near-ramps.unnamed', source: 'near-ramps.source', method: 'near-ramps.method', rated: 'near-ramps.rated_lead', rated_method: 'near-ramps.method', page: 'near-ramps.page' },
    bus_stop: { lead: 'near-ramps.stops_lead', unnamed: 'near-ramps.stops_unnamed', source: 'near-ramps.stops_source', method: 'near-ramps.stops_method', rated: 'near-ramps.rated_stops_lead', rated_method: 'near-ramps.rated_stops_method', page: 'near-ramps.stops_page' },
  };
  let pane;
  const day = iso => new Date(iso).toLocaleDateString(document.documentElement.lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

  /** write(id, part) opens the card of a stretch, also of another district, with its letter to the municipality. */
  function panel({ map, T, esc, spell, voiced, get, write }) {
    const load = file => (files[file] ||= get(`${file}-near-ramps.json`).then(d => (Object.assign(TEXT, d.text), d)).catch(e => { delete files[file]; throw e; }));
    const loaded = {}, title = (o) => voiced(o.name || T(SAID[o.kind].unnamed));
    const osm = (id) => `<a href="https://www.openstreetmap.org/${esc(id)}">OpenStreetMap</a>`;

    function list(kind) {
      const said = SAID[kind]; let box, at, d, part, marks, chosen;
      const clear = () => { marks?.remove(); marks = null; };

      // each listed place as a dot, and the chosen one with its grounds, if any, and the line 100 m around. The colours follow the page's own by themselves
      function draw(rows) {
        clear();
        if (!pane) { map.createPane('near').style.zIndex = 450; pane = L.svg({ pane: 'near', padding: 0.4 }); }
        marks = L.featureGroup().addTo(map);
        const ll = (c) => [c[1], c[0]], add = (l, css) => { marks.addLayer(l); Object.assign(l.getElement().style, css); return l; };
        const line = { pane: 'near', renderer: pane, interactive: false };
        if (chosen) {
          const around = { ...line, fill: false, weight: 3, dashArray: '8 7' };
          add(chosen.reach ? L.polygon(chosen.reach.map(ll), around) : L.circle(ll(chosen.xy), { ...around, radius: d.near_m }), { stroke: 'var(--ink)' });
          if (chosen.outline) add(L.polygon(chosen.outline.map(ll), { ...line, weight: 2, fillOpacity: 0.18 }), { stroke: 'var(--ink)', fill: 'var(--ink)' });
        }
        for (const o of rows) {
          const dot = add(L.circleMarker(ll(o.xy), { pane: 'near', renderer: pane, radius: o === chosen ? 10 : 7, weight: 2, fillOpacity: 1 }), { stroke: 'var(--land)', fill: 'var(--ink)' });
          dot.bindTooltip(() => title(o)).on('click', () => { choose(o); box.querySelector('.go[aria-pressed=true]')?.scrollIntoView({ block: 'center' }); });
        }
      }
      function choose(o) {
        chosen = o === chosen ? null : o; show();
        if (chosen) map.fitBounds((o.reach ? L.latLngBounds(o.reach.map((c) => [c[1], c[0]])) : L.latLng(o.xy[1], o.xy[0]).toBounds(2 * d.near_m)).pad(0.05));
      }
      // the page of the place itself, whose letter is about the sidewalks around it, and the letter about the street that has the most of these ramps, or of these crossings without one, which counts them
      const letter = (o) => (o.page ? `<p><a href="./${esc(o.page)}">${T(said.page)}</a></p>` : '')
        + (o.letter ? `<p><button class="write" data-id="${esc(o.letter[0])}" data-part="${esc(o.letter[2] || '')}">${T(o.ramps ? 'near-ramps.write' : 'near-ramps.write_crossings', { street: spell(o.letter[1]) })}</button></p>` : '');
      function row(o, i) {
        const n = o.crossings, text = o.ramps ? T(o.ramps === 1 ? 'near-ramps.rated_one' : 'near-ramps.rated_ramps', { n: o.ramps }) : n ? T(n === 1 ? 'near-ramps.crossing' : 'near-ramps.crossings', { n }) + (o.blank ? T('near-ramps.of_them_blank', { n: o.blank }) : '') : '';
        return `<button class="go" data-i="${i}" aria-pressed="${o === chosen}"><b>${title(o)}</b><br><span class="s">${[T('near-ramps.street', { street: spell(o.street) }), text].filter(Boolean).join('. ')}</span></button>`
          + (o === chosen ? `<p class="s" style="margin-top:8px">${o.edge ? T('near-ramps.edge') + ' ' : ''}${T(said.source)} ${o.osm.map(osm).join(', ')}</p>${letter(o)}` : '');
      }
      function show() {
        const rows = here(kind, d, part), sum = (c, of) => of.reduce((s, k) => s + (c[k] || 0), 0);
        const c = d.count[kind][part] || {}, all = Object.values(d.count[kind]), every = [...Object.keys(STATES), 'level', 'ramp'], bare = ['none', 'blank'], total = (of) => all.reduce((s, x) => s + sum(x, of), 0);
        const buttons = () => {
          for (const b of box.querySelectorAll('.go')) b.onclick = () => { choose(rows[b.dataset.i]); box.querySelector(`[data-i="${b.dataset.i}"]`).focus({ preventScroll: true }); };
          for (const b of box.querySelectorAll('.write')) b.onclick = () => write(b.dataset.id, b.dataset.part || null);
          draw(rows);
        };
        if (['rated', 'unmarked'].some((s) => c[s])) {
          box.innerHTML = `<p>${T(said.rated, { n: c.rated || 0, any: sum(c, ['rated', 'ramp']), all: sum(c, ['rated', 'ramp', 'unmarked']), none: c.unmarked || 0 })}</p>${rows.map(row).join('')}`
            + `<p class="s" style="margin-top:12px">${T('near-ramps.rated_unknown')}</p><p class="s">${T(said.rated_method, { date: day(d.read_on) })}</p>`;
          return buttons();
        }
        box.innerHTML = `<p>${T(said.lead, { part, n: sum(c, bare), all: sum(c, every), town: total(bare), of: total(every) })}</p>`
          + Object.keys(STATES).map((s) => { const v = rows.filter((o) => o.state === s); return v.length ? `<h3 style="font-size:17px;margin:18px 0 0">${T(STATES[s])} (${v.length})</h3>${v.map((o) => row(o, rows.indexOf(o))).join('')}` : ''; }).join('')
          + `<p class="s" style="margin-top:12px">${T('near-ramps.level')} ${T('near-ramps.unknown')}</p><p class="s">${T(said.method, { date: day(d.read_on) })}</p>`;
        buttons();
      }
      return {
        clear,
        fill(to, file, p) { if (at !== (at = `${file} ${p}`)) chosen = null; [box, d, part] = [to, loaded[file], p]; show(); },
      };
    }
    const here = (kind, d, part) => d.places.filter((o) => o.kind === kind && o.part === part), lists = { school: list('school'), bus_stop: list('bus_stop') };
    const ready = async (file) => (loaded[file] = await load(file));
    return {
      load: ready,
      count: async (kind, file, part) => here(kind, await ready(file), part).length,
      /** Shows a list in its box. The file of the town is loaded by then. */
      fill: (kind, box, file, part) => lists[kind].fill(box, file, part),
      /** Takes the marks of a list off the map, or those of both. */
      clear: (kind) => (kind ? [lists[kind]] : Object.values(lists)).forEach((x) => x.clear()),
    };
  }
  return { panel };
})();
