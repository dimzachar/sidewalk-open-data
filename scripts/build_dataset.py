"""Build the Agios Nikolaos street-width dataset.

Input : Overture Maps extracts, <extract_dir>/<settlement>/seg.parquet and bld.parquet; published_widths.json;
        mobility_plan_2020.geojson (from extract_study.py); osm_tags.json (raw tags by way id).
Output: segments.geojson, segments.csv
Usage : python build_dataset.py <extract_dir> <data_dir> <out_dir>

Every width keeps its own status:
  survey    width class read from the municipality's mobility plan drawings, April 2020
  existing  measured or described as the current state in a published study
  planned   proposed in a study or tender
  osm       width tag typed in by an OpenStreetMap contributor, method not recorded
  estimated gap between facing building footprints. It is NOT a street width: it also
            contains the sidewalks, front yards and any footprint error.
"""
import warnings; warnings.filterwarnings("ignore", category=DeprecationWarning)
import csv, json, math, os, statistics as st, sys
from collections import Counter, defaultdict
import duckdb
from pyproj import Transformer
from shapely import wkb
from shapely.geometry import LineString, mapping
from shapely.ops import substring, transform
from shapely.strtree import STRtree

SRC, DATA, OUT = sys.argv[1:4]
AREAS = {'agios-nikolaos': (25.698, 35.176, 25.728, 35.2065),   # the two settlements the survey maps in detail,
         'elounda': (25.712, 35.2545, 25.7315, 35.268)}         # not the whole municipality
SKIP = {'motorway', 'trunk', 'track', 'path', 'cycleway', 'unknown', 'footway'}
SKIP_SUB = {'driveway', 'parking_aisle', 'link', 'crosswalk', 'sidewalk'}
STEP, REACH, END = 4.0, 20.0, 6.0                 # transect spacing, max distance per side, junction margin (m)
MIN_BOTH, MIN_SHARE = 4, 0.35                     # transects with a building on both sides needed for an estimate

to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform    # Greek Grid
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform
db = duckdb.connect()

def rows(name, cols):
    p = os.path.join(SRC, AREA, name + '.parquet')
    return db.execute(f"select {cols} from read_parquet(?) where bbox.xmin<? and bbox.xmax>? and bbox.ymin<? and bbox.ymax>?",
                      [p, BBOX[2], BBOX[0], BBOX[3], BBOX[1]]).fetchall()

def at(rules, a, b):
    m = (a + b) / 2
    for x in rules or []:
        lo, hi = x['between'] or (0, 1)
        if lo <= m <= hi: return x['value']

def oneway(ar):
    for a in ar or []:
        w = a['when'] or {}
        if a['access_type'] == 'denied' and w.get('heading') and not w.get('mode') and not w.get('using') and not a['between']:
            return {'backward': 'forward', 'forward': 'backward'}[w['heading']]

def frontage(line):
    L, gaps, n, d = line.length, [], 0, END
    while d <= L - END:
        p, q, r = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(L, d + 1))
        dx, dy = r.x - q.x, r.y - q.y
        h = math.hypot(dx, dy); d += STEP
        if not h: continue
        n += 1; side = []
        for s in (1, -1):
            ray = LineString([p, (p.x - s * dy / h * REACH, p.y + s * dx / h * REACH)])
            hit = [ray.intersection(blds[i]).distance(p) for i in btree.query(ray, 'intersects')]
            side.append(min(hit) if hit else None)
        if None not in side and min(side) > 0.2: gaps.append(sum(side))
    return gaps, n

def heading(l, d):
    a, b = l.interpolate(max(0, d - 2)), l.interpolate(min(l.length, d + 2))
    return math.atan2(b.y - a.y, b.x - a.x)

def parallel(l, pt, h):
    t = abs((heading(l, l.project(pt)) - h + math.pi / 2) % math.pi - math.pi / 2)
    return t < math.radians(25)

def load(layer):
    ls = [(transform(to_m, LineString(f['geometry']['coordinates'])), f['properties']['width_class_m'])
          for f in json.load(open(f'{DATA}/mobility_plan_2020.geojson'))['features'] if f['properties']['layer'] == layer]
    return ls, STRtree([l for l, _ in ls])

ROADS, WALKS = load('carriageway'), load('sidewalk')
PLAN = [l for l, _ in ROADS[0]]
NEAR, SIDE = 9.0, 10.0        # search distance (m) for the plan's street line, and each way for its sidewalk lines

def modal(v, n):              # accept a class only if most of the stretch agrees
    k, c = Counter(v).most_common(1)[0] if v else (None, 0)
    return k if c >= 2 and c / n >= .6 else None

def across(p, h, side, lines, tree, far=25.0):
    """The lines that run the same way beside p, on its left (1) or right (-1), nearest first: [(metres, number)]"""
    ray, out = LineString([p, (p.x - math.sin(h) * side * far, p.y + math.cos(h) * side * far)]), []
    for i in tree.query(ray, 'intersects'):
        x = ray.intersection(lines[i])
        if x.geom_type == 'Point' and x.distance(p) > 3 and parallel(lines[i], x, h): out.append((x.distance(p), i))
    return sorted(out)

def pair(p, h, twin=0):
    """Sidewalk classes (left, right) at p. The plan draws the two sides as a pair 6 m apart, 3 m either side of its
    own street line, which can sit a few metres off the OpenStreetMap line. So read the pair, not the nearest line.
    twin: the side, 1 or -1, on which the other carriageway of a divided road lies. When the plan has it on the other side, the nearest
    line is that of the other carriageway, and the sidewalk read there would be across the whole road."""
    near = [(l.distance(p), i) for i in ROADS[1].query(p.buffer(NEAR)) for l in [ROADS[0][i][0]] if parallel(l, p, h) and l.distance(p) <= NEAR]
    c = p if not near else (lambda l: l.interpolate(l.project(p)))(ROADS[0][min(near)[1]][0])
    if near and twin and not across(c, h, twin, PLAN, ROADS[1]) and (own := across(c, h, -twin, PLAN, ROADS[1])):
        near = [own[0]]; c = PLAN[own[0][1]].interpolate(PLAN[own[0][1]].project(c))
    nx, ny = -math.sin(h), math.cos(h)                       # unit vector to the left
    ray = LineString([(c.x - nx * SIDE, c.y - ny * SIDE), (c.x + nx * SIDE, c.y + ny * SIDE)])
    hit = []
    for i in WALKS[1].query(ray, 'intersects'):
        l, k = WALKS[0][i]
        x = ray.intersection(l)
        for q in getattr(x, 'geoms', [x]):
            if q.geom_type == 'Point' and parallel(l, q, h): hit.append(((q.x - c.x) * nx + (q.y - c.y) * ny, k))
    road = ROADS[0][min(near)[1]][1] if near else None
    two = [(abs(a + b) / 2, ka, kb, a, b) for a, ka in hit for b, kb in hit if 5 <= a - b <= 7]
    one = lambda s: min(((abs(abs(o) - 3), k) for o, k in hit if o * s > 0 and 1.5 <= abs(o) <= 4.5), default=(0, None))[1]
    walk = [k for o, k in hit if abs(o) < 1.5 and k == 'pedestrian street']
    if two and min(two)[0] <= 6:
        off, *both, a, b = min(two); here = (p.x - c.x) * nx + (p.y - c.y) * ny
        # a pair that has neither line of the street in it belongs to the next street, when the lines in the right place say something else
        if off <= 4 or b < here < a or not walk and all(one(s) in (None, k) for s, k in zip((1, -1), both)): return road, *both
    return (road, *walk * 2) if walk else (road, one(1), one(-1))

def survey(line, twin=0):
    ds = [x * 4.0 + 4 for x in range(int(max(0, line.length - 4) // 4))] or [line.length / 3, line.length * 2 / 3]
    got = [pair(line.interpolate(d), heading(line, d), twin) for d in ds]
    r, a, b = (modal([g[k] for g in got if g[k]], len(got)) for k in range(3))
    return (r, a, b) if r or a or b else (None, None, None)

# read from the street line of the parking lane beside it, looked at by eye: its sidewalk lies on the other side, and is left blank
MISREAD = {'27385ab2-0000': 'left'}
WALK = {'left': 'survey_sidewalk_left_class_m', 'right': 'survey_sidewalk_right_class_m'}

def twins(props, lines):
    """For each stretch of a divided road, the side on which the carriageway of the other direction lies: {number: 1 left, -1 right}"""
    tree, out = STRtree(lines), {}
    for j, (p, l) in enumerate(zip(props, lines)):
        if not p['oneway'] or l.length < 20: continue
        for side in (1, -1):
            seen = 0
            for d in (.15, .25, .35, .45, .55, .65, .75, .85):
                c, h = l.interpolate(d, normalized=True), heading(l, d * l.length)
                seen += any(k != j and props[k]['oneway'] and props[k]['road_class'] == p['road_class'] and math.cos(heading(lines[k], lines[k].project(c)) - h) < 0
                            for _, k in across(c, h, side, lines, tree))
            if seen >= 5: out[j] = side; break
    return out

def own_side(props, lines):
    """Read the sidewalks of divided roads again, now that the place of the other carriageway is known. Gives the ids that changed."""
    changed = []
    for j, twin in twins(props, lines).items():
        p, plain = props[j], lambda v: None if v == 'pedestrian street' else v
        if survey(lines[j], twin) == survey(lines[j]): continue
        _, left, right = survey(lines[j], twin); p[WALK['left']], p[WALK['right']] = plain(left), plain(right); changed.append(p['id'])
    for p in props:
        if p['id'] in MISREAD: p[WALK[MISREAD[p['id']]]] = None; changed.append(p['id'])
    return changed

COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west']
def compass(line, s):         # which side of the street "left" (1) or "right" (-1) is
    a, b = line.coords[0], line.coords[-1]
    brg = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) - 90 * s
    return COMPASS[round(brg / 45) % 8]

tags = json.load(open(f'{DATA}/osm_tags.json', encoding='utf8'))
pub = json.load(open(f'{DATA}/published_widths.json', encoding='utf8'))
bypart = defaultdict(list)
for w in pub['widths']:
    for s in w.get('segments', []): bypart[s].append(w)

feats = []
for AREA, BBOX in AREAS.items():
    blds = [transform(to_m, wkb.loads(bytes(g))) for g, in rows('bld', 'geometry::BLOB')]
    btree = STRtree(blds)
    segs = []
    for r in rows('seg', 'id,names.primary,class,subclass,connectors,width_rules,road_surface,access_restrictions,sources,geometry::BLOB,subtype'):
        if r[10] != 'road' or r[2] in SKIP or r[3] in SKIP_SUB: continue
        if r[2] == 'service' and not r[1]: continue
        segs.append(r)

    deg = Counter()
    for r in segs:
        for c in r[4]: deg[c['connector_id']] += 1 if c['at'] in (0, 1) else 2

    for sid, name, cls, sub, conns, wr, surf, ar, src, g, _ in segs:
        line = transform(to_m, wkb.loads(bytes(g)))
        cuts = sorted({0.0, 1.0} | {c['at'] for c in conns if deg[c['connector_id']] > 2})
        # long stretches change width along the way, so cut them into pieces of at most 60 m
        cuts = [a + (b - a) * i / n for a, b in zip(cuts, cuts[1:]) for n in [math.ceil((b - a) * line.length / 60)] for i in range(n)] + [1.0]
        for a, b in zip(cuts, cuts[1:]):
            part = substring(line, a, b, normalized=True)
            mid = to_ll(*part.interpolate(.5, True).coords[0])
            if part.length < 3 or not (BBOX[0] < mid[0] < BBOX[2] and BBOX[1] < mid[1] < BBOX[3]): continue
            gaps, n = frontage(part)
            ok = len(gaps) >= MIN_BOTH and len(gaps) / n >= MIN_SHARE
            osm = [s for s in src if s['dataset'] == 'OpenStreetMap' and s['record_id'][0] == 'w' and
                   (s['between'] is None or s['between'][0] <= (a + b) / 2 <= s['between'][1])]
            p = dict(id=f'{sid[:8]}-{round(a*10000):04d}', overture_id=sid, settlement=AREA, osm_way=osm[0]['record_id'].split('@')[0][1:] if osm else None,
                     street_name=name, road_class=cls, length_m=round(part.length, 1),
                     oneway=oneway(ar), surface=at(surf, a, b), clear_passage_m=None)
            t = tags.get(p['osm_way'], {})
            p['lanes'], p['wheelchair_access'], p['osm_sidewalk'] = t.get('lanes'), t.get('wheelchair'), t.get('sidewalk') or t.get('sidewalk:both')
            rc, wl, wr_ = survey(part)
            p['survey_pedestrian_street'] = True if 'pedestrian street' in (wl, wr_) else None
            p['survey_road_class_m'] = rc
            p['survey_sidewalk_left_class_m'], p['survey_sidewalk_right_class_m'] = [None if v == 'pedestrian street' else v for v in (wl, wr_)]
            p['left_side_is'], p['right_side_is'] = compass(part, 1), compass(part, -1)
            p['survey_date'] = '2020-04' if rc or wl or wr_ else None
            for k in ('existing', 'planned'):
                m = [w for w in bypart.get(sid, []) if w['status'] == k]
                w = m[0] if m else {}
                # studies give left and right by travel direction; turn them to match this line's direction
                flip = w.get('left_is') and abs((COMPASS.index(w['left_is']) - COMPASS.index(compass(part, 1)) + 4) % 8 - 4) > 2
                for f in ('road_width', 'sidewalk_left', 'sidewalk_right', 'plan_line_width'):
                    v = w.get({'sidewalk_left': 'sidewalk_right', 'sidewalk_right': 'sidewalk_left'}.get(f, f) if flip else f)
                    p[f'{k}_{f}_min_m'], p[f'{k}_{f}_max_m'] = v if v else (None, None)
                p[f'{k}_source'], p[f'{k}_date'], p[f'{k}_note'] = w.get('source'), w.get('date'), w.get('note')
            ow = at(wr, a, b)
            p['osm_width_m'] = ow
            p['osm_last_edit'] = osm[0]['update_time'][:10] if osm and osm[0]['update_time'] else None
            p['estimated_frontage_gap_median_m'] = round(st.median(gaps), 1) if ok else None
            p['estimated_frontage_gap_narrowest_m'] = round(sorted(gaps)[len(gaps) // 10], 1) if ok else None
            p['estimate_transects'] = len(gaps) if ok else None
            has = lambda k: any(p[f'{k}_{f}_min_m'] is not None for f in ('road_width', 'sidewalk_left', 'sidewalk_right', 'plan_line_width'))
            p['best_evidence'] = 'existing' if has('existing') else 'survey' if p['survey_date'] else 'planned' if has('planned') else 'osm' if ow else 'estimated' if ok else 'unknown'
            p['confidence'] = {'existing': 'medium', 'survey': 'medium', 'planned': 'medium', 'osm': 'low', 'estimated': 'low'}.get(p['best_evidence'])
            feats.append(dict(type='Feature', properties=p, geometry=mapping(transform(lambda x, y: tuple(round(v, 6) for v in to_ll(x, y)), part))))

print('read again on divided roads:', own_side([f['properties'] for f in feats], [transform(to_m, LineString(f['geometry']['coordinates'])) for f in feats]))
os.makedirs(OUT, exist_ok=True)
json.dump(dict(type='FeatureCollection', features=feats), open(f'{OUT}/segments.geojson', 'w', encoding='utf8'), ensure_ascii=False)
with open(f'{OUT}/segments.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, list(feats[0]['properties'])); w.writeheader(); w.writerows(x['properties'] for x in feats)

for AREA in AREAS:
  F = [x for x in feats if x['properties']['settlement'] == AREA]
  km = lambda t: round(sum(x['properties']['length_m'] for x in F if t(x['properties'])) / 1000, 2)
  print(AREA, 'segments', len(F), 'km', km(lambda p: 1))
  for k in ('existing', 'survey', 'planned', 'osm', 'estimated', 'unknown'):
    print('  ', k, sum(x['properties']['best_evidence'] == k for x in F), km(lambda p: p['best_evidence'] == k), 'km')
