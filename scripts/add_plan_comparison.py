"""Compare the planned width of the whole street with the street today.

Usage : python add_plan_comparison.py <layers_dir> <out_dir>     (run after add_city_gis.py)

Planned: city_plan_street_width_m, between the legal street lines, sidewalks included.
Today  : road + both sidewalks, as a range, from the first of these that covers the stretch:
         study    the exact 2021 study
         outline  the municipal road outline, give or take 0.5 m, plus the 2020 survey's sidewalk ranges
         survey   the 2020 survey's road range plus its sidewalk ranges

plan_state  narrower   even the widest reading of today is below the plan
            wider      even the narrowest reading of today is above it
            overlap    the plan falls inside today's range, so no difference can be shown
            unknown    a part of today's width is missing, or two sources disagree on the road
            unclear    legal lines exist, but do not frame this stretch clearly (junction, square, divided street, road off its line)
            pedestrian pedestrian streets and steps, where road plus sidewalks does not describe the street
            blank      no planned width
plan_gap_*  planned minus today. A blank end of a range is open, such as "over 11 m".
A gap says nothing about why: a plan may not be carried out yet.
"""
import csv, json, math, os, statistics as st, subprocess, sys
from collections import Counter
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import LineString, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

WFS = 'https://gis.dimosagn.gr/geoserver/agnvec/wfs?service=WFS&version=1.1.0&request=GetFeature&outputFormat=application/json&srsName=EPSG:2100&typeName=agnvec:'
ROADS = ['roa_pol_odiko_diktyo_entos_oikismon', 'roa_pol_odiko_diktyo_ektos_oikismon', 'roa_pol_pezodromos']
STEP, END, REACH, MARGIN, FEWEST = 4.0, 6.0, 20.0, 0.5, 3
PARALLEL, OUTSIDE, MAX_SPREAD = 20, 1.0, 1.5      # degrees, metres, metres
ROAD = {'<5.5': (None, 5.5), '5.5-7.5': (5.5, 7.5), '7.5-11': (7.5, 11), '>11': (11, None)}
WALK = {'none': (0, 0), '<1.0': (0, 1), '1.0-1.5': (1, 1.5), '1.5-2.1': (1.5, 2.1), '2.1-3.0': (2.1, 3), '>3.0': (3, None)}
COLUMNS = ['plan_state', 'plan_readings', 'today_basis', 'today_street_width_min_m', 'today_street_width_max_m', 'plan_gap_min_m', 'plan_gap_max_m']

def today(p):
    """(basis, min, max) of road plus both sidewalks, or None."""
    study = [(p[f'existing_{k}_min_m'], p[f'existing_{k}_max_m']) for k in ('road_width', 'sidewalk_left', 'sidewalk_right')]
    walks = [WALK.get(p[f'survey_sidewalk_{s}_class_m']) for s in ('left', 'right')]
    if all(a is not None for a, _ in study): basis, parts = 'study', study
    elif p['outline_check'] in ('agrees', 'not surveyed'):
        w = p['outline_road_width_m']; basis, parts = 'outline', [(w - MARGIN, w + MARGIN), *walks]
    elif p['outline_check'] is None: basis, parts = 'survey', [ROAD.get(p['survey_road_class_m']), *walks]
    else: return None                                       # outline and survey disagree on the road
    if None in parts: return None
    ends = [None if any(x[i] is None for x in parts) else round(sum(x[i] for x in parts), 2) for i in (0, 1)]
    return basis, *ends

def compare(p, readings):
    """Values for COLUMNS. `readings` is the number of clear readings of the legal lines, None if they do not settle on the planned width."""
    plan, none = p['city_plan_street_width_m'], [None] * 4
    if plan is None: return [None, None, None, *none]
    if p['road_class'] in ('steps', 'pedestrian') or p['survey_pedestrian_street']: return ['pedestrian', None, None, *none]
    if readings is None: return ['unclear', None, None, *none]
    t = today(p)
    if not t: return ['unknown', readings, None, *none]
    basis, lo, hi = t
    least, most = (None if x is None else round(plan - x, 2) for x in (hi, lo))
    state = 'narrower' if least is not None and least > 0 else 'wider' if most is not None and most < 0 else 'overlap'
    return [state, readings, basis, lo, hi, least, most]

def layer(folder, name, keep=lambda p: True):
    f = os.path.join(folder, name + '.json')
    if not os.path.exists(f): subprocess.run(['curl', '-sSf', '-m', '120', '-o', f, WFS + name], check=True)
    g = [shape(x['geometry']) for x in json.load(open(f, encoding='utf8'))['features'] if x['geometry'] and keep(x['properties'])]
    return [x if x.is_valid else make_valid(x) for x in g]

def main(folder, out):
    to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
    # 1 = street line, 2 = street line and building line in one
    drawn = [part for g in layer(folder, 'epo_lin_poleodomiki_grammi', lambda p: str(p['kodikos_eidous_grammhs']) in ('1', '2')) for part in getattr(g, 'geoms', [g])]
    pieces = [LineString(c) for part in drawn for c in zip(part.coords, part.coords[1:]) if c[0] != c[1]]; legal = STRtree(pieces)
    roads = [g for n in ROADS for g in layer(folder, n)]; outlines = STRtree(roads)
    F = json.load(open(f'{out}/segments.geojson', encoding='utf8'))
    streets = [transform(to_m, shape(f['geometry'])) for f in F['features']]; network = STRtree(streets)

    def clear_readings(me):
        """Whole-street widths where parallel legal lines stand on both sides, with this road, and no other street, between them."""
        line, good, n, d = streets[me], [], 0, END
        while d <= line.length - END:
            p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP; n += 1
            h = math.hypot(b.x - a.x, b.y - a.y)
            if not h: continue
            ux, uy = (b.x - a.x) / h, (b.y - a.y) / h; reach = []
            for s in (1, -1):
                ray = LineString([p, (p.x - s * uy * REACH, p.y + s * ux * REACH)])
                hits = [(pieces[i].intersection(ray).distance(p), i) for i in legal.query(ray, 'intersects')]
                if not hits: break
                w, i = min(hits); (x1, y1), (x2, y2) = pieces[i].coords
                if abs((x2 - x1) * ux + (y2 - y1) * uy) / pieces[i].length < math.cos(math.radians(PARALLEL)): break
                reach.append(w)
            if len(reach) < 2: continue
            L, R = reach
            at = lambda v: (p.x - v * uy, p.y + v * ux)
            if any(i != me and streets[i].distance(p) > .5 for i in network.query(LineString([at(L), at(-R)]), 'intersects')): continue
            full = LineString([at(REACH), at(-REACH)])
            road = unary_union([roads[i].intersection(full) for i in outlines.query(full, 'intersects')])
            road = [q for q in getattr(road, 'geoms', [road]) if q.length > 1]
            if road:
                road = [q for q in road if q.distance(p) < 2.5]
                if not road: continue                       # the road runs somewhere else
                side = [(x - p.x) * -uy + (y - p.y) * ux for x, y in max(road, key=lambda q: q.length).coords]
                if max(side) > L + OUTSIDE or min(side) < -R - OUTSIDE: continue
            good.append(L + R)
        return good, n

    for i, f in enumerate(F['features']):
        p, readings = f['properties'], None
        if p['city_plan_street_width_m'] is not None:
            v, n = clear_readings(i)
            if len(v) >= max(FEWEST, n / 2):
                q = st.quantiles(v, n=4)
                if q[2] - q[0] < MAX_SPREAD and abs(st.median(v) - p['city_plan_street_width_m']) <= .5: readings = len(v)
        p.update(zip(COLUMNS, compare(p, readings)))
    json.dump(F, open(f'{out}/segments.geojson', 'w', encoding='utf8'), ensure_ascii=False)
    with open(f'{out}/segments.csv', 'w', newline='', encoding='utf-8-sig') as o:
        w = csv.DictWriter(o, list(F['features'][0]['properties'])); w.writeheader(); w.writerows(x['properties'] for x in F['features'])
    km = Counter()
    for f in F['features']: km[f['properties']['plan_state'], f['properties']['today_basis']] += f['properties']['length_m'] / 1000
    for k, v in sorted(km.items(), key=str): print(*k, round(v, 1), 'km')

if __name__ == '__main__': main(*sys.argv[1:3])
