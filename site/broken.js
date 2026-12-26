/* Sidewalks in poor condition, by how wide they are: a list of streets under the view "Condition", and the same sides alone on the map.
   The page loads this file when the view is first opened. A town with the view gets it by itself, once text/broken.json has its figures for the whole town, as in broken.town.narrow.athens. */
self.Broken = (() => {
  const SIDES = ['left', 'right'], width = (p, d) => p[`survey_sidewalk_${d}_class_m`], poor = (p, d) => p[`survey_sidewalk_${d}_condition`] === 'poor';
  /* Which sides of a stretch each list is about. A class counts only when every width in it fits: Athens' "1.0-2.0" is neither narrow nor wide. */
  const KINDS = {
    narrow: (p) => SIDES.map((d) => width(p, d) === '<1.0' && poor(p, d)),
    // both sides must be wide, and the marked ones are those in poor condition
    wide: (p) => SIDES.map((d) => SIDES.every((e) => width(p, e) === '>2.0') && poor(p, d)),
  };
  const FIRST = 12, MOST = 60;
  let kind = 'narrow', only = false, all = false;
  const metres = (rows) => rows.reduce((s, r) => s + r.p.length_m, 0);

  /** The stretches of a list, and its streets with the longest first. */
  function find(rows, name) {
    const found = rows.map((p) => ({ p, sides: KINDS[name](p) })).filter((r) => r.sides.includes(true)), by = new Map();
    for (const r of found) if (r.p.street_name) (by.get(r.p.street_name) || by.set(r.p.street_name, []).get(r.p.street_name)).push(r);
    const streets = [...by].map(([street, on]) => ({ street, on, m: metres(on), both: metres(on.filter((r) => r.sides.every(Boolean))) }));
    return { found, streets: streets.sort((a, b) => b.m - a.m || a.street.localeCompare(b.street, 'el')), nameless: metres(found.filter((r) => !r.p.street_name)) };
  }

  /** Whether the map leaves out a side, or a street drawn as one line, because the visitor asked for the sides of the list alone. */
  const hides = (p, side) => only && !KINDS[kind](p)[side];

  /** Fills the box. rows are the streets that need a sidewalk; open(p) shows a stretch; paint() draws the map again. */
  function fill(box, { rows, area, T, num, esc, open, paint }) {
    const { found, streets, nameless } = find(rows, kind), km = (m) => num(m / 1000, 1), shown = streets.slice(0, all ? MOST : FIRST);
    box.innerHTML = `<div class="seg two" role="group" aria-label="${T('broken.which')}" style="margin-top:24px">${Object.keys(KINDS).map((k) => `<button id="broken-${k}" aria-pressed="${k === kind}">${T('broken.title.'+k)}</button>`).join('')}</div>
<h2 style="margin-top:0">${T('broken.title.'+kind)}</h2>
<p id="broken-lead">${T('broken.lead.'+kind, { n: km(metres(found)), all: km(metres(rows.map((p) => ({ p })))) })} ${T('broken.town.'+kind + '.' + area)}</p>
<div class="b tg"><button id="broken-only" aria-pressed="${only}">${T('broken.only')}</button></div>
<div id="broken-list" style="margin-top:12px">${shown.map((s, i) => `<button class="go rk" data-n="${i}"><span>${i + 1}</span><span><b>${esc(s.street)}</b><br><span class="s">${s.both ? T(s.both === s.m ? 'broken.both' : 'broken.partly', { n: Math.round(s.both) }) : T('broken.one')}</span></span><span>${T('m', { w: Math.round(s.m) })}</span></button>`).join('')}</div>
${streets.length > FIRST ? `<button id="broken-all" style="margin-top:12px">${all ? T('rank.first') : streets.length > MOST ? T('rank.more', { n: MOST, all: streets.length }) : T('rank.all', { n: streets.length })}</button>` : ''}
<p class="s" style="margin-top:12px">${nameless ? T('broken.nameless', { n: km(nameless) }) + ' ' : ''}${T('broken.unknown')} ${T('broken.limits')}</p>`;
    const again = (id) => { fill(box, { rows, area, T, num, esc, open, paint }); box.querySelector(id).focus(); };
    box.querySelector('#broken-only').onclick = () => { only = !only; again('#broken-only'); paint(); };
    if (streets.length > FIRST) box.querySelector('#broken-all').onclick = () => { all = !all; again('#broken-all'); };
    for (const k in KINDS) box.querySelector('#broken-' + k).onclick = () => { kind = k; all = false; again('#broken-' + k); if (only) paint(); };
    // the longest stretch, on which the bad side is sure to be seen
    for (const b of box.querySelectorAll('.rk')) b.onclick = () => open(shown[b.dataset.n].on.reduce((a, r) => (r.p.length_m > a.p.length_m ? r : a)).p);
  }
  return { fill, find, hides };
})();
