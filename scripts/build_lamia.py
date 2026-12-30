"""Build the Lamia dataset from the municipality's accessibility plan (Σ.Α.Π.), deliverable Π.1, June 2023.

Map 10 of the plan (page 152 of the PDF) draws one line per side of a city block, coloured by the width class of its sidewalk, over a
printed Greek Grid. The plan describes the central part of the city and the axes that lead to it, not all of Lamia.

Usage : python scripts/build_lamia.py <plan.pdf> <data_dir>
        the PDF: https://www.lamia.gr/sites/default/files/field/file/article/2023-11/ΠΑΡΑΔΟΤΕΟ%201_ΣΑΠ%20ΔΗΜΟΥ%20ΛΑΜΙΕΩΝ.pdf
Output: lamia.geojson, lamia.csv

The lines and their classes are the plan's. This script only decides which two block sides face each other across a street, and draws the
stretch halfway between them, so nothing here comes from OpenStreetMap. A side with no line facing it is a stretch with the other side
blank. The plan has no road widths, so there are none here.
"""
import csv, json, math, sys
from collections import Counter, defaultdict
import numpy as np, pymupdf
from pyproj import Transformer
from shapely.geometry import LineString
from shapely.strtree import STRtree
from extract_study import drawn_lines, read_page

PAGE = 152
KM_X, KM_Y = 363000, 4309000                # the grid line nearest the top left corner of the map, as printed on its frame
MAP_RIGHT = 870                             # the map ends here (points); the legend and the small map are to its right
STEP, REACH, TURN, SQUARE = 2.0, 36.0, 30, 20    # metres between readings, how far the facing side may be, and degrees it may turn and be out of square
SHORT, GAP = 10.0, 15.0                     # a shorter pair is left out, and a shorter break in a pair is bridged (m)
CORNER = 15.0                               # a side reaches further into a junction than the one facing it: shorter ends are left out (m)
HALF = 4.0                                  # a side with nothing facing it: its street is drawn this far in front of it (m)
POINTS = ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')
to_deg = Transformer.from_crs(2100, 4326, always_xy=True).transform

def grid(drawings):
    """Page points to Greek Grid metres, from the ticks on the map's frame, which are 1 km apart."""
    ticks = [g['rect'] for g in drawings if g['type'] == 's' and min(g['color']) > .99 and abs(g['width'] - 1.42) < .02 and g['rect'].x1 < MAP_RIGHT]
    xs = sorted({round(r.x0, 1) for r in ticks if r.width < .1}); ys = sorted({round(r.y0, 1) for r in ticks if r.height < .1})
    a, b = np.diff(xs), np.diff(ys)
    assert len(xs) == 4 and len(ys) == 5 and max(*a, *b) - min(*a, *b) < .3, 'the grid of map 10 was not found'
    k = 1000 / ((xs[-1] - xs[0]) / 3)
    assert abs(k / (15000 * .0254 / 72) - 1) < .002, 'the grid does not agree with the printed scale of 1:15,000'
    return lambda p: np.column_stack([KM_X + (p[:, 0] - xs[0]) * k, KM_Y + (p[:, 1] + ys[0]) * k])

def heading(line, d):
    a, b = line.interpolate(max(0, d - 2)), line.interpolate(min(line.length, d + 2))
    return math.atan2(b.y - a.y, b.x - a.x)

def apart(a, b, whole):
    """The smallest angle between two directions, in degrees; whole is pi when a line and its reverse are the same."""
    return math.degrees(abs((a - b + whole / 2) % whole - whole / 2))

sheet = read_page(pymupdf.open(sys.argv[1])[PAGE - 1])
place = grid(sheet['drawings'])
sides = [(e['class'], LineString(place(p))) for e, p in drawn_lines(sheet, sheet['legends'][0])[0] if p[:, 0].max() < MAP_RIGHT]        # the legend's own samples are to the right
lines = [l for _, l in sides]; tree = STRtree(lines); foot = [c == 'pedestrian street' for c, _ in sides]

def facing(i, d):
    """(facing line, midpoint, on the left) of the nearest line that runs the same way straight across from this point."""
    q = lines[i].interpolate(d); h = heading(lines[i], d); best = None
    for j in tree.query(q.buffer(REACH)):
        if j == i or foot[j] != foot[i]: continue
        at = lines[j].project(q); o = lines[j].interpolate(at); far = o.distance(q)
        if not .3 < far <= REACH or best and far >= best[0]: continue
        across = math.atan2(o.y - q.y, o.x - q.x)
        if apart(heading(lines[j], at), h, math.pi) > TURN or abs(apart(across, h, 2 * math.pi) - 90) > SQUARE: continue
        best = far, j, ((q.x + o.x) / 2, (q.y + o.y) / 2), math.sin(across - h) > 0
    return best and best[1:]

reads = []                                  # per side, per reading: (distance along it, what faces it)
for i, l in enumerate(lines):
    n = max(1, round(l.length / STEP))
    reads.append([((k + .5) * l.length / n, facing(i, (k + .5) * l.length / n)) for k in range(n)])

def runs(i, want):
    """Pieces of side i whose readings pass, with short breaks bridged: [(from, to, readings)]"""
    out = []
    for d, f in reads[i]:
        if not want(f): continue
        if out and d - out[-1][1] < GAP: out[-1][1] = d; out[-1][2].append(f)
        else: out.append([d, d, [f]])
    return [(a, b, fs) for a, b, fs in out if b - a + STEP >= SHORT]

# two sides that face each other are one stretch, measured from the one that sees more of the other
seen = {(i, j): sum(f is not None and f[0] == j for _, f in reads[i]) for i in range(len(lines)) for j in {f[0] for _, f in reads[i] if f}}
stretches, covered = [], defaultdict(list)
for (i, j), n in seen.items():
    back = seen.get((j, i), 0)
    if not back or (back, -j) > (n, -i): continue        # facing holds only when both see each other
    for a, b, fs in runs(i, lambda f: f and f[0] == j):
        mid = LineString([f[1] for f in fs]).simplify(.5)
        if mid.length < SHORT: continue
        left = Counter(f[2] for f in fs).most_common(1)[0][0]
        stretches.append(dict(line=mid, left=j if left else i, right=i if left else j))
        covered[i].append((a - STEP, b + STEP))
        t = sorted(lines[j].project(lines[i].interpolate(d)) for d in (a, b)); covered[j].append((t[0] - STEP, t[1] + STEP))
# what is left of each side
alone = Counter()
for i, l in enumerate(lines):
    rest = [d for d, _ in reads[i] if not any(a <= d <= b for a, b in covered[i])]
    pieces = []
    for d in rest:
        if pieces and d - pieces[-1][1] < 1.5 * STEP: pieces[-1][1] = d
        else: pieces.append([d, d])
    votes, corners, mid = Counter(f[2] for _, f in reads[i] if f), Counter(), l.interpolate(l.length / 2)
    for j in tree.query(l.buffer(3)):       # the block lies on the side to which the sides joined at its corners turn
        if j == i or l.distance(lines[j]) > 3: continue
        m = lines[j].interpolate(lines[j].length / 2); h = heading(l, l.project(m)); p = l.interpolate(l.project(m))
        if m.distance(p) > 5: corners[math.sin(math.atan2(m.y - p.y, m.x - p.x) - h) < 0] += 1
    # two corners that agree count for more than what the side faces here and there: across its own block it can see the back of the next one
    # (on a pedestrian street both sides are the same street, so there it does not matter)
    first = votes.most_common(1)[0][0] if votes else None
    if not votes or len(corners) == 1 and sum(corners.values()) > 1 and not foot[i]: votes = corners
    for a, b in pieces:
        if b - a + STEP < CORNER: alone['corners'] += b - a + STEP; continue
        if not votes or len(votes) > 1 and len(set(votes.values())) == 1: alone['street side not clear'] += b - a + STEP; continue
        left = votes.most_common(1)[0][0]
        part = LineString([l.interpolate(d) for d in np.arange(max(0, a - STEP / 2), min(l.length, b + STEP / 2) + .01, 1)]).simplify(.1)
        o = part.offset_curve(HALF if left else -HALF)
        if o.geom_type != 'LineString' or o.is_empty: alone['bent'] += part.length; continue
        stretches.append(dict(line=o, left=None if left else i, right=i if left else None,
                              was=part.offset_curve(HALF if first else -HALF) if first is not None and first != left else o)); alone['one side'] += part.length

features = []
for s in stretches:
    if foot[s['left'] if s['left'] is not None else s['right']]: ped, walks = True, (None, None)
    else: ped, walks = None, tuple(None if k is None else sides[k][0] for k in (s['left'], s['right']))
    a, b = s['line'].interpolate(0), s['line'].interpolate(s['line'].length)
    left = round((math.degrees(math.atan2(b.x - a.x, b.y - a.y)) - 90) / 45) % 8
    features.append(dict(type='Feature', properties=dict(id='', settlement='lamia', length_m=round(s['line'].length, 1), left_side_is=POINTS[left], right_side_is=POINTS[(left + 4) % 8],
        survey_date='2023-06', survey_sidewalk_left_class_m=walks[0], survey_sidewalk_right_class_m=walks[1], survey_pedestrian_street=ped, clear_passage_m=None,
        best_evidence='survey', confidence='medium'), geometry=dict(type='LineString', coordinates=[[round(v, 6) for v in to_deg(*c)] for c in s['line'].coords])))
# numbered from north to south. A stretch whose side was put right keeps the number of the place where it was first drawn, because links and reports hold it
start = [[round(v, 6) for v in to_deg(*s.get('was', s['line']).coords[0])] for s in stretches]
features = [features[n] for n in sorted(range(len(features)), key=lambda n: [-start[n][1], start[n][0]])]
for n, f in enumerate(features): f['properties']['id'] = f'lam-{n}'

OUT = sys.argv[2]
with open(f'{OUT}/lamia.geojson', 'w', encoding='utf8') as f:
    f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in features) + '\n]}\n')
with open(f'{OUT}/lamia.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, features[0]['properties']); w.writeheader(); w.writerows(x['properties'] for x in features)

rows = [f['properties'] for f in features]; both = [r for r in rows if r['survey_sidewalk_left_class_m'] and r['survey_sidewalk_right_class_m']]
print(len(rows), 'stretches,', round(sum(r['length_m'] for r in rows) / 1000, 1), 'km;', len(both), 'with both sides; left over (m):', {k: round(v) for k, v in alone.items()})
drawn, count, got = Counter(), Counter(c for c, _ in sides), Counter()
for c, l in sides: drawn[c] += l.length
for r in rows:
    if r['survey_pedestrian_street']: got['pedestrian street'] += 2 * r['length_m']
    for k in ('left', 'right'): got[r[f'survey_sidewalk_{k}_class_m']] += r['length_m']
for c, n in count.items(): print(f'{c:18} {n:4} lines {n / len(sides):6.1%}   drawn {drawn[c] / 1000:5.1f} km, on street sides {got[c] / 1000:5.1f} km')
