"""Collect steps, crossings and kerbs from OpenStreetMap and the guide path for blind people from the municipality's geoportal.
Usage : python fetch_access.py <data_dir>
Reads <data_dir>/segments.geojson to keep only what is near a mapped street, and writes <data_dir>/access.geojson.

Only what a source records is written. A street with nothing here is unknown: nobody has mapped every ramp or crossing.
kind      steps, crossing, kerb or guide_path
markings  marked, unmarked, or blank when the tags are missing or contradict each other
kerb      lowered, flush, raised, or none (OpenStreetMap: kerb=no, there is no kerb)
stretches ids of the mapped stretches it lies on, for the street card
Slope is left out: OpenStreetMap gives a percentage on three paths only, and neither source has heights for the towns.
"""
import json, sys, urllib.request, xml.etree.ElementTree as ET
from collections import Counter
from pyproj import Transformer
from shapely import transform
from shapely.geometry import LineString, MultiLineString, Point, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

DATA = sys.argv[1]
AREAS = {'agios-nikolaos': (25.696, 35.174, 25.7245, 35.2085), 'elounda': (25.710, 35.2525, 25.7335, 35.270)}
OSM = 'https://api.openstreetmap.org/api/0.6/map?bbox='
GUIDE = 'ugs_lin_diadromi_tyflon'
GUIDE_DATE = '2019-12-20'      # date of the dataset in the geoportal's own metadata record
WFS = 'https://gis.dimosagn.gr/geoserver/agnvec/wfs?service=WFS&version=1.1.0&request=GetFeature&outputFormat=application/json&srsName=EPSG:2100&typeName=agnvec:'
NEAR_TOWN = 60                 # metres from a mapped street
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
to_deg = Transformer.from_crs(2100, 4326, always_xy=True).transform
get = lambda u: urllib.request.urlopen(u, timeout=120).read()

S = json.load(open(f'{DATA}/segments.geojson', encoding='utf8'))['features']
ids = [f['properties']['id'] for f in S]; town = [f['properties']['settlement'] for f in S]
streets = [transform(shape(f['geometry']), to_m, interleaved=False) for f in S]; tree = STRtree(streets)

def on(g):
    """Stretches a thing lies on: within 8 m of a point, or beside at least 5 m (or half) of a line."""
    if g.geom_type == 'Point': hit = [i for i in tree.query(g.buffer(8)) if streets[i].distance(g) <= 8]
    else:
        reach = 4 if g.geom_type == 'LineString' else 10          # steps are the street itself, the guide path is on its sidewalk
        z = g.buffer(reach); hit = [i for i in tree.query(z) if streets[i].intersection(z).length >= min(5 if reach == 4 else 10, streets[i].length / 2)]
    return sorted(hit, key=lambda i: (streets[i].distance(g), ids[i]))

out = []
def add(kind, source, ref, g, date, **more):
    n = tree.nearest(g)
    if streets[n].distance(g) > NEAR_TOWN: return
    d = transform(g, lambda x, y: [v.round(6) for v in to_deg(x, y)], interleaved=False)
    p = dict(id=f'{kind}-{ref}', kind=kind, settlement=town[n], source=source, source_id=ref, date=date, name=None, markings=None, kerb=None,
             step_count=None, handrail=None, ramp=None, stretches=[ids[i] for i in on(g)])
    p.update(more); out.append(dict(type='Feature', properties=p, geometry=mapping(d)))

def markings(*tags):
    said = set()
    for t in tags:
        said |= {{'marked': 'marked', 'uncontrolled': 'marked', 'zebra': 'marked', 'traffic_signals': 'marked', 'unmarked': 'unmarked'}.get(t.get('crossing'))}
        m = t.get('crossing:markings'); said |= {m and ('unmarked' if m == 'no' else 'marked')}
    said.discard(None)
    return said.pop() if len(said) == 1 else None

seen = set()
for box in AREAS.values():
    root = ET.fromstring(get(OSM + ','.join(map(str, box))))
    tags = {(e.tag, e.get('id')): {t.get('k'): t.get('v') for t in e.iter('tag')} for e in root}
    node = {n.get('id'): Point(to_m(float(n.get('lon')), float(n.get('lat')))) for n in root.iter('node')}
    day = {(e.tag, e.get('id')): (e.get('timestamp') or '')[:10] for e in root}
    ways = [(w.get('id'), [n.get('ref') for n in w.iter('nd')]) for w in root.iter('way')]
    cross = {}                                                     # crossing node -> tags of the footway drawn across there
    for i, nd in ways:
        t = tags['way', i]
        if ('way', i) in seen or not all(n in node for n in nd): continue
        if t.get('highway') == 'steps':
            count = t.get('step_count', '')
            add('steps', 'osm', f'way/{i}', LineString([node[n] for n in nd]), day['way', i], name=t.get('name'), step_count=int(count) or None if count.isdigit() else None,
                handrail=t.get('handrail') if t.get('handrail') in ('yes', 'no', 'partial') else None,
                ramp=t.get('ramp') if t.get('ramp') in ('yes', 'no') else None)
        elif t.get('footway') == 'crossing':
            at = [n for n in nd if tags['node', n].get('highway') == 'crossing']
            for n in at: cross.setdefault(n, []).append(t)
            if not at: add('crossing', 'osm', f'way/{i}', LineString([node[n] for n in nd]).interpolate(.5, normalized=True), day['way', i], markings=markings(t))
        else: continue
        seen.add(('way', i))
    for i, g in node.items():
        t = tags['node', i]
        if ('node', i) in seen: continue
        seen.add(('node', i))
        if t.get('highway') == 'crossing': add('crossing', 'osm', f'node/{i}', g, day['node', i], markings=markings(t, *cross.get(i, [])))
        k = {'lowered': 'lowered', 'flush': 'flush', 'raised': 'raised', 'no': 'none'}.get(t.get('kerb'))
        if k: add('kerb', 'osm', f'node/{i}', g, day['node', i], kerb=k)

# the municipality draws the two edges of the paving strip in many short pieces: keep pieces that touch as one path
lines = [l for f in json.loads(get(WFS + GUIDE))['features'] for l in shape(f['geometry']).geoms if l.length > .05]
zones = unary_union([l.buffer(1) for l in lines])
for n, z in enumerate(sorted(zones.geoms, key=lambda z: (round(z.centroid.x), round(z.centroid.y))), 1):
    add('guide_path', 'municipality', f'{GUIDE}/{n}', MultiLineString([l for l in lines if z.intersects(l)]), GUIDE_DATE)

out.sort(key=lambda f: f['properties']['id'])
with open(f'{DATA}/access.geojson', 'w', encoding='utf8') as f:
    f.write('{"type": "FeatureCollection", "features": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in out) + '\n]}\n')
for a in AREAS: print(a, Counter((p['kind'], p['markings'] or p['kerb'] or p['ramp'] and 'ramp ' + p['ramp']) for p in (x['properties'] for x in out) if p['settlement'] == a))
print('on no mapped stretch:', Counter(x['properties']['kind'] for x in out if not x['properties']['stretches']))
