/* What a visitor chooses in a <select> that acts at once, as the school on /school.
   With the arrow keys, or by typing a name, a browser reports every line on the way there as a choice. Acting on each took visitors who use the keyboard away at the first one.
   So a line that a key brings waits for Enter, or for Tab to go on, and a mouse, a finger or a screen reader's own list still acts at once. tests/test_choice.py */
const KEY = 300; // milliseconds: a change this soon after a key comes from it. Later, the key only opened the list, and the visitor chose in it
const CHOOSES = ['Enter', ' ']; // these open the list, or take a line in it

/** Calls go() when the visitor has chosen, and hint() when a first line waits for Enter. */
export function chosen(field, go, hint) {
  let last = null, waits = false;
  const take = () => { waits = false; go(); };
  field.onkeydown = e => {
    last = e;
    if (!waits || !(e.key === 'Enter' || (e.key === 'Tab' && !e.shiftKey))) return;
    e.preventDefault(); take();
  };
  field.onchange = e => {
    if (!last || CHOOSES.includes(last.key) || e.timeStamp - last.timeStamp > KEY) return take();
    if (!waits) hint();
    waits = true;
  };
}
