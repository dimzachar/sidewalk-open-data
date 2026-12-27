"""The lists of problems for a whole town that the page opens one part at a time, which is Athens. The build runs it, and nothing is stored in data/.

One small file for each list, <file>-city-<list>.json, is fetched when a visitor asks for the whole town (site/city.js), so that nobody has to download all
seven districts. It has a street in each row, with the longest first:

[name, metres, the district of the stretch that the list opens, its id, its middle as longitude and latitude, all districts of the street, ...figures of the list]

The lists follow the rules of site/features/wide-road.js and site/broken.js. tests/test_city.py holds the two against each other, district by district.
"""
from collections import defaultdict
from shapely.geometry import LineString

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
