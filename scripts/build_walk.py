"""What the walking routes need besides the streets that the page has already loaded. Runs with every build of the site.

<town>-walk.json, for a town with crossings or ramps of its own, or with parts:
crossings  {stretch id: [at its start, at its end]}, what the town's source says about crossing the street there, null where it says nothing
           Athens: both_ends, one_end or none, the kerb ramps of the crossing, or level where it is level with the street or at a pedestrian
           street and has no ramp record, because the survey asks for no ramp there. Chania: adequate (the ramps on both sides) or not_adequate (a ramp on either side)
streets    only for a town with parts, because the page loads one part at a time and a walk may cross several.
           names, classes: lists that the rows point into. rows: id, district, name, left and right sidewalk, p for a pedestrian street or s for steps,
           the side of the compass that is on the left, the sides where the source marks something in a wheelchair's way (1 left, 2 right, 3 both,
           0 for none marked or not known), and the line in millionths of a degree: the first point, then the step to each next one.
           A 1 after it where the sidewalks were rebuilt after the recording (data/rebuilt/), and a 2 where the source does not say on which part of the street

Where two records of one place differ, the worse one counts. Nothing is assumed where there is no record.
"""
from collections import defaultdict
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
from near_ramps import LEVEL

to_metres = Transformer.from_crs(4326, 2100, always_xy=True).transform
NEAR = 20                      # a crossing or ramp belongs to the end of a stretch that is this near (m), and to neither if it is further along
TOUCH = 1                      # a street that ends this close to the middle of another meets it there (m)
POINTS = ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')
WORST = ('none', 'one_end', 'both_ends', 'level')

def _end(line, p):
    """Which end of the line the point is at, 0 or 1, or None."""
    d = line.project(p); end = int(d > line.length / 2)
    return end if min(d, line.length - d) < NEAR else None

def _side(line, p):
    d = line.project(p); a, b = line.interpolate(max(0, d - 2)), line.interpolate(min(line.length, d + 2))
    return 'left' if (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x) > 0 else 'right'

def crossings(rows, access):
    lines = {x['properties']['id']: LineString([to_metres(*c) for c in x['geometry']['coordinates']]) for x in rows}
    found, sides = defaultdict(list), defaultdict(lambda: defaultdict(list))
    for x in access:
        o = x['properties']; xy = x['geometry']['coordinates']
        ramps = o.get('ramps') or ('level' if o.get('place') == LEVEL else None)
        if o['kind'] == 'crossing' and ramps and o.get('place') != 'footbridge':          # a footbridge is another way over, usually with steps
            p = LineString([to_metres(*c) for c in xy]).interpolate(.5, normalized=True)
            for i in o['stretches']:
                if (end := _end(lines[i], p)) is not None: found[i, end].append(ramps)
        if o['kind'] == 'ramp' and o.get('rating'):
            p = Point(to_metres(*xy[len(xy) // 2]))
            for i in o['stretches']:
                if (end := _end(lines[i], p)) is not None: sides[i, end][_side(lines[i], p)].append(o['rating'])
    says = {k: min(v, key=WORST.index) for k, v in found.items()}
    for k, v in sides.items():
        if 'not_adequate' in v['left'] + v['right']: says[k] = 'not_adequate'
        elif v['left'] and v['right']: says[k] = 'adequate'
    out = {}
    for (i, end), v in sorted(says.items()): out.setdefault(i, [None, None])[end] = v
    return out

def joined(rows):
    """The lines, with a point added wherever another street ends on them."""
    xy = [[tuple(c) for c in x['geometry']['coordinates']] for x in rows]
    lines = [LineString([to_metres(*c) for c in l]) for l in xy]; tree = STRtree(lines); extra = defaultdict(dict)
    for l in xy:
        for c in (l[0], l[-1]):
            p = Point(to_metres(*c))
            for i in tree.query(p.buffer(TOUCH)):
                d = lines[i].project(p)
                if c not in xy[i] and lines[i].distance(p) < TOUCH and TOUCH < d < lines[i].length - TOUCH: extra[i][c] = d
    for i, add in extra.items():
        at = [(lines[i].project(Point(q)), c) for q, c in zip(lines[i].coords, xy[i])]
        at[0], at[-1] = (0, xy[i][0]), (lines[i].length, xy[i][-1])
        xy[i] = [c for _, c in sorted(at + [(d, c) for c, d in add.items()], key=lambda v: v[0])]
    return xy

def streets(rows, rebuilt=()):
    names, classes = {}, {}; out = []
    nth = lambda d, v: None if v is None else d.setdefault(v, len(d))
    for x, xy in zip(rows, joined(rows)):
        p = x['properties']; whole = [[round(v * 1e6) for v in c] for c in xy]
        steps = whole[0] + [b[k] - a[k] for a, b in zip(whole, whole[1:]) for k in (0, 1)]
        out.append([p['id'], p['district'], nth(names, p['street_name']), nth(classes, p['survey_sidewalk_left_class_m']), nth(classes, p['survey_sidewalk_right_class_m']),
                    'p' if p['survey_pedestrian_street'] else 's' if p['survey_steps'] else None, POINTS.index(p['left_side_is']), sum(n for n, k in ((1, 'left'), (2, 'right')) if p.get(f'survey_obstacles_{k}') not in (None, 'none')), steps, *([1 + rebuilt[p['id']]['part']] if p['id'] in rebuilt else [])])
    return dict(names=list(names), classes=list(classes), rows=out)

def build(town, rows, access, rebuilt=()):
    """The file of a town, or None when the page needs none."""
    if 'routes' not in town.get('tools', ()) or not (access or 'parts' in town): return None
    out = dict(crossings=crossings(rows, access))
    if 'parts' in town: out['streets'] = streets(rows, rebuilt)
    return out
