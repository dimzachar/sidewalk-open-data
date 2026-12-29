/* What a source marks on a sidewalk at exact places, and where along the street it is: on the card of a street and in the letter to the municipality (features/ask-town.js).
   Chania has this today, in survey_marks_left and survey_marks_right: "obstacle:12|48;bad:10-45" is an obstacle 12 m and another 48 m from the first point of the stretch, and
   paving in bad condition from 10 to 45 m (scripts/build_chania.py). The page fetches this file only for a town that has it.
   - A distance is told from the end of the stretch where another street with a name begins, because that can be found on site. Where neither end has one, it is told from its compass end.
   - The same plan counted the vehicles that stood illegally on the sidewalk, once for each side of a block (survey_parked_on_sidewalk_left and _right). They have a line of their own on the card. They are not marks:
     the count is of the whole side and has a date.
   - The source says neither what an obstacle is, nor what width is left, nor when it was seen, so nothing here does. A side without a mark is not said to be free.
   tests/test_spots.py works the figures out again from the data. */
self.Spots = (() => {
  const SIDES = ['left', 'right'], SAY = 2; // how many kinds the card names for each side
  const POINTS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
  const key = c => c.map(v => v.toFixed(5)).join();
  /** What is marked on a side: [[kind, [[from, to]]]], where a single place has the same metre twice. */
  const read = v => (v ? v.split(';').map(k => { const [kind, at] = k.split(':'); return [kind, at.split('|').map(x => { const [a, b = a] = x.split('-').map(Number); return [a, b]; }), at.includes('-')]; }) : []);
  const marked = p => !!(p.survey_marks_left || p.survey_marks_right), any = p => marked(p) || SIDES.some(d => p[`survey_parked_on_sidewalk_${d}`]);

  /** From which end the distances of a stretch are told: {back, street, other} or {back, point}. other: the street at its other end, when that has one. rows: the stretches of the town. */
  function start(p, rows) {
    const ends = [p.xy[0], p.xy.at(-1)].map(key), named = [null, null];
    for (const o of rows) if (o.street_name && o.street_name !== p.street_name) for (const c of [o.xy[0], o.xy.at(-1)]) { const i = ends.indexOf(key(c)); if (i >= 0) named[i] ||= o.street_name; }
    const back = !named[0] && !!named[1];
    if (named[+back]) return { back, street: named[+back], other: named[+!back] };
    const [[x, y], [u, v]] = [p.xy[0], p.xy.at(-1)], turn = Math.atan2((x - u) * Math.cos((y * Math.PI) / 180), y - v);
    return { back, point: POINTS[(Math.round(turn / (Math.PI / 4)) + 8) % 8] };
  }
  /** The marks of one side, told from there: [{kind, long, n, at: [nearest, furthest]}], in the order of the column. n: how many places, or how many metres when long. */
  function side(p, d, { back }) {
    const m = Math.round(p.length_m), far = ([a, b]) => (back ? [Math.max(0, m - b), Math.max(0, m - a)] : [a, b]);
    return read(p[`survey_marks_${d}`]).map(([kind, at, long]) => {
      const all = at.map(far);
      return { kind, long, n: long ? all.reduce((sum, [a, b]) => sum + b - a, 0) : all.length, at: [Math.min(...all.map(x => x[0])), Math.max(...all.map(x => x[1]))] };
    });
  }
  /** T: the texts, of the language that is wanted. */
  const name = ({ kind, n, long }, town, T) => T(`way.${kind}${long || n > 1 ? '' : '.one'}.${town}`, { n });
  const span = ([a, b], T, town) => (a === b ? T(`way.at.${town}`, { a }) : T(`way.between.${town}`, { a, b }));

  const number = (p, d, T) => `<span class="sd" data-side="${d}" role="img" aria-label="${T(`walk.${p[`${d}_side_is`]}`)}"></span>`;
  /** The lines on the card, or nothing. */
  const card = (p, rows, page) => marks(p, rows, page) + parked(p, page);
  function parked(p, { T }) {
    const sides = SIDES.map(d => [d, p[`survey_parked_on_sidewalk_${d}`]]).filter(x => x[1]).map(([d, n]) => number(p, d, T) + T(`way.vehicles${n > 1 ? '' : '.one'}.${p.settlement}`, { n }));
    return sides.length ? `<p id="on-sidewalk">${T(`way.parked.${p.settlement}`, { sides: sides.join(', ') })}</p>` : '';
  }
  function marks(p, rows, { T, spell }) {
    if (!marked(p)) return '';
    const town = p.settlement, o = start(p, rows);
    const sides = SIDES.map(d => [d, side(p, d, o)]).filter(x => x[1].length).map(([d, all]) => {
      const at = [Math.min(...all.map(x => x.at[0])), Math.max(...all.map(x => x.at[1]))];
      return `${number(p, d, T)}${all.slice(0, SAY).map(x => name(x, town, T)).join(', ')}${all[SAY] ? ` +${all.length - SAY}` : ''}, ${span(at, T, town)}`;
    });
    return `<p id="in-way">${T(`way.line.${town}`, { sides: sides.join('. '), from: o.street ? spell(o.street) : T(`way.end.${o.point}.${town}`) }).replace(/\.\./g, '.')}</p>`; // a Greek metre has a full stop of its own
  }

  /** The same for a whole street: {all, on}. all: every mark together, [{kind, long, n}]. on: its stretches, those with the most marks first, as {p, n, start, sides: [[compass, marks]]}. */
  function street(stretches, rows) {
    const all = new Map(), on = stretches.filter(marked).map(p => {
      const o = start(p, rows), sides = SIDES.map(d => [p[`${d}_side_is`], side(p, d, o)]).filter(x => x[1].length); let n = 0;
      for (const [, marks] of sides) for (const x of marks) { const sum = all.get(x.kind) || { ...x, n: 0 }; sum.n += x.n; all.set(x.kind, sum); n += x.long ? 1 : x.n; }
      return { p, n, start: o, sides };
    });
    return { all: [...all.values()], on: on.sort((a, b) => b.n - a.n) };
  }
  return { any, card, street, name, span };
})();
