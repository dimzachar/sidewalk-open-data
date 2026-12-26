"""Build the Athens dataset from the municipality's own walkability survey, "Walkable Athens".

The survey was made by NTUA for the Municipality of Athens, from 360-degree street images and GIS (images assessed in 2022, project
finished in March 2024). Its two layers are the map files of https://walkable.cityofathens.gr/map:
  street_lines.json  one line per street stretch between junctions, with the mean road width from kerb to kerb (G_24) and the kind of street (G_28)
  audit_lines.json   one line per side of a city block, with the class of its mean sidewalk width (A_272) and whether there is a sidewalk (A_271)

Usage : python scripts/build_athens.py <layer_dir> <overture_segments.parquet> <data_dir>
        <layer_dir> holds the two files above, from https://walkable.cityofathens.gr/assets/geodata/
        the parquet is an Overture Maps extract (theme transportation, type segment). It only gives streets their names.
Output: athens.geojson, athens.csv

A road width is the mean over the survey's whole line, also where this script cuts a long line at its junctions.
The street lines, the road widths and the sidewalk classes are the survey's. This script only decides which block side runs along which
street and where a long line is cut, and leaves a side blank when the block sides along it do not agree. No width is estimated.
"""
import warnings; warnings.filterwarnings("ignore", category=DeprecationWarning)
import csv, json, math, re, sys
from collections import Counter, defaultdict
import duckdb
from pyproj import Transformer
from shapely import wkb
from shapely.geometry import Point, mapping, shape
from shapely.ops import linemerge, substring, transform
from shapely.strtree import STRtree

LAYERS, SEGMENTS, OUT = sys.argv[1:4]
STEP, REACH, TURN = 4.0, 30.0, 25          # metres between readings along a block side, how far its street may be, and degrees it may turn
LONG, SHORT = 120.0, 15.0                   # a longer line is cut at junctions, into pieces longer than this (m)
AGREE, COVER = .6, .5                       # share of the readings that must agree, and share of the street they must cover
NAME_REACH, NAME_SHARE = 12.0, .6           # a street gets the OpenStreetMap name that lies beside most of it
WALK = {1: '<1.0', 2: '1.0-2.0', 3: '>2.0', 4: 'none'}                       # A_272, as the survey words it
KIND = {1: 'pedestrian', 2: 'steps', 3: 'steps', 4: 'calmed', 7: 'dirt', 8: 'one_lane', 9: 'one_lane', 10: 'one_lane', 11: 'two_lanes',
        12: 'two_lanes', 13: 'two_lanes', 14: 'more_lanes', 15: 'more_lanes', 16: 'more_lanes'}                                  # G_28
POINTS = ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')

from_web = Transformer.from_crs(3857, 2100, always_xy=True).transform       # Greek Grid, so that lengths are real metres
from_deg = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_deg = Transformer.from_crs(2100, 4326, always_xy=True).transform

def layer(name):
    """Every connected line of a survey layer, in metres."""
    for f in json.load(open(f'{LAYERS}/{name}.json', encoding='utf8'))['features']:
        g = linemerge(transform(from_web, shape(f['geometry'])))
        for i, line in enumerate(getattr(g, 'geoms', [g])):
            if line.length > 1: yield i, line, f['properties']

def heading(line, d):
    a, b = line.interpolate(max(0, d - 2)), line.interpolate(min(line.length, d + 2))
    return math.atan2(b.y - a.y, b.x - a.x)

def parallel(a, b): return abs((a - b + math.pi / 2) % math.pi - math.pi / 2) < math.radians(TURN)

def readings(line):
    n = max(1, round(line.length / STEP))
    for i in range(n): yield (i + .5) * line.length / n, line.length / n

def beside(tree, lines, p, h, reach):
    """The nearest line that runs the same way as this point's own line."""
    best = None
    for i in tree.query(p.buffer(reach)):
        d = lines[i].distance(p)
        if d <= reach and (best is None or d < best[0]) and parallel(heading(lines[i], lines[i].project(p)), h): best = d, i
    return best and best[1]

# the survey's streets; a line that is there twice counts once
streets, seen = [], {}
for i, line, p in layer('street_lines'):
    key = frozenset(tuple(round(v, 1) for v in c) for c in line.coords)
    row = dict(line=line, id=f"ath-{p['FID_1']}" + (f'-{i}' if i else ''), district=p['dk_name'][0], neighbourhood=p['geitonia'], kind=KIND.get(p['G_28']), road=p['G_24'] or None)
    if key in seen:
        if seen[key]['road'] != row['road']: seen[key]['road'] = None       # the two copies disagree
        continue
    seen[key] = row; streets.append(row)
# some lines run along a whole street, past many blocks: cut those where another street meets them, so that each block keeps its own sidewalks
lines = [s['line'] for s in streets]; tree = STRtree(lines); cut = []
for n, s in enumerate(streets):
    line = s['line']; at = set()
    if line.length > LONG:
        for i in tree.query(line.buffer(1)):
            if i == n: continue
            for q in [Point(c) for c in (lines[i].coords[0], lines[i].coords[-1])] + [g for g in getattr(line.intersection(lines[i]), 'geoms', [line.intersection(lines[i])]) if g.geom_type == 'Point']:
                if q.distance(line) < 1: at.add(round(line.project(q), 1))
    stops = [0]
    for d in sorted(at):
        if d - stops[-1] > SHORT and line.length - d > SHORT: stops.append(d)
    stops.append(line.length)
    for k, (a, b) in enumerate(zip(stops, stops[1:])):
        cut.append({**s, 'line': substring(line, a, b), 'id': s['id'] + (f'.{k}' if len(stops) > 2 else '')})
streets = cut
lines = [s['line'] for s in streets]; tree = STRtree(lines)

# which side of which street each block side runs along, read every few metres
sides = [{'left': Counter(), 'right': Counter()} for _ in streets]; total, placed = Counter(), Counter()
for _, line, p in layer('audit_lines'):
    there, c = p['A_271'], WALK.get(p['A_272'])
    if (there, c == 'none') not in ((1, True), (2, False), (3, False)) or c is None: c = '?'       # not surveyed, or its two answers contradict each other
    for d, m in readings(line):
        q = line.interpolate(d); total[c] += m
        i = beside(tree, lines, q, heading(line, d), REACH)
        if i is None: continue
        s = lines[i]; at = s.project(q); h = heading(s, at); o = s.interpolate(at)
        left = math.cos(h) * (q.y - o.y) - math.sin(h) * (q.x - o.x) > 0
        sides[i]['left' if left else 'right'][c] += m; placed[c] += m

def agreed(c, length):
    k, m = c.most_common(1)[0] if c else ('?', 0)
    whole = sum(c.values())
    return k if k != '?' and m >= AGREE * whole and whole >= COVER * length else None

names = [(transform(from_deg, wkb.loads(bytes(g))), n) for g, n in duckdb.connect().execute(
    "select geometry, names.primary from read_parquet(?) where subtype='road' and names.primary is not null and class not in ('cycleway','track')", [SEGMENTS]).fetchall()]
name_lines = [n[0] for n in names]; name_tree = STRtree(name_lines)

features = []
for s, side in zip(streets, sides):
    line = s['line']; votes = Counter(); n = 0
    for d, _ in readings(line):
        i = beside(name_tree, name_lines, line.interpolate(d), heading(line, d), NAME_REACH); n += 1
        if i is not None: votes[names[i][1]] += 1
    name, v = votes.most_common(1)[0] if votes else (None, 0)
    a, b = line.interpolate(0), line.interpolate(line.length)
    left = round((math.degrees(math.atan2(b.x - a.x, b.y - a.y)) - 90) / 45) % 8
    ped, steps = s['kind'] == 'pedestrian', s['kind'] == 'steps'
    walks = {k: None if ped or steps else agreed(side[k], line.length) for k in side}      # a pedestrian street has no sidewalk to judge
    known = s['road'] or ped or steps or any(walks.values())
    row = dict(id=s['id'], settlement='athens', district=s['district'], neighbourhood=s['neighbourhood'], street_name=name if v >= NAME_SHARE * n else None,
               road_class=s['kind'], length_m=round(line.length, 1), left_side_is=POINTS[left], right_side_is=POINTS[(left + 4) % 8],
               survey_date='2022' if known else None, survey_road_width_m=s['road'], survey_sidewalk_left_class_m=walks['left'],
               survey_sidewalk_right_class_m=walks['right'], survey_pedestrian_street=True if ped else None, survey_steps=True if steps else None, clear_passage_m=None,
               best_evidence='survey' if known else 'unknown', confidence='medium' if known else None)
    xy = [[round(v, 6) for v in to_deg(*c)] for c in line.simplify(.3).coords]
    features.append({'type': 'Feature', 'properties': row, 'geometry': {'type': 'LineString', 'coordinates': xy}})
features.sort(key=lambda f: (f['properties']['district'], int(re.split(r'[-.]', f['properties']['id'])[1]), f['properties']['id']))

with open(f'{OUT}/athens.geojson', 'w', encoding='utf8') as f:
    f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in features) + '\n]}\n')
with open(f'{OUT}/athens.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, features[0]['properties']); w.writeheader(); w.writerows(x['properties'] for x in features)

rows = [f['properties'] for f in features]
print(len(rows), 'stretches,', round(sum(r['length_m'] for r in rows) / 1000), 'km;', sum(r['street_name'] is not None for r in rows), 'named')
got = Counter()
for r in rows:
    for k in ('left', 'right'): got[r[f'survey_sidewalk_{k}_class_m']] += r['length_m']
for c in (*WALK.values(), '?'): print(f'{c:8} survey {total[c] / 1000:6.1f} km, beside a street {placed[c] / 1000:6.1f} km, street sides {got[None if c == "?" else c] / 1000:6.1f} km')
