// {"on": ["town"], "view": "plan", "towns": ["agia-paraskevi", "agrinio", "alexandroupoli", "amfissa", "argostoli", "arta", "delta", "drama", "edessa", "egaleo", "glyfada", "grevena", "heraklion", "igoumenitsa", "ilion", "ioannina", "kalamata", "kallithea", "karditsa", "karpenisi", "kastoria", "katerini", "keratsini-drapetsona", "kifisia", "kilkis", "komotini", "kordelio-evosmos", "lefkada", "livadeia", "maroussi", "messolonghi", "mytilene", "nafplio", "nea-smyrni", "neapoli-sykies", "nikaia-rentis", "oraiokastro", "papagou-cholargos", "patras", "penteli", "peristeri", "preveza", "pyrgos", "rhodes", "sparta", "syros-ermoupoli", "trikala", "tripoli", "veria", "volos", "xanthi", "zakynthos"]}
/* "Narrowest planned streets": streets that the city plan makes under 6 m wide in all, sidewalks included, in the towns with planned widths only.
   The plan says how wide a street should be, so nothing here is about the street as it is today. Corfu town is left out: it has widths
   between property lines, which no plan sets. Agios Nikolaos and Chania have surveys, and lists of their own. */
const NARROW = 6, LEAST = 50, FIRST = 12, MOST = 60; // metres of width, and metres of a street that is long enough for the list
const metres = rows => rows.reduce((sum, p) => sum + p.length_m, 0), longest = rows => rows.reduce((a, p) => (p.length_m > a.length_m ? p : a));
const width = p => p.city_plan_street_width_m, mean = rows => rows.reduce((sum, p) => sum + width(p) * p.length_m, 0) / metres(rows);
let all = false, place, shaded, weight;

/** The stretches with a planned width, those under NARROW, both again with pedestrian streets and steps as the colours of the map count them, and their streets with the narrowest first. The report of a town (report.js) lists them too. */
function find({ rows, onFoot }) {
  const every = rows.filter(width), read = every.filter(p => !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class)), thin = p => width(p) < NARROW, found = read.filter(thin), by = new Map();
  for (const p of found) if (p.street_name) by.has(p.street_name) ? by.get(p.street_name).push(p) : by.set(p.street_name, [p]);
  return { read, found, coloured: { read: every, found: every.filter(thin) }, streets: [...by].map(([name, on]) => ({ name, on, m: metres(on), w: mean(on) })).filter(o => o.m >= LEAST).sort((a, b) => a.w - b.w || b.m - a.m) };
}
/** Why the colours of the map say more: they count pedestrian streets and steps too. Nothing where that changes no figure. */
function rest({ read, found, coloured }, { T, num }) {
  const km = r => num(metres(r) / 1000, 1), all = km(coloured.read), under = km(coloured.found);
  return all === km(read) && under === km(found) ? '' : `<p class="s">${T('narrow-plan.on_foot', { km: under, all })}</p>`;
}
/** "Planned 4.0–5.5 m, along 120 m" */
function along({ on, m }, { T, num }) {
  const least = num(Math.min(...on.map(width)), 1), most = num(Math.max(...on.map(width)), 1);
  return T('narrow-plan.row', { w: least === most ? least : `${least}–${most}`, n: num(Math.round(m)) });
}

export default {
  find, along, rest,
  town(box, app) {
    const { town, rows, onFoot, open, map, marks, thick, keep, T, num, spell } = app;
    if (place !== (place = town)) all = false;
    const plan = find({ rows, onFoot }), { read, found, streets } = plan, km = r => num(metres(r) / 1000, 1), shown = streets.slice(0, all ? MOST : FIRST);

    const row = ({ name, on, m, w }, i) => `<button class="go rk"><span>${i + 1}</span><span><b>${spell(name)}</b><br>${along({ on, m }, app)}</span><span>${T('m', { w: num(w, 1) })}</span></button>`;
    const more = streets.length <= FIRST ? '' : all ? T('rank.first') : streets.length > MOST ? T('rank.more', { n: MOST, all: streets.length }) : T('rank.all', { n: streets.length });
    box.innerHTML = `<div class="un">${T('narrow-plan.planned')}</div><p style="margin-top:10px">${T('narrow-plan.intro')}</p><p><i class="find-key"></i>${T('narrow-plan.count', { km: km(found), all: km(read) })}</p>` + rest(plan, app)
      + shown.map(row).join('') + (more ? `<button class="more">${more}</button>` : '')
      + ['narrow-plan.list', 'narrow-plan.unknown'].map(k => `<p class="s">${T(k)}</p>`).join('');
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(longest(shown[i].on), 1)));
    const button = box.querySelector('.more');
    if (button) button.onclick = () => { all = !all; marks.clearLayers(); this.town(box, app); box.querySelector('.more').focus(); };
    if (button && all) keep(button, streets.length, 'narrow-plan', () => streets.map((o, i) => ({ name: o.name, p: longest(o.on), html: row(o, i) })));

    // shaded from below, so that the colours of the planned widths stay as they are
    if (!map.getPane('narrow-plan')) {
      map.createPane('narrow-plan').style.zIndex = 390;
      shaded = L.svg({ pane: 'narrow-plan', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 11 * thick(map.getZoom()) }));
    for (const p of found) L.polyline(p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'narrow-plan', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
