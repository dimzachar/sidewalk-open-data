// {"on": ["street"], "view": "walk", "needs": "narrow", "act": true}
/* "Challenge a friend": leads from the card of a street to the page /duel, with this street already chosen. The page does the rest (site/duel.js).
   A street that is mostly unread cannot play there, so that is said here already, with the same limits as HALF and SURE in duel.js. */
import { whole } from './whole-street.js';

const HALF = 0.5, SURE = 100;

export default {
  street(box, { street: p, rows, sides, onFoot, T }) {
    let all = 0, read = 0;
    for (const o of whole(p, rows, { sides, onFoot }).parts) for (const known of o.pair ? [true, true] : (o.sides || []).filter(([, , mid]) => !mid).map(([, c]) => !!c)) (all += o.m), known && (read += o.m);
    if (read < SURE || read < HALF * all) { box.innerHTML = `<div class="un">${T('dare.few')}</div>`; return; }
    const [x, y] = Summary.middle(p.xy), page = document.documentElement.lang === 'el' ? 'el/duel' : 'duel';
    box.innerHTML = `<p>${T('dare.intro')}</p><div class="b"><a class="bt" href="${page}#mine=${p.settlement},${y.toFixed(5)},${x.toFixed(5)}">${T('dare.go')}</a></div>`;
  },
};
