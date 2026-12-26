/* Loads the features in site/features/. Each is a file of its own and gets a fold-out on the page, so a new one changes no shared file.

   The first line of site/features/<name>.js says where it belongs:
     // {"on": ["town"], "view": "walk", "towns": ["athens"]}
   on     "town" for a fold-out under the map, "street" for one under the card of the street, or both
   view   only for towns that offer this view, such as "walk" for those with sidewalk widths. May be left out
   towns  only for these towns. May be left out
   Its texts are in site/text/<name>.json. <name>.title names the fold-out under the map, and <name>.street the one under a street.

   The file exports what fills them, for the place it says it is on:
     export default { town(box, app) {}, street(box, app) {} };
   They are called when the visitor opens the fold-out, and again when another town, part, street or language is chosen while it is open.
   box is empty each time. The file and its texts are fetched the first time, so nobody downloads a feature they do not open.
   app has the tools that index.html hands to Features.panel(), and:
     town, part  what is open. part is null for a town without parts
     rows        the stretches of the town, or of its open part, as in the dataset
     street      the stretch that the visitor chose, for street()
     marks       a Leaflet layer for what the feature draws. It is emptied before each call and when the fold-out is closed */
const Features = (() => {
  // {name: {on, view, towns, text}}, with the titles in text. scripts/build_site.py puts it here
  const all = __FEATURES__, files = {}, tries = {};
  for (const f of Object.values(all)) Object.assign(TEXT, f.text);

  const load = (name, get) => (files[name] ||= (async () => {
    // a browser may remember that a file did not load, so another try gets another address
    const again = tries[name] ? `?try=${tries[name]}` : '';
    tries[name] = (tries[name] || 0) + 1;
    const [text, file] = await Promise.all([get(`features/${name}.json`), import(`./features/${name}.js${again}`)]);
    Object.assign(TEXT, text);
    return file.default;
  })().catch(e => { delete files[name]; throw e; }));

  function panel({ map, towns, ...tools }) {
    const { T, get, fault } = tools, folds = [];
    let now = {};
    for (const [name, feature] of Object.entries(all)) for (const on of feature.on) {
      const e = document.createElement('details');
      e.className = 'find'; e.id = `feature-${on}-${name}`; e.hidden = true;
      e.append(document.createElement('summary'), document.createElement('div'));
      document.getElementById(`features-${on}`).append(e);
      const fold = { name, on, e, feature, marks: null };
      e.ontoggle = () => fill(fold);
      folds.push(fold);
    }

    async function fill(fold) {
      const { name, on, e, feature } = fold, at = now[on];
      fold.marks?.remove();
      e.firstElementChild.innerHTML = T(`${name}.${on === 'town' ? 'title' : 'street'}`);
      e.hidden = !at || (feature.towns && !feature.towns.includes(at.town)) || (feature.view && !towns[at.town].views.includes(feature.view)) || false;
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
    const street = p => open('street', now.town?.town === p.settlement ? { ...now.town, street: p } : null);
    let chosen;
    return {
      town(at) { open('town', at); if (chosen?.settlement === at.town) street(chosen); },
      street(p) { chosen = p; street(p); },
      relabel: () => folds.forEach(fill),
    };
  }
  return { panel };
})();
