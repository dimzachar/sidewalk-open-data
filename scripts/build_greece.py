"""Make site/greece.json, the outline behind the map of towns: Greece, and the land around it.
Usage : curl -sSfL https://registry.npmjs.org/world-atlas/-/world-atlas-2.0.2.tgz | tar xz -C <dir>
        python scripts/build_greece.py <dir>/package/countries-10m.json site/greece.json
The shapes are Natural Earth's 1:10m countries (public domain), as packed by world-atlas. They are a backdrop only: no width comes from them.
"""
import json, sys
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union
SOURCE, OUT = sys.argv[1:3]
VIEW = box(15, 31, 34, 45)              # what can come into view around Greece
T = json.load(open(SOURCE, encoding='utf8'))
(kx, ky), (tx, ty) = T['transform']['scale'], T['transform']['translate']
arcs = []
for arc in T['arcs']:                   # TopoJSON keeps each point as a step from the one before
    x = y = 0; line = []
    for dx, dy in arc: x += dx; y += dy; line.append((x * kx + tx, y * ky + ty))
    arcs.append(line)
def ring(ids):
    out = []
    for i in ids: out += (arcs[i] if i >= 0 else arcs[~i][::-1])[1 if out else 0:]
    return out
def land(g):
    polygons = {'Polygon': [g.get('arcs')], 'MultiPolygon': g.get('arcs')}.get(g['type'], [])
    return shape({'type': 'MultiPolygon', 'coordinates': [[q for q in map(ring, p) if len(q) > 3] for p in polygons if len(ring(p[0])) > 3]}).buffer(0).intersection(VIEW)
def rounded(g): return json.loads(json.dumps(mapping(g)), parse_float=lambda v: round(float(v), 3))
countries = T['objects']['countries']['geometries']
greece = unary_union([land(g) for g in countries if g.get('id') == '300'])
around = unary_union([land(g) for g in countries if g.get('id') != '300']).simplify(.005)
assert not greece.is_empty and not around.is_empty
with open(OUT, 'w', encoding='utf8') as f:
    f.write('[\n' + ',\n'.join(json.dumps({'k': k, 'g': rounded(g)}, separators=(',', ':')) for k, g in (('around', around), ('greece', greece))) + '\n]')
