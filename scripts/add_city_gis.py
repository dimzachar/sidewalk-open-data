"""Add widths from the municipality's geoportal and the 2009 NTUA thesis to the dataset.

Usage : python add_city_gis.py <layers_dir> <data_dir> <out_dir>
Layers are downloaded from the portal's public download service (WFS) into <layers_dir> if missing.
Reads and rewrites <out_dir>/segments.geojson and segments.csv (run build_dataset.py first).

outline_road_width_m    distance across the municipality's digitised road outline: the carriageway, kerb to kerb,
                        parked cars included. Median of readings every 4 m. The layer carries no date.
outline_check           how it compares with the 2020 survey class: agrees (within 0.5 m of the class), differs,
                        may include sidewalks (outline as wide as the legal street), not surveyed
city_plan_street_width_m distance between the facing legal street lines: the whole street including sidewalks,
                        AS PLANNED. The street on the ground can be narrower.
thesis_2009_*           carriageway figures from the thesis, on the stretch where each cross-section was taken
"""
import csv, json, math, os, statistics as st, subprocess, sys
from collections import Counter
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import LineString, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

LAY, DATA, OUT = sys.argv[1:4]
WFS = 'https://gis.dimosagn.gr/geoserver/agnvec/wfs?service=WFS&version=1.1.0&request=GetFeature&outputFormat=application/json&srsName=EPSG:2100&typeName=agnvec:'
ROADS = ['roa_pol_odiko_diktyo_entos_oikismon', 'roa_pol_odiko_diktyo_ektos_oikismon', 'roa_pol_pezodromos']
PLAN = 'epo_lin_poleodomiki_grammi'
STEP, END, REACH, MAX_SPREAD = 4.0, 6.0, 20.0, 1.5
CLASS = {'<5.5': (0, 5.5), '5.5-7.5': (5.5, 7.5), '7.5-11': (7.5, 11), '>11': (11, 99)}
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform

def layer(name, keep=lambda p: True):
    f = os.path.join(LAY, name + '.json')
    if not os.path.exists(f): subprocess.run(['curl', '-sSf', '-m', '120', '-o', f, WFS + name], check=True)
    g = [shape(x['geometry']) for x in json.load(open(f, encoding='utf8'))['features'] if x['geometry'] and keep(x['properties'])]
    g = [x if x.is_valid else make_valid(x) for x in g]
    return g, STRtree(g)

roads = [layer(n) for n in ROADS]
roads = [g for r in roads for g in r[0]]; rtree = STRtree(roads)
# 1 = street line, 2 = street line and building line in one
lines, ltree = layer(PLAN, lambda p: str(p['kodikos_eidous_grammhs']) in ('1', '2'))

def across(line):
    outline, plan, n, d = [], [], 0, END
    while d <= line.length - END:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h: continue
        nx, ny = -(b.y - a.y) / h, (b.x - a.x) / h; n += 1
        ends = [(p.x + s * nx * REACH, p.y + s * ny * REACH) for s in (1, -1)]
        full = LineString(ends)
        got = [roads[i].intersection(full) for i in rtree.query(full, 'intersects')]
        if got:
            u = unary_union(got)
            w = [q.length for q in getattr(u, 'geoms', [u]) if q.length > 1 and q.distance(p) < 2.5]
            if w and max(w) < 30: outline.append(max(w))
        side = []
        for e in ends:
            ray = LineString([p, e]); hit = [lines[i].intersection(ray).distance(p) for i in ltree.query(ray, 'intersects')]
            side.append(min(hit) if hit else None)
        if None not in side: plan.append(sum(side))
    return outline, plan, n

def settle(v, n):             # one width only if at least half the readings exist and they agree
    if len(v) < max(2, n / 2): return None, None
    q = st.quantiles(v, n=4)
    return (round(st.median(v), 1), len(v)) if q[2] - q[0] < MAX_SPREAD else (None, None)

F = json.load(open(f'{OUT}/segments.geojson', encoding='utf8'))
thesis = {s['segment']: s for s in json.load(open(f'{DATA}/thesis_2009.json', encoding='utf8'))['sections']}
for f in F['features']:
    p = f['properties']
    outline, plan, n = across(transform(to_m, shape(f['geometry'])))
    w, k = settle(outline, n); q, _ = settle(plan, n)
    cls = p['survey_road_class_m']; chk = None
    walks = [p[f'survey_sidewalk_{s}_class_m'] for s in ('left', 'right')]
    if w is not None:
        lo, hi = CLASS.get(cls, (0, 99))
        chk = 'may include sidewalks' if q and w >= q - .6 and any(x not in (None, 'none') for x in walks) else \
              'not surveyed' if not cls else 'agrees' if lo - .5 <= w <= hi + .5 else 'differs'
    p['outline_road_width_m'], p['outline_readings'], p['outline_check'] = w, k, chk
    p['city_plan_street_width_m'] = q
    t = thesis.get(p['id'], {})
    p['thesis_2009_road_width_m'], p['thesis_2009_note'] = t.get('road_width_m'), t.get('note')
    if chk in ('agrees', 'not surveyed') and p['best_evidence'] not in ('existing', 'survey'): p['best_evidence'], p['confidence'] = 'outline', 'medium'

json.dump(F, open(f'{OUT}/segments.geojson', 'w', encoding='utf8'), ensure_ascii=False)
with open(f'{OUT}/segments.csv', 'w', newline='', encoding='utf-8-sig') as o:
    w = csv.DictWriter(o, list(F['features'][0]['properties'])); w.writeheader(); w.writerows(x['properties'] for x in F['features'])

for a in sorted({f['properties']['settlement'] for f in F['features']}):
    P = [f['properties'] for f in F['features'] if f['properties']['settlement'] == a]
    km = lambda t: round(sum(p['length_m'] for p in P if t(p)) / 1000, 1)
    print(a, 'total', km(lambda p: 1), '| outline', km(lambda p: p['outline_road_width_m']), {c: km(lambda p: p['outline_check'] == c) for c in ('agrees', 'differs', 'may include sidewalks', 'not surveyed')},
          '| plan', km(lambda p: p['city_plan_street_width_m']), '| evidence', {e: km(lambda p: p['best_evidence'] == e) for e in Counter(p['best_evidence'] for p in P)},
          '| any road width', km(lambda p: p['survey_road_class_m'] or p['existing_road_width_min_m'] or p['outline_check'] in ('agrees', 'not surveyed')), 'was', km(lambda p: p['survey_road_class_m'] or p['existing_road_width_min_m']))
