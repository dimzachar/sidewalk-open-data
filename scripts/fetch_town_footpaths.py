"""Fetch the footpaths and steps of OpenStreetMap that join a town's mapped streets, for the walking routes only.

Usage : python scripts/fetch_town_footpaths.py <town> [<town> ...]     (writes data/footpaths/<town>.geojson; run it again for newer paths)
        Agios Nikolaos and Elounda have a file of their own, see fetch_footpaths.py, which has the same rules.

kind   path (footway or path), steps or pedestrian
joins  where the path meets the inside of a mapped stretch, at a place where that stretch has no drawn point: [stretch, number of the path's point]
Left out: sidewalks, crossings and traffic islands drawn as separate lines, since they belong to a street and its own sources; escalators; ways closed to
          the public or for customers only; ways that run along a mapped street, which are nearly always its sidewalk without the tag that says so; ways inside buildings; squares drawn as an area; anything that no mapped street leads to.

Where a town's streets are OpenStreetMap's, a path meets them at the point they share. Athens, Chania and Larissa drew their own lines. There a path that shares a point
with an OpenStreetMap street is led to the nearest mapped line within 8 m, so its last metres are approximate.
A footpath has no width here and says nothing about a sidewalk, so it never enters a town's dataset.
"""
import json, math, os, sys, tempfile, xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import LineString, Point
from fetch_town_places import DATA, TILE, extract

to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform
KIND = {'footway': 'path', 'path': 'path', 'steps': 'steps', 'pedestrian': 'pedestrian'}
STREET = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'service', 'road', 'pedestrian', 'steps', 'footway', 'path'}
CLOSED = {'private', 'no', 'customers', 'permit', 'delivery'}
SAME, LED = 1, 8                 # metres to a drawn point that counts as the same; metres a path is led to a line that is not OpenStreetMap's
BESIDE, TURN, ALONG = 12, 20, .6 # a path runs along a street when this share of it is within so many metres of a line that differs by at most so many degrees

def heading(line, d):
    a, b = line.interpolate(max(0, d - 2)), line.interpolate(min(line.length, d + 2))
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x))

def walkable(t):
    return (t.get('highway') in KIND and t.get('footway') not in ('sidewalk', 'crossing', 'traffic_island') and t.get('area') != 'yes' and t.get('foot', t.get('access')) not in CLOSED
            and t.get('indoor') != 'yes' and t.get('conveying') in (None, 'no'))

def read(files):
    node, ways = {}, {}
    for f in files:
        root = ET.parse(f).getroot()
        for n in root.iter('node'): node[n.get('id')] = (round(float(n.get('lon')), 6), round(float(n.get('lat')), 6))
        for w in root.iter('way'):
            t = {x.get('k'): x.get('v') for x in w.iter('tag')}
            if t.get('highway') in STREET: ways[w.get('id')] = t, [n.get('ref') for n in w.iter('nd')], w.get('timestamp')[:10]
    return node, ways

def footpaths(town, rows, node, ways):
    lines = [LineString([to_m(*c) for c in x['geometry']['coordinates']]) for x in rows]; tree = STRtree(lines)
    osm = 'osm_way' in rows[0]['properties']; of = {}
    for i, x in enumerate(rows): of.setdefault(str(x['properties'].get('osm_way')), []).append(i)

    def meet(p, among, reach):
        """The nearest line within reach: its number, where on it, and whether that is a point it already has."""
        near = min(((lines[i].distance(p), int(i)) for i in among), default=(reach, None))
        if near[0] >= reach: return None
        i = near[1]; line = lines[i]; q = line.interpolate(line.project(p)); drawn = rows[i]['geometry']['coordinates']
        d, k = min((Point(c).distance(q), k) for k, c in enumerate(line.coords))
        return (i, tuple(drawn[k]), True) if d < SAME else (i, tuple(round(v, 6) for v in to_ll(q.x, q.y)), False)

    paths = {i: w for i, w in ways.items() if walkable(w[0]) and i not in of and all(n in node for n in w[1])}
    def along(nd):
        line = LineString([to_m(*node[n]) for n in nd]); at = [(k + .5) / 10 * line.length for k in range(10)]
        def by(d):
            p, h = line.interpolate(d), heading(line, d)
            return any(lines[i].distance(p) < BESIDE and abs((heading(lines[i], lines[i].project(p)) - h + 90) % 180 - 90) < TURN for i in tree.query(p.buffer(BESIDE)))
        return sum(map(by, at)) / 10 >= ALONG
    paths = {i: w for i, w in paths.items() if KIND[w[0]['highway']] == 'steps' and osm or not along(w[1])}      # steps beside a street are not its sidewalk, but Athens has its own
    used = {n for _, nd, _ in paths.values() for n in nd}; joined = {}
    for i, (t, nd, _) in ways.items():      # the points that paths share with streets
        if i in paths or (osm and i not in of): continue
        for n in used & set(nd):
            if n in joined or n not in node: continue
            p = Point(to_m(*node[n])); at = meet(p, of[i], SAME) if osm else meet(p, tree.query(p.buffer(LED)), LED)
            if at: joined[n] = at
    reached, kept, left = set(joined), {}, dict(paths)
    while more := {i: w for i, w in left.items() if reached & set(w[1])}:
        kept |= more; reached |= {n for w in more.values() for n in w[1]}; left = {i: w for i, w in left.items() if i not in more}
    out = []
    for i, (t, nd, day) in sorted(kept.items(), key=lambda v: int(v[0])):
        xy = [joined[n][1] if n in joined else node[n] for n in nd]
        if len({*xy}) < 2: continue
        joins = [[rows[joined[n][0]]['properties']['id'], k] for k, n in enumerate(nd) if n in joined and not joined[n][2]]
        out.append(dict(type='Feature', properties=dict(id=f'way/{i}', settlement=town, kind=KIND[t['highway']], name=t.get('name'), source='osm', date=day, joins=joins or None),
                        geometry=dict(type='LineString', coordinates=xy)))
    print(town, Counter(x['properties']['kind'] for x in out), 'inside a stretch:', sum(not v[2] for v in joined.values()), 'of', len(joined), 'joints; not joined:', len(paths) - len(kept))
    return out

if __name__ == '__main__':
    cache = os.path.join(tempfile.gettempdir(), 'osm-extracts'); os.makedirs(cache, exist_ok=True); os.makedirs(f'{DATA}/footpaths', exist_ok=True)
    for town in sys.argv[1:]:
        with open(f'{DATA}/{town}.geojson', encoding='utf8') as f: rows = json.load(f)['features']
        squares = {(int(x / TILE), int(y / TILE)) for r in rows for x, y in r['geometry']['coordinates']}
        with ThreadPoolExecutor(2) as pool: files = [f for got in pool.map(lambda s: extract(cache, f'{s[0]}_{s[1]}', s[0] * TILE, s[1] * TILE, (s[0] + 1) * TILE, (s[1] + 1) * TILE), sorted(squares)) for f in got]
        found = footpaths(town, rows, *read(files))
        with open(f'{DATA}/footpaths/{town}.geojson', 'w', encoding='utf8') as f:
            f.write('{"type": "FeatureCollection", "features": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in found) + '\n]}\n')
