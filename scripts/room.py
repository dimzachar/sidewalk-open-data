"""How much of the measured streets has room for proper sidewalks on both sides, in the width that the street has today. build_space.py puts it on /space.

The rules are those of the picture "See it with proper sidewalks" (site/features/proper-sidewalk.js), so that anybody can look at the streets behind the figure:
- PROPER is the sidewalk that the Greek decision of 2022 asks for (Government Gazette B 6213, article 6): 2.05 m. SMALLER is its 1.50 m of clear passage with 0.20 m of kerb.
  Both are total widths. A sidewalk that is wider already stays as it is.
- LANE is what has to be left of the road: the 3.5 m of the same decision for emergency vehicles. That is one direction without parking, so the metres
  that keep two directions (TWO, two lanes of 3 m of the Global Street Design Guide) are counted by themselves.
- A stretch counts where the road and both sidewalks have a width of today. A range counts at its worst for the road: a street has room only when every width in the range leaves it.
  A class that begins at 2 m counts as wide enough, because the 5 cm to 2.05 m cannot be read from it.
- Pedestrian streets and steps are left out, and so are divided roads: their two halves are two lines on the map, and the side between them is no sidewalk.
tests/test_room.py holds the outcome of every stretch against the picture's, and counts Athens and Larissa again from their own files.
"""
from collections import defaultdict
from find_work import divided

PROPER, SMALLER, LANE, TWO = 2.05, 1.7, 3.5, 6
KINDS = ('study', 'surveyed', 'outline')      # the most exact first, as Picture.facts() in site/picture.js

def today(s):
    """The widths of the two sidewalks and the road, or None when one is not known."""
    if s['on_foot']: return None
    found = [w for w in s['widths'] if w['state'] == 'existing' and w['kind'] in KINDS]
    def best(part, side):
        w = [w for w in found if w['part'] == part and (w['side'] or None) == side]
        return min(w, key=lambda w: (w['confidence'] == 'low', KINDS.index(w['kind'])), default=None)
    left, right, road = best('sidewalk', 'left'), best('sidewalk', 'right'), best('road', None)
    if not left and not right:      # two sidewalks whose sides the source does not state
        both = [w for w in found if w['part'] == 'sidewalk' and not w['side']]
        if len(both) == 2: left, right = both
    return (left, right, road) if left and right and road else None

def outcome(left, right, road):
    """What the street has room for, and the metres of road that are left for certain: "already", "fits", "smaller", "unsure" or "narrow"."""
    low, high = (lambda w: w['min_m'] or 0), (lambda w: float('inf') if w['max_m'] is None else w['max_m'])
    enough = lambda w: w['figure'] == 'class' and low(w) >= 2
    needs = lambda to, end: round(sum(0 if enough(w) else max(0, to - end(w)) for w in (left, right)), 2)
    if not needs(PROPER, low): return 'already', low(road)
    may = False
    for to, name in ((PROPER, 'fits'), (SMALLER, 'smaller')):
        if name == 'smaller' and not needs(to, low): return name, low(road)
        rest = round(low(road) - needs(to, low), 2)
        if rest >= LANE: return name, rest
        may = may or round(high(road) - needs(to, high), 2) >= LANE
    return ('unsure' if may else 'narrow'), None

def count(stretches):
    """Metres of a town: all its streets, those with all three widths, those of them that are divided, and the rest by outcome."""
    names, m = defaultdict(list), defaultdict(float)
    for s in stretches:
        if s['street_name']: names[s['street_name']].append(s)
    for s in stretches:
        if s['on_foot']: continue
        m['all'] += s['length_m']
        if not (w := today(s)): continue
        others = [o['line'] for o in names[s['street_name']] if o is not s] if s['street_name'] else []
        if any(divided(s['line'], side, others) for side in ('left', 'right')): m['divided'] += s['length_m']; continue
        name, rest = outcome(*w); m['read'] += s['length_m']; m[name] += s['length_m']
        if name == 'fits': m['two' if rest >= TWO else 'one'] += s['length_m']
    return dict(m)
