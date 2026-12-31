/* Loads the features in site/features/. Each is a file of its own and gets a fold-out on the page, so a new one changes no shared file.

   The first line of site/features/<name>.js says where it belongs:
     // {"on": ["town"], "view": "walk", "towns": ["athens"]}
   on     "map" for a tool that colours the map its own way: a button beside the views, named <name>.map, which shows it in the place of the colours of the view,
         "problem" for a list of what is wrong in the town: a fold-out under "Problems on this map", which switches the map to the view of the list,
         "town" for anything else as a fold-out under the map, "street" for one under the card of the street, or more than one of these.
         "area" for what is about a neighbourhood that was looked up: a fold-out in the group of the town, there only while its name is on the map. {name} in its title is that name
   view   only for towns that offer this view, such as "walk" for those with sidewalk widths. May be left out
   towns  only for these towns. May be left out
   needs  "narrow" for what belongs only under a street with a name, or a place between streets that have one (nameless.js), where a sidewalk is missing or at most 1.5 m wide, "doubt" for those and the ones where a side has no known width or where the source marked an obstacle for a wheelchair or a sidewalk in poor condition, or measured less than a wheelchair needs beside one. "measured" for what needs today's width of the road and of both sidewalks. "offline" for what a browser must be able to keep a page for. May be left out. "checked" on a street: only where the city checked a side of it for its own plan (city-check.js)
   open   true for what an "area" shows at once, without a press. May be left out
   act    true for what a visitor can do about a street: it stands under "What you can do" on its card, and the others under "More about this street". May be left out
   first  true for a tool that comes before the others in its group. May be left out
   Its texts are in site/text/<name>.json. <name>.title names the fold-out under the map or in the list of problems, and <name>.street the one under a street.

   The file exports what fills them, for the place it says it is on:
     export default { problem(box, app) {}, map(box, app) {}, town(box, app) {}, area(box, app) {}, street(box, app) {} };
   They are called when the visitor opens the fold-out, and again when another town, part, street or language is chosen while it is open.
   box is empty each time. The file and its texts are fetched the first time, so nobody downloads a feature they do not open.
   A list of problems can also have count(app), which gives the number of its streets, shown beside its title. With 0 the list is left out in this town.
   For that the file, not its texts, is fetched when a visitor opens the group. app then has no marks.
   app has the tools that index.html hands to Features.panel(). One is spell(name), which writes a street's name as HTML, in Latin letters on the English page. And it has:
     keep        keep(button, streets, name, rows) puts a button after another one that saves a list of more than 60 streets as a table (keep.js).
                 rows() gives {name, p, html} for each street: the stretch to link to, and its row as the list shows it.
                 A fifth argument says that the list is of the whole town and not of the open part (city.js)
     town, part  what is open. part is null for a town without parts
     rows        the stretches of the town, or of its open part, as in the dataset. For town(), problem() and map() without those that lie in the next municipality,
                 and for problem() without those that were rebuilt after the recording
     every       the same with those, for what colours the map
     street      the stretch that the visitor chose, for street()
     place       the neighbourhood, for area(): {name} as HTML, {at} its point as [lon, lat], and {near} the districts of the town that lie around it
     district    district(n) fetches the stretches of another district of the town
     walked, walks, narrow, classes   whether a stretch needs sidewalks, the classes of its two sides, and the classes that the town's headline counts and that its source has
     sides       the classes of the two sides of a stretch as they are today: unknown where it was rebuilt after the recording, whose widths walks() still gives
     tight       whether a width class is "none" or ends at 1.5 m or less
     marks       a Leaflet layer for what the feature draws. It is emptied before each call and when the fold-out is closed */
const Features = (() => {
  // {name: {on, view, only, text}}, with the titles in text. scripts/build_site.py puts it here, and with "only" the towns that a feature is for know it themselves:
  // their entry in TOWNS lists it. A list of towns here would grow the first download with every town
  const all = __FEATURES__, files = {}, tries = {};
  // the fingerprints of the script and the texts of each, {name: [script, texts]}, put here by scripts/build_versions.py. Without them the plain address is used
  const versions = {}, at = (name, i) => `/${versions[name] ? `v/${versions[name][i]}/` : ''}features/${name}.${['js', 'json'][i]}`;
  for (const f of Object.values(all)) Object.assign(TEXT, f.text);

  const texts = {};
  // a file of a feature that did not load is asked for again the next time
  const script = name => (files[name] ||= (async () => {
    // a browser may remember that a file did not load, so another try gets another address
    const load = () => { const n = tries[name] || 0; tries[name] = n + 1; return import(at(name, 0) + (n ? `?try=${n}` : '')); };
    return (await arrived(at(name, 0), load)).default;
  })().catch(e => { delete files[name]; throw e; }));
  const words = (name, get) => (texts[name] ||= get(at(name, 1)).then(t => Object.assign(TEXT, t)).catch(e => { delete texts[name]; throw e; }));
  const load = async (name, get) => (await Promise.all([script(name), words(name, get)]))[0];

  const tight = c => c === 'none' || (!/^[>≥]/.test(c) && parseFloat(c.replace(/^[<≤]/, '').split('-').at(-1)) <= 1.5);

  function panel({ map, towns, ...page }) {
    // what is said of one street takes the widths from before its works for unknown (docs/rebuilt.md). walks() has them as they were recorded, for the shares of a whole area
    const tools = { ...page, tight, sides: p => (p.rebuilt ? [null, null] : page.sides(p)) }, { T, get, fault, sides, onFoot } = tools, folds = [];
    const called = p => !!(p.street_name || p.block); // a street without a name counts once nameless.js knows where it is
    const narrow = p => !p.rebuilt && called(p) && !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class) && (sides(p).some(c => c && tight(c)) || (p.survey_sidewalk_narrower_m ?? 9) < 1.5);
    // whether a source that also rates the sidewalks says more than "good" of one, counted vehicles parked illegally there, or found no proper ramps or guide path
    const told = p => !!towns[p.settlement]?.state && ['left', 'right', 'narrower', 'wider'].some(d => ![undefined, null, 'good'].includes(p[`survey_sidewalk_${d}_condition`]) || p[`survey_illegal_parking_${d}`] || Fit.lacks(p, d));
    const poor = p => ['left', 'right'].some(d => p[`survey_sidewalk_${d}_condition`] === 'poor');
    const doubt = p => narrow(p) || (!p.rebuilt && called(p) && !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class) && ((p.survey_sidewalk_narrower_m == null && sides(p).some(c => !c)) || [p.survey_obstacles_left, p.survey_obstacles_right, p.survey_marks_left, p.survey_marks_right, p.survey_parked_on_sidewalk_left, p.survey_parked_on_sidewalk_right].some(o => o && o !== 'none') || ['left', 'right'].some(d => ['none', 'part'].includes(Fit.guide(p, d)) || Fit.cramped(p, d) || p[`visit_obstacles_${d}`] === 'unmeasured' || p[`visit_at_obstacles_${d}_m`] < 0.9) || poor(p) || told(p)));
    // whether today's width of the road and of both sidewalks is known
    const measured = p => ['road_(width|class)', 'sidewalk_(left|narrower)', 'sidewalk_(right|wider)'].every(w => Object.keys(p).some(k => p[k] != null && RegExp(`^(survey|outline|basemap|existing)_${w}`).test(k))) && !onFoot(p) && !p.rebuilt;
    let now = {};
    for (const [name, feature] of Object.entries(all)) for (const on of feature.on) {
      const e = document.createElement('details');
      e.className = 'find'; e.id = `feature-${on}-${name}`; e.hidden = true;
      if (on === 'problem') { e.dataset.streets = ''; if (feature.view) e.dataset.view = feature.view; }
      e.innerHTML = '<summary><span></span><b class="n"></b></summary><div></div>';
      document.getElementById(`features-${on === 'street' && feature.act ? 'act' : on}`).append(e);
      const fold = { name, on, e, feature, marks: null };
      if (on === 'map') {
        const b = (fold.b = document.createElement('button')); b.id = `m-${name}`; b.className = 'tool'; b.ariaPressed = 'false';
        document.getElementById('m-walk').after(b);
        b.onclick = () => { e.open = true; };
        b.parentNode.addEventListener('click', x => { if (x.target.closest('button') && x.target !== b) e.open = false; });
      }
      e.ontoggle = () => { if (fold.b) mark(fold); fill(fold); };
      folds.push(fold);
    }

    function mark({ b, e }) {
      b.ariaPressed = String(e.open); document.getElementById(`m-${page.mode()}`)?.setAttribute('aria-pressed', !e.open);
      if (e.open) Folds.bring(e);
    }
    async function fill(fold) {
      const { name, on, e, feature } = fold, at = now[on];
      fold.marks?.remove();
      e.querySelector('span').innerHTML = T(`${name}.${{ street: 'street', map: 'map' }[on] || 'title'}`, { name: at?.place?.name });
      e.hidden = !at || (feature.only && !towns[at.town].only?.includes(name)) || (feature.view && !towns[at.town].views.includes(feature.view)) || (feature.needs === 'narrow' && !narrow(at.street)) || (feature.needs === 'doubt' && !doubt(at.street)) || (feature.needs === 'measured' && !measured(at.street)) || (feature.needs === 'checked' && on === 'street' && !at.street.city_check_left && !at.street.city_check_right) || (feature.needs === 'offline' && !(navigator.serviceWorker && self.caches)) || false;
      if (fold.b) { fold.b.innerHTML = T(`${name}.map`); fold.b.hidden = e.hidden; if (e.hidden) e.open = false; }
      // a box and marks of its own for each call: what an earlier one still adds is not on the page any more
      const box = document.createElement('div'), marks = (fold.marks = L.layerGroup());
      e.lastElementChild.replaceWith(box);
      if (e.hidden || !e.open) return;
      marks.addTo(map);
      try {
        const file = await load(name, get);
        if (box.isConnected) await file[on](box, { ...tools, ...at, map, marks });
      } catch (x) {
        fault(x, `feature ${name}`);
        box.textContent = T('not_loaded');
      }
    }
    const open = (on, at) => { now[on] = at; for (const f of folds) if (f.on === on) fill(f); };
    // a street of another town is chosen before that town is open, and then has to wait for it
    const street = p => open('street', p && now.town?.town === p.settlement ? { ...now.town, rows: now.town.every, street: p } : null);
    // a neighbourhood, or nothing when its name leaves the map
    const area = place => {
      if (place && place.at !== now.area?.place.at) for (const f of folds) if (f.feature.open) f.e.open = true;
      if (now.area || place) open('area', place ? { ...now.town, rows: now.town.every, place } : null);
    };
    let chosen;
    // What cant-pass.js needs to say where a street without a name is, asked for with the card and side by side: one after the other they are three waits on a slow phone.
    // nameless.js fetches the streets of the town by itself, and then gets the answer of this request
    const asked = new Set();
    const early = p => {
      if (called(p) || asked.has(p.settlement)) return;
      asked.add(p.settlement); import('./nameless.js').catch(() => {}); // cant-pass.js asks again, and does without
      document.head.append(Object.assign(document.createElement('link'), { rel: 'preload', as: 'fetch', crossOrigin: 'anonymous', href: `cant-pass/unnamed/${p.settlement}.json` }));
    };
    // the numbers beside the lists of problems, for problems.js
    const counters = Object.fromEntries(folds.filter(f => f.on === 'problem').map(({ name, e }) => [e.id, async () => (await script(name)).count?.({ ...tools, ...now.problem, map }) ?? null]));
    return {
      counters, area,
      // the file of a feature with the page's tools, for what the page itself asks of it, or null in a town that the feature is not for. Its texts are there too
      async use(name, town) { const { only, view } = all[name]; if ((only && !towns[town].only?.includes(name)) || (view && !towns[town].views.includes(view))) return null; const file = await load(name, get); return { file, tools }; },
      town(at) { for (const on of ['problem', 'map', 'town']) open(on, on === 'problem' ? { ...at, rows: at.rows.filter(p => !p.rebuilt) } : at); if (chosen?.settlement === at.town) street(chosen); },
      street(p) { chosen = p; if (p) early(p); street(p); },
      relabel: () => folds.forEach(fill),
    };
  }
  return { panel };
})();
