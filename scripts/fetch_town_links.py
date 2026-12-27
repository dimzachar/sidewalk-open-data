"""Fetch the streets of OpenStreetMap that lie between the measured streets of a town whose source covers only some of them, for the walking routes only.

Usage : python scripts/fetch_town_links.py <town> [<town> ...]     (writes data/links/<town>.geojson; run it again for newer streets)

A route through such a town needs a way from one measured street to the next. These streets give it. Nothing says how wide their sidewalks are, or whether
there are any, so each is "unknown" in a route, unless it is a pedestrian street, and none enters the dataset, the map or any figure.

kind     street, pedestrian, or gap for what lies between the end of a drawn line and its junction
joins    where the street meets the inside of a measured stretch, at a place where that stretch has no drawn point: [stretch, number of the link's point]
Left out: the parts of a street that are measured already; motorways, trunk roads, slip roads, service roads, and streets closed to people on foot;
          streets further than 500 m from every measured one; dead ends, and anything that no measured street leads to.

The lines of Agioi Anargyroi-Kamatero, Orestiada, Piraeus and Serres are OpenStreetMap's, so a link meets them at a shared point. Lamia's come from a drawing and stop short of
the junctions. There each end is led to the nearest junction within 30 m, and that short gap counts as unknown too.
"""
import json, os, sys, tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from shapely import STRtree
from shapely.geometry import LineString, Point
from fetch_town_footpaths import CLOSED, DATA, SAME, TILE, TURN, extract, heading, read, to_ll, to_m

ROADS = {'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'pedestrian', 'road'}
NEAR = 500                       # metres from a measured street
DRAWN = {'lamia'}                # towns whose lines are not OpenStreetMap's
OVER, LED, GAP = 10, 8, 30       # for those: metres between a measured line and the same street, metres a link is led to a line, metres from the end of a line to its junction

def open_to_walkers(t):
    return t.get('highway') in ROADS and t.get('area') != 'yes' and t.get('foot') not in CLOSED | {'use_sidepath'} and (t.get('foot') or t.get('access') not in CLOSED)

def links(town, rows, node, ways):
    drawn = town in DRAWN; over, led = (OVER, LED) if drawn else (SAME * 2, SAME)
    lines = [LineString([to_m(*c) for c in x['geometry']['coordinates']]) for x in rows]; tree = STRtree(lines)
    at = {n: Point(to_m(*c)) for n, c in node.items()}

    def measured(a, b):
        """Whether the piece between two points is a street that the town's source covers."""
        line = LineString([at[a], at[b]]); n = max(3, int(line.length // 10)); hit = 0
        for k in range(n):
            d = (k + .5) / n * line.length; p, h = line.interpolate(d), heading(line, d)
            hit += any(lines[i].distance(p) < over and abs((heading(lines[i], lines[i].project(p)) - h + 90) % 180 - 90) < TURN for i in tree.query(p.buffer(over)))
        return hit / n >= .6

    roads = {i: w for i, w in ways.items() if open_to_walkers(w[0]) and all(n in node for n in w[1])}
    near = lambda n: len(tree.query(at[n], predicate='dwithin', distance=NEAR)) > 0
    uses = Counter(n for _, nd, _ in roads.values() for n in set(nd)); runs = []
    for i, (t, nd, day) in roads.items():      # what is not measured, cut where streets meet
        run = [nd[0]]
        for a, b in zip(nd, nd[1:]):
            if a == b: continue
            if near(a) and near(b) and not measured(a, b): run.append(b)
            else: runs.append((i, run)); run = [b]
            if uses[b] > 1: runs.append((i, run)); run = [b]
        runs.append((i, run))
    runs = [r for r in runs if len(r[1]) > 1]

    joined = {}
    for n in {n for _, r in runs for n in r}:
        p = at[n]; best = min(((lines[i].distance(p), int(i)) for i in tree.query(p.buffer(led))), default=(led, None))
        if best[0] >= led: continue
        i = best[1]; q = lines[i].interpolate(lines[i].project(p)); xy = rows[i]['geometry']['coordinates']
        d, k = min((Point(c).distance(q), k) for k, c in enumerate(lines[i].coords))
        joined[n] = (i, tuple(xy[k]), True) if d < SAME else (i, tuple(round(v, 6) for v in to_ll(q.x, q.y)), False)
    gaps = []
    if drawn:      # from the ends of the measured lines to the junctions they stop short of
        cross = [n for n, c in uses.items() if c > 1 and near(n)]; there = STRtree([at[n] for n in cross]); joined = {n: v for n, v in joined.items() if n not in set(cross)}
        for i, line in enumerate(lines):
            for end in (0, -1):
                p = Point(line.coords[end]); j = there.nearest(p)
                if j is not None and at[cross[j]].distance(p) <= GAP: gaps.append((rows[i]['properties']['id'] + ('a' if end == 0 else 'b'), tuple(rows[i]['geometry']['coordinates'][end]), cross[j]))

    # only what a measured street leads to
    beside = defaultdict(set)
    for _, r in runs:
        for a, b in zip(r, r[1:]): beside[a].add(b); beside[b].add(a)
    reached = {*joined, *(n for *_, n in gaps)}; todo = list(reached)
    while todo:
        for n in beside[todo.pop()] - reached: reached.add(n); todo.append(n)
    runs = [r for r in runs if r[1][0] in reached]; met = {*joined, *(n for *_, n in gaps)}
    while True:      # a street that leads nowhere links nothing
        ends = Counter(n for _, r in runs for n in (r[0], r[-1])); kept = [(i, r) for i, r in runs if all(n in met or ends[n] > 1 for n in (r[0], r[-1])) or met & set(r[1:-1]) and any(n in met or ends[n] > 1 for n in (r[0], r[-1]))]
        if len(kept) == len(runs): break
        runs = kept
    out, count = [], Counter()
    def add(id, xy, name, day, joins=None, kind='street'):
        xy = [c for k, c in enumerate(xy) if not k or c != xy[k - 1]]
        if len(xy) > 1: out.append(dict(type='Feature', properties=dict(id=id, settlement=town, kind=kind, name=name, source='osm', date=day, joins=joins or None), geometry=dict(type='LineString', coordinates=xy)))
    for i, r in sorted(runs, key=lambda v: int(v[0])):
        t, _, day = roads[i]; count[i] += 1; xy, joins = [], []
        for n in r:
            c = joined[n][1] if n in joined else node[n]
            if xy and xy[-1] == c: continue
            if n in joined and not joined[n][2]: joins.append([rows[joined[n][0]]['properties']['id'], len(xy)])
            xy.append(c)
        add(f'way/{i}-{count[i]}', xy, t.get('name'), day, joins, 'pedestrian' if t['highway'] == 'pedestrian' else 'street')
    for id, c, n in gaps: add('gap/' + id, [c, joined[n][1] if n in joined else node[n]], None, None, kind='gap')
    print(town, len(out), 'links,', round(sum(LineString([to_m(*c) for c in x['geometry']['coordinates']]).length for x in out) / 1000, 1), 'km beside', round(sum(x.length for x in lines) / 1000, 1), 'km measured')
    return out

if __name__ == '__main__':
    cache = os.path.join(tempfile.gettempdir(), 'osm-extracts'); os.makedirs(cache, exist_ok=True); os.makedirs(f'{DATA}/links', exist_ok=True)
    for town in sys.argv[1:]:
        with open(f'{DATA}/{town}.geojson', encoding='utf8') as f: rows = json.load(f)['features']
        xs, ys = zip(*(c for r in rows for c in r['geometry']['coordinates']))
        squares = [(i, j) for i in range(int(min(xs) / TILE), int(max(xs) / TILE) + 1) for j in range(int(min(ys) / TILE), int(max(ys) / TILE) + 1)]
        with ThreadPoolExecutor(2) as pool: files = [f for got in pool.map(lambda s: extract(cache, f'{s[0]}_{s[1]}', s[0] * TILE, s[1] * TILE, (s[0] + 1) * TILE, (s[1] + 1) * TILE), squares) for f in got]
        found = links(town, rows, *read(files))
        with open(f'{DATA}/links/{town}.geojson', 'w', encoding='utf8') as f:
            f.write('{"type": "FeatureCollection", "features": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in found) + '\n]}\n')
