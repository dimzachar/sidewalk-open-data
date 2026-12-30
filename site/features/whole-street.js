// {"on": ["street"], "view": "walk"}
/* "The whole street": every stretch of the street in the card, in the order one walks them, with the narrowest and the unread ones pointed out.
   - A name can belong to several streets of a town. Stretches at most GAP metres apart are taken for one street: of the gaps
     between same-named pieces, 2,016 are smaller, only 31 are 300 to 500 m, and 171 are larger. A gap inside the street is said, and
     so is another street with the same name further off.
   - Widths are compared in the classes that the town's own source uses. Unknown is never narrow: it is counted by itself.
   - The side of a divided road that faces the other carriageway is the middle of the road, not a missing or unread sidewalk, as in finds.js.
   A street that is looked up by its name opens at its narrowest stretch, and named() gives its card the same few lines about the whole street.
   - A street without a name is the stretches with the same block (nameless.js).
   tests/test_whole_street.py works the same out again from the data. */
const GAP = 300, SAY = 30, APART = 50; // metres: between pieces of one street, a gap worth saying, and between two carriageways
const NORTH = 110950, SIDES = ['left', 'right'];
export const least = c => (c === 'none' ? -1 : '<≤'.includes(c[0]) ? 0 : parseFloat(c.replace(/[>≥]/, '')) + (c[0] === '>' ? 0.01 : 0));
export const inClass = w => (w === 0 ? 'none' : w < 1 ? '<1.0' : w < 1.5 ? '1.0-1.5' : w <= 2.1 ? '1.5-2.1' : w <= 3 ? '2.1-3.0' : '>3.0'); // as the map colours a width in metres
const key = c => c.map(v => v.toFixed(5)).join(), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]), metres = all => all.reduce((sum, s) => sum + s.m, 0);

function toLine(p, [a, b]) {
  const dx = b[0] - a[0], dy = b[1] - a[1], long = dx * dx + dy * dy, t = long ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / long)) : 0;
  return far(p, [a[0] + t * dx, a[1] + t * dy]);
}
const segments = s => (s.segments ||= s.at.slice(1).map((b, i) => [s.at[i], b]));
const between = (a, b) => Math.min(...a.at.flatMap(p => segments(b).map(l => toLine(p, l))), ...b.at.flatMap(p => segments(a).map(l => toLine(p, l))));

/** Whether the other carriageway runs beside the middle of s on this side: 0 for left, 1 for right. The rule of Finds.divided() in finds.js. */
export function middle(s, side, street) {
  if (['both', SIDES[side]].includes(s.p.road_middle)) return true; // the other one is in the next district (scripts/city_streets.py)
  let rest = segments(s).reduce((sum, [a, b]) => sum + far(a, b), 0) / 2, i = 0;
  while (i < s.at.length - 2 && far(...segments(s)[i]) < rest) rest -= far(...segments(s)[i++]);
  const [a, b] = segments(s)[i], long = far(a, b); if (!long) return false;
  const u = (b[0] - a[0]) / long, v = (b[1] - a[1]) / long, x = a[0] + u * rest, y = a[1] + v * rest;
  const from = c => { const dx = c[0] - x, dy = c[1] - y; return [dx * u + dy * v, (dy * u - dx * v) * (side ? -1 : 1)]; };
  return street.some(o => o !== s && segments(o).some(l => {
    const [p, q] = l.map(from); if (p[0] === q[0] || p[0] * q[0] > 0 || Math.abs(q[0] - p[0]) <= Math.abs(q[1] - p[1])) return false;
    const away = p[1] - ((q[1] - p[1]) * p[0]) / (q[0] - p[0]); return away > 2 && away <= APART;
  }));
}

/** Stretches as middle() reads them, with their points in metres. */
export const planar = rows => { const east = 111320 * Math.cos((rows[0].xy[0][1] * Math.PI) / 180); return rows.map(p => ({ p, at: p.xy.map(c => [c[0] * east, c[1] * NORTH]) })); };

/** The names of the streets that end at each corner, in the order of rows. Kept as long as rows is, because a list asks for hundreds of streets of one town.
    Its length counts too, in case streets are added to it. */
const kept = new WeakMap();
function corners(rows) {
  let found = kept.get(rows);
  if (found?.count !== rows.length) {
    kept.set(rows, (found = { count: rows.length, names: new Map() }));
    for (const o of rows) if (o.street_name) for (const c of [o.xy[0], o.xy.at(-1)]) {
      const at = key(c), names = found.names.get(at);
      if (!names) found.names.set(at, [o.street_name]); else if (!names.includes(o.street_name)) names.push(o.street_name);
    }
  }
  return found.names;
}

/** The street that p is part of: {parts, west, elsewhere}. Each part is a run of stretches that say the same, in walking order:
    {on, m, foot, sides: [[compass, class or null, middle]] or pair: [class, class], from, to, gap}. gap: metres to what came before.
    tell(stretch) may give more that the stretches of a part must have in common. */
export function whole(p, rows, { sides, onFoot }, tell) {
  const east = 111320 * Math.cos((p.xy[0][1] * Math.PI) / 180), crossing = corners(rows), other = at => crossing.get(at)?.find(name => name !== p.street_name);
  const all = rows.filter(o => (p.block ? o.block?.spot === p.block.spot : o.street_name === p.street_name)).map(o => ({ p: o, m: o.length_m, at: o.xy.map(c => [c[0] * east, c[1] * NORTH]), ends: [key(o.xy[0]), key(o.xy.at(-1))] }));
  // the stretches that touch, and then the pieces that are close enough
  const left = new Set(all), pieces = [];
  for (const first of all) {
    if (!left.delete(first)) continue;
    const piece = [first];
    for (const a of piece) for (const b of left) if (a.ends.some(e => b.ends.includes(e))) { piece.push(b); left.delete(b); }
    pieces.push(piece);
  }
  const street = pieces.splice(pieces.findIndex(piece => piece.some(s => s.p === p)), 1);
  for (const a of street) for (let i = pieces.length - 1; i >= 0; i--) if (a.some(s => pieces[i].some(o => between(s, o) <= GAP))) street.push(...pieces.splice(i, 1));

  // it is read from its west end, or from its north end when it runs more from north to south
  const flat = street.flat(), tips = flat.flatMap(s => [s.at[0], s.at.at(-1)]);
  let ends = [tips[0], tips[0]];
  for (const a of tips) for (const b of tips) if (far(a, b) > far(...ends)) ends = [a, b];
  const west = Math.abs(ends[0][0] - ends[1][0]) >= Math.abs(ends[0][1] - ends[1][1]);
  if (west ? ends[0][0] > ends[1][0] : ends[0][1] < ends[1][1]) ends.reverse();
  const along = c => (c[0] - ends[0][0]) * (ends[1][0] - ends[0][0]) + (c[1] - ends[0][1]) * (ends[1][1] - ends[0][1]);
  const near = piece => Math.min(...piece.flatMap(s => [along(s.at[0]), along(s.at.at(-1))]));

  const parts = [], done = [];
  for (const piece of street.sort((a, b) => near(a) - near(b))) {
    // how far each point is from the start of the piece, along it
    const start = piece.flatMap(s => [[s.ends[0], s.at[0]], [s.ends[1], s.at.at(-1)]]).reduce((a, b) => (along(b[1]) < along(a[1]) ? b : a))[0];
    const way = new Map([[start, 0]]);
    for (let more = true; more;) { more = false; for (const { ends: [a, b], m } of piece) for (const [x, y] of [[a, b], [b, a]]) if (way.has(x) && way.get(x) + m < (way.get(y) ?? Infinity) - 1e-6) { way.set(y, way.get(x) + m); more = true; } }
    const rest = new Set(piece), nearest = s => Math.min(...s.ends.map(e => way.get(e)));
    let gap = done.length ? Math.min(...piece.flatMap(s => done.map(o => between(s, o)))) : 0;
    while (rest.size) {
      // one line is followed to its end before the next begins, so that the two carriageways of a divided road do not mix
      let s = [...rest].reduce((a, b) => (nearest(b) < nearest(a) ? b : a)), back = way.get(s.ends[1]) < way.get(s.ends[0]), last = null;
      while (s) {
        rest.delete(s); done.push(s);
        const foot = !!onFoot(s.p) || ['pedestrian', 'steps'].includes(s.p.road_class), order = back ? [1, 0] : [0, 1], read = sides(s.p);
        const one = { on: [s], m: s.m, foot, from: other(s.ends[order[0]]), to: other(s.ends[order[1]]), gap };
        if (!foot) {
          // two widths of which the source does not say which is on which side
          if (!read.some(Boolean) && s.p.survey_sidewalk_narrower_m != null) one.pair = [s.p.survey_sidewalk_narrower_m, s.p.survey_sidewalk_wider_m].map(inClass);
          else one.sides = order.map(d => [s.p[`${SIDES[d]}_side_is`], read[d] ?? null, (!read[d] || read[d] === 'none') && middle(s, d, flat)]);
        }
        const same = JSON.stringify([foot, one.pair, one.sides?.map(x => x.slice(1)), tell?.(s.p)]);
        if (last?.same === same) {
          if (s.m > Math.max(...last.on.map(o => o.m))) last.sides = one.sides; // the compass of the longest stretch
          last.on.push(s); last.m += s.m; last.to = one.to;
        } else parts.push((last = { ...one, same }));
        gap = 0;
        const end = s.ends[order[1]], a = s.at.at(back ? 0 : -1), b = s.at.at(back ? 1 : -2), next = [...rest].filter(o => o.ends.includes(end));
        const turn = o => { const [q, r] = o.ends[0] === end ? [o.at[0], o.at[1]] : [o.at.at(-1), o.at.at(-2)]; return ((a[0] - b[0]) * (r[0] - q[0]) + (a[1] - b[1]) * (r[1] - q[1])) / (far(a, b) * far(q, r) || 1); };
        s = next.length ? next.reduce((x, y) => (turn(y) > turn(x) ? y : x)) : null;
        if (s && turn(s) < 0) s = null; // it would go back: that is another line
        if (s) back = s.ends[0] !== end;
      }
    }
  }
  return { parts, west, elsewhere: pieces.length > 0 };
}

/** The classes of the sidewalks in a part, without what is unknown or the middle of the road. */
export const classes = part => part.pair || (part.sides || []).filter(([, c, mid]) => c && !mid).map(([, c]) => c);
export const unread = part => (part.sides || []).some(([, c, mid]) => !c && !mid);

/** What the parts of a street say together: its metres, its narrowest known class, whether there are others, the metres with it, with an unread side and for pedestrians only. */
function sum(parts) {
  const read = [...new Set(parts.flatMap(classes))].sort((a, b) => least(a) - least(b)), low = read[0] ?? null;
  return { m: metres(parts), low, more: read.length > 1, thin: metres(parts.filter(o => classes(o).includes(low))), missing: metres(parts.filter(unread)), foot: metres(parts.filter(o => o.foot)) };
}
const about = ({ low, more, thin, missing, foot }, { T, nice }) => [
  foot && T('whole-street.on_foot', { n: Math.round(foot) }),
  !low ? T('whole-street.nothing') : more ? T('whole-street.least', { w: nice(low), n: Math.round(thin) }) : T('whole-street.same', { w: nice(low) }).replace('.</b>.', '.</b>'), // the Greek "μ." ends the sentence already
  missing && T('whole-street.missing', { n: Math.round(missing) })].filter(Boolean).join(' ');

/** The longest street of those that share a name, as whole() gives it. all: every stretch with the name. */
export function longest(all, rows, tools) {
  const left = new Set(all); let best = null;
  for (const p of all) if (left.has(p)) {
    const street = whole(p, rows, tools);
    for (const s of street.parts.flatMap(o => o.on)) left.delete(s.p);
    if (!best || metres(street.parts) > metres(best.parts)) best = street;
  }
  return best;
}

/** A street that was looked up by its name, from all stretches with that name: {p, on, says, same}. p is the stretch to open, the longest of the narrowest known ones.
    on holds the stretches of its street, and says(part, o) is what the card of stretch o says about all of them. With several streets of one name it is the longest.
    city is for a town that is open one district at a time: the streets with this name in all of it (scripts/city_streets.py), none when the name is in this district only, and nothing when that is not known.
    same: the fold-out would say the same, so it leaves that out. null when there is nothing to add to the card of one stretch: a single stretch, a pedestrian street, or no known sidewalk. */
export function named(all, rows, tools, city) {
  const { T } = tools, { parts, elsewhere } = longest(all, rows, tools), on = parts.flatMap(o => o.on), here = sum(parts), ids = new Set(on.map(s => s.p.id));
  const row = city?.find(r => r[6].some(id => ids.has(id))), [m, low, more, thin, missing, where, pieces, foot] = row || [];
  const street = row ? { m, low, more, thin, missing, foot } : here;
  if (!street.low || (on.length < 2 && !(pieces?.length > 1))) return null;
  const p = (here.low ? parts.filter(o => classes(o).includes(here.low)) : parts).flatMap(o => o.on).reduce((a, s) => (s.m > a.m ? s : a)).p, others = city?.length ? city.length > 1 : elsewhere;
  const says = (part, o) => [`<b>${T(part && !city ? 'whole-street.named_district' : 'whole-street.named', { n: Math.round(street.m) })}</b>`, about(street, tools),
    street.more && (here.low !== street.low ? T('whole-street.other_district', { part: where.map(n => T(`part.${o.settlement}.${n}`)).join(', ') }) : o === p && T('whole-street.below')),
    others && T('whole-street.more')].filter(Boolean).join(' ');
  return { p, on: new Set(on.map(s => s.p)), says, same: !(pieces?.length > 1) };
}

let shaded, weight;
export default {
  named,
  street(box, { street: p, part, rows, sides, onFoot, open, map, marks, thick, T, num, spell, nice }) {
    if (!p.street_name && !p.block) { box.innerHTML = `<div class="un">${T('whole-street.unnamed')}</div>`; return; }
    const { parts, west, elsewhere } = whole(p, rows, { sides, onFoot }), m = v => T('m', { w: num(Math.round(v)) });
    const all = sum(parts), narrow = o => all.more && classes(o).includes(all.low);
    const said = o => {
      if (o.foot) return T('whole-street.foot');
      if (o.pair) return T('whole-street.pair', { a: nice(o.pair[0]), b: nice(o.pair[1]) });
      return o.sides.map(([d, c, mid]) => `${T('walk.'+d)}: ${mid ? T('whole-street.middle') : c ? nice(c) : T('whole-street.unknown')}`).join('<br>');
    };
    const row = (o, i) => {
      const flags = [narrow(o) && T('whole-street.narrowest'), unread(o) && T('whole-street.unread'), o.on.some(s => s.p === p) && T('whole-street.here')].filter(Boolean);
      const title = o.from && o.from === o.to ? T('whole-street.at', { a: spell(o.from) }) : o.from && o.to ? T('whole-street.between', { a: spell(o.from), b: spell(o.to) }) : o.from ? T('whole-street.from', { a: spell(o.from) }) : o.to ? T('whole-street.to', { b: spell(o.to) }) : T('whole-street.part', { n: i + 1 });
      return (o.gap >= SAY ? `<p class="s" style="margin:10px 0">${T('whole-street.gap', { n: Math.round(o.gap) })}</p>` : '')
        + `<button class="go rk"${o.on.some(s => s.p === p) ? ' aria-current="true"' : ''}><span>${i + 1}</span><span><b>${title}</b><br>${said(o)}${flags.length ? `<br><b${narrow(o) ? ' style="color:var(--w0)"' : ''}>${flags.join(', ')}</b>` : ''}</span><span>${m(o.m)}</span></button>`;
    };
    box.innerHTML = `<p>${T(west ? 'whole-street.west' : 'whole-street.north', { n: Math.round(metres(parts)) })}</p>${document.querySelector('#named[data-same]') ? '' : `<p>${about(all, { T, nice })}</p>`}`
      + parts.map(row).join('')
      + [T('whole-street.method'), parts.some(o => o.sides?.some(x => x[2])) && T('whole-street.divided'), elsewhere && T('whole-street.elsewhere'), part && T('whole-street.district')].filter(Boolean).map(t => `<p class="s" style="margin-top:8px">${t}</p>`).join('');
    // the longest stretch of a row, where its widths are sure to be seen
    box.querySelectorAll('.rk').forEach((b, i) => (b.onclick = () => open(parts[i].on.reduce((a, s) => (s.m > a.m ? s : a)).p, 2)));

    if (!map.getPane('whole-street')) {
      map.createPane('whole-street').style.zIndex = 390;
      shaded = L.svg({ pane: 'whole-street', padding: 0.4 });
      map.on('zoomend', () => weight());
    }
    weight = () => marks.eachLayer(l => l.setStyle({ weight: 8 * thick(map.getZoom()) }));
    for (const s of parts.flatMap(o => o.on)) L.polyline(s.p.xy.map(c => [c[1], c[0]]), { renderer: shaded, pane: 'whole-street', interactive: false, lineCap: 'butt', className: 'find-band' }).addTo(marks);
    weight();
  },
};
