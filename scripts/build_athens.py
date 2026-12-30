"""Build the Athens dataset from the municipality's own walkability survey, "Walkable Athens".

The survey was made by NTUA for the Municipality of Athens, from 360-degree street images and GIS (images assessed in 2022, project
finished in March 2024). Its layers are the map files of https://walkable.cityofathens.gr/map:
  street_lines.json  one line per street stretch between junctions, with the mean road width from kerb to kerb (G_24) and the kind of street (G_28)
  audit_lines.json   one line per side of a city block, with the class of its mean sidewalk width (A_272) whether there is a sidewalk (A_271)
                     and the sidewalk's mean condition (A_273), whether something at one point or more hinders a wheelchair (OBSTACLES below),
                     and whether a guide path for blind people is laid along it (A_29)
  crossings.json     one line per place to cross, with its kind (Category), zebra marking (B_21) and kerb ramps (B_22)
  ramps.json         one point per kerb ramp, with its condition (B_23) and whether a wheelchair has room to turn beside it (B_24)

Usage : python scripts/build_athens.py <layer_dir> <overture_segments.parquet> <data_dir>
        <layer_dir> holds the four files above, from https://walkable.cityofathens.gr/assets/geodata/
        the parquet is an Overture Maps extract (theme transportation, type segment). It only gives streets their names.
Output: athens.geojson, athens.csv, athens-access.geojson (crossings and ramps)

A road width is the mean over the survey's whole line, also where this script cuts a long line at its junctions.
The street lines, the road widths and the sidewalk classes are the survey's. This script only decides which block side runs along which
street and where a long line is cut, and leaves a side blank when the block sides along it do not agree.
An obstacle belongs to a whole block side: the survey says neither where along it the obstacle is nor what width is left there. No width is estimated. A 0 in the survey means that nothing was recorded, and stays blank.
"""
import warnings; warnings.filterwarnings("ignore", category=DeprecationWarning)
import csv, json, math, re, sys
from collections import Counter
import duckdb
from pyproj import Transformer
from shapely import wkb
from shapely.geometry import Point, shape
from shapely.ops import linemerge, polygonize, substring, transform, unary_union
from shapely.strtree import STRtree

LAYERS, SEGMENTS, OUT = sys.argv[1:4]
STEP, REACH, TURN = 4.0, 30.0, 25          # metres between readings along a block side, how far its street may be, and degrees it may turn
NEXT, OFF = 8.0, 6.0                        # a street drawn inside the block: how far the street outside may be, and how far off its place this one may be (m)
LONG, SHORT = 120.0, 15.0                   # a longer line is cut at junctions, into pieces longer than this (m)
AGREE, COVER = .6, .5                       # share of the readings that must agree, and share of the street they must cover
NAME_REACH, NAME_SHARE = 12.0, .6           # a street gets the OpenStreetMap name that lies beside most of it
WALK = {1: '<1.0', 2: '1.0-2.0', 3: '>2.0', 4: 'none'}                       # A_272, as the survey words it
STATE = {1: 'poor', 2: 'fair', 3: 'good', 4: 'works', 5: 'none'}              # A_273; works: being dug up or rebuilt when the images were taken
# "at least one point on the sidewalk" with this, "that hinders the comfortable movement of a wheelchair" (1 no, 2 yes), as the legend in the survey site's own
# script words each code. A_21014 is worded as "level differences on the sidewalk without a suitable ramp for a wheelchair", and is written there with a Greek Α.
# Left out are A_21015 and "Εμπόδ", which that legend does not have. The most frequent come first
OBSTACLES = {'A_2109': 'poles', 'A_2107': 'damage', 'A_2105': 'trees', 'A_21014': 'levels', 'A_2113': 'buildings', 'A_2111': 'private', 'A_2110': 'utility_boxes', 'A_2104': 'stalls',
             'A_2112': 'stops', 'A_2101': 'kiosks', 'A_2108': 'tables', 'A_2106': 'benches'}
# A_29, "Όδευση τυφλών": whether there are special tiles for people with low vision along the block side. The legend's words are no, "along the whole length" and "on a part of the side"
GUIDE = {1: 'none', 2: 'whole', 3: 'part'}
PLACE = {1: 'junction', 2: 'pedestrian_street', 4: 'footbridge', 5: 'mid_block'}         # Category
MARKINGS, RAMPS = {1: 'none', 2: 'clear', 3: 'worn'}, {1: 'none', 2: 'one_end', 3: 'both_ends'}                              # B_21, B_22
RAMP_STATE, TURNING = {1: 'poor', 2: 'works', 3: 'good'}, {1: 'no', 2: 'yes'}                                                # B_23, B_24
ACROSS = 10.0                               # how far the middle of a crossing may be from the street it crosses (m)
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

def beside(tree, lines, p, h, reach, fits=lambda o: True):
    """The nearest line that runs the same way as this point's own line."""
    best = None
    for i in tree.query(p.buffer(reach)):
        d = lines[i].distance(p)
        if not fits(lines[i].interpolate(lines[i].project(p))): continue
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
sides, states, guides = ([{'left': Counter(), 'right': Counter()} for _ in streets] for _ in range(3)); total, placed = Counter(), Counter()
blocks = [b for b in polygonize(unary_union([line for _, line, _ in layer('audit_lines')])) if b.area > 30]; block_tree = STRtree(blocks)
def street_of(p, h):
    """The street that a point of a block side faces, and whether that street is drawn on the wrong side of it.
    A block side faces away from its block. Some streets are drawn a few metres inside a block: the lanes of a ramp, whose edge belongs to the street beside
    the ramp, or a street off its place, whose sidewalk is on the other side of its line."""
    i = beside(tree, lines, p, h, REACH)
    if i is None: return None, False
    x, y = -math.sin(h), math.cos(h); inner = [{k for k in block_tree.query(q) if blocks[k].contains(q)} for q in (Point(p.x + x * .4, p.y + y * .4), Point(p.x - x * .4, p.y - y * .4))]
    if bool(inner[0]) == bool(inner[1]): return i, False                                      # no closed block here, or one on each side
    way = 1 if inner[0] else -1; within = lambda o: ((o.x - p.x) * x + (o.y - p.y) * y) * way > 0
    s = lines[i]
    if s.distance(p) > OFF or not within(s.interpolate(s.project(p))): return i, False      # further off it is the far edge of a small block, which may count
    out = beside(tree, lines, p, h, NEXT, lambda o: not within(o))
    return (i, True) if out is None else (out, False)
marked = [{k: {o: Counter() for o in OBSTACLES.values()} for k in ('left', 'right')} for _ in streets]
for _, line, p in layer('audit_lines'):
    there, c = p['A_271'], WALK.get(p['A_272'])
    if (there, c == 'none') not in ((1, True), (2, False), (3, False)) or c is None: c = '?'       # not surveyed, or its two answers contradict each other
    state = STATE.get(p['A_273'])
    if c == '?' or state is None or (state == 'none') != (c == 'none'): state = '?'
    hinder = {o: '?' if c in ('?', 'none') else {1: 'no', 2: 'yes'}.get(p[code], '?') for code, o in OBSTACLES.items()}
    guide = '?' if c in ('?', 'none') else GUIDE.get(p['A_29'], '?')
    for d, m in readings(line):
        q = line.interpolate(d); total[c] += m
        i, over = street_of(q, heading(line, d))
        if i is None: continue
        s = lines[i]; at = s.project(q); h = heading(s, at); o = s.interpolate(at)
        left = (math.cos(h) * (q.y - o.y) - math.sin(h) * (q.x - o.x) > 0) != over
        for found, v in ((sides, c), (states, state), (guides, guide)): found[i]['left' if left else 'right'][v] += m
        for o, v in hinder.items(): marked[i]['left' if left else 'right'][o][v] += m
        placed[c] += m

def agreed(c, length):
    k, m = c.most_common(1)[0] if c else ('?', 0)
    whole = sum(c.values())
    return k if k != '?' and m >= AGREE * whole and whole >= COVER * length else None

def in_the_way(c, length):
    """What hinders a wheelchair on this side, 'none' where every kind was looked for and none was marked, or None."""
    said = {o: agreed(v, length) for o, v in c.items()}
    return ';'.join(o for o, v in said.items() if v == 'yes') or ('none' if set(said.values()) == {'no'} else None)

names = [(transform(from_deg, wkb.loads(bytes(g))), n) for g, n in duckdb.connect().execute(
    "select geometry, names.primary from read_parquet(?) where subtype='road' and names.primary is not null and class not in ('cycleway','track')", [SEGMENTS]).fetchall()]
name_lines = [n[0] for n in names]; name_tree = STRtree(name_lines)

features = []
for s, side, state, guide, found in zip(streets, sides, states, guides, marked):
    line = s['line']; votes = Counter(); n = 0
    for d, _ in readings(line):
        i = beside(name_tree, name_lines, line.interpolate(d), heading(line, d), NAME_REACH); n += 1
        if i is not None: votes[names[i][1]] += 1
    name, v = votes.most_common(1)[0] if votes else (None, 0)
    a, b = line.interpolate(0), line.interpolate(line.length)
    left = round((math.degrees(math.atan2(b.x - a.x, b.y - a.y)) - 90) / 45) % 8
    ped, steps = s['kind'] == 'pedestrian', s['kind'] == 'steps'
    walks = {k: None if ped or steps else agreed(side[k], line.length) for k in side}      # a pedestrian street has no sidewalk to judge
    # where there is no sidewalk the class says so, and there is no condition to give
    cond = {k: None if ped or steps or walks[k] == 'none' or v == 'none' else v for k in side for v in [agreed(state[k], line.length)]}
    way = {k: None if ped or steps or walks[k] == 'none' else in_the_way(found[k], line.length) for k in side}
    path = {k: None if ped or steps or walks[k] == 'none' else agreed(guide[k], line.length) for k in side}
    known = s['road'] or ped or steps or any(walks.values()) or any(cond.values()) or any(way.values()) or any(path.values())
    row = dict(id=s['id'], settlement='athens', district=s['district'], neighbourhood=s['neighbourhood'], street_name=name if v >= NAME_SHARE * n else None,
               road_class=s['kind'], length_m=round(line.length, 1), left_side_is=POINTS[left], right_side_is=POINTS[(left + 4) % 8],
               survey_date='2022' if known else None, survey_road_width_m=s['road'], survey_sidewalk_left_class_m=walks['left'],
               survey_sidewalk_right_class_m=walks['right'], survey_sidewalk_left_condition=cond['left'], survey_sidewalk_right_condition=cond['right'],
               survey_obstacles_left=way['left'], survey_obstacles_right=way['right'],
               survey_guide_path_left=path['left'], survey_guide_path_right=path['right'],
               survey_pedestrian_street=True if ped else None, survey_steps=True if steps else None, clear_passage_m=None,
               best_evidence='survey' if known else 'unknown', confidence='medium' if known else None)
    xy = [[round(v, 6) for v in to_deg(*c)] for c in line.simplify(.3).coords]
    features.append({'type': 'Feature', 'properties': row, 'geometry': {'type': 'LineString', 'coordinates': xy}})
features.sort(key=lambda f: (f['properties']['district'], int(re.split(r'[-.]', f['properties']['id'])[1]), f['properties']['id']))

# crossings, each with the street it crosses, and kerb ramps, each with the streets of the crossings it stands on
access, over = [], []
def add(kind, p, geometry, on, **said):
    xy = [[round(v, 6) for v in to_deg(*c)] for c in geometry.coords]
    row = dict(id=f"ath-{kind[0]}{p['OBJECTID']}", kind=kind, settlement='athens', district=p['dk_name'][0], source='athens', date='2022',
               **said, stretches=on)
    access.append({'type': 'Feature', 'properties': row, 'geometry': {'type': 'LineString', 'coordinates': xy} if len(xy) > 1 else {'type': 'Point', 'coordinates': xy[0]}})
def raw(name):
    for f in json.load(open(f'{LAYERS}/{name}.json', encoding='utf8'))['features']: yield f['properties'], transform(from_web, shape(f['geometry']))
for p, g in raw('crossings'):
    line = max(getattr(g, 'geoms', [g]), key=lambda x: x.length); a, b = Point(line.coords[0]), Point(line.coords[-1]); mid = line.interpolate(.5, normalized=True)
    h = math.atan2(b.y - a.y, b.x - a.x); best = None
    for i in tree.query(mid.buffer(ACROSS)):
        d = lines[i].distance(mid); turn = abs((heading(lines[i], lines[i].project(mid)) - h + math.pi / 2) % math.pi - math.pi / 2)
        if d <= ACROSS and turn > math.pi / 4 and (best is None or d < best[0]): best = d, i
    on = [streets[best[1]]['id']] if best else []; over.append((line, on))
    add('crossing', p, line, on, place=PLACE[p['Category']], markings=MARKINGS.get(p['B_21']), ramps=RAMPS.get(p['B_22']))
over_tree = STRtree([o[0] for o in over])
for p, g in raw('ramps'):
    on = sorted({i for k in over_tree.query(g.buffer(1)) if over[k][0].distance(g) < 1 for i in over[k][1]})
    add('ramp', p, g, on, condition=RAMP_STATE.get(p['B_23']), turning_space=TURNING.get(p['B_24']))
access.sort(key=lambda f: (f['properties']['district'], f['properties']['kind'], int(f['properties']['id'][5:])))
with open(f'{OUT}/athens-access.geojson', 'w', encoding='utf8') as f:
    f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in access) + '\n]}\n')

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
state = Counter()
for r in rows:
    for k in ('left', 'right'): state[r[f'survey_sidewalk_{k}_condition']] += r['length_m']
print('condition, km of street sides:', {k or 'blank': round(v / 1000, 1) for k, v in state.items()})
km = Counter()
for r in rows:
    for k in ('left', 'right'):
        for o in (r[f'survey_obstacles_{k}'] or 'blank').split(';'): km[o] += r['length_m']
print('obstacles for a wheelchair, km of street sides:', {k: round(v / 1000, 1) for k, v in km.most_common()})
km = Counter()
for r in rows:
    for k in ('left', 'right'): km[r[f'survey_guide_path_{k}'] or 'blank'] += r['length_m']
print('guide paths for blind people, km of street sides:', {k: round(v / 1000, 1) for k, v in km.most_common()})
for kind in ('crossing', 'ramp'):
    q = [f['properties'] for f in access if f['properties']['kind'] == kind]
    print(len(q), kind + 's,', sum(not p['stretches'] for p in q), 'beside no mapped street;', {k: dict(Counter(p[k] for p in q)) for k in ('markings', 'ramps', 'condition', 'turning_space') if k in q[0]})
