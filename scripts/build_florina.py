"""Build the centre of Florina from the map of sidewalk widths in its charging point plan, which is a picture.

The map draws every street as a white strip with a line on each edge: black, or coloured by the width of the sidewalk on that side. Its streets
follow OpenStreetMap to within a few metres, too far off for a line that is 6 m from the middle. So the whole picture is laid on the streets first
(read_sides.align), and then each stretch looks for its own strip a little to the left and right before the colour of the two edges is read.

Usage : python scripts/build_florina.py <cache_dir> <data_dir>
        <cache_dir> keeps the plan and the OpenStreetMap streets, so that a second run downloads nothing.
Output: florina.csv and .geojson. Prints how well the picture fits and how much was read.
"""
import sys
from collections import Counter
import numpy as np
from scipy import ndimage
from shapely.ops import unary_union
from shapely.strtree import STRtree
import build_picture_towns, map_layer, read_sides, trace_picture

TOWN, PAGE, WIDTH, BOX = 'florina', 50, 1501, (21.385, 40.765, 21.43, 40.795)
PLAN = 'https://cityoflorina.gr/wp-content/uploads/2021/10/SFIO_FLORINA_PARADOTEO-P1_A-.pdf'
# as the picture shows them. The legend says 0, 0.1-1.0, 1.1-1.5, 1.6-2.0 and over 2.0 m; its own yellow is much paler than the lines, but the order leaves no doubt
COLOURS = [('none', (212, 18, 28)), ('<1.0', (245, 130, 75)), ('1.0-1.5', (235, 200, 50)), ('1.6-2.0', (168, 214, 100)), ('>2.0', (24, 150, 64))]
SKIP = [(0, 0, 790, 75), (1065, 750, 1501, 972)]                 # title and legend
START = [[.755, 0], [0, .755], [280442, 4517629]]                # found by trying every position at many scales
AWAY, HALF, END = 8.0, np.arange(4.0, 9.1, .5), 9.0              # metres a strip may lie from its street; from its middle to its edges; left out near a junction
EVERY, STEP = 2.0, .5                                            # metres between readings along a street, and across it
STRIP, COVER, AGREE, FEWEST = .55, .5, .8, 4                     # share of both edges that must be drawn; share of places with a colour, share of those that agree, places

MISREAD = {'158072376-1': -1}      # the side that is the edge of the street beside it, looked at by eye; -1 is the right side
MOVED = {'87704013-1'}             # the coloured line lies on the other side, looked at by eye: on the river road only the river's side is drawn, here and in the map of obstacles

def across(layer, A, line):
    """A layer of the picture beside a street: one row per place along it, one column per half metre from right to left."""
    end = min(END, line.length / 4); at = np.linspace(end, line.length - end, max(1, round((line.length - 2 * end) / EVERY)) + 1)
    p, a, b = (np.array([line.interpolate(min(max(d + e, 0), line.length)).coords[0][:2] for d in at]) for e in (0, -3, 3))
    u = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]; n = np.column_stack([-u[:, 1], u[:, 0]])
    reach = AWAY + HALF[-1] + 1; offs = np.arange(-reach, reach + .01, STEP)
    q = read_sides.pixels((p[:, None] + n[:, None] * offs[None, :, None]).reshape(-1, 2), A) - .5
    return offs, ndimage.map_coordinates(layer, q[:, ::-1].T, order=0, cval=0).reshape(len(at), len(offs))

def strip(offs, drawn):
    """(how far the middle of the strip lies to the left of the street, from there to its edges), or None where no strip is clear."""
    share, best = drawn.mean(0), None
    at = lambda x: share[np.clip(np.round((x - offs[0]) / STEP).astype(int), 0, len(offs) - 1)]
    for t in np.arange(-AWAY, AWAY + .01, STEP):
        for h in HALF:
            edges = min(at(t + h), at(t - h)); inner = at(t + np.arange(-h + 2, h - 1.99, STEP)).mean()
            score = edges - inner - .01 * abs(t)
            if edges >= STRIP and (best is None or score > best[0]): best = score, t, h
    return best and best[1:]

def shared(strips, streets):
    """The sides, as (stretch, side), whose edge can't be told apart from another street's. Where two lines of OpenStreetMap lie in one strip, such as
    the two carriageways of a street, nothing is read for either. An edge that two strips claim is read for neither."""
    out, near = set(), STRtree(streets)
    middle = {i: streets[i].interpolate(.5, normalized=True) for i in strips}
    for i, (t, h) in strips.items():
        for j in near.query(middle[i].buffer(30)):
            if j == i or j not in strips or streets[j].distance(middle[i]) > 25: continue
            d = streets[j].project(middle[i]); a, b = (np.array(streets[j].interpolate(min(max(d + e, 0), streets[j].length)).coords[0][:2]) for e in (-3, 3))
            c, e = (np.array(streets[i].interpolate(streets[i].length / 2 + x).coords[0][:2]) for x in (-3, 3))
            v, u = (b - a) / np.hypot(*(b - a)), (e - c) / np.hypot(*(e - c))
            if abs(u @ v) < .9 or not 1 < d < streets[j].length - 1: continue
            same = np.sign(u @ v); n = np.array([-u[1], u[0]]); gap = ((a + b) / 2 - (c + e) / 2) @ n; tj, hj = strips[j]; tj = gap + same * tj
            if abs(tj - t) < 5: out |= {(i, 1), (i, -1), (j, 1), (j, -1)}; continue
            for s in (1, -1):
                if min(abs(t + s * h - tj - r * hj) for r in (1, -1)) < 3: out.add((i, s))
    return out

def read(line, A, drawn, classes, found):
    """{1: left, -1: right}, each a class number or None."""
    offs = across(drawn, A, line)[0]
    t, h = found; _, seen = across(classes, A, line); out = {}
    for s in (1, -1):
        near = seen[:, np.abs(offs - (t + s * h)) <= 1.5]
        got = [Counter(r[r > 0].tolist()).most_common(1)[0][0] if (r > 0).any() else None for r in near]
        n = Counter(g for g in got if g); total = sum(n.values())
        k, m = n.most_common(1)[0] if n else (None, 0)
        out[s] = k - 1 if total >= max(FEWEST, COVER * len(got)) and m >= AGREE * total else None
    return out

def layers(rgb):
    """(what is drawn, coloured or black; the number of the legend colour of each pixel, from 1, or 0)."""
    d, ink = trace_picture.classify(rgb, [c for _, c in COLOURS])
    for x0, y0, x1, y1 in SKIP: ink[y0:y1, x0:x1] = False
    return (ink | (rgb.max(-1) < 130)).astype(np.uint8), np.where(ink, d.argmin(0) + 1, 0).astype(np.uint8), ink

def colours(cache):
    """(the picture, its place, the streets, {number of a street: {1: left, -1: right}, each a class or None}). read_obstacles.py reads the plan's map of obstacles with it too."""
    folder = f'{cache}/{TOWN}'; S = build_picture_towns.streets(folder, BOX); lines = [s[4] for s in S]
    rgb, _ = build_picture_towns.picture(build_picture_towns.study(PLAN, folder), PAGE, WIDTH)
    drawn, classes, ink = layers(rgb); H, W = rgb.shape[:2]
    only = rgb.copy(); only[~ink] = 128                           # the ground is as white as the streets, so only the coloured lines can place the picture
    A, off, fit, blocks = read_sides.align(only, [c for _, c in COLOURS], SKIP, [np.array(l.coords)[:, :2] for l in lines], START, 300, 90)
    print(f'{fit} of {blocks} blocks of the picture fit the streets, {off:.1f} m off (median)')
    strips = {}
    for i, l in enumerate(lines):
        q = read_sides.pixels(np.array(l.coords)[:, :2], A)
        if (q < 0).any() or (q >= [W, H]).any() or S[i][1]['highway'] in ('pedestrian', 'steps'): continue
        if any(((q >= [x0 - 15, y0 - 15]) & (q < [x1, y1 + 15])).all(1).any() for x0, y0, x1, y1 in SKIP): continue
        strips[i] = strip(*across(drawn, A, l))
    unclear = shared({i: s for i, s in strips.items() if s}, lines)
    got = {i: {s: None if k is None or (i, s) in unclear else COLOURS[k][0] for s, k in read(lines[i], A, drawn, classes, found).items()}
           if found else {1: None, -1: None} for i, found in strips.items()}
    got = {i: {k: g[-k] for k in g} if f'{S[i][0]}-{S[i][3]}' in MOVED else g for i, g in got.items()}
    return rgb, A, S, got

def build(cache, data):
    rgb, A, S, got = colours(cache); lines = [s[4] for s in S]
    known = unary_union([lines[i].buffer(30) for i, g in got.items() if any(g.values())]).buffer(-25)
    rows = []
    for i, g in got.items():
        way, tags, edited, count, line = S[i]
        if s := MISREAD.get(f'{way}-{count}'): g[s] = None
        seen = any(g.values())
        if not seen and not known.contains(line): continue
        rows.append(map_layer.feature(dict(
            id=f'flo-{way}-{count}', settlement=TOWN, osm_way=int(way), street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=map_layer.side(line, 1), right_side_is=map_layer.side(line, -1), survey_date=None,
            survey_sidewalk_left_class_m=g[1], survey_sidewalk_right_class_m=g[-1], clear_passage_m=None, osm_last_edit=edited,
            best_evidence='survey' if seen else 'unknown', confidence='medium' if seen else None), line))
    map_layer.write(data, TOWN, rows)
    km = Counter()
    for r in rows:
        for k in ('left', 'right'): km[r['properties'][f'survey_sidewalk_{k}_class_m']] += r['properties']['length_m'] / 1000
    print(f'{len(rows)} stretches, {sum(km.values()) / 2:.1f} km; street sides:', ', '.join(f'{k} {v:.1f} km' for k, v in sorted(km.items(), key=str)))
    return rgb, A, S, got

if __name__ == '__main__': build(*sys.argv[1:3])
