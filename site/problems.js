/* The heading "Problems on this map": every list of what is wrong in the open town, whatever view the map shows.
   A list is a fold-out, <details class="find">, in #problems. A new one needs no change here or in index.html: it is a file in site/features/
   that says {"on": ["problem"]} (see site/features.js). The older ones have a line of their own in index.html.
     data-view  the view the list is about. Opening the list switches the map to it, and leaving the view closes the list
     data-own   the view is there for this list, so choosing the view opens the list
   data-streets  its count is of streets
   Whoever fills a list also says when a town has no use for it, with hidden. A list that turns out to be empty is left out too, unless it is open.
   The counts need the scripts of the lists, so they are worked out only when a visitor opens the group. */
const Problems = (() => {
  /** counters: {id of a fold-out: () => how many streets or places it lists, null when it cannot say}. view(name) shows a view, and gives false when it did not load. */
  function panel({ T, view, counters, fault }) {
    const box = document.getElementById('problems'), msg = document.getElementById('problems-msg'), counts = new Map();
    const folds = () => [...box.querySelectorAll('details.find')];
    const group = document.getElementById('g-problems');
    let turn = 0, tops = new Map();

    function draw(e) {
      const n = counts.get(e);
      e.classList.toggle('none', n === 0 && !e.open);
      e.querySelector('.n').textContent = n ? ('streets' in e.dataset ? T(n === 1 ? 'problems.street' : 'problems.streets', { n }) : n) : '';
    }
    async function count() {
      const now = ++turn; counts.clear(); folds().forEach(draw);
      if (!group.open) return;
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
    group.addEventListener('toggle', e => { if (e.target === group && group.open) count(); });
    // "toggle" does not bubble, so it is caught on its way down
    box.addEventListener('toggle', async ({ target: e }) => {
      if (!e.matches('.find')) return;
      draw(e);
      if (!e.open || !e.dataset.view) return;
      msg.textContent = '';
      // The list goes to its place at once, because it can be there and in use before the data of its view has come. Moving it only then would take it away under a finger
      if (document.getElementById(`m-${e.dataset.view}`)?.ariaPressed !== 'true') Folds.bring(e, true);
      let own = false; const touch = () => { own = true; }, touches = ['pointerdown', 'wheel', 'keydown'];
      touches.forEach(n => addEventListener(n, touch, true));
      const shown = await view(e.dataset.view);
      touches.forEach(n => removeEventListener(n, touch, true));
      if (shown === false) { e.open = false; msg.textContent = T('not_loaded'); }
      else if (shown && e.open) { // what is above the list has changed its height. One that the visitor uses by now stays where it was, also in a browser that does not see to that itself
        if (own) e.style.scrollMarginTop = `${tops.get(e)}px`;
        e.scrollIntoView({ block: 'start' }); e.style.scrollMarginTop = '';
      }
    }, true);
    return {
      /** The data of a view has come and the page is about to change for it: remembers where the open lists are. */
      before() { tops = new Map(folds().filter(e => e.open).map(e => [e, e.getBoundingClientRect().top])); },
      /** Another view is on the map. chosen: the visitor asked for the view itself, not for a list. */
      view(name, chosen) {
        msg.textContent = '';
        for (const e of folds()) {
          if (e.open && e.dataset.view && e.dataset.view !== name) e.open = false;
          if (chosen && 'own' in e.dataset && e.dataset.view === name) group.open = e.open = true;
        }
      },
      count, relabel: () => folds().forEach(draw),
    };
  }
  return { panel };
})();
