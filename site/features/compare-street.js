// {"on": ["street"]}
/* "Compared with the rest of the town": where the widths of the chosen stretch lie among all the widths that are known in the town, or in its open district.
   It compares sidewalks where the town has them, else the planned width of the whole street, else the width of the road. One kind is never compared with another.
   Shares are by length. What is unknown is in none of them, and the page says how much is known.
   tests/test_compare_street.py works the same out again from the data. */
import { least, inClass } from './whole-street.js';

const PLAN = [[6, '<6'], [9, '6-9'], [13.001, '9-13'], [Infinity, '>13']]; // as the map colours planned widths
const planned = p => p.city_plan_street_width_m || p.property_line_street_width_m || null;
const step = w => PLAN.find(([end]) => w < end)[1];

/** What a stretch has to compare: [[text key of the side or null, class, metres or null]]. */
const KINDS = {
  walk: (p, sides) => (p.survey_sidewalk_narrower_m != null ? [['one', p.survey_sidewalk_narrower_m], ['other', p.survey_sidewalk_wider_m]].map(([k, w]) => [k, inClass(w)])
    : sides(p).map((c, i) => [i ? p.right_side_is : p.left_side_is, c])),
  plan: p => [[null, planned(p) && step(planned(p))]],
  road: p => [[null, p.survey_road_class_m || null]],
};
const SAY = {
  walk: ['compare-street.walk', 'compare-street.known.walk', 'compare-street.note.walk'],
  plan: ['compare-street.plan', 'compare-street.known.plan', 'compare-street.note.plan'],
  road: ['compare-street.road', 'compare-street.known.road', 'compare-street.note.road'],
};

export default {
  street(box, { street: p, part, rows, sides, onFoot, T, num, nice }) {
    const walked = o => !onFoot(o) && !['pedestrian', 'steps'].includes(o.road_class), all = rows.filter(walked);
    const kind = Object.keys(KINDS).find(k => all.some(o => KINDS[k](o, sides).some(x => x[1])));
    if (!walked(p) || !kind) { box.innerHTML = `<div class="un">${T(kind ? 'compare-street.foot' : 'compare-street.nothing')}</div>`; return; }

    const by = new Map(); let known = 0, total = 0;
    for (const o of all) for (const [, c] of KINDS[kind](o, sides)) {
      total += o.length_m; if (!c) continue;
      known += o.length_m; by.set(c, (by.get(c) || 0) + o.length_m);
    }
    const classes = [...by.keys()].sort((a, b) => least(a) - least(b)), here = KINDS[kind](p, sides);
    const share = m => { const v = (100 * m) / known; return m && v < 1 ? T('compare-street.under_1') : `${num(Math.round(v))}%`; };
    const sum = test => classes.filter(test).reduce((s, c) => s + by.get(c), 0), side = k => (k ? T('walk.'+k) : '');
    const say = ([k, c]) => {
      const who = k ? `<b>${side(k)}</b>: ` : '';
      if (!c) return `<p>${who}${T('compare-street.unknown')}</p>`;
      return `<p>${who}${T(SAY[kind][0], { w: nice(c), less: share(sum(x => least(x) < least(c))), more: share(sum(x => least(x) > least(c))) })}</p>`;
    };
    const row = c => {
      const mine = here.filter(x => x[1] === c), names = mine.map(x => side(x[0])).filter(Boolean).join(', ');
      return `<li data-class="${c.replace('<', '&lt;')}"${mine.length ? ' data-here' : ''} style="display:grid;grid-template-columns:minmax(0,1fr) auto;gap:0 10px;padding:7px 0;border-bottom:1px solid var(--line)">`
        + `<span>${mine.length ? `<b>${nice(c)}</b>, ${names || T('compare-street.here')}` : nice(c)}</span><b>${share(by.get(c))}</b>`
        + `<i style="grid-column:1/3;height:6px;margin-top:4px;width:${((100 * by.get(c)) / known).toFixed(1)}%;min-width:1px;background:var(--${mine.length ? 'ink' : 'unknown'})"></i></li>`;
    };
    box.innerHTML = here.map(say).join('') + `<ul style="list-style:none;margin:12px 0;padding:0">${classes.map(row).join('')}</ul>`
      + `<p class="s">${T(SAY[kind][1], { n: num(known / 1000, 1), all: num(total / 1000, 1) })} ${T(part ? 'compare-street.district' : 'compare-street.town')}</p>`
      + `<p class="s">${T(SAY[kind][2])}</p>`;
  },
};
