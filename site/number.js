/* How a text writes its numbers, one way everywhere. Greek has a point for thousands and a comma for decimals: 1.187 and 1.575,0. scripts/figures.py is the same for the pages that the build writes, and tests/test_figures.py
   holds the two against each other. scripts/build_site.py also puts these functions into the script of the map page, so a script that runs only there finds them without asking for this file. */
export const figure = (v, l, d) => { const s = d == null ? String(v) : v.toFixed(d), [whole, rest] = s.split('.'); return l === 'el' ? whole.replace(/(\d)(?=(\d{3})+$)/g, '$1.') + (rest ? ',' + rest : '') : s; };
/** A text with its {gaps} filled. A number, or a text of nothing but digits, is written as above, but a year and a page are no amounts. */
export const put = (text, l, v = {}) => text.replace(/\{(\w+)\}/g, (_, k) => ((typeof v[k] === 'number' || /^\d{4,}$/.test(v[k])) && !/^((year|page)s?|y|due|approved)$/.test(k) ? figure(v[k], l) : v[k]));
