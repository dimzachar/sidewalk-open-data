"""Which schools and bus stops of a town have no recorded ramp nearby, for the lists in the view "Crossings, ramps". The build runs it, and nothing is stored in data/.

It needs a town whose survey says for each crossing whether it has ramps, and data/places/<town>.json. That is Athens today.
Within NEAR metres of a place, in a straight line and from the edge of its grounds where OpenStreetMap draws them:

ramp         at least one ramp is recorded
none         crossings are recorded, and the survey says of every one that it has no ramp
level        no ramp is recorded, but at least one crossing is level with the street or leads to a pedestrian street and has no ramp record. The survey's legend
             says that such a crossing needs none, so the place is counted and not listed as a problem
blank        crossings are recorded, none with a ramp and none level, and the survey left the ramps of at least one blank, such as a footbridge
no_crossing  no crossing and no ramp is recorded

A ramp or crossing that is not recorded may still exist, and a recorded ramp does not make a place accessible.
"""
import json, re, unicodedata
from collections import Counter, defaultdict
from pyproj import Transformer
from shapely import STRtree, transform, union_all
from shapely.geometry import LineString, Point, Polygon

NEAR, KINDS = 100, ('school', 'bus_stop')
LEVEL = 'pedestrian_street'      # the survey's kind "Ισοσταθμία ή πεζόδρομος": level with the street, or at a pedestrian street
TWICE = 5       # metres. Two bus stops this near with the same name are one, mapped twice: those on the two sides of a street are further apart
SAME = 100      # metres. Schools of the same name whose grounds are this near are one: OpenStreetMap often draws each building or yard of a school by itself
GAP = 150       # metres. Ground this close to surveyed streets on all sides, such as a large block, counts as surveyed
BORDER = 25     # metres. A place on the outer side of the last surveyed street still counts
# mapped as a school or kindergarten in OpenStreetMap, though the name or tags there say that it is something else. Read on 2026-12-28. They stay in data/places/
NO_SCHOOLS = {
    'node/6217453459': 'driving school, Athens', 'node/13252347820': 'drawing workshop, Athens', 'node/4311006790': 'conservatory, Athens', 'node/4400862578': 'conservatory, Athens',
    'node/4384304721': 'dance, Zografou', 'node/4566994400': 'psychological support centre, Athens', 'node/4682090818': 'tutoring, Athens', 'node/6566634929': 'tutoring, Acharnes',
    'node/5144952921': 'indoor playground, Thessaloniki', 'node/5245190721': 'conservatory, Thessaloniki', 'node/5502799162': 'conservatory, Thessaloniki', 'node/6374579731': 'language school, Kalamaria',
}
_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
_deg = Transformer.from_crs(2100, 4326, always_xy=True).transform
metres = lambda g: transform(g, _m, interleaved=False)

def same_name(name):
    """What two spellings of one name have in common: "10ο Δημοτικό" and "10ο ΔΗΜΟΤΙΚΟ"."""
    return re.sub(r'[\W_]', '', ''.join(c for c in unicodedata.normalize('NFD', name) if not unicodedata.combining(c)).upper())

def ring(g, simplify=0):
    """The outline of the grounds as one line. Where they are several pieces, it goes from one to the next and back along the same way, so that it can be filled like any other. Empty for a single point."""
    if g.geom_type == 'Point': return []
    pieces = [(p if p.geom_type == 'Polygon' else p.buffer(8, quad_segs=4)).exterior.simplify(simplify) for p in getattr(g, 'geoms', [g])]; out = list(pieces[0].coords)
    for c in (list(p.coords) for p in pieces[1:]):
        i, j = min(((i, j) for i in range(len(out)) for j in range(len(c))), key=lambda k: Point(out[k[0]]).distance(Point(c[k[1]])))
        out = out[:i + 1] + c[j:-1] + c[:j + 1] + out[i:]
    return out

def _ring(g): return [[round(v, 5) for v in _deg(*c)] for c in ring(g)]

def sites(places, kind):
    """OpenStreetMap often has a school twice, as its grounds and as a point for each school in them. Those are one place here, and so are a bus stop that was mapped twice
    and the schools at one point: the point is the address of a page (build_school.py), so a second one there would open the page of the first. Schools of one name within SAME m are one
    place too, with all their grounds. "was" has the points that such a place had as well, because they are in links that people sent."""
    found = [(o, metres(Polygon(o['outline']).buffer(0) if 'outline' in o else Point(o['xy']))) for o in places if o['kind'] == kind and o['osm'] not in NO_SCHOOLS]
    groups, first = {}, {}
    for i, (o, g) in enumerate(found):
        at = (*(round(v, 5) for v in o['xy']), g.geom_type) if kind == 'school' else i      # two stops or two clinics with different names can stand side by side
        groups.setdefault(first.setdefault(at, i), []).append(i)
    grounds = [i for i in groups if found[i][1].geom_type != 'Point']; tree = STRtree([found[i][1] for i in grounds]) if grounds else None
    if kind == 'bus_stop':
        stops = STRtree([g for _, g in found])
        for i, (o, g) in enumerate(found):
            same = [j for j in stops.query(g, 'dwithin', TWICE) if j < i and j in groups and o['name'] and found[j][0]['name'] and same_name(found[j][0]['name']) == same_name(o['name'])]
            if same: groups[min(same)].append(i); del groups[i]
    for i in list(groups):
        if found[i][1].geom_type != 'Point' or not grounds: continue
        at = tree.query(found[i][1], 'dwithin', 1)
        if len(at): groups[grounds[min(at)]] += groups.pop(i)
    joined = {i: [i] for i in groups}
    if kind == 'school':
        by_name = defaultdict(list)
        for i, members in groups.items():
            for n in {same_name(found[j][0]['name']) for j in members if found[j][0]['name']}: by_name[n].append(i)
        for same in by_name.values():
            for k, i in enumerate(same):
                for j in same[:k]:
                    a, b = (next(h for h in joined if x in joined[h]) for x in (i, j))
                    if a != b and found[i][1].distance(found[j][1]) <= SAME: joined[b] += joined.pop(a)
    for heads in joined.values():
        i = min(heads, key=lambda h: found[h][0]['xy']); members = [j for h in sorted(heads) for j in groups[h]]; names = {}      # one name may be there twice, with and without quotation marks
        for j in members:
            if n := found[j][0]['name']: names.setdefault(same_name(n), n)
        was = [xy for xy in [found[h][0]['xy'] for h in sorted(heads)] + [xy for j in members for xy in found[j][0].get('was', [])] if xy != found[i][0]['xy']]
        yield {'name': ', '.join(names.values()) or None, 'osm': [found[j][0]['osm'] for j in members], 'xy': found[i][0]['xy'], **({'was': was} if was else {})}, union_all([found[h][1] for h in heads]) if len(heads) > 1 else found[i][1]

def find(places, streets, access, kinds=KINDS):
    """places, streets and access as in the data files. Returns the count of each state by part of the town, and every place without a recorded ramp or a level crossing."""
    lines = [metres(LineString(x['geometry']['coordinates'])) for x in streets]; near_street = STRtree(lines)
    named = [i for i, x in enumerate(streets) if x['properties'].get('street_name')]; near_name = STRtree([lines[i] for i in named])
    surveyed = union_all([l.buffer(GAP, quad_segs=4) for l in lines]).buffer(-GAP, quad_segs=4)
    kind = lambda k: [x for x in access if x['properties']['kind'] == k]
    crossings = kind('crossing'); near_crossing = STRtree([metres(LineString(x['geometry']['coordinates'])) for x in crossings])
    near_ramp = STRtree([metres(Point(x['geometry']['coordinates'])) for x in kind('ramp')])
    count, listed = {}, []
    for k in kinds:
        for o, g in sites(places['places'], k):
            if surveyed.distance(g.representative_point()) > BORDER: continue       # in the next town, where the survey says nothing
            part = streets[near_street.nearest(g)]['properties'].get('district')
            near = [crossings[i]['properties'] for i in near_crossing.query(g, 'dwithin', NEAR)]; ramps = [x['ramps'] for x in near]
            state = ('ramp' if {'one_end', 'both_ends'} & set(ramps) or len(near_ramp.query(g, 'dwithin', NEAR)) else
                     'no_crossing' if not ramps else 'level' if any(x['ramps'] is None and x['place'] == LEVEL for x in near) else 'blank' if None in ramps else 'none')
            count.setdefault(k, {}).setdefault(part, Counter())[state] += 1
            if state in ('ramp', 'level'): continue
            reach = g.buffer(NEAR)
            listed.append({'kind': k, 'part': part, 'state': state, **o, 'street': streets[named[near_name.nearest(g)]]['properties']['street_name'],
                           'crossings': len(ramps), 'blank': ramps.count(None),
                           'edge': reach.difference(surveyed).area > .05 * reach.area,      # part of what is near lies outside the survey
                           **({'reach': _ring(reach.simplify(1)), 'outline': _ring(g)} if g.geom_type != 'Point' else {})})
    order = ('none', 'blank', 'no_crossing')
    listed.sort(key=lambda o: (o['kind'], o['part'] or '', order.index(o['state']), -o['crossings'], o['name'] or '~'))
    return {'read_on': places['read_on'], 'near_m': NEAR, 'count': count, 'places': listed}

def write(path, places, streets, access, text):
    if not any('ramps' in x['properties'] for x in access): return      # the survey rates ramps but does not say which crossings lack one
    with open(path, 'w', encoding='utf8') as f: json.dump({**find(places, streets, access), 'text': text}, f, ensure_ascii=False, separators=(',', ':'))
