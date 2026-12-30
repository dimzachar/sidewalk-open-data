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

  /** Watches the search box. result() says what the box shows for a text: how many towns and streets, and the id of a
      town that is not on the map, or null while it is still loading. */
  function search({ current, result }) {
    let typed = '', timer;
    addEventListener('pagehide', () => look(true)); // a phone may close the page without leaving the box
    /** Streets can share the name of a missing town, so with streets in the list only a visitor who leaves without choosing counts. */
    function look(left) {
      clearTimeout(timer);
      const text = typed.trim(), r = text.length > 2 && result(text), at = current();
      if (!r || r.towns || ((r.streets || r.guessed) && !left)) return; // a guess that is chosen is no miss (guess.js)
      typed = '';
      if (r.missing) count('town', r.missing); else if (!r.streets) count('search', at);
    }
    return {
      type(text) { typed = text; clearTimeout(timer); timer = setTimeout(look, PAUSE, false); },
      chose() { typed = ''; clearTimeout(timer); },
      leave() { look(true); },
    };
  }
  return { count, search };
})();
