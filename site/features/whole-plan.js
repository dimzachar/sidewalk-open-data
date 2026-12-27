// {"on": ["street"], "view": "plan", "towns": ["agia-paraskevi", "agrinio", "delta", "egaleo", "heraklion", "ilion", "kalamata", "katerini", "keratsini-drapetsona", "maroussi", "messolonghi", "nikaia-rentis", "patras", "penteli", "peristeri", "syros-ermoupoli", "volos"]}
/* "The whole street, as planned": the width that the city plan gives the street in the card, from one end of it to the other, in the towns with planned widths only.
   What belongs to one street, and the order of its stretches, is as in whole-street.js. Neighbouring stretches of the same colour on the map share a row,
   which gives their smallest and largest width. A stretch without a planned width stays unknown and is counted by itself.
   Nothing here is about the street as it is today, and every text says so. Corfu town is left out: its widths lie between property lines, which no plan sets.
   tests/test_whole_plan.py works the same out again from the data. */
import { whole, longest, middle, planar } from './whole-street.js';

const SAY = 30, STEPS = [[6, '<6'], [9, '6-9'], [13.001, '9-13'], [Infinity, '>13']]; // metres: a gap worth saying, and the steps of the map's colours
const width = p => p.city_plan_street_width_m || null, step = p => (width(p) ? STEPS.find(([end]) => width(p) < end)[1] : null);
const metres = parts => parts.reduce((sum, o) => sum + o.m, 0);

/** The street that p is part of, as whole() gives it, with the planned widths of each part: [smallest, largest], or null where the plan gives none. */
export function plan(p, rows, onFoot) {
  const street = whole(p, rows, { onFoot, sides: o => [step(o), step(o)] });
  for (const o of street.parts) { const w = o.foot ? [] : o.on.map(s => width(s.p)).filter(Boolean); o.plan = w.length ? [Math.min(...w), Math.max(...w)] : null; }
  return street;
}

const wide = ([a, b], { T, num }) => T('m', { w: num(a, 1) === num(b, 1) ? num(a, 1) : `${num(a, 1)}–${num(b, 1)}` });
/** The smallest and largest planned width of a street, the metres without one, and the sentences about them. */
function sum(parts, tools) {
  const { T } = tools, known = parts.filter(o => o.plan), least = Math.min(...known.map(o => o.plan[0])), most = Math.max(...known.map(o => o.plan[1])), blank = metres(parts.filter(o => !o.plan && !o.foot));
  return { known, least, most, said: [!known.length ? T('whole-plan.nothing') : T(least < most ? 'whole-plan.range' : 'whole-plan.same', { w: wide([least, most], tools) }), known.length && blank && T('whole-plan.blank', { n: Math.round(blank) })].filter(Boolean) };
}

/** What the card of a street says that was looked up by its name, as named() in whole-street.js: here the planned widths, and the stretch where the plan is narrowest. */
export function named(all, rows, tools) {
  const { T } = tools, { p: first } = longest(all, rows, { onFoot: tools.onFoot, sides: () => [null, null] }).parts[0].on[0], { parts, elsewhere } = plan(first, rows, tools.onFoot);
  const on = parts.flatMap(o => o.on), { known, least, most } = sum(parts, tools);
  if (on.length < 2 || !known.length) return null;
  const p = known.flatMap(o => o.on).filter(s => width(s.p) === least).reduce((a, s) => (s.m > a.m ? s : a)).p;
  const says = (_, o) => [`<b>${T('whole-plan.named', { n: Math.round(metres(parts)) })}</b>`, ...sum(parts, tools).said, o === p && least < most && T('whole-plan.below'), elsewhere && T('whole-plan.more')].filter(Boolean).join(' ');
  return { p, on: new Set(on.map(s => s.p)), says, same: true };
}

let shaded, weight;
export default {
  named,
  street(box, { street: p, rows, onFoot, open, map, marks, thick, T, num, spell }) {
    if (!p.street_name) { box.innerHTML = `<div class="un">${T('whole-plan.unnamed')}</div>`; return; }
    const { parts, west, elsewhere } = plan(p, rows, onFoot), m = v => T('m', { w: num(Math.round(v)) });
    const { least, most, said } = sum(parts, { T, num }), narrow = o => o.plan && least < most && o.plan[0] === least;
    const row = (o, i) => {
      const flags = [narrow(o) && T('whole-plan.narrowest'), o.on.some(s => s.p === p) && T('whole-plan.here')].filter(Boolean);
      const [a, b] = [o.from, o.to].map(n => n && spell(n));
      const title = a && o.from === o.to ? T('whole-plan.at', { a }) : a && b ? T('whole-plan.between', { a, b }) : a ? T('whole-plan.from', { a }) : b ? T('whole-plan.to', { b }) : T('whole-plan.part', { n: i + 1 });
      return (o.gap >= SAY ? `<p class="s" style="margin:10px 0">${T('whole-plan.gap', { n: Math.round(o.gap) })}</p>` : '')
        + `<button class="go rk"${o.on.some(s => s.p === p) ? ' aria-current="true"' : ''}><span>${i + 1}</span><span><b>${title}</b><br>${o.foot ? T('whole-plan.foot') : o.plan ? T('whole-plan.width', { w: wide(o.plan, { T, num }) }) : T('whole-plan.unknown')}${flags.length ? `<br><b>${flags.join(', ')}</b>` : ''}</span><span>${m(o.m)}</span></button>`;
    };
    const flat = planar(parts.flatMap(o => o.on.map(s => s.p))), divided = flat.some(s => middle(s, 0, flat) || middle(s, 1, flat));
    box.innerHTML = `<div class="un">${T('whole-plan.planned')}</div><p style="margin-top:10px">${[
      T(west ? 'whole-plan.west' : 'whole-plan.north', { n: Math.round(metres(parts)) }),
      ...(document.querySelector('#named[data-same]') ? [] : said)].join(' ')}</p>`
      + parts.map(row).join('')
      + ['whole-plan.method', divided && 'whole-plan.divided', elsewhere && 'whole-plan.elsewhere'].filter(Boolean).map(k => `<p class="s" style="margin-top:8px">${T(k)}</p>`).join('');
    // the longest stretch of a row, or in the narrowest row the one that is narrowest
    const best = o => o.on.reduce((a, s) => (narrow(o) && width(s.p) !== width(a.p) ? width(s.p) < width(a.p) : s.m > a.m) ? s : a).p;
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(best(parts[i]), 2)));

    if (!map.getPane('whole-plan')) {
      map.createPane('whole-plan').style.zIndex = 390;
      shaded = L.svg({ pane: 'whole-plan', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const s of parts.flatMap(o => o.on)) L.polyline(s.p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'whole-plan', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
