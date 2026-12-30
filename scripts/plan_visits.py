"""Widths that an accessibility plan gives in words, from visits, put on the stretches of a street.

data/visits/<town>.csv has one row for each width in the text: the PDF page, the street, the two cross streets, the side as the plan says it (both, north, south, east or west) and the
narrowest and widest width in metres. All names are OpenStreetMap's. A later row takes the place of an earlier one, for the
exceptions inside a longer part. A row without a width is a part that the plan describes, but whose width is left out here: it only marks the stretches as visited.

Not every sentence of the plan is a row. docs/towns/chalandri.md lists those that are left out, such as a range from narrow to wide that does not say which block is which.
"""
import csv, heapq
from collections import defaultdict
import numpy as np
from shapely.geometry import Point

FAR, GAP = 35, 25      # how far, in metres, a cross street may end from the street, and the widest gap between two pieces of the street
TOWARDS = {'north': (0, 1), 'south': (0, -1), 'east': (1, 0), 'west': (-1, 0)}
SQUARE = .35           # the plan's side is not used where the street runs nearly towards it
APART = 35             # how far, in metres, the two carriageways of a divided road may lie from each other

def rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        return [{**r, 'page': int(r['page']), **{k: float(r[k]) if r[k] else None for k in ('narrowest_m', 'widest_m')}} for r in csv.DictReader(f)]

def place(q): return round(q[0]), round(q[1])

def ends(street, other, points):
    """The points of a street where another one meets it, and how far that is. A divided road is met more than once."""
    off = {p: min(line.distance(Point(p)) for line in other) for p in points}; best = min(off.values())
    return [p for p in points if off[p] <= best + 3], best

def between(street, first, last, far=FAR):
    """The shortest way along a street from one cross street to another: ([(number of the stretch, whether it is walked as drawn)], first point, last point).
    street: {number: line}; first and last: the lines of the cross streets."""
    way = defaultdict(list)
    for i, line in street.items():
        a, b = place(line.coords[0]), place(line.coords[-1]); way[a].append((b, i, True, line.length)); way[b].append((a, i, False, line.length))
    points = list(way)
    for n, a in enumerate(points):
        for b in points[n + 1:]:
            d = float(np.hypot(a[0] - b[0], a[1] - b[1]))
            if d < GAP: way[a].append((b, None, True, 5 * d)); way[b].append((a, None, True, 5 * d))      # a gap at a junction costs more than the street itself
    (start, off), (goal, off2) = ends(street, first, points), ends(street, last, points); best = None
    if max(off, off2) > far: raise SystemExit(f'a cross street is {max(off, off2):.0f} m from the street')
    for s in start:
        cost, back, queue = {s: 0}, {}, [(0, s)]
        while queue:
            d, u = heapq.heappop(queue)
            if d > cost[u]: continue
            for v, i, along, m in way[u]:
                if d + m < cost.get(v, float('inf')): cost[v] = d + m; back[v] = u, i, along; heapq.heappush(queue, (d + m, v))
        for g in goal:
            if 5 < cost.get(g, 0) and (best is None or cost[g] < best[0]):
                on, u = [], g
                while u != s:
                    u, i, along = back[u]
                    if i is not None: on.append((i, along))
                best = cost[g], on[::-1], s, g
    if not best: raise SystemExit('the cross streets are not joined by the street')
    return best[1:]

def beside(street, on):
    """The other carriageway of a divided road, along the way that between() found: [(number of the stretch, whether it is walked as drawn)].
    The way runs on one of the two, and the plan speaks of the sidewalks of both."""
    taken, out = {i for i, _ in on}, []
    for j, line in street.items():
        if j in taken: continue
        middle, ahead = line.interpolate(.5, normalized=True), heading(line, line.length / 2)
        for i, along in on:
            other = street[i]; at = other.project(middle)
            if not 0 < at < other.length or not 2 < other.distance(middle) <= APART: continue
            u = heading(other, at); turn = ahead[0] * u[0] + ahead[1] * u[1]
            if abs(turn) > .9: out.append((j, along == (turn > 0))); break
    return out

def heading(line, at):
    a, b = (line.interpolate(min(max(at + d, 0), line.length)) for d in (-1, 1)); long = a.distance(b)
    return (b.x - a.x) / long, (b.y - a.y) / long

def widths(table, streets, far={}):
    """{(number of the stretch, 'left' or 'right'): (narrowest, widest, page)} for the rows of a table. streets: {name: {number: line}}. far: {street: metres} where a cross street stops short.
    On a divided road both carriageways get the width on both hands: whoever asks leaves out the hand that is the middle of the road."""
    out = {}
    for r in table:
        name, side = r['street'], r['side']
        for k in ('street', 'from', 'to'):
            if r[k] not in streets: raise SystemExit(f'no street is called {r[k]}')
        try: on, a, b = between(streets[name], *(list(streets[r[k]].values()) for k in ('from', 'to')), far.get(name, FAR))
        except SystemExit as e: raise SystemExit(f'{name}, {r["from"]} to {r["to"]}: {e}')
        if side == 'both': hands = {True: ('left', 'right'), False: ('left', 'right')}
        else:
            dx, dy = b[0] - a[0], b[1] - a[1]; lean = (-dy * TOWARDS[side][0] + dx * TOWARDS[side][1]) / np.hypot(dx, dy)      # how far the left of the way looks to that side
            if abs(lean) < SQUARE: raise SystemExit(f'{name}, {r["from"]} to {r["to"]}: the {side} side cannot be told')
            hands = {True: ('left',) if lean > 0 else ('right',), False: ('right',) if lean > 0 else ('left',)}
        for i, along in on + beside(streets[name], on):
            for d in hands[along]:
                out[i, d] = r['narrowest_m'], r['widest_m'], r['page']
    return out
