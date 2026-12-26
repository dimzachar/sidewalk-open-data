"""Build the Piraeus dataset from the municipality's accessibility plan (ΣΑΠ), deliverable 2, February 2024.

The plan inspected chosen walking routes on site. Its tables (PDF pages 60 to 181) give, for each side of each block, the road width, the
sidewalk's total width and its width at obstacles such as poles, trees and steps. data/piraeus_readings.csv holds those rows as printed,
with the page, one row per side of a block. Street names follow OpenStreetMap; where a table's own wording was unclear (merged cells,
"Τριπόλεως to Τριπόλεως"), the block's ends come from the caption of the same number on the pages after the table.

Usage : python scripts/extract_study.py streets 23.615,37.925,23.665,37.965 streets.geojson
        python scripts/build_piraeus.py streets.geojson <data_dir>
Output: piraeus.geojson, piraeus.csv

A block's line is the part of the street between the two streets named in the table. Nothing is estimated: a block that cannot be found
is printed and left out, and a side with no row stays blank. When the two sides' blocks end at different places, the line is cut there.
"""
import csv, heapq, json, math, sys
from collections import defaultdict
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import LineString, Point

STREETS, OUT = sys.argv[1], Path(sys.argv[2])
REACH, SHORTEST = 35, 10            # how far a named street may end from the one it meets, and the shortest block (m)
fwd, back = (Transformer.from_crs(a, b, always_xy=True).transform for a, b in ((4326, 2100), (2100, 4326)))
POINTS = ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')
AIM = {'north': (0, 1), 'south': (0, -1), 'east': (1, 0), 'west': (-1, 0)}
number = lambda s: float(s) if s != '' else None

ways = defaultdict(list)            # each street's ways, as points in metres
for f in json.loads(Path(STREETS).read_text(encoding='utf8'))['features']:
    ways[f['properties']['name']].append(([fwd(*c) for c in f['geometry']['coordinates']], f['properties']))

def network(name):
    links, kinds = defaultdict(set), {}
    for line, p in ways[name]:
        for a, b in zip(line, line[1:]):
            links[a].add(b); links[b].add(a); kinds[frozenset((a, b))] = p['highway']
    return links, kinds

def meets(name, links, side):
    """The points of a street where another begins or crosses, twice: those with a branch on the surveyed side, and all of them."""
    def turned(q, b):               # does the other street leave towards the surveyed side?
        ahead = max(links[q], key=lambda v: math.dist(v, q)); h = math.atan2(ahead[1] - q[1], ahead[0] - q[0])
        n = (-math.sin(h), math.cos(h)); s = 1 if n[0] * AIM[side][0] + n[1] * AIM[side][1] > 0 else -1
        return ((b[0] - q[0]) * n[0] + (b[1] - q[1]) * n[1]) * s > 0
    at, ours = set(), set()
    for line, _ in ways[name]:
        for i, c in enumerate(line):
            if c in links:
                at.add(c)
                if any(turned(c, line[j]) for j in (i - 1, i + 1) if 0 <= j < len(line)): ours.add(c)
    if at: return ours, at
    d = {v: min(LineString(l).distance(Point(v)) for l, _ in ways[name]) for v in links} if name in ways else {}
    near = min(d, key=d.get, default=None)
    at = {near} if near and d[near] <= REACH else set()
    return at, at

def path(links, a, b):
    todo, seen = [(0, a, [a])], set()
    while todo:
        d, v, p = heapq.heappop(todo)
        if v == b: return d, p
        if v in seen: continue
        seen.add(v)
        for w in links[v]: heapq.heappush(todo, (d + math.dist(v, w), w, p + [w]))

with open(OUT / 'piraeus_readings.csv', encoding='utf-8-sig', newline='') as f: ROWS = list(csv.DictReader(f))
streets, lost = defaultdict(list), []
for r in ROWS:
    links, _ = network(r['street'])
    ends = []
    for k in ('start', 'end'):      # a street that forks is named as its own cross street
        ends.append([{v for v in links if len(links[v]) > 2}] * 2 if r[k] == r['street'] else meets(r[k], links, r['side']))
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):       # a block ends where a street leaves on its own side, if one does
        found = [p for a in ends[0][i] for b in ends[1][j] if (p := path(links, a, b)) and p[0] >= SHORTEST]
        if found: break
    if not found: lost.append(r); continue
    least = min(found)[0]           # a divided road has two lines: always take the western one
    streets[r['street']].append((r, min((p for p in found if p[0] < least + 5), key=lambda p: p[1][0][0])[1]))

features = []
for name, found in streets.items():
    kinds = network(name)[1]; on = defaultdict(dict)
    for r, p in found:
        for e in map(frozenset, zip(p, p[1:])):
            assert r['side'] not in on[e], (name, r, on[e][r['side']])
            on[e][r['side']] = r
    done = set()
    for r, p in found:
        piece = []
        for a, b in [*zip(p, p[1:]), (None, None)]:
            e = frozenset((a, b)); same = piece and a and e not in done and on[e] == on[frozenset(piece[-2:])]
            if same: piece.append(b); done.add(e); continue
            if piece:
                line = LineString(piece); rows = on[frozenset(piece[-2:])]; (x0, y0), (x1, y1) = piece[0], piece[-1]
                n = -(y1 - y0), x1 - x0
                left = {'left' if n[0] * AIM[s][0] + n[1] * AIM[s][1] > 0 else 'right': (s, x) for s, x in rows.items()}
                assert len(left) == len(rows)
                turn = round((math.degrees(math.atan2(x1 - x0, y1 - y0)) - 90) / 45) % 8
                facing = {'left': POINTS[turn], 'right': POINTS[(turn + 4) % 8]}
                any_row = next(iter(rows.values()))
                roads = [number(x[f'road_{k}_m']) for x in rows.values() for k in ('min', 'max')]
                row = dict(id=f'pir-{len(features) + 1}', settlement='piraeus', street_name=name, road_class=kinds[frozenset(piece[-2:])], length_m=round(line.length, 1),
                           left_side_is=facing['left'], right_side_is=facing['right'], survey_date='2023', survey_road_width_min_m=min(roads), survey_road_width_max_m=max(roads))
                for k in ('left', 'right'):
                    s, x = left.get(k, (None, None)); get = lambda c: number(x[c]) if x else None
                    row |= {f'survey_sidewalk_{k}_min_m': get('sidewalk_min_m'), f'survey_sidewalk_{k}_max_m': get('sidewalk_max_m'), f'survey_at_obstacles_{k}_m': get('narrowest_m'),
                            f'survey_block_{k}': f"{x['start']} – {x['end']}" if x else None, f'survey_page_{k}': int(x['page']) if x else None}
                if line.length < SHORTEST: piece = []; print('left out, the middle of a junction:', name, round(line.length), 'm')
                else: features.append({'type': 'Feature', 'properties': row | dict(clear_passage_m=None, best_evidence='survey', confidence='medium'),
                                 'geometry': {'type': 'LineString', 'coordinates': [[round(v, 6) for v in back(*c)] for c in piece]}})
                piece = []
            if a and e not in done: piece = [a, b]; done.add(e)

with open(OUT / 'piraeus.geojson', 'w', encoding='utf8') as f:
    f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in features) + '\n]}\n')
with open(OUT / 'piraeus.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, features[0]['properties']); w.writeheader(); w.writerows(x['properties'] for x in features)
print(len(ROWS), 'rows;', len(features), 'stretches,', round(sum(f['properties']['length_m'] for f in features)), 'm')
for r in lost: print('not placed:', r['page'], r['street'], r['start'], '–', r['end'], r['side'])
