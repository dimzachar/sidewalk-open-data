"""Build the Thessaloniki dataset: road and sidewalk widths measured on the municipality's topographic base map.

Usage : python scripts/build_thessaloniki.py <cache_dir> <data_dir>     (writes thessaloniki.geojson and thessaloniki.csv; needs mapbox-vector-tile)
Downloads into <cache_dir> if missing: the base map (vector tiles, CC BY 4.0) and the street lines (OpenStreetMap).

The base map has lines and no width numbers, and does not say when it was surveyed. Every 4 m along a street, look to both sides:
basemap_road_width_m             from kerb to kerb
basemap_sidewalk_left/right_m    from the kerb to the first wall, fence or building behind it
Each is the median of its readings, kept only where at least 3 readings and half of the stretch agree.
A building behind an open front yard would make the sidewalk too wide. So where a side has a wall or fence, on this stretch or the
next one of the same street line, buildings further back are left out, and a sidewalk of more than WIDEST metres is left blank. A side with no kerb line stays blank too:
the map does not say whether the sidewalk is missing or was not drawn.
"""
import csv, json, math, os, statistics as st, sys
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely import make_valid, transform
from shapely.geometry import LineString, box, mapping, shape
from shapely.strtree import STRtree
from build_city_plan import pieces, streets
from map_layer import side, to_degrees as to_ll

TOWN, BOX, GRID = 'thessaloniki', (22.895, 40.580, 22.995, 40.670), (8, 9)
TILES, LEVEL = 'https://maps.thessaloniki.gr/server/rest/services/Hosted/ypovathro_No_Astikos/VectorTileServer/tile', 16
KERB, WALL, HOUSE, OTHER, OWN = 'kerb', 'wall', 'building', 'other', 'blocks'
LAYERS = {'ΚΡΑΣΠΕΔΑ': KERB, 'ΤΟΙΧΕΙΑ_ΠΕΡΙΦΡΑΞΕΙΣ': WALL, 'ΑΡΧΑΙΑ ΤΕΙΧΗ': WALL, 'ΠΑΡΚΑ_ΠΑΡΤΕΡΙΑ': OTHER, 'ΔΙΑΦΟΡΕΣ_ΚΑΤΑΣΚΕΥΕΣ': OTHER,
          **dict.fromkeys(('ΙΣΟΓΕΙΟ_ΚΤΙΣΜΑ', 'ΜΟΝΟΚΑΤΟΙΚΙΕΣ', 'ΠΟΛΥΚΑΤΟΙΚΙΕΣ', 'ΕΚΚΛΗΣΙΕΣ', 'ΕΙΔΙΚΑ_ΚΤΙΡΙΑ', 'ΣΧΟΛΕΙΑ', 'ΝΟΣΟΚΟΜΕΙΑ', 'ΑΠΟΘΗΚΕΣ', 'ΥΠΟΣΤΕΓΑ', 'ΕΡΕΙΠΙΟ'), HOUSE),
          'Thessaloniki_OT_0701010001_light': OWN}
STEP, END, REACH, FEWEST = 4.0, 6.0, 25.0, 3      # metres between readings, left out at each end, looked each way; readings needed
PARALLEL, NEAR, WIDEST = 25, 15, 6.0              # degrees; metres from a block of the municipality; widest sidewalk believed, metres
THIN, NARROWEST = .3, 2.5                         # metres: below these, two lines of the same thing were read, not a sidewalk or a road
ROAD_SPREAD, WALK_SPREAD, BEHIND = 1.5, .8, .5    # metres: how far the middle half of the readings may differ; how far behind a wall a building is set back
web_to_m = Transformer.from_crs(3857, 2100, always_xy=True).transform

def tile_of(lon, lat):
    n = 2 ** LEVEL
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

def base_map(folder):
    """The lines of the base map in metres, by kind. Each tile repeats a little of the next one, so it is cut at its own edge."""
    import mapbox_vector_tile, subprocess
    x0, y1 = tile_of(BOX[0], BOX[1]); x1, y0 = tile_of(BOX[2], BOX[3]); found = {k: [] for k in (KERB, WALL, HOUSE, OTHER, OWN)}
    def tile(xy):
        x, y = xy; f = os.path.join(folder, f'{LEVEL}_{y}_{x}.pbf')
        if not os.path.exists(f):
            code = subprocess.run(['curl', '-s', '--compressed', '--retry', '3', '-m', '60', '-o', f + '.part', '-w', '%{http_code}', f'{TILES}/{LEVEL}/{y}/{x}.pbf'], capture_output=True, text=True).stdout
            if code == '404': open(f, 'w').close()         # outside the municipality
            elif code == '200': os.rename(f + '.part', f)
            else: raise SystemExit(f'tile {y}/{x}: {code}')
        return x, y, open(f, 'rb').read()
    with ThreadPoolExecutor(4) as pool: tiles = list(pool.map(tile, [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]))
    half = math.pi * 6378137; size = 2 * half / 2 ** LEVEL
    for x, y, raw in tiles:
        if not raw: continue
        for name, layer in mapbox_vector_tile.decode(raw).items():
            kind, e = LAYERS.get(name), layer['extent']
            if not kind: continue
            place = lambda a, b: web_to_m(-half + (x + a / e) * size, half - (y + 1 - b / e) * size)
            for f in layer['features']:
                g = shape(f['geometry'])
                if kind == OWN: found[kind].append(transform(make_valid(g).intersection(box(0, 0, e, e)), place, interleaved=False)); continue
                for p in getattr(g, 'geoms', [g]):
                    for line in ([p.exterior, *p.interiors] if p.geom_type == 'Polygon' else [p]):
                        cut = LineString(line.coords).intersection(box(0, 0, e, e))
                        found[kind] += [transform(c, place, interleaved=False) for c in getattr(cut, 'geoms', [cut]) if c.geom_type == 'LineString' and c.length]
    return found

def edges_of(found):
    """Every straight piece of the kerbs, walls, buildings and other lines, with its kind."""
    out = [(LineString(c), kind) for kind in (KERB, WALL, HOUSE, OTHER) for l in found[kind] for c in zip(l.coords, l.coords[1:]) if c[0] != c[1]]
    return [e for e, _ in out], [k for _, k in out]

def look(p, ux, uy, s, edges, kinds, tree):
    """From a point on the street to one side: (distance to the kerb, distance from there to the front, kind of front); None where unclear."""
    ray = LineString([p, (p.x - s * uy * REACH, p.y + s * ux * REACH)]); hits = []
    for i in tree.query(ray, 'intersects'):
        (x1, y1), (x2, y2) = edges[i].coords
        along = abs((x2 - x1) * ux + (y2 - y1) * uy) / edges[i].length >= math.cos(math.radians(PARALLEL))
        hits.append((edges[i].intersection(ray).distance(p), kinds[i], along))
    hits.sort()
    if not hits or hits[0][1] != KERB or not hits[0][2]: return None, None, None
    kerb = hits[0][0]
    for d, kind, along in hits[1:]:
        if kind == KERB and d - kerb < THIN: continue                    # the kerb stone drawn with two lines
        return kerb, *((d - kerb, kind) if kind in (WALL, HOUSE) and along else (None, None))
    return kerb, None, None

def readings(line, me, lines, network, edges, kinds, tree, through=None):
    """(road widths, {1: left fronts, -1: right fronts}, places tried); a front is (width, kind)
    through: a function that says whether the way from the street to a kerb leads through a city block, so that the kerb is that of the next street."""
    road, walk, n, d = [], {1: [], -1: []}, 0, min(END, line.length / 4)
    stop = line.length - d
    while d <= stop:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP; n += 1
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h: continue
        ux, uy, kerbs = (b.x - a.x) / h, (b.y - a.y) / h, {}
        for s in (1, -1):
            k, w, kind = look(p, ux, uy, s, edges, kinds, tree)
            if k is None: continue
            end = (p.x - s * uy * k, p.y + s * ux * k)
            if any(i != me and lines[i].distance(p) > .5 for i in network.query(LineString([p, end]), 'intersects')): continue      # another street comes first
            if through and through(LineString([p, end])): continue
            kerbs[s] = k
            if w is not None: walk[s].append((w, kind))
        if len(kerbs) == 2: road.append(kerbs[1] + kerbs[-1])
    return road, walk, n

def settle(v, n, spread):
    if len(v) < max(FEWEST, n / 2): return None, None
    q = st.quantiles(v, n=4)
    return (round(st.median(v), 1), len(v)) if q[2] - q[0] < spread else (None, None)

def front(v, n, beside=()):
    """The width of one sidewalk, how many readings, and what they end at; `beside` holds the readings of the stretches before and after."""
    walls = [w for w, k in (*v, *beside) if k == WALL]
    if len(walls) >= 2: v = [(w, k) for w, k in v if k == WALL or w <= st.median(walls) + BEHIND]
    w, m = settle([w for w, _ in v], n, WALK_SPREAD)
    if w is None or not THIN <= w <= WIDEST: return None, None, None
    return w, m, WALL if 2 * sum(k == WALL for _, k in v) >= len(v) else HOUSE

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    found = base_map(cache); edges, kinds = edges_of(found); tree = STRtree(edges); blocks = STRtree(found[OWN])
    cut = list(pieces(*streets(cache, BOX, GRID, blocks))); lines = [c[4] for c in cut]; network = STRtree(lines); feats, read = [], {}
    for i, (way, t, date, k, line) in enumerate(cut):
        if not len(blocks.query(line.interpolate(line.length / 2).buffer(NEAR), 'intersects')): continue
        on_foot = t['highway'] in ('pedestrian', 'steps')           # no kerbs to look for
        read[way, k] = i, *(([], {1: [], -1: []}, 0) if on_foot else readings(line, i, lines, network, edges, kinds, tree))
    for (way, k), (i, road, fronts, n) in read.items():
        _, t, date, _, line = cut[i]; kind = t['highway'].removesuffix('_link')
        beside = lambda s: [f for j in (k - 1, k + 1) if (way, j) in read for f in read[way, j][2][s]]
        (w, m), (l, lm, lk), (r, rm, rk) = settle(road, n, ROAD_SPREAD), front(fronts[1], n, beside(1)), front(fronts[-1], n, beside(-1))
        if w is not None and w < NARROWEST: w = m = None
        known = any(v is not None for v in (w, l, r))
        feats.append(dict(type='Feature', properties=dict(
            id=f'the-{way}-{k}', settlement=TOWN, osm_way=way, street_name=t.get('name'), road_class=kind, length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(t.get('oneway')), left_side_is=side(line, 1), right_side_is=side(line, -1),
            basemap_road_width_m=w, basemap_road_readings=m, basemap_sidewalk_left_m=l, basemap_sidewalk_left_readings=lm, basemap_sidewalk_left_to=lk,
            basemap_sidewalk_right_m=r, basemap_sidewalk_right_readings=rm, basemap_sidewalk_right_to=rk,
            clear_passage_m=None, osm_last_edit=date, best_evidence='basemap' if known else 'unknown', confidence='medium' if known else None),
            geometry=mapping(LineString([[round(v, 6) for v in to_ll(*c)] for c in line.coords]))))
    with open(f'{data}/{TOWN}.geojson', 'w', encoding='utf8') as f:
        f.write('{"type": "FeatureCollection", "features": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in feats) + '\n]}\n')
    with open(f'{data}/{TOWN}.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, list(feats[0]['properties'])); w.writeheader(); w.writerows(x['properties'] for x in feats)
    km = lambda key: round(sum(f['properties']['length_m'] for f in feats if key is None or f['properties'][key] is not None) / 1000, 1)
    print(len(feats), 'stretches', km(None), 'km; road', km('basemap_road_width_m'), 'km; left', km('basemap_sidewalk_left_m'), 'km; right', km('basemap_sidewalk_right_m'), 'km')

if __name__ == '__main__': main(*sys.argv[1:3])
