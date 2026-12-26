"""Add the "where to fix first" columns: sidewalk need, and the reasons a stretch matters.

Usage : python add_priority.py <layers_dir> <osm_places.json> <out_dir>     (run after add_city_gis.py)

need_level  from the BETTER of the two sides, since a pedestrian needs at least one:
            3 no sidewalk on either side, 2 under 1.0 m, 1 1.0-1.5 m, 0 at least 1.5 m on one side
            blank when a side is unknown and the known side is under 1.5 m, or for pedestrian streets and steps
need_state  ranked, unknown or not applicable
near_*      straight-line distance of at most 150 m from the stretch, not walking distance
A wide class is total width. It never means that the street has 1.50 m of clear passage.
"""
import csv, json, os, sys, urllib.request
from pyproj import Transformer
from shapely.geometry import Point, shape
from shapely.ops import transform
LAY, OSM, OUT = sys.argv[1:4]
NEAR = 150
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform
ORDER = ['none', '<1.0', '1.0-1.5', '1.5-2.1', '2.1-3.0', '>3.0']

WFS = ('https://gis.dimosagn.gr/geoserver/agnvec/wfs?service=WFS&version=1.1.0&request=GetFeature'
       '&outputFormat=application/json&srsName=EPSG:2100&typeName=agnvec:')
def city(name, field):
    r, path = [], os.path.join(LAY, name + '.json')
    if not os.path.exists(path): urllib.request.urlretrieve(WFS + name, path)
    for f in json.load(open(os.path.join(LAY, name + '.json'), encoding='utf8'))['features']:
        g = shape(f['geometry']); r.append((Point(g.centroid.x, g.centroid.y), f['properties'][field], 'municipality'))
    return r
osm = [(Point(to_m(p['lon'], p['lat'])), p) for p in json.load(open(OSM, encoding='utf8'))]
def plus(base, keep, label, gap):       # add OpenStreetMap places the municipal list does not already have nearby
    return base + [(g, p.get('name') or label, 'OpenStreetMap') for g, p in osm if keep(p) and all(g.distance(b[0]) > gap for b in base)]
places = {
    'school': plus(city('edu_poi_scholikes_monades', 'scholeio'), lambda p: p['amenity'] in ('school', 'kindergarten'), 'School or kindergarten', 100),
    'health': plus(city('cprot_las_choroi_parochis_ygeias', 'name_gr'), lambda p: p['amenity'] in ('hospital', 'clinic', 'social_facility'), 'Health or care service', 30),
    'bus_stop': [(g, p.get('name') or 'Bus stop', 'OpenStreetMap') for g, p in osm if p['highway'] == 'bus_stop' or p['amenity'] == 'bus_station']}

def klass(w): return 'none' if w == 0 else '<1.0' if w < 1 else '1.0-1.5' if w < 1.5 else '1.5-2.1' if w <= 2.1 else '2.1-3.0' if w <= 3 else '>3.0'
F = json.load(open(f'{OUT}/segments.geojson', encoding='utf8'))
used = set()
for f in F['features']:
    p, g = f['properties'], transform(to_m, shape(f['geometry']))
    sides = []
    for s in ('left', 'right'):             # the newer exact study wins over the survey range; its narrowest figure counts
        e = p[f'existing_sidewalk_{s}_min_m']
        sides.append(klass(e) if e is not None else p[f'survey_sidewalk_{s}_class_m'])
    known = [ORDER.index(x) for x in sides if x]
    if p['road_class'] in ('steps', 'pedestrian') or p['survey_pedestrian_street']: state, need = 'not applicable', None
    elif known and max(known) >= 3: state, need = 'ranked', 0
    elif len(known) == 2: state, need = 'ranked', 3 - max(known)
    else: state, need = 'unknown', None
    p['need_state'], p['need_level'] = state, need
    p['main_road'] = p['road_class'] in ('primary', 'secondary', 'tertiary')
    for k, L in places.items():
        d, i = min((q[0].distance(g), i) for i, q in enumerate(L))
        used.update((k, j) for j, q in enumerate(L) if q[0].distance(g) <= NEAR)
        p[f'near_{k}'], p[f'near_{k}_m'] = (L[i][1], round(d)) if d <= NEAR else (None, None)
json.dump(F, open(f'{OUT}/segments.geojson', 'w', encoding='utf8'), ensure_ascii=False)
with open(f'{OUT}/segments.csv', 'w', newline='', encoding='utf-8-sig') as o:
    w = csv.DictWriter(o, list(F['features'][0]['properties'])); w.writeheader(); w.writerows(x['properties'] for x in F['features'])
json.dump([dict(kind=k, name=places[k][i][1], source=places[k][i][2], xy=[round(v, 6) for v in to_ll(places[k][i][0].x, places[k][i][0].y)]) for k, i in sorted(used)],
          open(f'{OUT}/places.json', 'w', encoding='utf8'), ensure_ascii=False, indent=0)
P = [f['properties'] for f in F['features']]
for a in ('agios-nikolaos', 'elounda'):
    km = lambda t: round(sum(p['length_m'] for p in P if p['settlement'] == a and t(p)) / 1000, 1)
    print(a, {s: km(lambda p: p['need_state'] == s) for s in ('ranked', 'unknown', 'not applicable')}, 'need', {n: km(lambda p: p['need_level'] == n) for n in (3, 2, 1, 0)}, 'near', {k: km(lambda p: p[f'near_{k}']) for k in places})
print({k: len(v) for k, v in places.items()}, len(used))
