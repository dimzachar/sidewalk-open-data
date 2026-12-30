"""Build the Thessaloniki dataset: road and sidewalk widths measured on the municipality's topographic base map.

Usage : python scripts/build_thessaloniki.py <cache_dir> <data_dir>     (writes thessaloniki.geojson and thessaloniki.csv; needs mapbox-vector-tile)
Downloads into <cache_dir> if missing: the base map (vector tiles, CC BY 4.0) and the street lines (OpenStreetMap).

The base map has lines and no width numbers, and does not say when it was surveyed. Every 4 m along a street, look to both sides:
basemap_road_width_m             from kerb to kerb
basemap_sidewalk_left/right_m    from the kerb to the first wall, fence or building behind it
Each is the median of its readings, kept only where at least 3 readings and half of the stretch agree.
A building behind an open front yard would make the sidewalk too wide. So where a side has a wall or fence, on this stretch or the
next one of the same street line, buildings further back are left out, and a sidewalk of more than WIDEST metres is left blank. Where no wall
is drawn, the block line of the city plan (layer OT_all_thess) decides: a building that stands SET_BACK behind it has an open yard in front,
so the side is left blank, and so is one that stands less far behind it where nothing shows that the plan is off its place (is_yard). A side with no kerb line stays blank too: the map does not say whether the sidewalk is missing or was not drawn.
NOT_WALKS lists sides that were read off something else than a sidewalk, found by looking at the drawing.
"""
import csv, json, math, os, statistics as st, sys
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely import make_valid, transform
from shapely.geometry import LineString, Point, box, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree
from build_city_plan import pieces, streets
from map_layer import side, to_degrees as to_ll

TOWN, BOX, GRID = 'thessaloniki', (22.895, 40.580, 22.995, 40.670), (8, 9)
TILES, LEVEL = 'https://maps.thessaloniki.gr/server/rest/services/Hosted/ypovathro_No_Astikos/VectorTileServer/tile', 16
KERB, WALL, HOUSE, OTHER, OWN, PLAN = 'kerb', 'wall', 'building', 'other', 'blocks', 'plan'
LAYERS = {'ΚΡΑΣΠΕΔΑ': KERB, 'ΤΟΙΧΕΙΑ_ΠΕΡΙΦΡΑΞΕΙΣ': WALL, 'ΑΡΧΑΙΑ ΤΕΙΧΗ': WALL, 'ΠΑΡΚΑ_ΠΑΡΤΕΡΙΑ': OTHER, 'ΔΙΑΦΟΡΕΣ_ΚΑΤΑΣΚΕΥΕΣ': OTHER,
          **dict.fromkeys(('ΙΣΟΓΕΙΟ_ΚΤΙΣΜΑ', 'ΜΟΝΟΚΑΤΟΙΚΙΕΣ', 'ΠΟΛΥΚΑΤΟΙΚΙΕΣ', 'ΕΚΚΛΗΣΙΕΣ', 'ΕΙΔΙΚΑ_ΚΤΙΡΙΑ', 'ΣΧΟΛΕΙΑ', 'ΝΟΣΟΚΟΜΕΙΑ', 'ΑΠΟΘΗΚΕΣ', 'ΥΠΟΣΤΕΓΑ', 'ΕΡΕΙΠΙΟ'), HOUSE),
          'Thessaloniki_OT_0701010001_light': OWN, 'OT_all_thess': PLAN}
STEP, END, REACH, FEWEST = 4.0, 6.0, 25.0, 3      # metres between readings, left out at each end, looked each way; readings needed
PARALLEL, NEAR, WIDEST = 25, 15, 6.0              # degrees; metres from a block of the municipality; widest sidewalk believed, metres
THIN, NARROWEST = .3, 2.5                         # metres: below these, two lines of the same thing were read, not a sidewalk or a road
ROAD_SPREAD, WALK_SPREAD, BEHIND = 1.5, .8, .5    # metres: how far the middle half of the readings may differ; how far behind a wall a building is set back
SET_BACK, PLAN_WALK = 1.5, .3                     # metres: a building this far behind the plan's block line has a yard; nearer than this to the kerb, the line says nothing
ROOM, BOTH_BACK = 2.0, .8                          # metres: a narrower strip is not doubted when the plan is unclear; set back on both sides of the street
# Sides left blank after a look at the drawing, on 2026-12-29: the stretch and L or R for its left or right side.
NOT_WALKS = {*(
    # the wall of the planted strip between the two carriageways of a divided road
    '110306622-0L 110306622-1L 110306622-2L 110306622-3L 110306622-4L 162439461-1L 162439461-2L 162443752-0L 162443752-1L 162443752-2L '
    '681830731-0L 681830731-1L 681830731-2L 681830731-3L 681830731-4L 681872455-0L 681872455-1L 681872457-0L 681872457-1L 681872457-2L '
    '681872458-0L 681872458-1L 681872459-0L 681872466-0L 681872472-0L 681872472-1L 681872475-0L 681872482-0L 681872482-1L '
    # the strip beside the barrier of the ring road
    '14299546-0L 162381765-0L 333794849-0L 333794849-1L 131815826-0L 131815826-1L 131815826-2L 131815826-3L 131815826-4L 131815826-5L '
    '131815826-6L 131815826-7L 131815826-8L 131815826-9L 131815826-10L 551500997-1L 333794845-1L 333794845-3L 333794851-0L 333794851-1L '
    '333794851-2L '
    # a flower bed at the kerb, with the sidewalk behind it
    '20395768-1R 20395768-3R 20395768-5R '
    # a front yard that the rule for the block line misses: walls fence it off, or run through it to the kerb
    '14886850-9L 14886877-4L 14889986-4L 14890176-2R 202100635-2R 971631862-0R '
    # the roadway itself: the only kerb belongs to the sidewalk across the street, and the street line lies on that kerb or behind it (found on 2026-12-30)
    '444420090-4R 444420090-5R 885450730-1L 181790636-5R 700768350-0R 614567466-1R '
    # one kerb between two walls: the drawing does not show on which side of it the roadway is
    '20421376-1L ').split()}
web_to_m = Transformer.from_crs(3857, 2100, always_xy=True).transform

def tile_of(lon, lat):
    n = 2 ** LEVEL
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

def base_map(folder):
    """The lines of the base map in metres, by kind. Each tile repeats a little of the next one, so it is cut at its own edge."""
    import mapbox_vector_tile, subprocess
    x0, y1 = tile_of(BOX[0], BOX[1]); x1, y0 = tile_of(BOX[2], BOX[3]); found = {k: [] for k in (KERB, WALL, HOUSE, OTHER, OWN, PLAN)}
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
                if kind in (OWN, PLAN): found[kind].append(transform(make_valid(g).intersection(box(0, 0, e, e)), place, interleaved=False)); continue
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

def readings(line, me, lines, network, edges, kinds, tree, through=None, seen=None):
    """(road widths, {1: left fronts, -1: right fronts}, places tried); a front is (width, kind)
    through: a function that says whether the way from the street to a kerb leads through a city block, so that the kerb is that of the next street
    seen: {1: [], -1: []}, to be filled with the way from the street to each front"""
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
            if w is None: continue
            walk[s].append((w, kind))
            if seen: seen[s].append((p, (p.x - s * uy * (k + w), p.y + s * ux * (k + w))))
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

def plan_lines(blocks):
    """The outer lines of the plan's blocks. A block that two tiles share is one again."""
    edge = unary_union([b.buffer(.02) for b in blocks if not b.is_empty]).boundary
    return list(getattr(edge, 'geoms', [edge]))

def behind_plan(ways, plan, tree):
    """How many metres behind the plan's block line the fronts stand (their median; less than 0: before it), None where no line is near two of them."""
    out = []
    for p, (x, y) in ways:
        far = math.hypot(x - p.x, y - p.y); ux, uy = (x - p.x) / far, (y - p.y) / far; start = Point(p.x - 3 * ux, p.y - 3 * uy)
        ray = LineString([start, (x + 9 * ux, y + 9 * uy)]); cuts = [c for i in tree.query(ray, 'intersects') for c in [plan[i].intersection(ray)]]
        found = [far + 3 - g.distance(start) for c in cuts for g in getattr(c, 'geoms', [c])]
        if found: out.append(min(found, key=abs))
    return st.median(out) if len(out) > 1 else None

def is_yard(w, behind, across, near):
    """True where a sidewalk that ends at a building holds an open yard too, or may well do.
    behind, across: how far behind the block line the fronts stand on this side and on the other side of the street, or None
    near: the readings here and on the stretches before and after. Walls that stand no nearer than the building show that the sidewalk reaches it.
    A building a little behind the line counts only where the other side does not show that the plan is drawn off its place."""
    if behind is None: return False
    leaves = w - behind >= PLAN_WALK                                 # the line does not lie on the kerb or over the road
    if not (behind >= SET_BACK and leaves):
        if w < ROOM: return False
        if across is None: doubt = behind >= 1
        elif across >= BOTH_BACK: doubt = behind >= .5               # both sides stand back from their lines
        else: doubt = behind >= 1 and leaves and across > -BOTH_BACK
        if not doubt: return False
    walls = [f for f, k in near if k == WALL]
    return len(walls) < 2 or min(walls) < w - BEHIND

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    found = base_map(cache); edges, kinds = edges_of(found); tree = STRtree(edges); blocks = STRtree(found[OWN]); plan = plan_lines(found[PLAN]); ptree = STRtree(plan)
    cut = list(pieces(*streets(cache, BOX, GRID, blocks))); lines = [c[4] for c in cut]; network = STRtree(lines); feats, read, seen = [], {}, {}; out = {False: 0, True: 0}
    for i, (way, t, date, k, line) in enumerate(cut):
        if not len(blocks.query(line.interpolate(line.length / 2).buffer(NEAR), 'intersects')): continue
        on_foot = t['highway'] in ('pedestrian', 'steps')           # no kerbs to look for
        seen[way, k] = {1: [], -1: []}
        read[way, k] = i, *(([], {1: [], -1: []}, 0) if on_foot else readings(line, i, lines, network, edges, kinds, tree, seen=seen[way, k]))
    for (way, k), (i, road, fronts, n) in read.items():
        _, t, date, _, line = cut[i]; kind = t['highway'].removesuffix('_link')
        beside = lambda s: [f for j in (k - 1, k + 1) if (way, j) in read for f in read[way, j][2][s]]
        def walk(s):
            got = front(fronts[s], n, beside(s)); listed = f'{way}-{k}{"L" if s == 1 else "R"}' in NOT_WALKS
            if got[0] is None or not listed and not (got[2] == HOUSE and is_yard(got[0], *(behind_plan(seen[way, k][z], plan, ptree) for z in (s, -s)), [*fronts[s], *beside(s)])): return got
            out[listed] += 1; return None, None, None
        (w, m), (l, lm, lk), (r, rm, rk) = settle(road, n, ROAD_SPREAD), walk(1), walk(-1)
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
    print('left out:', out[False], 'sides with an open yard,', out[True], 'listed')
    print(len(feats), 'stretches', km(None), 'km; road', km('basemap_road_width_m'), 'km; left', km('basemap_sidewalk_left_m'), 'km; right', km('basemap_sidewalk_right_m'), 'km')

if __name__ == '__main__': main(*sys.argv[1:3])
