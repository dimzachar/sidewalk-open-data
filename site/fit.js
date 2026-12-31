/* Whether the sidewalks of a stretch are wide enough for somebody, by their total width. Used by the card of a street and by features/who-fits.js.
   - A side is wide enough only when all of its width class is: Athens' "1.0-2.0" is not enough for 1.5 m. It is too narrow when the class ends at or under the need.
     Anything else, and a side without a width, is unknown. A width in metres counts at its narrowest point, where the source gives that.
   - It is never the clear passage: nothing here says that somebody can pass.
   - One rule for obstacles in every town: what a source marks on a sidewalk counts, whatever the source calls it, see inWay(). A street where every wide enough side has such a mark is 'hindered', and not wide enough:
     nobody knows whether enough is left. It is not unknown either, because its width is known. A side without a mark counts by its width alone, and nobody may have looked there, so the page says that too.
     Things that are only counted (trees and parked vehicles in Dafni-Ymittos, vehicles in Chania) are no such mark, because the source does not say that they are in the way. */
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
  /** What the source of the widths says of obstacles on a whole sidewalk, as a word, or null (Rafina, Kos, Florina, Orestiada). */
  const onIt = (p, d) => p[`survey_sidewalk_${d}_obstacles`] || null;
  const marked = (p, d) => ![null, '0', 'few'].includes(onIt(p, d));
  /** What the source of the widths says of the condition of a whole sidewalk, as a word, or null (seven towns, scripts/read_quality.py). Obstacles are part of it only in the words that begin with "both". */
  const quality = (p, d) => p[`survey_sidewalk_${d}_quality`] || null;
  const worn = (p, d) => ['both_not_good', 'both_very_low', 'both_low'].includes(quality(p, d));
  /** The width left at the narrowest obstacle of a side, where the source measured it. */
  const atObstacle = (p, d) => p[`survey_at_obstacles_${d}_m`];
  /** Whether a source marks something in the way on a side that can leave less than the need. Where it measured what is left at the narrowest point, that figure decides (Piraeus, and the parts of streets that the plan of Chalandri describes).
      Else every mark counts: a kind of obstacle on the side of a block (Athens), an exact place (Chania), a word for the whole sidewalk (Rafina, Kos, Florina, Orestiada), "good, with obstacles" (Irakleio), or a low rating of damage and obstacles together (worn()). i is 0 or 1, for the left and the right or the narrower and the wider sidewalk. */
  function inWay(p, i, need) {
    if (p.survey_sidewalk_narrower_m != null) return p[`survey_sidewalk_${['narrower', 'wider'][i]}_condition`] === 'good_obstacles';
    const d = SIDES[i], least = atObstacle(p, d);
    if (least != null) return least < need;
    if (p.visit_date) { // where the text speaks of both sides together, a side of which it says nothing more is meant too
      const e = !p[`visit_obstacles_${d}`] && p[`visit_obstacles_${SIDES[1 - i]}`] === 'part' ? SIDES[1 - i] : d;
      return p[`visit_obstacles_${e}`] === 'unmeasured' || (p[`visit_at_obstacles_${e}_m`] ?? Infinity) < need;
    }
    return marked(p, d) || worn(p, d) || (p[`survey_obstacles_${d}`] || 'none') !== 'none' || !!p[`survey_marks_${d}`] || p[`survey_sidewalk_${d}_condition`] === 'good_obstacles';
  }
  /** Whether the source of this stretch looked for something in the way on any side, also where it found none. */
  const looked = p => !!p.visit_date || ['left', 'right', 'narrower', 'wider'].some(d => atObstacle(p, d) != null || onIt(p, d) || quality(p, d)?.startsWith('both') || p[`survey_obstacles_${d}`] || p[`survey_marks_${d}`] || p[`survey_sidewalk_${d}_condition`] === 'good_obstacles');
  /** One wide side with nothing marked in the way is enough: 'fits'. 'hindered' when every wide side has something. The street is too narrow only when both sides are known to be. */
  function judge(p, need) {
    if (p.rebuilt) return 'unknown'; // rebuilt after the recording: nobody knows how wide its sidewalks are today
    const s = both(p), wide = [0, 1].filter(i => s[i] && s[i][0] >= need);
    if (wide.length) return wide.every(i => inWay(p, i, need)) ? 'hindered' : 'fits';
    return s.every(r => r && short(r, need)) ? 'narrow' : 'unknown';
  }
  /** The sides that are wide enough by themselves. */
  const wide = (p, need) => SIDES.filter(d => range(p, d)?.[0] >= need);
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
  /** What the card says: the answer of judge(), in more words where the source has them. null when no width is known. 'wide' is 'hindered', where nothing more is known.
      'squeezed' and 'squeezed_one' are also for a sidewalk that was measured at its obstacles (Piraeus). A sidewalk of which an obstacle leaves nothing is there, so it is never called missing: 'blocked' on both sides, 'blocked_one' where the other side has none. */
  function card(p, need) {
    const s = both(p), is = judge(p, need);
    if (s.every(r => !r)) return p.visit_date && part(p, need)?.startsWith('squeezed') ? part(p, need) : null;
    if (p.survey_sidewalk_narrower_m == null) {
      const gone = SIDES.filter(d => missing(p, d)).length, blocked = SIDES.filter(d => range(p, d) && !missing(p, d) && atObstacle(p, d) === 0).length;
      if (gone === 2) return 'none';
      if (blocked && gone + blocked === 2) return gone ? 'blocked_one' : 'blocked';
    }
    if (p.visit_date && is !== 'narrow') { // Chalandri. What the widths alone show is said first
      const told = part(p, need);
      return is === 'fits' ? (['free_here', 'wide_part'].includes(told) ? told : is) : told?.startsWith('squeezed') ? told : is === 'hindered' ? 'wide' : is;
    }
    if (is !== 'hindered') return is;
    const tight = SIDES.map(d => (atObstacle(p, d) ?? Infinity) < need);
    return !tight.some(Boolean) ? 'wide' : s.every((r, i) => tight[i] || (r && short(r, need))) ? 'squeezed' : 'squeezed_one';
  }
  /** What to say of the guide path for blind people on a side: 'whole', 'part', 'none', or null. The Greek rule of 2022 lays it in 1.5 m of clear walking space, and on one side of a
      calmed street. So a missing one is said only where the sidewalk is over 2 m wide, and not on a calmed street that has one opposite. */
  const guide = (p, d) => {
    const at = x => p[`survey_guide_path_${x}`] || null, other = at(d === 'left' ? 'right' : 'left');
    return at(d) !== 'none' || (range(p, d)?.[0] >= 2 && !(p.road_class === 'calmed' && ['whole', 'part'].includes(other))) ? at(d) : null;
  };
  /** What a survey says of a whole sidewalk, as {ramps, path, obstacles, quality}, each a word or null: ramps and guide path in Orestiada, obstacles as in onIt(), quality as in quality(). A missing guide path is said only where the sidewalk is over 2 m wide, as in guide(). */
  const extras = (p, d) => { const path = p[`survey_sidewalk_${d}_guide_path`]; return { ramps: p[`survey_sidewalk_${d}_ramps`] || null, path: path && (path !== 'none' || range(p, d)?.[0] >= 2) ? path : null, obstacles: onIt(p, d), quality: quality(p, d) }; };
  /** The words of quality() that are a reason to write, the worst first in every town. */
  const POOR = ['both_not_good', 'both_very_low', 'very_low', 'paving_poor', 'poor_quality', 'both_low', 'low', 'both_medium', 'medium', 'paving_fair'];
  /** Of these, the lowest steps of each plan: what the report of a town counts, as LOW in scripts/in_the_way.py. */
  const LOW = ['both_not_good', 'both_very_low', 'both_low', 'paving_poor', 'poor_quality', 'very_low', 'low'];
  /** Whether that is something to repair: no ramps, ramps that are not to standard, no guide path, obstacles, or a condition that is not good. */
  const lacks = (p, d) => { const { ramps, path } = extras(p, d); return ['none', 'not_to_standard'].includes(ramps) || path === 'none' || marked(p, d) || POOR.includes(quality(p, d)); };
  /** What a side has in a wheelchair's way that can be moved, only where the sidewalk itself has the survey's widest class, over 2 m on average: there clearing it can be enough. A narrower class does not show that.
      loose() in scripts/in_the_way.py is the same. */
  const loose = (p, d) => (p[`survey_sidewalk_${d}_class_m`] === '>2.0' ? (p[`survey_obstacles_${d}`] || '').split(';').filter(k => TOWNS[p.settlement].loose?.includes(k)) : []);
  /** What stands beside a share that still counts streets rebuilt after the recording (docs/rebuilt.md), or nothing. counted() in scripts/town_files.py says the same. */
  function since(rows, T) {
    const n = new Set(rows.filter((p) => p.rebuilt).map((p) => p.rebuilt)).size;
    return n ? `<p class="since">${T(n > 1 ? 'rebuilt.counted' : 'rebuilt.counted_one', { n })}</p>` : '';
  }
  return { judge, since, card, part, wide, inWay, looked, guide, extras, lacks, atObstacle, cramped, loose, POOR, LOW };
})();
