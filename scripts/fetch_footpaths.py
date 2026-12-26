"""Collect the footpaths of OpenStreetMap that join the mapped streets, for the walking routes only.
Usage : python fetch_footpaths.py <data_dir>
Reads <data_dir>/segments.geojson and writes <data_dir>/footpaths.geojson, one record per OpenStreetMap way.

kind      path (footway or path), steps or pedestrian. Ways already in segments.geojson are not repeated.
Left out: sidewalks and crossings drawn as separate lines, since they belong to a street and its own sources;
          ways closed to the public or for customers only; squares drawn as an area; anything that no mapped street leads to.
A footpath has no width here and says nothing about a sidewalk, so it never enters segments.csv.
"""
import json, math, sys, urllib.request, xml.etree.ElementTree as ET
from collections import Counter

DATA = sys.argv[1]
AREAS = {'agios-nikolaos': (25.696, 35.174, 25.7245, 35.2085), 'elounda': (25.710, 35.2525, 25.7335, 35.270)}
OSM = 'https://api.openstreetmap.org/api/0.6/map?bbox='
KIND = {'footway': 'path', 'path': 'path', 'steps': 'steps', 'pedestrian': 'pedestrian'}
CLOSED = {'private', 'no', 'customers', 'permit', 'delivery'}
JOIN = 1                       # metres between an OpenStreetMap point and the same point of the dataset, which is rounded

def apart(a, b): return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(35.22)), (a[1] - b[1]) * 110950)

S = json.load(open(f'{DATA}/segments.geojson', encoding='utf8'))['features']
have = {f['properties']['osm_way'] for f in S}
out, missed = [], 0
for town, box in AREAS.items():
    root = ET.fromstring(urllib.request.urlopen(OSM + ','.join(map(str, box)), timeout=120).read())
    where = {n.get('id'): (round(float(n.get('lon')), 6), round(float(n.get('lat')), 6)) for n in root.iter('node')}
    ways = [(w, {t.get('k'): t.get('v') for t in w.iter('tag')}, [n.get('ref') for n in w.iter('nd')]) for w in root.iter('way')]
    drawn = {tuple(c) for f in S if f['properties']['settlement'] == town for c in f['geometry']['coordinates']}
    joined = {}                # OpenStreetMap point of a mapped street -> the same point as the dataset has it
    for w, t, nd in ways:
        if w.get('id') not in have: continue
        for n in nd:
            c = min(drawn, key=lambda c: abs(c[0] - where[n][0]) + abs(c[1] - where[n][1])) if n in where and n not in joined else None
            if c and apart(c, where[n]) < JOIN: joined[n] = c
    paths = []
    for w, t, nd in ways:
        if t.get('highway') not in KIND or w.get('id') in have or t.get('footway') in ('sidewalk', 'crossing') or t.get('area') == 'yes': continue
        if t.get('foot', t.get('access')) in CLOSED or t.get('indoor') == 'yes' or not all(n in where for n in nd): continue
        paths.append((w, t, nd))
    reached, kept = set(joined), []
    while more := [p for p in paths if p not in kept and reached & set(p[2])]:
        kept += more; reached |= {n for p in more for n in p[2]}
    missed += len(paths) - len(kept)
    for w, t, nd in kept:
        xy = [joined.get(n, where[n]) for n in nd]
        out.append(dict(type='Feature', properties=dict(id=f"way/{w.get('id')}", settlement=town, kind=KIND[t['highway']], name=t.get('name'), surface=t.get('surface'),
                                                        source='osm', date=w.get('timestamp')[:10]), geometry=dict(type='LineString', coordinates=xy)))

out.sort(key=lambda f: f['properties']['id'])
with open(f'{DATA}/footpaths.geojson', 'w', encoding='utf8') as f:
    f.write('{"type": "FeatureCollection", "features": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in out) + '\n]}\n')
print(Counter((f['properties']['settlement'], f['properties']['kind']) for f in out), 'not joined to a mapped street:', missed)
