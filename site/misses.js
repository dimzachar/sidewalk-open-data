/* Counting what visitors look for in vain, so that new work follows real use: a municipality that is not on the map, a search
   that found nothing, and a route that no mapped street allows. Only the kind and a name from the site's own lists are sent, never
   what was typed and nothing about the visitor. worker/misses.ts adds them to one total a day. */
const Misses = (() => {
  const MOST = 5;       // a visit sends no more than this, and each thing once: every request counts towards the free 100,000 a day
  const PAUSE = 2000;   // ms without typing before a search counts as finished
  const sent = new Set();
  function count(kind, place) {
    const key = kind + ' ' + place;
    if (sent.has(key) || sent.size >= MOST) return;
    sent.add(key);
    fetch('api/miss', { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind, place }) }).catch(() => {});
  }

  /** The one municipality with every typed word in its name, whichever alphabet was used, or nothing when none or several have. */
  function named(typed, all, { sound, words }) {
    const asked = words(typed).map(sound);
    const fits = asked.length ? Object.keys(all).filter(id => all[id].some(n => { const own = words(n).map(sound); return asked.every(w => own.includes(w)); })) : [];
    return fits.length === 1 ? fits[0] : null;
  }

  /** Watches the search box. result() says what the box shows for a text: how many towns and streets, or null while it is still loading. */
  function search({ get, sound, words, current, result }) {
    let typed = '', timer, all;
    /** Streets can share the name of a missing town, so with streets in the list only a visitor who leaves without choosing counts. */
    async function look(left) {
      clearTimeout(timer);
      const text = typed.trim(), r = text.length > 2 && result(text), at = current();
      if (!r || r.towns || (r.streets && !left)) return;
      typed = '';
      const town = named(text, await (all ||= get('greece-towns.json')), { sound, words });
      if (town) count('town', town); else if (!r.streets) count('search', at);
    }
    const quietly = left => look(left).catch(() => { all = null; }); // a total that is one too low is no fault to report
    return {
      type(text) { typed = text; clearTimeout(timer); timer = setTimeout(quietly, PAUSE, false); },
      chose() { typed = ''; clearTimeout(timer); },
      leave() { quietly(true); },
    };
  }
  return { count, named, search };
})();
