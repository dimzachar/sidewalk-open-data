/* The choice between the open district and the whole of Athens, for the lists of problems that have it. scripts/city_lists.py writes the lists of the
   whole town, and a visitor who asks for one downloads that list alone. The map keeps showing one district, and a pressed street opens its own. */
const lists = {}, chosen = new Set();

/** The streets of the whole town, when the visitor chose them for this list: [{name, m, p, places, figures}]. Else null.
    p is where the street opens: a stretch with no more than its address, which open() and the saved table understand. */
export const city = kind => (chosen.has(kind) ? lists[kind] : null);

/** Puts the choice at the top of a list. again() fills the list anew. */
export function choice(box, kind, { town, T, get, fault }, again) {
  const e = document.createElement('div'); e.className = 'b tg city'; e.setAttribute('role', 'group'); e.setAttribute('aria-label', T('city.which')); e.style.marginBottom = '12px';
  e.innerHTML = [['here', 'city.here'], ['all', 'city.all']].map(([k, text]) => `<button data-city="${k}" aria-pressed="${chosen.has(kind) === (k === 'all')}">${T(text)}</button>`).join('');
  box.prepend(e);
  const [here, all] = e.children, show = k => { again(); box.querySelector(`[data-city=${k}]`)?.focus(); };
  here.onclick = () => { chosen.delete(kind); show('here'); };
  all.onclick = async () => {
    try {
      lists[kind] ||= (await get(`${town}-city-${kind}.json`)).map(([name, m, district, id, x, y, places, ...figures]) => ({ name, m, places, figures, p: { id, district, settlement: town, xy: [[x, y], [x, y]], far: true } }));
    } catch (x) { fault(x, `the whole town's ${kind}`); all.textContent = T('not_loaded'); return; }
    if (!e.isConnected) return; // another district or language meanwhile
    chosen.add(kind); show('all');
  };
}
