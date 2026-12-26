"""Shared steps for a town whose widths come from a municipal map server (GeoServer, WFS). Used by scripts/build_<town>.py.

download(server, layer, folder)   the features of a layer in EPSG:2100 (metres), kept in <folder>. Stops if the server holds more than it sent.
segments(shapes)                  the straight pieces of lines and outlines, for facing()
facing(line, pieces, tree)        distances across a street between the nearest parallel pieces on its two sides, read every 4 m
across(line, ...)                 widths of the outlines (sidewalks) beside a street, read square to it every 2 m, for each side
osm_streets(folder, box)          OpenStreetMap streets in stretches of at most 60 m, for a layer that has no street lines of its own
settle(readings, tried)           one width out of those readings, or None when they are too few or too far apart
side(line, s)                     compass side of the left (1) or right (-1) of a line
feature(row, line)                a GeoJSON feature, back in degrees
write(folder, town, features)     data/<town>.geojson and data/<town>.csv, holding the same

What a column means and what counts as blank differs from layer to layer, so that stays in the town's own script.
"""
import csv, json, math, os, statistics as st, subprocess, xml.etree.ElementTree as ET
from collections import Counter
from pyproj import Transformer
from shapely.geometry import LineString, mapping, shape
from shapely.ops import substring, transform

STEP, END, FEWEST = 4.0, 6.0, 3        # metres between readings and left out at each end; readings needed
PARALLEL, MAX_SPREAD = 20, 1.5         # degrees a piece may turn from the street; metres between the middle half of the readings
COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west']
CLOSE, SLACK = 2.0, 1.15               # metres between readings across an outline; a reading this many times its widest point cuts a corner
STREETS = {'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street', 'pedestrian', 'steps'}
to_metres = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_degrees = Transformer.from_crs(2100, 4326, always_xy=True).transform

def download(server, layer, folder):
    os.makedirs(folder, exist_ok=True)
    f = os.path.join(folder, layer.replace(':', '_') + '.json')
    if not os.path.exists(f):
        url = f'{server}?service=WFS&version=2.0.0&request=GetFeature&typeNames={layer}&srsName=EPSG:2100&outputFormat=application/json'
        subprocess.run(['curl', '-sSf', '-m', '300', '-o', f + '.part', url], check=True); os.replace(f + '.part', f)
    return check(json.load(open(f, encoding='utf8')), layer)

def check(answer, layer):
    held, sent = answer.get('numberMatched', answer.get('totalFeatures')), len(answer['features'])
    if held != sent: raise SystemExit(f'{layer}: the server holds {held} features and sent {sent}')
    if '2100' not in json.dumps(answer.get('crs')): raise SystemExit(f'{layer}: not in EPSG:2100, but {answer.get("crs")}')
    return answer['features']

def segments(shapes):
    out = []
    for g in shapes:
        g = g.boundary if 'Polygon' in g.geom_type else g
        for part in getattr(g, 'geoms', [g]):
            c = [p[:2] for p in part.coords]; out += [LineString(ab) for ab in zip(c, c[1:]) if ab[0] != ab[1]]
    return out

def facing(line, pieces, tree, reach=25.0):
    """The readings, and how many places were tried."""
    good, tried, d = [], 0, min(END, line.length / 4)
    stop = line.length - d
    while d <= stop:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP; tried += 1
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h: continue
        ux, uy, ends = (b.x - a.x) / h, (b.y - a.y) / h, []
        for s in (1, -1):
            ray = LineString([(p.x, p.y), (p.x - s * uy * reach, p.y + s * ux * reach)])
            hits = [(pieces[i].intersection(ray).distance(p), i) for i in tree.query(ray, 'intersects')]
            if not hits: break
            w, i = min(hits); (x1, y1), (x2, y2) = pieces[i].coords
            if abs((x2 - x1) * ux + (y2 - y1) * uy) / pieces[i].length < math.cos(math.radians(PARALLEL)): break
            ends.append(w)
        if len(ends) == 2: good.append(sum(ends))
    return good, tried

def across(line, me, lines, network, outlines, widest, tree, reach=15.0):
    """{1: left, -1: right}, each a list of (width, which outline), and how many places were tried. `widest` holds the width of each outline
    at its widest point: a longer reading runs along another street's sidewalk. `lines` and `network` are all the streets, `me` is this one."""
    got, tried = {1: [], -1: []}, max(1, round(line.length / CLOSE))
    for k in range(tried):
        d = (k + .5) * line.length / tried
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1))
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h: continue
        ux, uy = (b.x - a.x) / h, (b.y - a.y) / h
        for s in got:
            ray = LineString([(p.x, p.y), (p.x - s * uy * reach, p.y + s * ux * reach)]); hits = []
            for i in tree.query(ray, 'intersects'):
                x = outlines[i].intersection(ray)
                hits += [(g.distance(p), i, g) for g in getattr(x, 'geoms', [x]) if g.length > .05]
            if not hits: continue
            _, i, g = min(hits, key=lambda q: q[0])
            if g.length > widest[i] * SLACK: continue
            if any(j != me and lines[j].distance(p) > .5 for j in network.query(LineString([p, g.centroid]), 'intersects')): continue    # beyond another street
            got[s].append((g.length, int(i)))
    return got, tried

def osm_streets(folder, box):
    """(way, tags, date of the last edit, number of the stretch, line in metres) for each stretch. Ways are cut at their junctions first."""
    f = os.path.join(folder, 'osm.xml')
    if not os.path.exists(f):
        os.makedirs(folder, exist_ok=True)
        subprocess.run(['curl', '-sSf', '-m', '120', '-o', f + '.part', 'https://api.openstreetmap.org/api/0.6/map?bbox=' + ','.join(map(str, box))], check=True); os.replace(f + '.part', f)
    root = ET.parse(f).getroot(); ways = {}
    where = {n.get('id'): to_metres(float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    for w in root.iter('way'):
        t = {x.get('k'): x.get('v') for x in w.iter('tag')}
        if t.get('highway', '').removesuffix('_link') in STREETS and t.get('area') != 'yes':
            ways[w.get('id')] = (t, w.get('timestamp')[:10], [n.get('ref') for n in w.iter('nd')])
    used, out = Counter(n for _, _, nd in ways.values() for n in nd), []
    for way, (t, date, nd) in sorted(ways.items(), key=lambda w: int(w[0])):
        run, count = nd[:1], 0
        for k, n in enumerate(nd[1:], 1):
            run.append(n)
            if used[n] < 2 and k < len(nd) - 1: continue
            line = LineString([where[x] for x in run]); run = [n]
            if line.length < 3: continue
            parts = math.ceil(line.length / 60)
            for i in range(parts):
                out.append((way, t, date, count, substring(line, i / parts, (i + 1) / parts, normalized=True))); count += 1
    return out

def settle(readings, tried):
    if len(readings) < max(FEWEST, tried / 2): return None
    q = st.quantiles(readings, n=4)
    return round(st.median(readings), 1) if q[2] - q[0] < MAX_SPREAD else None

def side(line, s):
    a, b = line.coords[0], line.coords[-1]
    return COMPASS[round((math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) - 90 * s) / 45) % 8]

def feature(row, line):
    return {'type': 'Feature', 'properties': row, 'geometry': mapping(transform(lambda x, y, *_: tuple(round(v, 6) for v in to_degrees(x, y)), line))}

def write(folder, town, features):
    with open(f'{folder}/{town}.geojson', 'w', encoding='utf8') as f:
        f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in features) + '\n]}\n')
    with open(f'{folder}/{town}.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, features[0]['properties']); w.writeheader(); w.writerows(x['properties'] for x in features)
