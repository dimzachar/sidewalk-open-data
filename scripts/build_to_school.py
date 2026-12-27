"""The schools that a visitor can walk to with the walking routes, <out_dir>/<town>-schools.json. scripts/build_site.py runs it for every town with routes.

Each school is [name or null, longitude, latitude]. They are the schools and kindergartens of the page /schools, with those in the same grounds as one (near_ramps.py).
Where the gate is was not recorded, so the point is the middle of the school. Where that is further than REACH m from every street of the town, it is the edge
of the grounds nearest to a street. A school that the streets of the town do not reach either way is left out, because no route could end there.
The file is fetched with the routes and holds no widths, so the terms of a town's widths do not matter here.
"""
import json, os
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points
import near_ramps

REACH = 100      # as in site/route.js
UNNAMED = 'School or kindergarten'      # what the older file of Agios Nikolaos and Elounda calls one without a name

def schools(places, streets, kind='school'):
    """places and streets as in the data files. kind: "health" gives the health services in the same way, for build_homes.py."""
    lines = [near_ramps.metres(LineString(x['geometry']['coordinates'])) for x in streets]; tree = STRtree(lines); out = []
    for o, ground in near_ramps.sites([{'osm': None, **p, 'name': None if p['name'] in (UNNAMED, 'Health service') else p['name']} for p in places], kind):
        at = near_ramps.metres(Point(o['xy']))
        if at.distance(lines[tree.nearest(at)]) >= REACH - 1:
            street = lines[tree.nearest(ground)]
            if ground.distance(street) >= REACH - 1: continue
            at = nearest_points(ground, street)[0]
            o['xy'] = [round(v, 6) for v in near_ramps._deg(at.x, at.y)]
        out.append([o['name'], *o['xy']])
    return sorted(out, key=lambda s: (s[0] or '~', s[1:]))

def build(data, out, towns):
    for town, t in towns.items():
        if 'routes' not in t['tools']: continue
        file = t.get('file'); path = f'{data}/places/{file}.json' if file else f'{data}/places.json'; places = []
        if os.path.exists(path):
            with open(path, encoding='utf8') as f: places = json.load(f)
            if file: places = places['places']
        with open(f'{data}/{file or "segments"}.geojson', encoding='utf8') as f: streets = [x for x in json.load(f)['features'] if x['properties']['settlement'] == town or file]
        with open(f'{out}/{town}-schools.json', 'w', encoding='utf8') as f: json.dump(schools(places, streets), f, ensure_ascii=False, separators=(',', ':'))

def towns(out):
    """The towns that have schools to walk to."""
    names = [n[:-len('-schools.json')] for n in sorted(os.listdir(out)) if n.endswith('-schools.json')]
    return [n for n in names if os.path.getsize(f'{out}/{n}-schools.json') > 2]
