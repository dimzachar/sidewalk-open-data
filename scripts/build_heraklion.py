"""Build the Heraklion dataset: the planned width of each street, from the municipality's city plan.

Usage : python scripts/build_heraklion.py <cache_dir> <data_dir>     (writes heraklion.geojson and heraklion.csv)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap) and the legal city blocks (layer tsp_pol_ot of the
municipality's map server, CC BY 4.0). The server is asked over plain http, the address the national catalogue gives, because
its https leaves out a certificate.

city_plan_street_width_m  distance between the facing legal blocks: the whole street, sidewalks included, AS PLANNED.
                          Median of readings every 4 m, kept only where at least 3 readings and half of the stretch agree.
plan_readings             how many readings that is
plan_state                unknown (nothing says how wide the street is today) or pedestrian (pedestrian streets and steps)
No official source found gives the road or the sidewalks as they are, so survey_* and clear_passage_m stay blank and
best_evidence is unknown: a plan is not evidence of the street today.
"""
import csv, json, math, os, statistics as st, subprocess, sys, xml.etree.ElementTree as ET
from collections import Counter
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import LineString, mapping, shape
from shapely.ops import substring, transform
from shapely.strtree import STRtree

TOWN, BOX, GRID = 'heraklion', (25.098, 35.298, 25.187, 35.348), (5, 4)      # the box is asked for in tiles, as the API limits each answer
OSM = 'https://api.openstreetmap.org/api/0.6/map?bbox='
BLOCKS = 'http://services.heraklion.gr/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=herakliovect:tsp_pol_ot&srsName=EPSG:2100&outputFormat=application/json'
KEEP = {'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street', 'pedestrian', 'steps', 'service'}
STEP, END, REACH, FEWEST = 4.0, 6.0, 25.0, 3      # metres between readings, left out at each end, looked each way; readings needed
PARALLEL, MAX_SPREAD, NEAR = 20, 1.5, 15          # degrees, metres, metres from a block for a street to count as inside the plan
COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west']
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform

def fetch(folder, name, url):
    f = os.path.join(folder, name)
    if not os.path.exists(f): subprocess.run(['curl', '-sSf', '--proxytunnel', '-m', '120', '-o', f, url], check=True)
    return f

def streets(folder, box=BOX, grid=GRID):
    """OpenStreetMap streets in metres: {way: (tags, date, node ids)}, {node: point}"""
    (x0, y0, x1, y1), (nx, ny), where, ways = box, grid, {}, {}
    for i in range(nx):
        for j in range(ny):
            b = (x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, x0 + (x1 - x0) * (i + 1) / nx, y0 + (y1 - y0) * (j + 1) / ny)
            root = ET.parse(fetch(folder, f'osm_{i}_{j}.xml', OSM + ','.join(f'{v:.5f}' for v in b))).getroot()
            for n in root.iter('node'): where[n.get('id')] = to_m(float(n.get('lon')), float(n.get('lat')))
            for w in root.iter('way'):
                t = {x.get('k'): x.get('v') for x in w.iter('tag')}; kind = t.get('highway', '').removesuffix('_link')
                if kind in KEEP and t.get('area') != 'yes' and (kind != 'service' or t.get('name')):
                    ways[w.get('id')] = (t, w.get('timestamp')[:10], [n.get('ref') for n in w.iter('nd')])
    return ways, where

def pieces(ways, where):
    """Each way cut at its junctions, then into stretches of at most 60 m."""
    used = Counter(n for _, _, nd in ways.values() for n in nd)
    for way, (t, date, nd) in sorted(ways.items(), key=lambda w: int(w[0])):
        nd = [n for n in nd if n in where]; run, count = nd[:1], 0
        for k, n in enumerate(nd[1:], 1):
            run.append(n)
            if used[n] < 2 and k < len(nd) - 1: continue
            line = LineString([where[x] for x in run]); run = [n]
            if line.length < 3: continue
            parts = math.ceil(line.length / 60)
            for i in range(parts):
                yield way, t, date, count, substring(line, i / parts, (i + 1) / parts, normalized=True); count += 1

def readings(line, me, lines, network, edges, legal, blocks, btree):
    """Widths where parallel block edges face each other with this street, and no other, between them; and how many places were tried."""
    good, n, d = [], 0, min(END, line.length / 4)
    stop = line.length - d
    while d <= stop:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP; n += 1
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h or any(blocks[i].contains(p) for i in btree.query(p, 'intersects')): continue
        ux, uy, ends = (b.x - a.x) / h, (b.y - a.y) / h, []
        for s in (1, -1):
            ray = LineString([p, (p.x - s * uy * REACH, p.y + s * ux * REACH)])
            hits = [(edges[i].intersection(ray).distance(p), i) for i in legal.query(ray, 'intersects')]
            if not hits: break
            w, i = min(hits); (x1, y1), (x2, y2) = edges[i].coords
            if abs((x2 - x1) * ux + (y2 - y1) * uy) / edges[i].length < math.cos(math.radians(PARALLEL)): break
            ends.append((w, (p.x - s * uy * w, p.y + s * ux * w)))
        if len(ends) < 2: continue
        if any(i != me and lines[i].distance(p) > .5 for i in network.query(LineString([ends[0][1], ends[1][1]]), 'intersects')): continue
        good.append(ends[0][0] + ends[1][0])
    return good, n

def settle(v, n):
    if len(v) < max(FEWEST, n / 2): return None, None
    q = st.quantiles(v, n=4)
    return (round(st.median(v), 1), len(v)) if q[2] - q[0] < MAX_SPREAD else (None, None)

def side(line, s):            # compass side of "left" (1) and "right" (-1)
    a, b = line.coords[0], line.coords[-1]
    return COMPASS[round((math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) - 90 * s) / 45) % 8]

def polygons(*files):
    return [make_valid(shape(f['geometry'])) for name in files for f in json.load(open(name, encoding='utf8'))['features'] if f['geometry']]

def build(cache, data, town, prefix, blocks, box=BOX, grid=GRID, inside=None):
    """Writes <town>.geojson and <town>.csv: streets near a block, and whose middle is inside the area if one is given."""
    btree = STRtree(blocks)
    rings = [r for b in blocks for g in getattr(b, 'geoms', [b]) if g.geom_type == 'Polygon' for r in (g.exterior, *g.interiors)]
    edges = [LineString(c) for r in rings for c in zip(r.coords, r.coords[1:]) if c[0] != c[1]]; legal = STRtree(edges)
    cut = list(pieces(*streets(cache, box, grid))); lines = [c[4] for c in cut]; network = STRtree(lines); feats = []
    for i, (way, t, date, k, line) in enumerate(cut):
        middle = line.interpolate(line.length / 2)
        if not len(btree.query(middle.buffer(NEAR), 'intersects')) or (inside and not inside.contains(middle)): continue
        plan, n = settle(*readings(line, i, lines, network, edges, legal, blocks, btree)); kind = t['highway'].removesuffix('_link')
        walk = kind in ('pedestrian', 'steps')
        feats.append(dict(type='Feature', properties=dict(
            id=f'{prefix}-{way}-{k}', settlement=town, osm_way=way, street_name=t.get('name'), road_class=kind, length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(t.get('oneway')), left_side_is=side(line, 1), right_side_is=side(line, -1),
            survey_pedestrian_street=None, survey_road_class_m=None, survey_sidewalk_left_class_m=None, survey_sidewalk_right_class_m=None, survey_date=None,
            clear_passage_m=None, city_plan_street_width_m=plan, plan_state=None if plan is None else 'pedestrian' if walk else 'unknown',
            plan_readings=n, osm_last_edit=date, best_evidence='unknown', confidence=None),
            geometry=mapping(transform(lambda x, y: tuple(round(v, 6) for v in to_ll(x, y)), line))))
    with open(f'{data}/{town}.geojson', 'w', encoding='utf8') as f:
        f.write('{"type": "FeatureCollection", "features": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in feats) + '\n]}\n')
    with open(f'{data}/{town}.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, list(feats[0]['properties'])); w.writeheader(); w.writerows(x['properties'] for x in feats)
    km = lambda test: round(sum(f['properties']['length_m'] for f in feats if test(f['properties'])) / 1000, 1)
    print(len(feats), 'stretches', km(lambda p: 1), 'km, planned width for', km(lambda p: p['city_plan_street_width_m']), 'km')

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    build(cache, data, TOWN, 'her', polygons(fetch(cache, 'blocks.json', BLOCKS)))

if __name__ == '__main__': main(*sys.argv[1:3])
