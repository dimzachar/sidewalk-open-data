/* How the fold-outs of the panel behave, whatever is in them. It keeps the visitor's place, because on a phone the map covers the upper part of the screen.
   - A fold-out that the visitor opens moves up under the map, so that its choices and not only its title are in view.
   - A tool may recolour the map, so it closes when another tool, a list of problems or the routes are opened, and it closes those lists. Two lists can be open together.
   - Closing a group closes what is in it. Otherwise its colours stay on the map with nothing that explains them.
   - A text field that gets the focus from the keyboard or a script comes out from under the map: browsers bring only the line with the cursor into view, and not past what covers it.
   - A street opened from a list leads back to its row in the list when its card is closed. */
const Folds = (() => {
  const aside = document.querySelector('aside'), TOOLS = '#g-town .find,#features-map .find', LISTS = '#g-problems .find', phone = matchMedia('(max-width:680px)');
  let pressed, row, stop = () => {};

  /** Puts a fold-out under the map. What it holds may still be on its way, and until then the page can be too short, so it is put there again as the fold-out grows.
      wide: also on a wide screen, where it goes to the top of the panel. */
  function bring(e, wide) {
    stop(); if (!phone.matches && !wide) return;
    const there = () => Math.abs(e.getBoundingClientRect().top - parseFloat(getComputedStyle(e).scrollMarginTop)) < 2;
    const grown = new ResizeObserver(() => { if (e.open) e.scrollIntoView({ block: 'start' }); if (!e.open || there()) stop(); });
    // the visitor's own scrolling always wins
    const own = ['pointerdown', 'wheel', 'keydown'];
    stop = () => { grown.disconnect(); own.forEach(n => removeEventListener(n, stop, true)); };
    own.forEach(n => addEventListener(n, stop, true));
    grown.observe(e);
  }
  document.addEventListener('click', ({ target }) => {
    pressed = target.closest?.('aside summary')?.parentElement;
    if (!target.closest?.('#card,#features-street')) row = target.closest?.('aside .go');
  }, true);
  document.addEventListener('keydown', ({ key, target }) => { if (key === 'Enter' && target.matches?.('input')) row = null; }, true); // a street that is searched for
  aside.addEventListener('focusin', ({ target: e }) => {
    if (e.matches('textarea:not(:active)') && phone.matches && e.getBoundingClientRect().top < parseFloat(getComputedStyle(e).scrollMarginTop)) e.scrollIntoView({ block: 'start' }); // :active is a press on it, where it must stay
  });
  // "toggle" does not bubble, so it is caught on its way down
  aside.addEventListener('toggle', ({ target: e }) => {
    if (!e.open) { if (e.matches('.group')) for (const f of e.querySelectorAll('.find[open]')) f.open = false; return; }
    if (e.matches(`${TOOLS},${LISTS},#walk`)) for (const f of aside.querySelectorAll(e.matches(TOOLS) ? `${TOOLS},${LISTS}` : TOOLS)) if (f !== e) f.open = false;
    if (e === pressed && e.matches('.group,.find,#sum,.rep')) bring(e);
  }, true);

  return {
    bring,
    /** Back to the row that opened the street. false when no list did, or when it is closed by now. */
    back() {
      if (!row?.isConnected || !row.checkVisibility()) return false;
      row.scrollIntoView({ block: 'center' }); row.focus({ preventScroll: true });
      return true;
    },
  };
})();
