// {"on": ["street"], "view": "plan", "towns": ["agia-paraskevi", "agrinio", "alexandroupoli", "amfissa", "argostoli", "arta", "delta", "drama", "edessa", "egaleo", "glyfada", "grevena", "heraklion", "igoumenitsa", "ilion", "ioannina", "kalamata", "kallithea", "karditsa", "karpenisi", "kastoria", "katerini", "keratsini-drapetsona", "kifisia", "kilkis", "komotini", "kordelio-evosmos", "lefkada", "livadeia", "maroussi", "messolonghi", "mytilene", "nafplio", "nea-smyrni", "neapoli-sykies", "nikaia-rentis", "oraiokastro", "papagou-cholargos", "patras", "penteli", "peristeri", "preveza", "pyrgos", "rhodes", "sparta", "syros-ermoupoli", "trikala", "tripoli", "veria", "volos", "voula", "xanthi", "zakynthos"]}
/* "The whole street, as planned": the width that the city plan gives the street in the card, from one end of it to the other, in the towns with planned widths only.
   What belongs to one street, and the order of its stretches, is as in whole-street.js. Neighbouring stretches of the same colour on the map share a row,
   which gives their smallest and largest width. A stretch without a planned width stays unknown and is counted by itself.
   Nothing here is about the street as it is today, and every text says so. In Corfu town the widths lie between property lines, which no plan sets:
   whole-lines.js is the same for them, with texts of its own.
   tests/test_whole_plan.py works the same out again from the data. */
import { whole, longest, middle, planar } from './whole-street.js';

const SAY = 30, STEPS = [[6, '<6'], [9, '6-9'], [13.001, '9-13'], [Infinity, '>13']]; // metres: a gap worth saying, and the steps of the map's colours
const WRITTEN = ['peristeri', 'voula']; // here the municipality writes the width of each street, and it was not measured on the plan
const planned = p => p.city_plan_street_width_m || null, step = w => (w ? STEPS.find(([end]) => w < end)[1] : null);
const metres = parts => parts.reduce((sum, o) => sum + o.m, 0);

/** The street that p is part of, as whole() gives it, with the planned widths of each part: [smallest, largest], or null where the plan gives none. */
export function plan(p, rows, onFoot, width = planned) {
  const street = whole(p, rows, { onFoot, sides: o => [step(width(o)), step(width(o))] });
  for (const o of street.parts) { const w = o.foot ? [] : o.on.map(s => width(s.p)).filter(Boolean); o.plan = w.length ? [Math.min(...w), Math.max(...w)] : null; }
  return street;
}

/** The feature for one kind of width of the whole street. name: its file and the start of its texts, width(p): that width of a stretch or null. */
export function feature(name, width) {
  const wide = ([a, b], { T, num }) => T('m', { w: num(a, 1) === num(b, 1) ? num(a, 1) : `${num(a, 1)}–${num(b, 1)}` });
  /** The smallest and largest planned width of a street, the metres without one, and the sentences about them. */
  function sum(parts, tools) {
    const { T } = tools, known = parts.filter(o => o.plan), least = Math.min(...known.map(o => o.plan[0])), most = Math.max(...known.map(o => o.plan[1])), blank = metres(parts.filter(o => !o.plan && !o.foot));
    return { known, least, most, said: [!known.length ? T(`${name}.nothing`) : T(`${name}.${least < most ? 'range' : 'same'}`, { w: wide([least, most], tools) }), known.length && blank && T(`${name}.blank`, { n: Math.round(blank) })].filter(Boolean) };
  }

  /** What the card of a street says that was looked up by its name, as named() in whole-street.js: here the planned widths, and the stretch where the plan is narrowest. */
  function named(all, rows, tools) {
    const { T } = tools, { p: first } = longest(all, rows, { onFoot: tools.onFoot, sides: () => [null, null] }).parts[0].on[0], { parts, elsewhere } = plan(first, rows, tools.onFoot, width);
    const on = parts.flatMap(o => o.on), { known, least, most } = sum(parts, tools);
    if (on.length < 2 || !known.length) return null;
    const p = known.flatMap(o => o.on).filter(s => width(s.p) === least).reduce((a, s) => (s.m > a.m ? s : a)).p;
    const says = (_, o) => [`<b>${T(`${name}.named`, { n: Math.round(metres(parts)) })}</b>`, ...sum(parts, tools).said, o === p && least < most && T(`${name}.below`), elsewhere && T(`${name}.more`)].filter(Boolean).join(' ');
    return { p, on: new Set(on.map(s => s.p)), says, same: true };
  }

  let shaded, weight;
  return {
    named,
    street(box, { street: p, rows, onFoot, open, map, marks, thick, T, num, spell }) {
      if (!p.street_name && !p.block) { box.innerHTML = `<div class="un">${T(`${name}.unnamed`)}</div>`; return; }
      const { parts, west, elsewhere } = plan(p, rows, onFoot, width), m = v => T('m', { w: num(Math.round(v)) });
      const { least, most, said } = sum(parts, { T, num }), narrow = o => o.plan && least < most && o.plan[0] === least;
      const row = (o, i) => {
        const flags = [narrow(o) && T(`${name}.narrowest`), o.on.some(s => s.p === p) && T(`${name}.here`)].filter(Boolean);
        const [a, b] = [o.from, o.to].map(n => n && spell(n));
        const title = a && o.from === o.to ? T(`${name}.at`, { a }) : a && b ? T(`${name}.between`, { a, b }) : a ? T(`${name}.from`, { a }) : b ? T(`${name}.to`, { b }) : T(`${name}.part`, { n: i + 1 });
        return (o.gap >= SAY ? `<p class="s" style="margin:10px 0">${T(`${name}.gap`, { n: Math.round(o.gap) })}</p>` : '')
          + `<button class="go rk"${o.on.some(s => s.p === p) ? ' aria-current="true"' : ''}><span>${i + 1}</span><span><b>${title}</b><br>${o.foot ? T(`${name}.foot`) : o.plan ? T(`${name}.width`, { w: wide(o.plan, { T, num }) }) : T(`${name}.unknown`)}${flags.length ? `<br><b>${flags.join(', ')}</b>` : ''}</span><span>${m(o.m)}</span></button>`;
      };
      const flat = planar(parts.flatMap(o => o.on.map(s => s.p))), divided = flat.some(s => middle(s, 0, flat) || middle(s, 1, flat));
      box.innerHTML = `<div class="un">${T(`${name}.planned`)}</div><p style="margin-top:10px">${[
        T(`${name}.${west ? 'west' : 'north'}`, { n: Math.round(metres(parts)) }),
        ...(document.querySelector('#named[data-same]') ? [] : said)].join(' ')}</p>`
        + parts.map(row).join('')
        + [WRITTEN.includes(p.settlement) ? 'written' : 'method', divided && 'divided', elsewhere && 'elsewhere'].filter(Boolean).map(k => `<p class="s" style="margin-top:8px">${T(`${name}.${k}`)}</p>`).join('');
      // the longest stretch of a row, or in the narrowest row the one that is narrowest
      const best = o => o.on.reduce((a, s) => (narrow(o) && width(s.p) !== width(a.p) ? width(s.p) < width(a.p) : s.m > a.m) ? s : a).p;
      box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(best(parts[i]), 2)));

      if (!map.getPane(name)) {
        map.createPane(name).style.zIndex = 390;
        shaded = L.svg({ pane: name, padding: 0.4 });
        map.on('zoomend', () => weight());
      }
      weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
      for (const s of parts.flatMap(o => o.on)) L.polyline(s.p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: name, interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
      weight();
    },
  };
}

export default feature('whole-plan', planned);
