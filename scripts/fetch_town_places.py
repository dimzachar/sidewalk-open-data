"""Fetch the schools, health services and bus stops near a town's streets from OpenStreetMap, for the view "Fix first" and the search by name.

Usage : python scripts/fetch_town_places.py <town> [<town> ...]     (writes data/places/<town>.json; run it again for newer places)

It reads the town's own file, so it needs nothing else. Without data/places/<town>.json the town still has the view, which then
counts only the sidewalks and says that schools, health services and bus stops have not been looked up.

school      amenity=school or kindergarten
health      amenity=hospital, clinic or nursing_home, healthcare=hospital, clinic or centre, and homes and day centres for people who need care.
            Doctors' offices and pharmacies are left out. OpenStreetMap often maps a private practice as a clinic, so a few of those are in it.
            Add the ones of one doctor to PRACTICES in build_health.py: the site then leaves them out, and they stay in the file.
            BUILDINGS are the hospitals that are mapped only as a building.
            Music, driving and tutoring schools that are mapped as schools go in NO_SCHOOLS in near_ramps.py
bus_stop    highway=bus_stop or amenity=bus_station

Only bus stops within 150 m of a stretch with a sidewalk width are kept, and schools and health services within 150 m of any street of the town: they are looked for
by name, also where no width is known. Hospitals further away are in data/hospitals_outside.json (fetch_hospitals.py). A town without any, such as one with planned widths only, has no such view. Its schools
and health services are then for the search alone (build_places.py), so all its streets count and bus stops are left out.
A school drawn as an area keeps its outline, because the distance is to its edge.
Extracts are kept for a day in the temporary folder, so that a run that stops can go on.
"""
import datetime, json, os, subprocess, sys, tempfile, time, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely import STRtree, transform
from shapely.geometry import LineString, Point, Polygon

NEAR, TILE = 150, .0075      # metres; degrees, small enough for OpenStreetMap's limit of 50,000 points in most places
DATA = os.path.join(os.path.dirname(__file__), '..', 'data')
CARE = {'nursing_home', 'assisted_living', 'group_home', 'day_care'}
# Hospitals that OpenStreetMap maps as building=hospital and nothing more. Read on 2026-12-30. Most buildings of that kind are parts of a hospital, so each is named here.
# Left out because it has closed: the maternity clinic Λητώ in Athens (way/358370606)
BUILDINGS = {'way/345570119': 'Ιασώ, Maroussi', 'way/169470797': 'Ιασώ Παίδων, Maroussi', 'way/589685224': '404 military hospital, Larissa', 'way/574993719': 'Κυανούς Σταυρός, Thessaloniki',
             'way/1268132783': 'Κέντρο Υγείας Χανίων', 'way/1202474212': 'Κέντρο Υγείας Πύλης'}
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform

def kind(tags):
    amenity, care = tags.get('amenity'), tags.get('healthcare')
    if amenity in ('school', 'kindergarten'): return 'school'
    if amenity in ('hospital', 'clinic', 'nursing_home') or care in ('hospital', 'clinic', 'centre') or amenity == 'social_facility' and tags.get('social_facility') in CARE: return 'health'
    if tags.get('highway') == 'bus_stop' or amenity == 'bus_station': return 'bus_stop'

def judged(properties):
    """Whether a source gives this stretch a sidewalk width, or says that there is none."""
    return any('sidewalk' in k and not k.startswith('planned') and v is not None for k, v in properties.items())

def extract(cache, name, x0, y0, x1, y1):
    """The files that hold this square. OpenStreetMap refuses a square with too much in it, which is then cut in four."""
    path = f'{cache}/{name}.xml'
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 86400: return [path]
    for wait in (5, 15, 30, 0):
        code = subprocess.run(['curl', '-sS', '--compressed', '-m', '90', '-A', 'sidewalk-width-map', '-o', path + '.part', '-w', '%{http_code}',
                               f'https://api.openstreetmap.org/api/0.6/map?bbox={x0:.6f},{y0:.6f},{x1:.6f},{y1:.6f}'], capture_output=True, text=True).stdout
        if code == '200': os.replace(path + '.part', path); return [path]
        if code == '400':
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            return [f for i, q in enumerate([(x0, y0, x, y), (x, y0, x1, y), (x0, y, x, y1), (x, y, x1, y1)]) for f in extract(cache, f'{name}_{i}', *q)]
        time.sleep(wait)
    sys.exit(f'OpenStreetMap did not answer for {name}: {code}')      # half a town would push streets down the list

def read(path):
    """The places in one extract, by OpenStreetMap id: their tags and their points."""
    root = ET.parse(path).getroot()
    node = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    way = {w.get('id'): [node[n.get('ref')] for n in w.iter('nd') if n.get('ref') in node] for w in root.iter('way')}
    found = {}
    for what in ('node', 'way', 'relation'):
        for e in root.iter(what):
            tags = {t.get('k'): t.get('v') for t in e.iter('tag')}
            i = e.get('id')
            if f'{what}/{i}' in BUILDINGS: tags['healthcare'] = 'hospital'
            if not kind(tags): continue
            parts = [[node[i]]] if what == 'node' else [way[i]] if what == 'way' else [way[m.get('ref')] for m in e.iter('member') if m.get('type') == 'way' and m.get('role') != 'inner' and m.get('ref') in way]
            if any(parts): found[f'{what}/{i}'] = tags, [p for p in parts if p]
    return found

def shape_of(parts):
    parts = [[to_m(*c) for c in p] for p in parts]
    if len(parts) == 1 and len(parts[0]) == 1: return Point(parts[0][0])
    if len(parts) == 1 and len(parts[0]) > 3 and parts[0][0] == parts[0][-1]: return Polygon(parts[0]).buffer(0)
    return Polygon(LineString([c for p in parts for c in p]).convex_hull) if sum(map(len, parts)) > 2 else Point(parts[0][0])

def town_places(town, cache):
    with open(f'{DATA}/{town}.geojson', encoding='utf8') as f: streets = json.load(f)['features']
    walked = [x for x in streets if judged(x['properties'])]; lines, every = ([x['geometry']['coordinates'] for x in l] for l in (walked or streets, streets))
    squares = {(int((x + dx) / TILE), int((y + dy) / TILE)) for l in every for x, y in l for dx in (-.0018, .0018) for dy in (-.0014, .0014)}      # 150 m and a little more
    with ThreadPoolExecutor(2) as pool: files = [f for got in pool.map(lambda s: extract(cache, f'{s[0]}_{s[1]}', s[0] * TILE, s[1] * TILE, (s[0] + 1) * TILE, (s[1] + 1) * TILE), sorted(squares)) for f in got]
    found = {}
    for f in files: found.update(read(f))
    near, near_any = (STRtree([transform(LineString(l), to_m, interleaved=False) for l in some]) for some in (lines, every)); out = []
    for i, (tags, parts) in sorted(found.items()):
        if not walked and kind(tags) == 'bus_stop': continue
        g = shape_of(parts)
        if g.is_empty or not len((near if kind(tags) == 'bus_stop' else near_any).query(g, 'dwithin', NEAR)): continue
        p = {'kind': kind(tags), 'name': tags.get('name'), 'osm': i, 'xy': [round(v, 6) for v in to_ll(*g.representative_point().coords[0])]}
        if g.geom_type == 'Polygon': p['outline'] = [[round(v, 5) for v in to_ll(*c)] for c in g.simplify(3).exterior.coords]
        out.append(p)
    return out

if __name__ == '__main__':
    cache = os.path.join(tempfile.gettempdir(), 'osm-extracts'); os.makedirs(cache, exist_ok=True); os.makedirs(f'{DATA}/places', exist_ok=True)
    for town in sys.argv[1:]:
        places = town_places(town, cache)
        with open(f'{DATA}/places/{town}.json', 'w', encoding='utf8') as f:
            f.write('{"read_on": "%s", "places": [\n' % datetime.date.today() + ',\n'.join(json.dumps(p, ensure_ascii=False) for p in places) + '\n]}\n')
        print(town, {k: sum(p['kind'] == k for p in places) for k in ('school', 'health', 'bus_stop')})
