"""Streets without a name, cut where a named street meets them, so that people can say which one they mean: "unnamed street between X and Y".

nameless/<town>.json   {spot: {"ids": [id of each stretch], "at": [the streets with a name at its ends, or one that is near], "how": "between", "off", "near" or null}}

Stretches without a name are one street as long as they go on from end to end, turn at most BEND degrees there, and meet no street with a name. More would be a guess: nothing says that the
line behind the next street is the same one. The spot is the middle of its longest stretch, "lat,lon" to about 1 m, because people read it
in the letter: to 10 m it lay nearer to another street 776 times. "I can't pass here" is stored under it (scripts/build_cant_pass.py), so it stays the
same as long as the lines do. Presses stay behind under the old spot when the street gets a name or is cut in another way.
site/nameless.js puts the words on the page.
"""
import math
from collections import Counter, defaultdict
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

TOUCH, BEND, NEAR = 3.0, 45, 150.0      # metres from an end to a street that meets it, degrees, metres to a street that is only near
NORTH = 110950

def streets(rows):
    """{spot: {ids, at, how}} of the rows (id, name, line) of one town."""
    if not rows: return {}
    k = math.cos(math.radians(rows[0][2][0][1])) * 111320; flat = lambda line: LineString([(x * k, y * NORTH) for x, y in line])
    named = [(name, flat(line)) for _, name, line in rows if name]; tree = STRtree([l for _, l in named]); long = Counter()
    for name, l in named: long[name] += l.length
    none = [(i, line, flat(line)) for i, name, line in rows if not name]
    key = lambda c: tuple(round(v, 5) for v in c)
    def met(c):
        """The longest named street at an end."""
        found = {named[j][0] for j in tree.query(Point(c[0] * k, c[1] * NORTH), 'dwithin', TOUCH)}
        return min(found, key=lambda n: (-long[n], n), default=None)
    ends = [(key(line[0]), key(line[-1])) for _, line, _ in none]; street_at = {c: met(c) for e in ends for c in e}; on = defaultdict(list)
    for n, e in enumerate(ends):
        for side in (0, 1): on[e[side]].append((n, side))
    def out(n, side):
        """The direction in which a stretch leaves its end."""
        c = none[n][2].coords; (x1, y1), (x2, y2) = (c[0], c[1]) if side == 0 else (c[-1], c[-2]); h = math.hypot(x2 - x1, y2 - y1) or 1; return (x2 - x1) / h, (y2 - y1) / h
    goes_on = {}
    for c, there in on.items():
        if street_at[c]: continue
        pairs = sorted((out(*a)[0] * out(*b)[0] + out(*a)[1] * out(*b)[1], none[a[0]][0], none[b[0]][0], a, b) for i, a in enumerate(there) for b in there[i + 1:] if a[0] != b[0])
        for turn, _, _, a, b in pairs:      # the straightest first
            if turn <= -math.cos(math.radians(BEND)) and a not in goes_on and b not in goes_on: goes_on[a] = b; goes_on[b] = a
    done, found = set(), {}
    for n in range(len(none)):
        if n in done: continue
        def walk(side):
            """The stretches on from one side of n, and the end where the street stops."""
            run, at = [], (n, side)
            while at in goes_on:
                m, s = goes_on[at]
                if m == n or m in done: break      # round in a circle
                done.add(m); run.append(m); at = (m, 1 - s)
            return run, ends[at[0]][at[1]]
        done.add(n); (back, a), (on_, b) = walk(0), walk(1); all_ = [*reversed(back), n, *on_]
        if (abs(a[0] - b[0]) * k, a[0]) > (abs(a[1] - b[1]) * NORTH, b[0]) and a[0] > b[0] or abs(a[0] - b[0]) * k < abs(a[1] - b[1]) * NORTH and a[1] < b[1]: a, b = b, a      # from west to east, or from north to south
        at = [x for x in dict.fromkeys((street_at[a], street_at[b])) if x]; how = 'between' if len(at) == 2 else 'off' if at else None
        middle = max(all_, key=lambda m: (none[m][2].length, none[m][0])); p = none[middle][2].interpolate(.5, normalized=True)
        if not at:
            j = tree.nearest(p) if named else None
            if j is not None and named[j][1].distance(p) <= NEAR: at, how = [named[j][0]], 'near'
        spot = next(s for s in (f'{p.y / NORTH:.{d}f},{p.x / k:.{d}f}' for d in (5, 6)) if s not in found)
        found[spot] = {'ids': [none[m][0] for m in all_], 'at': at, 'how': how}
    return found
