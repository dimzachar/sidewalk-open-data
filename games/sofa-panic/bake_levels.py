"""Cuts the three levels out of the Athens street data.

    pip install shapely
    python games/sofa-panic/bake_levels.py

Real: where the streets run, their names, the surveyed road widths, which are
pedestrian. The survey gives sidewalks only as classes, so a level uses a round
figure inside each class (CLASS below). A game needs one number; the dataset
does not get it. The buildings, shops and everything on the street are invented.
"""
import heapq
import json
import math
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).parent
DATA = HERE.parents[1] / 'data' / 'athens.geojson'
CLASS = {'<1.0': 0.7, '1.0-2.0': 1.4, '>2.0': 2.2}
LEVELS = json.loads((HERE / 'routes.json').read_text())


def load(centre, reach=420):
    lon0, lat0 = centre
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    out = []
    for f in json.loads(DATA.read_text())['features']:
        if f['geometry']['type'] != 'LineString':
            continue
        # x goes east and z goes south, as the 3D scene has it
        pts = [((x - lon0) * kx, -(y - lat0) * ky) for x, y in f['geometry']['coordinates']]
        if any(abs(x) > reach or abs(z) > reach for x, z in pts):
            continue
        p = f['properties']
        road = p['survey_road_width_m']
        if not road:
            continue
        sides = sum(CLASS.get(p[f'survey_sidewalk_{s}_class_m'], 0) for s in ('left', 'right'))
        sides_of = [p[f'survey_sidewalk_{s}_class_m'] for s in ('left', 'right')]
        mid = LineString(f['geometry']['coordinates']).interpolate(0.5, normalized=True)
        out.append({'id': p['id'], 'part': p['district'], 'at': [round(mid.y, 6), round(mid.x, 6)], 'sides': sides_of,
                    'pts': pts, 'road': road, 'all': road + sides, 'name': p['street_name'],
                    'walk': bool(p['survey_pedestrian_street'])})
    return out


def key(p):
    return round(p[0]), round(p[1])


def route(streets, names, start, end):
    """The shortest way from one point to another that keeps to the named streets."""
    graph = {}
    for i, s in enumerate(streets):
        cost = LineString(s['pts']).length * (1 if s['name'] in names else 6)
        a, b = key(s['pts'][0]), key(s['pts'][-1])
        graph.setdefault(a, []).append((b, cost, i, 1))
        graph.setdefault(b, []).append((a, cost, i, -1))
    near = lambda q: min(graph, key=lambda k: math.dist(k, q))
    a, b = near(start), near(end)
    queue, seen = [(0, a, [])], set()
    while queue:
        cost, at, way = heapq.heappop(queue)
        if at == b:
            break
        if at in seen:
            continue
        seen.add(at)
        for to, c, i, d in graph[at]:
            heapq.heappush(queue, (cost + c, to, way + [(i, d)]))
    line, parts = [], []
    for i, d in way:
        pts = streets[i]['pts'][::d]
        line += pts if not line else pts[1:]
        s = streets[i]
        parts.append({**{k: s[k] for k in ('id', 'part', 'at', 'name', 'road', 'walk')}, 'sides': s['sides'][::d],
                      'to': round(LineString(line).length, 1)})
    return line, parts


def rings(shape):
    polys = getattr(shape, 'geoms', [shape])
    return [[[[round(x, 2), round(z, 2)] for x, z in r.coords[:-1]] for r in (p.exterior, *p.interiors)]
            for p in polys if p.geom_type == 'Polygon' and p.area > 0.5]


def bake(level):
    streets = load(level['centre'])
    line, parts = route(streets, level['streets'], level['start'], level['end'])
    way = LineString(line)
    # starts and ends a little inside the street, away from the junctions
    way_cut = LineString([way.interpolate(d) for d in [level.get('skip', 6)]] +
                         [Point(p) for p in line if level.get('skip', 6) < way.project(Point(p)) < way.length - level.get('skip_end', 6)] +
                         [way.interpolate(way.length - level.get('skip_end', 6))])
    flat = dict(cap_style='square', join_style='mitre', mitre_limit=2)
    edge = way.buffer(level.get('reach', 17))
    free = unary_union([LineString(s['pts']).buffer(s['all'] / 2, **flat) for s in streets])
    free = free.intersection(edge).buffer(-0.6).buffer(0.6, join_style='mitre')
    free = max(getattr(free, 'geoms', [free]), key=lambda p: p.intersection(way).length)
    free = Polygon(free.exterior, [h for h in free.interiors if Polygon(h).area > 25]).simplify(0.35)
    cars = unary_union([LineString(s['pts']).buffer(s['road'] / 2, **flat) for s in streets if not s['walk']])
    road = cars.intersection(free).simplify(0.2)
    paved = unary_union([LineString(s['pts']).buffer(s['all'] / 2 + 0.3, **flat) for s in streets if s['walk']])
    paved = paved.intersection(free).difference(road).simplify(0.2)

    walls, lots = [], []
    for ring in (free.exterior, *free.interiors):
        c = list(ring.coords)
        for (ax, az), (bx, bz) in zip(c, c[1:]):
            size = math.dist((ax, az), (bx, bz))
            if size < 0.05:
                continue
            nx, nz = (bz - az) / size, -(bx - ax) / size
            mx, mz = (ax + bx) / 2, (az + bz) / 2
            if free.contains(Point(mx + nx * 0.05, mz + nz * 0.05)):
                nx, nz = -nx, -nz  # points into the building
            # the end of a side street, not a real wall: road works close it there
            closed = Point(mx, mz).distance(way) > level.get('reach', 17) - 1.5 and size > 1.2
            walls.append([round(v, 2) for v in (ax, az, bx, bz, nx, nz)] + [int(closed)])
            count = max(1, round(size / 8.5))
            for i in range(count):
                p = [(ax + (bx - ax) * t / count, az + (bz - az) * t / count) for t in (i, i + 1)]
                for depth in (8, 6, 4.5, 3, 2, 1, 0.5):
                    lot = Polygon([p[0], p[1], (p[1][0] + nx * depth, p[1][1] + nz * depth), (p[0][0] + nx * depth, p[0][1] + nz * depth)])
                    if lot.is_valid and lot.intersection(free).area < 0.25:
                        break
                lots.append([round(v, 2) for v in (*p[0], *p[1], nx, nz, depth)] + [int(closed)])
    minx, minz, maxx, maxz = free.bounds
    blocks = box(minx - 30, minz - 30, maxx + 30, maxz + 30).difference(free)
    out = {'id': level['id'], 'route': [[round(x, 2), round(z, 2)] for x, z in way_cut.coords],
           'streets': [{**p, 'to': round(p['to'] - level.get('skip', 6), 1)} for p in parts],
           'free': rings(free), 'road': rings(road), 'paved': rings(paved), 'blocks': rings(blocks),
           'walls': walls, 'lots': lots}
    print(level['id'], round(way_cut.length), 'm', [(p['name'], p['road'], p['to']) for p in parts], len(lots), 'lots')
    return out


if __name__ == '__main__':
    baked = [bake(level) for level in LEVELS]
    (HERE / 'levels' / 'athens.js').write_text(
        '// Made by bake_levels.py from data/athens.geojson. Do not edit by hand.\nexport default ' +
        json.dumps(baked, ensure_ascii=False, separators=(',', ':')) + ';\n')
