"""The schools that a visitor can walk to with the walking routes, <out_dir>/<town>-schools.json. scripts/build_site.py runs it for every town with routes.

Each school is [name or null, longitude, latitude], and a list of its other points where OpenStreetMap has it in several pieces, because they are in links that people sent. They are the schools and kindergartens of the page /schools, with those in the same grounds as one (near_ramps.py).
Where the gate is was not recorded, so the point is the middle of the school. Where that is further than REACH m from every street of the town, it is the edge
of the grounds nearest to a street, and the middle stands at the end of its row. A school that the streets of the town do not reach either way is left out, because no route could end there.
The file is fetched with the routes and holds no widths, so the terms of a town's widths do not matter here.
"""
import json, os
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points
import again, near_ramps

REACH = 100      # as in site/route.js
UNNAMED = 'School or kindergarten'      # what the older file of Agios Nikolaos and Elounda calls one without a name

def schools(places, streets, kind='school', middles=False):
    """places and streets as in the data files. kind: "health" gives the health services in the same way, for build_homes.py. middles: a school that ends at the edge of its grounds has its middle at the end of its row, so that the page can say how far the two are apart."""
    lines = [near_ramps.metres(LineString(x['geometry']['coordinates'])) for x in streets]; tree = STRtree(lines); out = []
    piece = {tuple(p['xy']): near_ramps.metres(Polygon(p['outline']).buffer(0) if 'outline' in p else Point(p['xy'])) for p in places}
    for o, ground in near_ramps.sites([{'osm': None, **p, 'name': None if p['name'] in (UNNAMED, 'Health service') else p['name']} for p in places], kind):
        def end(xy, ground):
            at = near_ramps.metres(Point(xy))
            if at.distance(lines[tree.nearest(at)]) < REACH - 1: return xy
            street = lines[tree.nearest(ground)]
            if ground.distance(street) >= REACH - 1: return None
            at = nearest_points(ground, street)[0]
            return [round(v, 6) for v in near_ramps._deg(at.x, at.y)]
        if not (at := end(o['xy'], ground)): continue
        # another point ended a walk at the edge of its own piece of the grounds
        was = [p for xy in o.get('was', []) if (p := end(xy, piece.get(tuple(xy), ground)))]
        middle = [o['xy']] if middles and at is not o['xy'] else []
        out.append([o['name'], *at, *([was] if was or middle else []), *middle])
    return sorted(out, key=lambda s: (s[0] or '~', s[1:3]))

def build(data, out, towns):
    for town, t in towns.items():
        if 'routes' not in t['tools']: continue
        file = t.get('file'); path = f'{data}/places/{file}.json' if file else f'{data}/places.json'; places = []
        if os.path.exists(path):
            with open(path, encoding='utf8') as f: places = json.load(f)
            if file: places = places['places']
        streets = [x for x in again.read(f'{data}/{file or "segments"}.geojson')['features'] if x['properties']['settlement'] == town or file]
        with open(f'{out}/{town}-schools.json', 'w', encoding='utf8') as f: json.dump(schools(places, streets, middles=True), f, ensure_ascii=False, separators=(',', ':'))

def towns(out):
    """The towns that have schools to walk to."""
    names = [n[:-len('-schools.json')] for n in sorted(os.listdir(out)) if n.endswith('-schools.json')]
    return [n for n in names if os.path.getsize(f'{out}/{n}-schools.json') > 2]
