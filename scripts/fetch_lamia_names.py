"""Look up what OpenStreetMap calls each stretch of data/lamia.geojson. Needs internet, nothing else.

Usage : python scripts/fetch_lamia_names.py <data_dir>
Output: lamia-names.json, {stretch id: street name}, © OpenStreetMap contributors, ODbL

The names stay in a file of their own, apart from the widths, because the two have different terms (README, "Licence"). The page puts
them together. A stretch gets the name that lies beside at least 60% of it, and none if no street does.
"""
import json, math, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import LineString
from shapely.strtree import STRtree

DATA = Path(sys.argv[1]); NEAR, TURN, SHARE, STEP = 12.0, 25, .6, 4.0
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
line = lambda f: LineString([to_m(*c) for c in f['geometry']['coordinates']])
load = lambda p: json.loads(Path(p).read_text(encoding='utf8'))['features']

def heading(l, d):
    a, b = l.interpolate(max(0, d - 2)), l.interpolate(min(l.length, d + 2))
    return math.atan2(b.y - a.y, b.x - a.x)

rows = load(DATA / 'lamia.geojson')
xs, ys = zip(*(c for f in rows for c in f['geometry']['coordinates']))
with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable, str(Path(__file__).with_name('extract_study.py')), 'streets', f'{min(xs) - .001},{min(ys) - .001},{max(xs) + .001},{max(ys) + .001}', f'{d}/osm.geojson'], check=True)
    osm = [(line(f), f['properties']['name']) for f in load(f'{d}/osm.geojson') if f['properties']['name']]
lines = [l for l, _ in osm]; tree = STRtree(lines)

names = {}
for f in rows:
    l = line(f); votes = Counter(); n = max(1, round(l.length / STEP))
    for k in range(n):
        at = (k + .5) * l.length / n; q = l.interpolate(at); best = None
        for i in tree.query(q.buffer(NEAR)):
            far = lines[i].distance(q); turn = heading(lines[i], lines[i].project(q)) - heading(l, at)
            if far <= NEAR and (best is None or far < best[0]) and abs((turn + math.pi / 2) % math.pi - math.pi / 2) < math.radians(TURN): best = far, osm[i][1]
        if best: votes[best[1]] += 1
    if votes and votes.most_common(1)[0][1] >= SHARE * n: names[f['properties']['id']] = votes.most_common(1)[0][0]
(DATA / 'lamia-names.json').write_text(json.dumps(names, ensure_ascii=False, indent=0) + '\n', encoding='utf8')
print(f'{len(names)} of {len(rows)} stretches named, {len(set(names.values()))} names')
