/* Sidewalks in poor condition, by how wide they are: two lists of streets under "Problems on this map", and the sides of either list alone on the map.
   The page loads this file for the first of them. A town with the view gets it by itself, once text/broken.json has its figures for the whole town, as in broken.town.narrow.athens. */
self.Broken = (() => {
  const SIDES = ['left', 'right'], width = (p, d) => p[`survey_sidewalk_${d}_class_m`], poor = (p, d) => p[`survey_sidewalk_${d}_condition`] === 'poor';
  /* Which sides of a stretch each list is about. A class counts only when every width in it fits: Athens' "1.0-2.0" is neither narrow nor wide. */
  const KINDS = {
    narrow: (p) => SIDES.map((d) => width(p, d) === '<1.0' && poor(p, d)),
    // both sides must be wide, and the marked ones are those in poor condition
    wide: (p) => SIDES.map((d) => SIDES.every((e) => width(p, e) === '>2.0') && poor(p, d)),
  };
  const FIRST = 12, MOST = 60;
  let city = null; // city.js, for a town that is shown by district
  let only = null; // the list whose sides are alone on the map
  const all = new Set(); // the lists that are shown in full
  const metres = (rows) => rows.reduce((s, r) => s + r.p.length_m, 0);

  /** The stretches of a list, and its streets with the longest first. */
  function find(rows, name) {
    const found = rows.map((p) => ({ p, sides: KINDS[name](p) })).filter((r) => r.sides.includes(true)), by = new Map();
    for (const r of found) if (r.p.street_name) (by.get(r.p.street_name) || by.set(r.p.street_name, []).get(r.p.street_name)).push(r);
    const streets = [...by].map(([street, on]) => ({ street, on, m: metres(on), both: metres(on.filter((r) => r.sides.every(Boolean))) }));
    return { found, streets: streets.sort((a, b) => b.m - a.m || a.street.localeCompare(b.street, 'el')), nameless: metres(found.filter((r) => !r.p.street_name)) };
  }

  /** Whether the map leaves out a side, or a street drawn as one line, because the visitor asked for the sides of the list alone. */
  const hides = (p, side) => only && !KINDS[only](p)[side];
  /** How many streets a list has. null when it only has some without a name. */
  const count = (rows, kind) => { const { found, streets } = find(rows, kind); return streets.length || (found.length ? null : 0); };
  /** A list was closed. Gives true when the map has to be drawn again. */
  const close = (kind) => only === kind && !(only = null);

  /** Fills the box of a list. rows are the streets that need a sidewalk; open(p) shows a stretch; paint() draws the map again. */
  async function fill(box, kind, tools) {
    if (tools.part) city ||= await import('./city.js');
    draw(box, kind, tools);
  }
  function draw(box, kind, tools) {
    const { rows, area, part, T, num, spell, open, paint, keep } = tools, full = all.has(kind), whole = part && city.city(`poor-${kind}`);
    const { found, streets: here, nameless } = find(rows, kind), km = (m) => num(m / 1000, 1);
    // the longest stretch is the one to open: on it the bad side is sure to be seen
    const streets = whole ? whole.map(({ name, figures: [both], ...s }) => ({ ...s, street: name, both })) : here.map((s) => ({ ...s, p: s.on.reduce((a, r) => (r.p.length_m > a.p.length_m ? r : a)).p })), shown = streets.slice(0, full ? MOST : FIRST);
    const row = (s, i) => `<button class="go rk" data-n="${i}"><span>${i + 1}</span><span><b>${spell(s.street)}</b><br><span class="s">${s.both ? T(s.both === s.m ? 'broken.both' : 'broken.partly', { n: Math.round(s.both) }) : T('broken.one')}${s.places ? `<br>${T('city.in', { n: s.places })}` : ''}</span></span><span>${T('m', { w: Math.round(s.m) })}</span></button>`;
    box.innerHTML = `<p class="lead">${T('broken.lead.'+kind, { n: km(metres(found)), all: km(metres(rows.map((p) => ({ p })))) })} ${T('broken.town.'+kind + '.' + area)}${whole ? ` ${T('city.map')}` : ''}</p>
<div class="b tg"><button class="only" aria-pressed="${only === kind}">${T('broken.only')}</button></div>
<div style="margin-top:12px">${shown.map(row).join('')}</div>
${streets.length > FIRST ? `<button class="more">${full ? T('rank.first') : streets.length > MOST ? T('rank.more', { n: MOST, all: streets.length }) : T('rank.all', { n: streets.length })}</button>` : ''}
<p class="s" style="margin-top:12px">${nameless ? T('broken.nameless', { n: km(nameless) }) + ' ' : ''}${T('broken.unknown')} ${T('broken.limits')}</p>`;
    const again = (at) => { draw(box, kind, tools); box.querySelector(at).focus(); };
    box.querySelector('.only').onclick = () => {
      only = only === kind ? null : kind;
      for (const b of document.querySelectorAll('#problems .only')) b.setAttribute('aria-pressed', 'false'); // the other list may be open too
      again('.only'); paint();
    };
    if (streets.length > FIRST) box.querySelector('.more').onclick = () => { full ? all.delete(kind) : all.add(kind); again('.more'); };
    for (const b of box.querySelectorAll('.rk')) b.onclick = () => open(shown[b.dataset.n].p);
    if (full && streets.length > FIRST) keep(box.querySelector('.more'), streets.length, `poor-${kind}`, () => streets.map((s, i) => ({ name: s.street, p: s.p, html: row(s, i) })), whole);
    if (part) city.choice(box, `poor-${kind}`, { ...tools, town: area }, () => draw(box, kind, tools));
  }
  return { fill, find, count, close, hides };
})();
