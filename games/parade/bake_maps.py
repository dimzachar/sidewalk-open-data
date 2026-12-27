"""Cuts the neighbourhoods of the game out of the Athens street data.

    pip install shapely
    python games/parade/bake_maps.py

Real: where the streets run, their names, the surveyed road widths, which streets
are for pedestrians, and the class of the sidewalk on each side.
Invented: the houses. The survey has classes, not figures, so a sidewalk is drawn
at DRAWN metres. That is for the picture only and is never shown as data. A side
that was not read stays "?": it is drawn grey and does nothing in the game.
"""
import json
import math
import random
from pathlib import Path

from shapely.geometry import LineString, Point, box
from shapely.affinity import rotate
from shapely.ops import unary_union

HERE = Path(__file__).parent
DATA = HERE.parents[1] / 'data' / 'athens.geojson'
HALF = 255  # metres from the centre to the edge of a map
CENTRES = {'kypseli': (23.7366, 38.0012), 'exarchia': (23.7352, 37.9866), 'pangrati': (23.7462, 37.9682)}
CODE = {'none': 0, '<1.0': 1, '1.0-2.0': 2, '>2.0': 3, None: 5}  # 4 is a pedestrian street
DRAWN = {0: 0, 1: 0.7, 2: 1.5, 3: 2.7, 5: 1.1}


def load(centre):
    lon0, lat0 = centre
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    area = box(-HALF, -HALF, HALF, HALF)
    streets = []
    for f in json.loads(DATA.read_text())['features']:
        # x goes east and z goes south, as the 3D scene has it
        pts = [((x - lon0) * kx, -(y - lat0) * ky) for x, y in f['geometry']['coordinates']]
        line = LineString(pts)
        if not area.contains(line) or line.length < 1:
            continue
        p = f['properties']
        if p['survey_steps']:
            continue  # no prams on steps
        walk = bool(p['survey_pedestrian_street'])
        mid = LineString(f['geometry']['coordinates']).interpolate(0.5, normalized=True)
        streets.append({
            'pts': pts, 'line': line, 'id': p['id'], 'part': p['district'], 'name': p['street_name'] or '',
            'at': [round(mid.y, 6), round(mid.x, 6)], 'walk': walk,
            'road': p['survey_road_width_m'] or (6 if walk else 5),
            'cls': [4, 4] if walk else [CODE[p[f'survey_sidewalk_{s}_class_m']] for s in ('left', 'right')]})
    return streets


def network(streets):
    """Joins the ends, then keeps the biggest connected part without dead ends."""
    nodes = []

    def node(p):
        for i, q in enumerate(nodes):
            if math.dist(p, q) < 1.5:
                return i
        nodes.append(p)
        return len(nodes) - 1

    for s in streets:
        s['a'], s['b'] = node(s['pts'][0]), node(s['pts'][-1])
    streets = [s for s in streets if s['a'] != s['b']]
    while True:
        deg = {}
        for s in streets:
            for n in (s['a'], s['b']):
                deg[n] = deg.get(n, 0) + 1
        kept = [s for s in streets if deg[s['a']] > 1 and deg[s['b']] > 1]
        if len(kept) == len(streets):
            break
        streets = kept
    group = {n: n for n in deg}

    def top(n):
        while group[n] != n:
            n = group[n]
        return n
    for s in streets:
        group[top(s['a'])] = top(s['b'])
    tops = [top(s['a']) for s in streets]
    best = max(set(tops), key=tops.count)
    streets = [s for s, t in zip(streets, tops) if t == best]
    order = sorted({n for s in streets for n in (s['a'], s['b'])})
    new = {n: i for i, n in enumerate(order)}
    for s in streets:
        s['a'], s['b'] = new[s['a']], new[s['b']]
    return [nodes[n] for n in order], streets


def polys(shape, least=0.4):
    """Polygons in decimetres: [[outer ring, hole, ...], ...]"""
    return [[[round(v * 10) for x, z in r.coords[:-1] for v in (x, z)] for r in (p.exterior, *p.interiors)]
            for p in getattr(shape, 'geoms', [shape]) if p.geom_type == 'Polygon' and p.area > least]


def houses(blocks, seed):
    """Cuts each block into invented houses."""
    rnd, out = random.Random(seed), []
    for b in getattr(blocks, 'geoms', [blocks]):
        if b.geom_type != 'Polygon' or b.area < 12:
            continue
        rect = b.minimum_rotated_rectangle
        c = list(rect.exterior.coords)
        angle = math.degrees(math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]))
        flat = rotate(b, -angle, origin=(0, 0))
        x0, z0, x1, z1 = flat.bounds
        nx, nz = max(1, round((x1 - x0) / 13)), max(1, round((z1 - z0) / 13))
        for i in range(nx):
            for j in range(nz):
                cell = box(x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * j / nz, x0 + (x1 - x0) * (i + 1) / nx, z0 + (z1 - z0) * (j + 1) / nz)
                lot = rotate(flat.intersection(cell), angle, origin=(0, 0)).simplify(0.25)
                for ring in polys(lot, 6):
                    out.append([rnd.randint(11, 21), rnd.randint(0, 7), ring[0]])
    return out


def bake(name, centre):
    every = load(centre)
    nodes, streets = network(every)
    flat = dict(cap_style='flat', join_style='mitre', mitre_limit=2)
    road = unary_union([s['line'].buffer(s['road'] / 2, cap_style='square', join_style='mitre', mitre_limit=2) for s in streets if not s['walk']])
    layers = {k: [] for k in (0, 1, 2, 3, 4, 5)}
    for s in streets:
        if s['walk']:
            layers[4].append(s['line'].buffer(s['road'] / 2, cap_style='square', join_style='mitre', mitre_limit=2))
            continue
        for side, c in zip((-1, 1), s['cls']):  # shapely's left is our right, because z goes south
            w = DRAWN[c]
            if w:
                layers[c].append(s['line'].buffer(side * (s['road'] / 2 + w), single_sided=True, **flat))
    taken, drawn = road, {}
    for c in (4, 3, 2, 1, 5):
        shape = unary_union(layers[c]).difference(taken)
        drawn[c] = shape.simplify(0.05)
        taken = unary_union([taken, shape])
    free = taken.buffer(0.9, join_style='mitre').buffer(-0.9, join_style='mitre')  # closes the corners
    corners = free.difference(taken)
    edge = box(-HALF - 14, -HALF - 14, HALF + 14, HALF + 14)
    near = unary_union([s['line'].buffer(42) for s in streets]).intersection(edge)
    lots = houses(near.difference(free.buffer(0.15)), name)
    names = sorted({s['name'] for s in streets})
    site = json.loads((HERE.parents[1] / 'data' / 'site.json').read_text())['address']
    out = {'id': name, 'site': site, 'names': names, 'nodes': [[round(x * 10), round(z * 10)] for x, z in nodes],
           'edges': [[s['a'], s['b'], [round(v * 10) for p in s['pts'] for v in p], round(s['road'] * 10), *s['cls'],
                      names.index(s['name']), s['id'], *s['at'], s['part']] for s in streets],
           'road': polys(road.simplify(0.05)), 'corners': polys(corners, 0.05), 'walks': {k: polys(v) for k, v in drawn.items()}, 'lots': lots}
    total = {}
    for s in streets:
        for c in s['cls']:
            total[c] = total.get(c, 0) + s['line'].length
    text = '// Made by bake_maps.py from data/athens.geojson. Do not edit by hand.\nexport default ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n'
    (HERE / 'maps' / f'{name}.js').write_text(text)
    print(name, len(nodes), 'corners', len(streets), 'stretches', len(lots), 'houses', len(text) // 1024, 'KB', {k: round(v) for k, v in sorted(total.items())})


if __name__ == '__main__':
    for name, centre in CENTRES.items():
        bake(name, centre)
