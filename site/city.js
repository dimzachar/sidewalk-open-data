/* The choice between the open district and the whole of Athens, for the lists of problems that have it. scripts/city_lists.py writes the lists of the
   whole town, and a visitor who asks for one downloads that list alone. The map keeps showing one district, and a pressed street opens its own. */
const lists = {}, chosen = new Set();

/** The streets of the whole town, when the visitor chose them for this list: [{name, m, p, places, figures}]. Else null.
    p is where the street opens: a stretch with no more than its address, which open() and the saved table understand. */
export const city = kind => (chosen.has(kind) ? lists[kind] : null);

/** The streets of "Fix first" as the page ranks them: as if each had one stretch for every need and set of reasons, with all metres that share them. Also what
    the notes say about the town. scripts/city_lists.py explains the figures. Null when the visitor did not choose the whole town. */
export function ranked() {
  const list = city('fix'); if (!list) return null;
  list.rows ||= list.flatMap(({ name: street_name, m, figures: [walked, groups] }) => [
    ...Object.entries(groups).map(([c, length_m]) => ({ street_name, length_m, need_state: 'ranked', need_level: c >> 3, near_school: c & 1, near_health: c & 2, near_bus_stop: c & 4 })),
    { street_name, length_m: walked - m, need_state: 'unknown' },
  ]);
  return { rows: list.rows, about: list.about, at: (list.byName ||= new Map(list.map(o => [o.name, o]))) };
}

/** Puts the choice at the top of a list. again() fills the list anew. */
export function choice(box, kind, { town, T, get, fault }, again) {
  const e = document.createElement('div'); e.className = 'b tg city'; e.setAttribute('role', 'group'); e.setAttribute('aria-label', T('city.which')); e.style.marginBottom = '12px';
  e.innerHTML = [['here', 'city.here'], ['all', 'city.all']].map(([k, text]) => `<button data-city="${k}" aria-pressed="${chosen.has(kind) === (k === 'all')}">${T(text)}</button>`).join('');
  box.prepend(e);
  const [here, all] = e.children, show = k => { again(); box.querySelector(`[data-city=${k}]`)?.focus(); };
  here.onclick = () => { chosen.delete(kind); show('here'); };
  all.onclick = async () => {
    try {
      if (!lists[kind]) {
        const got = await get(`${town}-city-${kind}.json`);
        lists[kind] = Object.assign((got.rows || got).map(([name, m, district, id, x, y, places, ...figures]) => ({ name, m, places, figures, p: { id, district, settlement: town, xy: [[x, y], [x, y]], far: true } })), { about: got.about });
      }
    } catch (x) { fault(x, `the whole town's ${kind}`); all.textContent = T('not_loaded'); return; }
    if (!e.isConnected) return; // another district or language meanwhile
    chosen.add(kind); show('all');
  };
}
