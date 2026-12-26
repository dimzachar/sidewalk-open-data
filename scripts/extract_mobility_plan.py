"""Extract the vector width maps from the municipality's mobility plan (SVAK deliverable 2).

Drawings X.6.1 and X.6.2 (PDF pages 250, 251): carriageway width class, one line per street.
Drawings X.7.1 and X.7.2 (PDF pages 252, 253): sidewalk width class, one line per side of each street.
.1 is Agios Nikolaos and .2 is Elounda. All are dated April 2020. The drawings carry no coordinates, so they are fitted onto the
street network by iterative closest point, starting from their printed scale (1:7,500).

Usage: python extract_mobility_plan.py <deliverable2.pdf> <extract_dir> <out.geojson>
"""
import warnings; warnings.filterwarnings('ignore')
import json, os, sys
import numpy as np, pymupdf
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely import wkb
from shapely.geometry import LineString
import duckdb

PDF, NET, OUT = sys.argv[1:4]
fwd = Transformer.from_crs(4326, 2100, always_xy=True); inv = Transformer.from_crs(2100, 4326, always_xy=True)
ROAD = {(.24, .81, .25): '<5.5', (.11, .17, .88): '5.5-7.5', (1, .06, .07): '7.5-11', (.75, .06, .06): '>11'}
WALK = {(.66, .66, .66): 'none', (1, .06, .07): '<1.0', (1, .73, 0): '1.0-1.5', (.24, .81, .25): '1.5-2.1',
        (0, .6, .08): '2.1-3.0', (.11, .16, .74): '>3.0', (1, 1, 0): 'pedestrian street'}

def lines(page, table, width):
    out = []
    for g in pymupdf.open(PDF)[page - 1].get_drawings():
        if g['type'] != 's' or g['rect'].x0 > 1080 or g['dashes'] not in ('[] 0', '', None): continue
        if width and abs(g['width'] - width) > .05: continue
        k = next((v for c, v in table.items() if max(abs(a - b) for a, b in zip(c, g['color'])) < .012), None)
        if not k: continue
        pts = []
        for it in g['items']:
            if it[0] != 'l': continue
            a, b = (it[1].x, -it[1].y), (it[2].x, -it[2].y)
            if pts and pts[-1] != a:
                if len(pts) > 1: out.append((k, np.array(pts)))
                pts = []
            pts = pts or [a]; pts.append(b)
        if len(pts) > 1: out.append((k, np.array(pts)))
    return out

def dense(ls, step):
    r = []
    for l in ls:
        if l.length: r += [l.interpolate(d).coords[0] for d in np.arange(0, l.length, step)]
    return np.array(r)

# settlement: (carriageway page, sidewalk page, starting point: lon/lat and the same place on the page, read by eye)
AREAS = {'agios-nikolaos': (250, 252, ((25.7168, 35.1893), (680, -662))),
         'elounda': (251, 253, ((25.7225, 35.2620), (510, -624)))}
F = []
for area, (rp, wp, start) in AREAS.items():
    road, walk = lines(rp, ROAD, 1.87), lines(wp, WALK, None)
    net = [LineString(np.column_stack(fwd.transform(*np.array(wkb.loads(bytes(g)).coords).T[:2]))) for g, in duckdb.execute(
        "select geometry::BLOB from read_parquet(?) where subtype='road' and class not in ('footway','path','track','cycleway')", [os.path.join(NET, area, 'seg.parquet')]).fetchall()]
    N = dense(net, 2); tree = cKDTree(N)
    P = dense([LineString(p) for _, p in road], 1.5)
    S = 7500 * .0254 / 72
    best = None
    c, p0 = np.array(fwd.transform(*start[0])), np.array(start[1])
    for dx in range(-90, 91, 45):
        for dy in range(-90, 91, 45):
            A = np.array([[S, 0], [0, S], c + (dx, dy) - S * p0])
            for lim in (80, 60, 40, 30, 20, 15, 10, 8, 8, 8):
                Q = P @ A[:2] + A[2]; d, i = tree.query(Q); m = d < lim
                A = np.linalg.lstsq(np.column_stack([P[m], np.ones(m.sum())]), N[i[m]], rcond=None)[0]
            d = tree.query(P @ A[:2] + A[2])[0]; s = np.mean(d < 5)
            if best is None or s > best[0]: best = s, A, np.median(d)
    s, A, md = best
    print(f'{area} fit: {s:.0%} of drawn street points within 5 m of the network, median {md:.1f} m; scale {np.linalg.norm(A[0])/S:.4f}, {np.linalg.norm(A[1])/S:.4f} of printed; '
          f'rotation {np.degrees(np.arctan2(A[0,1],A[0,0])):.2f} deg')
    for layer, ls in (('carriageway', road), ('sidewalk', walk)):
        for k, p in ls:
            xy = np.column_stack(inv.transform(*(p @ A[:2] + A[2]).T)).round(6).tolist()
            F.append(dict(type='Feature', properties=dict(settlement=area, layer=layer, width_class_m=k), geometry=dict(type='LineString', coordinates=xy)))
    print(len(road), 'street lines,', len(walk), 'sidewalk lines')
json.dump(dict(type='FeatureCollection', features=F), open(OUT, 'w'))
