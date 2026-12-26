/* The heading "Problems on this map": every list of what is wrong in the open town, whatever view the map shows.
   A list is a fold-out, <details class="find">, in #problems. A new one needs no change here or in index.html: it is a file in site/features/
   that says {"on": ["problem"]} (see site/features.js). The older ones have a line of their own in index.html.
     data-view  the view the list is about. Opening the list switches the map to it, and leaving the view closes the list
     data-own   the view is there for this list, so choosing the view opens the list
   data-streets  its count is of streets
   Whoever fills a list also says when a town has no use for it, with hidden. A list that turns out to be empty is left out too, unless it is open.
   The counts need the scripts of the lists, so they are worked out only when a visitor comes near the heading. */
const Problems = (() => {
  /** counters: {id of a fold-out: () => how many streets or places it lists, null when it cannot say}. view(name) shows a view, and gives false when it did not load. */
  function panel({ T, view, counters, fault }) {
    const box = document.getElementById('problems'), msg = document.getElementById('problems-msg'), counts = new Map();
    const folds = () => [...box.querySelectorAll('details.find')];
    let near = false, turn = 0, watch;

    function draw(e) {
      const n = counts.get(e);
      e.classList.toggle('none', n === 0 && !e.open);
      e.querySelector('.n').textContent = n ? ('streets' in e.dataset ? T(n === 1 ? 'problems.street' : 'problems.streets', { n }) : n) : '';
    }
    async function count() {
      const now = ++turn; counts.clear(); folds().forEach(draw);
      // from the first town on, because before it the page is short and the heading always near
      watch ||= new IntersectionObserver(([seen]) => { if (seen.isIntersecting) { watch.disconnect(); near = true; count(); } }, { rootMargin: '200px', scrollMargin: '200px' });
      if (!near) return watch.observe(box);
      for (const e of folds()) {
        if (e.hidden || !counters[e.id]) continue;
        try {
          const n = await counters[e.id]();
          if (now !== turn) return; // another town meanwhile
          counts.set(e, n); draw(e);
        } catch (x) { if (now !== turn) return; fault(x, 'counting ' + e.id); } // the list is still there, without a number
        await new Promise(r => setTimeout(r)); // the map stays usable in between
        if (now !== turn) return;
      }
    }
    // "toggle" does not bubble, so it is caught on its way down
    box.addEventListener('toggle', async ({ target: e }) => {
      if (!e.matches('.find')) return;
      draw(e);
      if (!e.open || !e.dataset.view) return;
      msg.textContent = '';
      const shown = await view(e.dataset.view);
      if (shown === false) { e.open = false; msg.textContent = T('not_loaded'); }
      else if (shown && e.open) e.scrollIntoView({ block: 'start' }); // what is above the list has changed its height
    }, true);
    return {
      /** Another view is on the map. chosen: the visitor asked for the view itself, not for a list. */
      view(name, chosen) {
        msg.textContent = '';
        for (const e of folds()) {
          if (e.open && e.dataset.view && e.dataset.view !== name) e.open = false;
          if (chosen && 'own' in e.dataset && e.dataset.view === name) e.open = true;
        }
      },
      count, relabel: () => folds().forEach(draw),
    };
  }
  return { panel };
})();
