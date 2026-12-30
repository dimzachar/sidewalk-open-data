/* Whether the sidewalks of a stretch are wide enough for somebody, by their total width. Used by the card of a street and by features/who-fits.js.
   - A side is wide enough only when all of its width class is: Athens' "1.0-2.0" is not enough for 1.5 m. It is too narrow when the class ends at or under the need.
     Anything else, and a side without a width, is unknown. A width in metres counts at its narrowest point, where the source gives that.
   - It is never the clear passage: nothing here says that somebody can pass.
   - Where a plan describes a street after a visit (visit_date, Chalandri), its text also speaks of obstacles, and gives the width left at the narrowest one of a whole part of the street. There a wide sidewalk is not called wide enough,
     but unknown: only what is too narrow or missing is certain. The card also says where that narrowest point is too narrow, see part(). */
const Fit = (() => {
  const SIDES = ['left', 'right'];
  /** Where the width of a side begins and ends, in metres. null when it is unknown. */
  function range(p, d) {
    const c = p[`survey_sidewalk_${d}_class_m`];
    if (c === 'none') return [0, 0];
    if (c) { const n = c.replace(/^[<>≤≥]/, '').split('-').map(Number); return /^[<≤]/.test(c) ? [0, n[0]] : /^[>≥]/.test(c) ? [n[0], Infinity] : n; }
    const w = p[`outline_sidewalk_${d}_width_m`] ?? p[`visit_sidewalk_${d}_min_m`] ?? p[`basemap_sidewalk_${d}_m`] ?? p[`survey_sidewalk_${d}_min_m`];
    return w == null ? null : [w, w];
  }
  // Larissa gives both widths of some streets without saying which side has which
  const both = p => (p.survey_sidewalk_narrower_m == null ? SIDES.map(d => range(p, d)) : [p.survey_sidewalk_narrower_m, p.survey_sidewalk_wider_m].map(w => [w, w]));
  // a width that was measured is too narrow only below the need, a class also when it ends there
  const short = ([from, to], need) => to < need || (to === need && from < to);
  /** What the source of the widths says of obstacles on a whole sidewalk, as a word, or null (Rafina, Kos, Florina). */
  const onIt = (p, d) => p[`survey_sidewalk_${d}_obstacles`] || null;
  /** Whether it says that obstacles stand there. It never says how much a wheelchair has left, so such a sidewalk is not called wide enough, but unknown. */
  const hindered = (p, d) => ![null, '0', 'few'].includes(onIt(p, d));
  /** One wide side is enough. The street is too narrow only when both sides are known to be. */
  const judge = (p, need, s = both(p)) => (s.some(r => r && r[0] >= need) ? (p.visit_date || !s.some((r, i) => r && r[0] >= need && !hindered(p, SIDES[i])) ? 'unknown' : 'fits') : s.every(r => r && short(r, need)) ? 'narrow' : 'unknown');
  /** The sides that are wide enough by themselves. */
  const wide = (p, need) => SIDES.filter(d => range(p, d)?.[0] >= need);
  /** The width left at the narrowest obstacle of a side, where the source measured it. */
  const atObstacle = (p, d) => p[`survey_at_obstacles_${d}_m`];
  /** Whether less than a wheelchair needs is left at the narrowest obstacle of a side. Only where that was measured. */
  const cramped = (p, d) => (atObstacle(p, d) ?? Infinity) < 0.9;
  /** No sidewalk at all. One that begins at 0 m and gets wider is missing only in places. */
  const missing = (p, d) => range(p, d)?.[1] === 0 && !(p[`survey_sidewalk_${d}_max_m`] ?? p[`visit_sidewalk_${d}_max_m`]);
  /** What a plan's text says of the obstacles on the part of the street that p belongs to: 'squeezed' where both sides are too narrow at a point, 'squeezed_one' where one is and the other may be free, 'squeezed_some' where the
      text does not say which side, 'free_here' where it says that this block of the part has no obstacles, 'wide_part' where it names no such point on the part, and null where it says nothing that can be told. The point can be outside the stretch, so this is never "the stretch is too narrow". */
  function part(p, need) {
    const said = SIDES.map(d => p[`visit_obstacles_${d}`]), low = SIDES.map(d => (p[`visit_at_obstacles_${d}_m`] ?? Infinity) < need), at = said.map((x, i) => x === 'side' && low[i]), thin = SIDES.map(d => { const r = range(p, d); return !!r && short(r, need); });
    if (at.some(Boolean)) return at.every((x, i) => x || thin[i]) ? 'squeezed' : 'squeezed_one';
    if (said.some((x, i) => x === 'part' && low[i])) return 'squeezed_some';
    if (said.includes('none_here')) return 'free_here';
    return said.includes('unmeasured') || !said.some(Boolean) ? null : 'wide_part';
  }
  /** What the card says: as above, but with what an obstacle leaves of a side, where the source measured it. null when no width is known. 'wide' where only the sidewalk's own width is enough and obstacles are left out.
      A sidewalk of which an obstacle leaves nothing is there, so it is never called missing: 'blocked' on both sides, 'blocked_one' where the other side has none. */
  function card(p, need) {
    if (p.survey_sidewalk_narrower_m == null) {
      const gone = SIDES.filter(d => missing(p, d)).length, blocked = SIDES.filter(d => range(p, d) && !missing(p, d) && atObstacle(p, d) === 0).length;
      if (gone === 2) return 'none';
      if (blocked && gone + blocked === 2) return gone ? 'blocked_one' : 'blocked';
    }
    const s = both(p).map((r, i) => { const o = atObstacle(p, SIDES[i]); return r && o != null && o < r[1] ? [Math.min(r[0], o), o] : r; });
    if (!p.visit_date) { const is = s.every(r => !r) ? null : judge(p, need, s); return is === 'unknown' && s.some(r => r && r[0] >= need) ? 'wide' : is; }
    const own = s.every(r => !r) ? null : judge(p, need, s), told = part(p, need); // Chalandri. What the widths alone show is said first
    if (own === 'narrow') return own;
    if (told?.startsWith('squeezed')) return told;
    return s.some(r => r && r[0] >= need) ? told || 'wide' : own;
  }
  /** What to say of the guide path for blind people on a side: 'whole', 'part', 'none', or null. The Greek rule of 2022 lays it in 1.5 m of clear walking space, and on one side of a
      calmed street. So a missing one is said only where the sidewalk is over 2 m wide, and not on a calmed street that has one opposite. */
  const guide = (p, d) => {
    const at = x => p[`survey_guide_path_${x}`] || null, other = at(d === 'left' ? 'right' : 'left');
    return at(d) !== 'none' || (range(p, d)?.[0] >= 2 && !(p.road_class === 'calmed' && ['whole', 'part'].includes(other))) ? at(d) : null;
  };
  /** What a survey says of a whole sidewalk, as {ramps, path, obstacles}, each a word or null: ramps and guide path in Orestiada, obstacles as in onIt(). A missing guide path is said only where the sidewalk is over 2 m wide, as in guide(). */
  const extras = (p, d) => { const path = p[`survey_sidewalk_${d}_guide_path`]; return { ramps: p[`survey_sidewalk_${d}_ramps`] || null, path: path && (path !== 'none' || range(p, d)?.[0] >= 2) ? path : null, obstacles: onIt(p, d) }; };
  /** Whether that is something to repair: no ramps, ramps that are not to standard, no guide path, or obstacles. */
  const lacks = (p, d) => { const { ramps, path } = extras(p, d); return ['none', 'not_to_standard'].includes(ramps) || path === 'none' || hindered(p, d); };
  /** What a side has in a wheelchair's way that can be moved, only where the sidewalk itself has the survey's widest class, over 2 m on average: there clearing it can be enough. A narrower class does not show that.
      loose() in scripts/in_the_way.py is the same. */
  const loose = (p, d) => (p[`survey_sidewalk_${d}_class_m`] === '>2.0' ? (p[`survey_obstacles_${d}`] || '').split(';').filter(k => TOWNS[p.settlement].loose?.includes(k)) : []);
  return { judge, card, part, wide, hindered, guide, extras, lacks, atObstacle, cramped, loose };
})();
