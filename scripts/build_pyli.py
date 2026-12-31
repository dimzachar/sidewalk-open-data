"""Build the town of Pyli from map Χ.6 of its traffic study, "sidewalk width", a drawing at 1:2,000 of October 2025.

The drawing has the outline of every city block, and on it a line for each sidewalk in the colour of its width. Both are lines in the PDF, so no
colour is read from a picture. The sheet carries no coordinates, only its scale and north: it is laid on today's OpenStreetMap streets.

Usage : python scripts/build_pyli.py <cache_dir> <data_dir>
        <cache_dir> keeps the drawing and the OpenStreetMap streets, so that a second run downloads nothing.
Output: pyli.csv and .geojson. Prints how well the sheet fits the streets and the length read per class, beside the shares that the study prints.

drawing(page)          the sidewalks, (line, class), and all other outlines, in metres on the sheet
middles(walks, edges)  the middle of the street between two sidewalks that face each other, and a point on one of them
sides(line, ...)       {1: left, -1: right} of a street, each a list with one reading per place: what the first line beside the street is
"""
import os, sys, urllib.request
from collections import Counter
import numpy as np, pymupdf
from scipy import ndimage
from scipy.optimize import minimize
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree
import build_lykovrysi_pefki, build_picture_towns, map_layer, read_sides

TOWN, BOX = 'pyli', (21.605, 39.455, 21.635, 39.472)
MAP = 'https://dimospylis.gr/wp-content/uploads/2025/11/A0_X6-%CE%A0%CE%BB%CE%AC%CF%84%CE%BF%CF%82-%CF%80%CE%B5%CE%B6%CE%BF%CE%B4%CF%81%CE%BF%CE%BC%CE%AF%CE%BF%CF%85-1.pdf'
REPORT = 'https://dimospylis.gr/wp-content/uploads/2025/11/1%CE%B7-%CE%A4%CE%B5%CF%87%CE%BD%CE%B9%CE%BA%CE%AE-%CE%88%CE%BA%CE%B8%CE%B5%CF%83%CE%B7.pdf'
SCALE = 2000 * .0254 / 72          # metres in one point of the page, 1:2,000
SHEET = (0, 0, 2700, 1700)         # the part of the page with the map, in points. The legend lies to the right of it
# the colours of the legend. It says 0, 0.1-1.0, 1.1-1.5, 1.6-2.0 and over 2.0 m. Its 0 is "none, or not paved" (table 3.5 of the report)
CLASSES = {(227, 26, 28): 'none', (255, 255, 1): '<1.0', (255, 127, 0): '1.0-1.5', (51, 206, 40): '1.6-2.0', (62, 177, 249): '>2.0'}
WALK, EDGE = 2.83, (1.42, .85)     # how wide the sidewalks and the outlines are drawn, in points
FACING, REACH = (4, 18), 22        # metres between two sidewalks that face each other; how far from the middle of a street its edge is looked for
PARALLEL = 30                      # degrees that the edge may turn from the street
PIECE, FAR, CLEARLY = 2.4, 130, 15 # metres of a sidewalk that get one colour from a picture; how far, in RGB, it may be from the legend's, and how much nearer than to the next
SAID = {'none': 27, '>2.0': 14}    # per cent of the sidewalks, page 38 of the report. The other three have "about 20% each"

def study(folder):
    os.makedirs(folder, exist_ok=True); f = f'{folder}/x6.pdf'
    if not os.path.exists(f):
        with urllib.request.urlopen(urllib.request.Request(MAP, headers={'User-Agent': 'street-width-extractor/1'}), timeout=300) as r, open(f + '.part', 'wb') as o: o.write(r.read())
        os.replace(f + '.part', f)
    return pymupdf.open(f)[0]

def drawing(page):
    walks, edges = [], []
    for g in page.get_drawings():
        if g['type'] not in ('s', 'fs') or not g['width'] or not pymupdf.Rect(SHEET).contains(g['rect']): continue
        name = CLASSES.get(tuple(round(v * 255) for v in g['color'])) if abs(g['width'] - WALK) < .05 else None
        if name is None and min(abs(g['width'] - w) for w in EDGE) > .05: continue
        if min(g['color']) > .9: continue                                  # the white halo of a name
        for i in g['items']:
            if i[0] == 'l' and abs(i[1] - i[2]) > .5: (walks if name else edges).append((LineString([(p.x * SCALE, -p.y * SCALE) for p in i[1:3]]), name))
    return walks, edges

def middles(walks, edges):
    lines = [l for l, _ in walks + edges]; tree, out = STRtree(lines), []
    for line, _ in walks:
        for d in np.arange(3, line.length - 2, 4):
            p = np.array(line.interpolate(d).coords[0]); u = np.array(line.coords[1]) - line.coords[0]; n = np.array([-u[1], u[0]]) / np.hypot(*u)
            for s in (1, -1):
                ray = LineString([p + s * n, p + s * n * FACING[1]])
                hits = [(lines[j].intersection(ray).distance(Point(p)), j) for j in tree.query(ray, 'intersects')]
                if not hits: continue
                far, j = min(hits)
                if far >= FACING[0] and j < len(walks) and along(lines[j], u): out.append((p + s * n * far / 2, p))
    return out

def along(line, u):
    v = np.array(line.coords[-1]) - line.coords[0]
    return abs(v @ u) > np.cos(np.radians(PARALLEL)) * np.hypot(*v) * np.hypot(*u)

def sides(line, me, tree, network, drawn, end=6.0):
    """A reading is a class, '' for an edge without one, or None where another street or nothing at all comes first. drawn: (line, class or None)."""
    p, n = read_sides.places(line, end); out = {}
    for s in (1, -1):
        out[s] = []
        for a, v in zip(p, n):
            ray = LineString([a, a + s * v * REACH]); hits = [(drawn[j][0].intersection(ray).distance(Point(a)), j) for j in tree.query(ray, 'intersects') if along(drawn[j][0], [v[1], -v[0]])]
            if not hits: out[s].append(None); continue
            # a sidewalk is drawn on the outline of its block, and in a few places on another one: the last one drawn is the one to be seen
            near = min(hits)[0]; far, j = max((h for h in hits if h[0] < near + 1.5), key=lambda h: (drawn[h[1]][1] is not None, h[1]))
            crossed = any(k != me for k in network.query(LineString([a + s * v * .5, a + s * v * far]), 'intersects')) if far > .6 else False
            out[s].append(None if crossed else drawn[j][1] or '')
    return out

def laid(cache):
    """The streets, and the drawing: its sidewalks, its other outlines, the function that lays a point of the sheet on the streets, and its matrix."""
    folder = f'{cache}/{TOWN}'; S = build_picture_towns.streets(folder, BOX); lines = [s[4] for s in S]; network = STRtree(lines)
    walks, edges = drawing(study(folder)); mid, arm = (np.array(v) for v in zip(*middles(walks, edges)))
    theirs = np.array([1, -1]) / build_lykovrysi_pefki.SCALE              # place() takes points of a page at the scale of that town's sheets
    A, best, second = build_lykovrysi_pefki.place(mid * theirs, (arm - mid) * theirs, lines)
    flat = lambda q: np.asarray(q) * theirs @ A[:2] + A[2]
    off = [lines[network.nearest(Point(p))].distance(Point(p)) for p in flat(mid)]
    turn = theirs[:, None] * A[:2]
    print(f'{len(walks)} sidewalks. Fit {best:.2f} (next best place {second:.2f}), scale {np.sqrt(abs(np.linalg.det(turn))):.4f}, turned {np.degrees(np.arctan2(turn[0, 1], turn[0, 0])):.2f}°, '
          f'the middle of the drawn streets is {np.median(off):.1f} m from theirs (median), 9 of 10 within {np.quantile(off, .9):.1f} m')
    return S, walks, edges, flat, A

def found_on(S, drawn):
    """{number of the street in S: {1: left, -1: right}}, each a class or None."""
    lines = [s[4] for s in S]; network, tree = STRtree(lines), STRtree([l for l, _ in drawn])
    return {i: {s: read_sides.settle([r or None for r in v]) for s, v in sides(l, i, tree, network, drawn).items()} for i, l in enumerate(lines)}

def picture(folder, xref):
    """One of the report's own pictures of the same map, about 2.5 m a pixel."""
    f = f'{folder}/report.pdf'
    if not os.path.exists(f):
        with urllib.request.urlopen(urllib.request.Request(REPORT, headers={'User-Agent': 'street-width-extractor/1'}), timeout=300) as r, open(f + '.part', 'wb') as o: o.write(r.read())
        os.replace(f + '.part', f)
    p = pymupdf.Pixmap(pymupdf.open(f), xref); p = pymupdf.Pixmap(pymupdf.csRGB, p) if p.n != 3 else p
    return np.frombuffer(p.samples, np.uint8).reshape(p.height, p.width, 3)

def seen(rgb, m, walks):
    """The sidewalks of the drawing in pieces of about two metres, (piece, word), with the colour that a small picture of the same map has there.
    m: 'colours' (word, rgb), 'pixel' the metres of a pixel, 'corner' the pixel where the sheet begins, and 'skip' the boxes of the legend and the scale bar."""
    vivid = rgb.astype(float); vivid = np.clip((vivid.max(-1) - vivid.min(-1)) / 255 - .45, 0, None)
    for x0, y0, x1, y1 in m['skip']: vivid[y0:y1, x0:x1] = 0
    vivid = ndimage.gaussian_filter(vivid, .7); pieces = []
    for l, _ in walks:
        at = np.linspace(0, l.length, max(1, round(l.length / PIECE)) + 1); p = [l.interpolate(d).coords[0] for d in at]; pieces += [LineString(q) for q in zip(p, p[1:])]
    middle = np.array([p.interpolate(.5, normalized=True).coords[0] for p in pieces]) * [1, -1]; u = np.array([np.subtract(p.coords[1], p.coords[0]) / p.length for p in pieces]) * [1, -1]
    # the picture and the drawing come from one map, so the picture's place is where the most colour lies on the drawing's own lines
    place = lambda x, p: p @ np.reshape(x[:4], (2, 2)) + x[4:]; read = lambda im, q: ndimage.map_coordinates(im, q[:, ::-1].T, order=1, mode='nearest')
    x, steps = np.array([1 / m['pixel'], 0, 0, 1 / m['pixel'], *m['corner']]), np.array([.002] * 4 + [1, 1])
    for _ in range(4): x = x + steps * minimize(lambda v: -read(vivid, place(x + v * steps, middle)).mean(), np.zeros(6), method='Nelder-Mead', options=dict(initial_simplex=np.vstack([np.zeros(6), np.eye(6)]), maxiter=3000, xatol=1e-3, fatol=1e-7)).x
    q, n = place(x, middle), np.column_stack([-u[:, 1], u[:, 0]]); words, paint = zip(*m['colours']); off = []
    for d in (-1, -.5, 0, .5, 1):      # the line may be drawn up to a pixel beside
        c = np.stack([read(rgb[..., k].astype(float), q + d * n) for k in range(3)], -1); off.append(np.linalg.norm(c[:, None] - np.array(paint, float), axis=-1))
    off = np.min(off, 0); order = np.sort(off, 1)
    print(f'the picture has {1 / np.sqrt(abs(np.linalg.det(np.reshape(x[:4], (2, 2))))):.3f} m a pixel')
    return [(p, words[k] if near < FAR and second - near > CLEARLY else None) for p, k, near, second in zip(pieces, off.argmin(1), order[:, 0], order[:, 1])]

def quality(cache, m):
    """{number of a stretch: (its line, {1: left, -1: right})}: the words that a picture of the report has for the sidewalks of the drawing. read_quality.py keeps them."""
    S, walks, edges, flat, _ = laid(cache)
    drawn = [(LineString(flat(l.coords)), k) for l, k in seen(picture(f'{cache}/{TOWN}', m['xref']), m, walks) + [(l, None) for l, _ in edges]]
    return {f'{way}-{count}': (line, got) for (way, _, _, count, line), got in zip(S, found_on(S, drawn).values())}

def build(cache, data):
    S, walks, edges, flat, A = laid(cache); lines = [s[4] for s in S]
    drawn = [(LineString(flat(l.coords)), k) for l, k in walks + edges]; rows, found = [], found_on(S, drawn)
    area = unary_union([lines[i].buffer(build_picture_towns.CLOSE) for i, v in found.items() if any(v.values())]).buffer(5 - build_picture_towns.CLOSE)
    for i, (way, tags, edited, count, line) in enumerate(S):
        known = any(found[i].values())
        if not known and not area.contains(line): continue
        rows.append(map_layer.feature(dict(
            id=f'pyl-{way}-{count}', settlement=TOWN, osm_way=int(way), street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=map_layer.side(line, 1), right_side_is=map_layer.side(line, -1), survey_date='2025' if known else None,
            survey_sidewalk_left_class_m=found[i][1], survey_sidewalk_right_class_m=found[i][-1], clear_passage_m=None, osm_last_edit=edited,
            best_evidence='survey' if known else 'unknown', confidence='medium' if known else None), line))
    map_layer.write(data, TOWN, rows); km, sheet = Counter(), Counter()
    for r in rows:
        for k in ('left', 'right'): km[r['properties'][f'survey_sidewalk_{k}_class_m']] += r['properties']['length_m'] / 1000
    for l, k in walks: sheet[k] += l.length / 1000
    print(f"{len(rows)} stretches, {sum(r['properties']['length_m'] for r in rows) / 1000:.1f} km; {km.pop(None, 0):.1f} km of their sides are blank")
    for k in CLASSES.values(): print(f'{k:>8}: {km[k]:.1f} km read, {km[k] / sum(km.values()):.0%}; {sheet[k]:.1f} km drawn, {sheet[k] / sum(sheet.values()):.0%}; the study says {SAID.get(k, 20)}%')
    return S, A, drawn, found

if __name__ == '__main__': build(*sys.argv[1:3])
