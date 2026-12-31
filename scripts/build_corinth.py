"""Build the dataset of Corinth: road and sidewalk widths of its main streets, from drawing Α-2 of the municipality's traffic study, beside the planned widths.

Usage : python scripts/build_corinth.py read <drawing.pdf> <data_dir>     (writes corinth_sections.csv, the cross-sections as the drawing gives them)
        python scripts/build_corinth.py <cache_dir> <data_dir>            (writes corinth.geojson and corinth.csv)
The drawing lies in a Google Drive folder that no program can open (FOLDER), so its cross-sections are kept in data/corinth_sections.csv.

The drawing (QGIS, May 2024) has no text, only lines. A cross-section is a row of dimensions across a street: for each one a line from end to end, a leader
from its middle, and the figure in metres at the end of the leader. The figures are outlines of digits, each always the same shape (DIGITS).
The title says 1:3,000, but the sheet is drawn at 1:2,500 in EPSG:2100, north up: three in four of the dimensions are then as long as their figure says, within 0.3 m.
It is laid on the streets of OpenStreetMap by a shift alone (AT).

A section has a figure for each part of the street, in order: sidewalk, road, sidewalk, and on some streets a strip of 1.6 to 1.8 m beside the sidewalk
(the legend has cycle paths), an island, or the railway between two roads. kinds() says which is which; "parts" in the file has a letter for each figure.
A section with the road alone says nothing about the sidewalks: they stay unknown.

A section is measured at one place. It is given to the street from the junction before it to the junction after it. Where two sections lie on one such
piece, each stretch takes the nearer one. Farther than FAR nothing is given, and nothing round a corner (TURN), which leads into another street. The left and right of the section are turned to those of the street line by geometry.

survey_road_width_m                    the road. Blank where the drawing has two roads and OpenStreetMap one line
survey_sidewalk_left/right_min/max_m   the sidewalk, one figure in both columns
survey_section                         the number of the section in corinth_sections.csv
"""
import csv, sys
from collections import defaultdict
import numpy as np
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
import build_city_plan as plans, map_layer as ml

TOWN, DATE = 'corinth', '2024'
FOLDER = 'https://drive.google.com/drive/folders/1yZNTG6PVDkjZGDSY0EEQGDcIE2TRktw_'
SCALE = 2500 * .0254 / 72                       # metres in one point of the page
AT = (403760.7, 4197709.8)                      # EPSG:2100 of the page's lower left corner
HALO, BLUE = (.98, .98, .98), (.1, 0, 1)        # the colour of the outline around each figure, and of the dimension lines
# number of steps in the outline of a digit, and where its first two points lie from the digit's left edge
DIGITS = {'0': (13, 0, -6.4, 0, -7.9), '1': (10, 4.7, 0, 3.2, 0), '2': (23, 8.5, -1.5, 8.5, 0), '3': (31, 0, -3.4, 1.6, -3.6), '4': (12, 5.6, 0, 5.6, -3.1), '5': (23, 0, -3.4, 1.7, -3.5),
          '6': (20, 8.3, -9.7, 6.7, -9.6), '7': (12, 0, -11.2, 0, -12.7), '8': (17, 2.5, -7, 1.8, -7.2), '9': (23, .2, -3, 1.8, -3.1), '.': (5, 0, 0, 0, -1.8)}
CROSS, BEYOND = .35, 5                          # how far from square a street may cross a section (cosine), and metres looked for it past the ends
FAR = 100                                       # metres from a section to the farthest point of a stretch that takes its widths. The stretch that it stands on always does
TURN, ARM = 60, 15                              # degrees: a sharper bend between two stretches is a corner. Metres of each stretch that show its direction
STRIP, ROAD = (1.6, 1.8), 3                     # metres: a strip beside a sidewalk; no road is narrower
# sections with a figure whose leader is missing or drawn onto another dimension, read by eye: their middle on the page, in points, and the figures. None: a junction, not a street
BY_EYE = {(2391, 1541): [3.0, 1.8, 6.2, 1.9, 7.5, 3.0], (2247, 1381): [3.5, 1.8, 6.0, 2.0, 7.6, 3.0], (1927, 1946): [1.35, 8.5, 1.5], (1232, 1461): [3.6, 10.0, 1.7], (2202, 2034): [3.9, 7.3, 1.5, 7.25, 4.0], (2105, 1231): None}
size = lambda v: float(np.hypot(*v))

# --- the drawing

def strokes(content):
    """The figures, (matrix, outline), and the dimension lines of a page, from its own drawing commands."""
    here, stack, colour, width, path, figures, lines = np.array([[1., 0], [0, 1], [0, 0]]), [], None, 0, [], [], []
    for row in content.split('\n'):
        s = row.split()
        if not s: continue
        if set(s) <= {'q', 'Q'}:
            for c in s:
                if c == 'q': stack.append((here, colour, width))
                else: here, colour, width = stack.pop()
            path = []
        elif s[-1] == 'cm': m = np.array(s[:6], float).reshape(3, 2); here = np.vstack([m[:2] @ here[:2], m[2:] @ here[:2] + here[2:]])
        elif s[-1] == 'SCN' and len(s) == 4: colour = tuple(round(float(x), 2) for x in s[:3])
        elif s[-1] in 'mlch' and len(s[-1]) == 1: path.append((s[-1], [float(x) for x in s[:-1]]))
        elif s[-1] == 'd' and 'w' in s: width = float(s[0])
        elif s[-1] in ('S', 'f', 'f*', 'B', 'B*', 'n'):
            if s[-1] == 'S' and colour == HALO and abs(width - 5.906) < .01: figures.append((here, path))
            if s[-1] == 'S' and colour == BLUE: lines.append(np.array([p for _, p in path]) @ here[:2] + here[2])
            path = []
    return figures, lines

def figure(path):
    """The number that an outline draws, and its left and right edge. None for the name of a street."""
    rings = []
    for step, p in path:
        if step == 'm': rings.append([])
        if p: rings[-1].append(p)
    found = []
    for r in rings:
        left = min(x for p in r for x in p[::2]); first = [r[0][0] - left, r[0][1], r[1][0] - left, r[1][1]]
        for c, (n, *want) in DIGITS.items():
            if abs(len(r) - n) <= 1 and max(abs(a - b) for a, b in zip(first, want)) < .16: found.append((left, c))
    text = ''.join(c for _, c in sorted(found))
    return (float(text), found and min(found)[0], max(found)[0] + 8) if text.count('.') == 1 and len(text.split('.')[1]) == 2 else None

def dimensions(figures, lines):
    """[(figure, line from end to end)] by following each leader back from its figure, and how many figures have no leader."""
    lines = np.array(list({tuple(sorted(tuple(np.round(p, 1)) for p in l)): l for l in lines}.values())); middle = lines.mean(1); way = lines[:, 1] - lines[:, 0]; long = np.hypot(*way.T); out, none = [], 0
    for here, path in figures:
        f = figure(path)
        if not f: continue
        centre = np.array([(f[1] + f[2]) / 2, -6.4]) @ here[:2] + here[2]; u = here[0] / size(here[0]); found = None
        off, along = abs((centre - middle) @ [-u[1], u[0]]), abs((centre - middle) @ u); shelves = np.flatnonzero((long >= 14) & (abs(way @ u) > .98 * long) & (off < 8) & (along < 8))
        for shelf in sorted(shelves, key=lambda k: off[k] + along[k] * .3):
            for end in lines[shelf]:
                for k, j in np.argwhere(np.hypot(*(lines - end).transpose(2, 0, 1)) < .15):
                    at = np.flatnonzero(np.hypot(*(middle - lines[k, 1 - j]).T) < .2) if k != shelf else []
                    if len(at) and found is None: found = max(at, key=lambda i: long[i])
        if found is None: none += 1
        else: out.append((f[0], lines[found]))
    return out, none

def rows(dims):
    """The dimensions that go on from each other, as one section: [figures], one end, the other end, [lengths as drawn], from left to right on the sheet."""
    group = list(range(len(dims))); way = [(l[1] - l[0]) / size(l[1] - l[0]) for _, l in dims]
    for i, (_, a) in enumerate(dims):
        for j, (_, b) in enumerate(dims[:i]):
            if group[i] != group[j] and size(a[0] - b[0]) < 60 and abs(way[i] @ way[j]) > .97 and min(size(p - q) for p in a for q in b) < .6: old, new = group[i], group[j]; group = [new if g == old else g for g in group]
    out = []
    for g in sorted(set(group)):
        own = [dims[i] for i in range(len(dims)) if group[i] == g]; u = way[group.index(g)]; u = u if u[0] > 0 else -u
        own.sort(key=lambda d: d[1].mean(0) @ u); ends = sorted((p for _, l in own for p in l), key=lambda p: p @ u); out.append([[w for w, _ in own], ends[0], ends[-1], [size(l[1] - l[0]) * SCALE for _, l in own]])
    for (x, y), v in BY_EYE.items():
        near = [r for r in out if size((r[1] + r[2]) / 2 - (x, y)) < 14]; out = [r for r in out if not any(r is n for n in near)]
        if v: ends = sorted((p for r in near for p in r[1:3]), key=lambda p: p[0]); out.append([v, ends[0], ends[-1], None])
    return out

def kinds(v):
    """What each figure of a section is: S sidewalk, C strip beside a sidewalk, R road, I island or railway, ? not clear."""
    strip = lambda w: STRIP[0] <= w <= STRIP[1]
    if len(v) == 1: return 'R'
    if len(v) == 2: return 'SR' if v[0] < v[1] else 'RS'
    if len(v) == 3: return 'SRS' if v[1] == max(v) else 'RIR'          # the railway of the old station runs between two roads
    if len(v) == 4: return 'SCRS' if strip(v[1]) else 'SRIR' if v[0] < ROAD else 'RIRS'
    if len(v) == 5: return 'SRIRS' if min(v[1], v[3]) >= 5 else '?????'
    return 'SCRIRS' if strip(v[1]) else 'SRIRCS' if strip(v[4]) else '??????'

def read(pdf, data):
    import pymupdf
    figures, lines = strokes(pymupdf.open(pdf)[0].read_contents().decode('latin1')); dims, none = dimensions(figures, lines)
    found = sorted(rows(dims), key=lambda r: (-round(r[1][1]), r[1][0]))
    with open(f'{data}/corinth_sections.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['section', 'x0', 'y0', 'x1', 'y1', 'parts', 'widths_m'])
        for n, (v, a, b, _) in enumerate(found, 1): w.writerow([n, *(round(float(c), 1) for p in (a, b) for c in np.array(p) * SCALE + AT), kinds(v), ' '.join(map(str, v))])
    off = [abs(a - b) for v, _, _, d in found if d for a, b in zip(v, d)]
    print(f'{len(found)} sections; {none} figures without a leader; {sum(o < .3 for o in off)} of {len(off)} drawn as long as they say')

def sections(data):
    with open(f'{data}/corinth_sections.csv', encoding='utf-8-sig', newline='') as f:
        return [(int(r['section']), np.array([[r['x0'], r['y0']], [r['x1'], r['y1']]], float), r['parts'], [float(w) for w in r['widths_m'].split()]) for r in csv.DictReader(f)]

def crossings(sections, lines):
    """{section: [(where along it, number of the line)]}: the streets that a section crosses squarely, from its first end."""
    tree, out = STRtree(lines), {}
    for n, ends, *_ in sections:
        u = (ends[1] - ends[0]) / size(ends[1] - ends[0]); ray = LineString([ends[0] - u * BEYOND, ends[1] + u * BEYOND]); out[n] = []
        for i in tree.query(ray, 'intersects'):
            at = lines[i].intersection(ray).centroid; d = lines[i].project(at); a, b = (np.array(lines[i].interpolate(x).coords[0]) for x in (max(0, d - 1), min(lines[i].length, d + 1)))
            if abs((b - a) @ u) / size(b - a) < CROSS: out[n].append((ray.project(at), int(i)))
        out[n].sort()
    return out

def runs(lines):
    """For each stretch, all those between the same two junctions or corners."""
    group, at = list(range(len(lines))), defaultdict(list)
    for i, l in enumerate(lines):
        for p in (l.coords[0], l.coords[-1]): at[tuple(np.round(p, 1))].append(i)
    def bend(at, both):
        """Degrees that somebody turns who goes from one stretch into the other."""
        ways = []
        for l in (lines[i] for i in both): d = l.project(Point(at)); ways.append(np.subtract(l.interpolate(ARM if d < l.length / 2 else max(0, l.length - ARM)).coords[0], l.interpolate(d).coords[0]))
        return 180 - np.degrees(np.arccos(np.clip(ways[0] @ ways[1] / size(ways[0]) / size(ways[1]), -1, 1)))
    for p, both in at.items():
        if len(both) == 2 and both[0] != both[1] and bend(p, both) < TURN and group[both[0]] != group[both[1]]: old, new = (group[i] for i in both); group = [new if g == old else g for g in group]
    out = defaultdict(list)
    for i, g in enumerate(group): out[g].append(i)
    return {i: v for v in out.values() for i in v}

def given(kinds, widths, crossed):
    """[(line, road, sidewalk towards the first end, sidewalk towards the other)] of one section."""
    roads = [w for k, w in zip(kinds, widths) if k == 'R']; first, last = (widths[i] if kinds[i] == 'S' else None for i in (0, -1)); n = len(crossed)
    return [(i, roads[k] if n == len(roads) else None, first if k == 0 else None, last if k == n - 1 else None) for k, (_, i) in enumerate(crossed)]

def survey(every, lines):
    """{stretch: its columns}. A stretch takes the nearest section on its piece of street. One that begins within FAR of a section and ends beyond it stays on the map, with nothing known."""
    crossed, piece, taken, seen = crossings(every, lines), runs(lines), {}, set()
    for n, ends, parts, widths in every:
        if '?' in parts: continue
        for i, *found in given(parts, widths, crossed[n]):
            if found == [None] * 3: continue
            for k in piece[i]:
                (ax, ay), (bx, by) = lines[k].coords[0], lines[k].coords[-1]; ux, uy = ends[1] - ends[0]; here = Point(ends.mean(0)); off = lines[k].distance(here); seen |= {k} if off < FAR else set()
                road, first, last = found; left, right = (first, last) if (bx - ax) * uy - (by - ay) * ux < 0 else (last, first)      # the section runs from the left to the right of the street
                if (k == i or here.hausdorff_distance(lines[k]) <= FAR) and (k not in taken or off < taken[k][0]): taken[k] = off, dict(survey_road_width_m=road, survey_sidewalk_left_min_m=left, survey_sidewalk_left_max_m=left, survey_sidewalk_right_min_m=right, survey_sidewalk_right_max_m=right, survey_section=n)
    return {k: taken[k][1] if k in taken else {} for k in seen | set(taken)}

ORDER = ['id', 'settlement', 'osm_way', 'street_name', 'road_class', 'length_m', 'oneway', 'left_side_is', 'right_side_is', 'survey_date', 'survey_pedestrian_street', 'survey_road_width_m', 'survey_sidewalk_left_min_m', 'survey_sidewalk_left_max_m',
         'survey_sidewalk_right_min_m', 'survey_sidewalk_right_max_m', 'survey_section', 'clear_passage_m', 'city_plan_street_width_m', 'plan_state', 'plan_readings', 'osm_last_edit', 'best_evidence', 'confidence']

def main(cache, data):
    every = sections(data); feats = plans.features(TOWN, cache, lambda lines: survey(every, lines))
    for f in feats:
        p = f['properties']; known = p.get('survey_section') is not None
        f['properties'] = {k: p.get(k) for k in ORDER} | dict(survey_date=DATE if known else None, best_evidence='survey' if known else 'unknown', confidence='medium' if known else None)
    ml.write(data, TOWN, feats); rows = [f['properties'] for f in feats]; walk = lambda p, s: p[f'survey_sidewalk_{s}_min_m']
    km = lambda test: round(sum(p['length_m'] for p in rows if test(p)) / 1000, 1); used = {p['survey_section'] for p in rows} - {None}
    print(f"{len(rows)} stretches, {km(lambda p: 1)} km; {len(used)} of {len(every)} sections used, on {km(lambda p: p['survey_section'])} km and {len({p['street_name'] for p in rows if p['survey_section']})} street names; "
          f"road {km(lambda p: p['survey_road_width_m'])} km, a sidewalk {km(lambda p: walk(p, 'left') or walk(p, 'right'))} km, both {km(lambda p: walk(p, 'left') and walk(p, 'right'))} km; planned {km(lambda p: p['city_plan_street_width_m'])} km")
    print('not used:', *(f'{n} {parts} {ends.mean(0).round()}' for n, ends, parts, _ in every if n not in used), sep='\n  ')

if __name__ == '__main__': read(*sys.argv[2:4]) if sys.argv[1] == 'read' else main(*sys.argv[1:3])
