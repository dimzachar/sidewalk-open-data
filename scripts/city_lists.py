"""The lists of problems for a whole town that the page opens one part at a time, which is Athens. The build runs it, and nothing is stored in data/.

One small file for each list, <file>-city-<list>.json, is fetched when a visitor asks for the whole town (site/city.js), so that nobody has to download all
seven districts. It has a street in each row, with the longest first:

[name, metres, the district of the stretch that the list opens, its id, its middle as longitude and latitude, all districts of the street, ...figures of the list]

The lists follow the rules of site/features/wide-road.js and site/broken.js. tests/test_city.py works them out again from the data.

"Fix first" (fix) is a list of its own kind, because a visitor can leave out a reason and the page then ranks the streets anew. Its figures are the metres of the
street that need a sidewalk at all, and {level * 8 + reasons: metres} for those that were judged, where the reasons are the sum of school 1, health 2 and bus stop 4.
The rows come with what the notes under the list say. The rules are those of site/priority.js.
"""
from collections import defaultdict
from pyproj import Transformer
from shapely import STRtree, transform
from shapely.geometry import LineString, Point, Polygon

SIDES = ('left', 'right')
total = lambda rows: round(sum(p['length_m'] for p, _ in rows), 1)
widths = lambda p: [p[f'survey_sidewalk_{d}_class_m'] for d in SIDES]
poor = lambda p: [p[f'survey_sidewalk_{d}_condition'] == 'poor' for d in SIDES]

def _road(on):
    w = [p['survey_road_width_m'] for p, _ in on]
    return [min(w), max(w), total([x for x in on if set(widths(x[0])) == {'none'}])]

def _narrow(p): return [w == '<1.0' and bad for w, bad in zip(widths(p), poor(p))]
def _wide(p): return [widths(p) == ['>2.0', '>2.0'] and bad for bad in poor(p)]

# for each list: whether a stretch belongs in it, and the figures of a street
LISTS = {
    'wide-road': (lambda p: (p['survey_road_width_m'] or 0) >= 8 and set(widths(p)) <= {'none', '<1.0'}, _road),
    'poor-narrow': (lambda p: any(_narrow(p)), lambda on: [total([x for x in on if all(_narrow(x[0]))])]),
    'poor-wide': (lambda p: any(_wide(p)), lambda on: [total([x for x in on if all(_wide(x[0]))])]),
}

NEAR, LEAST = 150, 100       # metres from a place, and metres judged from which a street is ranked
REASONS = {'school': 1, 'health': 2, 'bus_stop': 4}
POINTS = {'none': 3, '<1.0': 2, '1.0-2.0': 0, '>2.0': 0}       # the fewest that a class of Athens is sure to deserve
_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
metres = lambda g: transform(g, _m, interleaved=False)

def need(p):
    """The points of the better side. None when an unknown side leaves it open."""
    known = [POINTS[w] for w in widths(p) if w]
    return 0 if 0 in known else min(known) if len(known) == 2 else None

def fix(features, near, rebuilt=()):
    """{'rows', 'about'} of "Fix first" for the whole town. near is what data/places/ has for it. rebuilt: the stretches rebuilt after the recording, whose need is unknown today."""
    shapes = [metres(Polygon(o['outline']) if 'outline' in o else Point(o['xy'])) for o in near['places']]; tree = STRtree(shapes)
    by, used, length = defaultdict(list), set(), defaultdict(float)
    for x in features:
        p, xy = x['properties'], x['geometry']['coordinates']; length['all'] += p['length_m']
        if p['survey_pedestrian_street'] or p['survey_steps']: continue
        n, code = None if p['id'] in rebuilt else need(p), None
        if n is None: length['unknown'] += p['length_m']
        else:
            found = tree.query(metres(LineString(xy)), 'dwithin', NEAR); used.update(found); length['judged'] += p['length_m']
            code = n and n * 8 + sum(REASONS[k] for k in {near['places'][i]['kind'] for i in found})       # without a need, the reasons do not count
        if p['street_name']: by[p['street_name']].append((p, xy, code))
    rows, out = [], 0
    for street, on in by.items():
        judged = [x for x in on if x[2] is not None]
        if sum(p['length_m'] for p, *_ in judged) < LEAST: out += 1; continue
        groups = defaultdict(float)
        for p, _, code in judged: groups[code] += p['length_m']
        points = lambda c: c and c // 8 + 2 * (c & 1) + (c & 2) + (c >> 2 & 1)
        p, xy, _ = max(judged, key=lambda x: (points(x[2]), x[0]['length_m'])); middle = LineString(xy).interpolate(.5, normalized=True)
        rows.append([street, round(sum(p['length_m'] for p, *_ in judged), 1), p['district'], p['id'], round(middle.x, 5), round(middle.y, 5), ', '.join(sorted({q['district'] for q, *_ in on})),
                     round(sum(p['length_m'] for p, *_ in on), 1), {c: round(v, 1) for c, v in sorted(groups.items())}])
    count = {k: sum(near['places'][i]['kind'] == k for i in used) for k in REASONS}
    return {'rows': sorted(rows), 'about': {'count': count, 'read_on': near['read_on'], 'out': out, **{k: round(v / 1000, 1) for k, v in length.items()}}}

def build(features):
    """{list: rows} from the features of a town with districts."""
    rows = [(x['properties'], x['geometry']['coordinates']) for x in features if x['properties']['street_name'] and not x['properties']['survey_pedestrian_street'] and not x['properties']['survey_steps']]
    out = {}
    for name, (belongs, figures) in LISTS.items():
        by = defaultdict(list)
        for p, xy in rows:
            if belongs(p): by[p['street_name']].append((p, xy))
        out[name] = []
        for street, on in by.items():
            p, xy = max(on, key=lambda x: x[0]['length_m']); middle = LineString(xy).interpolate(.5, normalized=True)
            out[name].append([street, total(on), p['district'], p['id'], round(middle.x, 5), round(middle.y, 5), ', '.join(sorted({q['district'] for q, _ in on})), *figures(on)])
        out[name].sort(key=lambda r: (-r[1], r[0]))
    return out
