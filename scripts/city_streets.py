"""What holds for a whole street that runs through several districts of a town that the page opens one district at a time, which is Athens.

The build writes <file>-city-streets.json, and the page fetches it when a visitor looks up a street by its name there. It has every street name that is in more than one district:

{name: [[metres, narrowest known class or null, 1 when there are other classes too, metres with the narrowest, metres with an unread side, the districts that have the narrowest, one id for each piece of the street in a district, metres for pedestrians only], ...]}

There is a row for each street with the name. The rules are those of site/features/whole-street.js: stretches at most 300 m apart are one street, unknown is never narrow, and the side of a
divided road that faces the other carriageway is neither missing nor unread. tests/test_whole_street.py compares the file with what the page works out from all districts.
"""
from collections import defaultdict
import math
from shapely import STRtree
from shapely.geometry import LineString
from find_work import divided

GAP = 300       # metres between two pieces of one street
FAR = 510       # metres: the 500 of wider-nearby.js, and some more because the page measures from the latitude of each street
SIDES = ('left', 'right')
least = lambda c: -1 if c == 'none' else 0 if c[0] in '<≤' else float(c.strip('>≥').split('-')[0]) + (.01 if c[0] == '>' else 0)

def pieces(items, flat):
    """The items in groups, where each is at most GAP from another of its group."""
    left, out = list(items), []
    while left:
        group = [left.pop(0)]
        for a in group:
            for b in [b for b in left if flat[a].distance(flat[b]) <= GAP]: left.remove(b); group.append(b)
        out.append(group)
    return out

def build(features):
    by, out = defaultdict(list), {}
    for f in features:
        if f['properties']['street_name']: by[f['properties']['street_name']].append((f['properties'], f['geometry']['coordinates']))
    for name, on in sorted(by.items()):
        if len({p['district'] for p, _ in on}) < 2: continue
        k = math.cos(math.radians(on[0][1][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in line]) for _, line in on]; out[name] = []
        for street in pieces(range(len(on)), flat):
            said, foot = [], 0
            for i in street:
                p, line = on[i]; others = [on[j][1] for j in street if j != i]
                if p['survey_pedestrian_street'] or p['survey_steps'] or p['road_class'] in ('pedestrian', 'steps'): said.append((p, [])); foot += p['length_m']; continue
                sides = [(s, p[f'survey_sidewalk_{s}_class_m'] or None) for s in SIDES]
                said.append((p, [c for s, c in sides if not (c in (None, 'none') and divided(line, s, others))]))
            read = sorted({c for _, v in said for c in v if c}, key=least); low = read[0] if read else None
            metres = lambda which: round(sum(p['length_m'] for p, v in said if which(v)))
            ids = [on[min(piece)][0]['id'] for d in sorted({on[i][0]['district'] for i in street}) for piece in pieces([i for i in street if on[i][0]['district'] == d], flat)]
            out[name].append([metres(lambda v: True), low, int(len(read) > 1), metres(lambda v: low and low in v), metres(lambda v: None in v), sorted({p['district'] for p, v in said if low and low in v}), ids, round(foot)])
    return out

def road_middle(features):
    """The sides that face the other carriageway of a divided road where that one lies in another district: {id: 'left', 'right' or 'both'}. The page has the streets of one district
    and could not tell, so the build writes it on the stretch. Only for a side that is unread or has no sidewalk: a known width stays a sidewalk."""
    by, out = defaultdict(list), {}
    for f in features:
        p = f['properties']
        if p['street_name'] and not (p['survey_pedestrian_street'] or p['survey_steps'] or p['road_class'] in ('pedestrian', 'steps')): by[p['street_name']].append((p, f['geometry']['coordinates']))
    for on in by.values():
        for p, line in on:
            away = [l for q, l in on if q['district'] != p['district']]
            found = [s for s in SIDES if p[f'survey_sidewalk_{s}_class_m'] in (None, '', 'none') and divided(line, s, away)] if away else []
            if found: out[p['id']] = found[0] if len(found) == 1 else 'both'
    return out

def wide_beside(features, part):
    """The streets of the other districts that "A wider sidewalk close by" (site/features/wider-nearby.js) may name under a street of this one: with a name, a sidewalk of at least
    1.5 m or for pedestrians only, and at most FAR metres from a street of this district that has a narrow or missing sidewalk. The page then decides by its own rules."""
    foot = lambda p: p['survey_pedestrian_street'] or p['road_class'] == 'pedestrian'; steps = lambda p: p['survey_steps'] or p['road_class'] == 'steps'
    read = lambda p: [c for s in SIDES if (c := p[f'survey_sidewalk_{s}_class_m'])]; wide = lambda c: least(c) >= 1.5
    k = math.cos(math.radians(features[0]['geometry']['coordinates'][0][1])) * 111320; flat = lambda f: LineString([(x * k, y * 110950) for x, y in f['geometry']['coordinates']])
    near = STRtree([flat(f) for f in features if (p := f['properties'])['district'] == part and p['street_name'] and not foot(p) and not steps(p) and not any(map(wide, read(p))) and read(p)])
    return [f for f in features if (p := f['properties'])['district'] != part and p['street_name'] and not steps(p) and (foot(p) or any(map(wide, read(p)))) and len(near.query(flat(f), 'dwithin', FAR))]
