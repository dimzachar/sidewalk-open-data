"""The schools and health services that the search box finds by name, <out_dir>/named-places.json. scripts/build_site.py runs it with every build.

They are the kinds "school" and "health" of data/places/ and data/places.json, all from OpenStreetMap. Bus stops are left out, because most are named after their street.
Left out as well: a place without a name, the practice of one person (build_health.py), and a place with no mapped street within REACH m of its grounds.
Several names on the same grounds are one place (near_ramps.py). A place in the files of two towns is listed once, in the town of the nearer street,
and so are two of the same name within REACH m of each other.

Each place is [name, kind, town and district as a number in "places", longitude, latitude, id of the nearest stretch, metres from the grounds to it], and a 1 at the end where the
page /school or /hospital has a picture and a letter for it (build_school.py, build_hospital.py).
There are no widths in the file, so the terms of a town's widths do not matter here. Everybody gets the same file, so what is typed is never sent.
"""
import json, math, os
from shapely import STRtree
from shapely.geometry import LineString
import again, build_health, build_to_school, near_ramps

REACH = 100      # metres, as for the schools of the walking routes
KINDS = ('school', 'health')
GENERIC = {build_to_school.UNNAMED, 'Health service'}      # what the older file of Agios Nikolaos and Elounda calls a place without a name

def named(places, streets):
    """The named places of one data file, each with its nearest street. places and streets as in the data files."""
    lines = [near_ramps.metres(LineString(x['geometry']['coordinates'])) for x in streets]; tree = STRtree(lines)
    places = [{**p, 'osm': p.get('osm'), 'name': None if p['name'] in GENERIC else p['name']} for p in places]
    for kind in KINDS:
        for o, ground in near_ramps.sites(build_health.services(places), kind):
            if not o['name']: continue
            i = tree.nearest(ground); far = ground.distance(lines[i])
            if far <= REACH: yield {'name': o['name'], 'kind': kind, 'xy': o['xy'], 'osm': o['osm'], 'far': far, 'street': streets[i]['properties']}

def find(data, towns):
    """Where they lie, and the row of each: [name, kind, where it lies as a number, longitude, latitude, id of the nearest street, metres to it]."""
    found = []
    for file in dict.fromkeys(t.get('file') for t in towns.values()):
        path = f'{data}/places/{file}.json' if file else f'{data}/places.json'
        if not os.path.exists(path): continue
        with open(path, encoding='utf8') as f: places = json.load(f)
        streets = again.read(f'{data}/{file or "segments"}.geojson')['features']
        has_parts = {a for a, t in towns.items() if t.get('parts')}
        for o in named(places['places'] if file else places, streets):
            town = o['street']['settlement']; found.append({**o, 'at': (town, o['street']['district']) if town in has_parts else (town,)})
    found.sort(key=lambda o: o['far']); seen, rows, at = set(), [], {}
    for o in found:
        ids = {i for i in o['osm'] if i}
        twin = any(r[:3] == [o['name'], KINDS.index(o['kind']), at.get(o['at'])] and math.dist(near_ramps._m(*r[3:5]), near_ramps._m(*o['xy'])) < REACH for r in rows)
        if ids & seen or twin: continue
        x, y = (round(v, 5) for v in o['xy']); seen |= ids
        rows.append([o['name'], KINDS.index(o['kind']), at.setdefault(o['at'], len(at)), x, y, o['street']['id'], round(o['far'])])
    return list(at), sorted(rows)

def build(out, found, letters={}):
    """found: what find() gave. letters: for each kind, the places with a picture and a letter, as (town, lat, lon). Their rows end in a 1."""
    at, rows = found; rows = [r + [1] * ((at[r[2]][0], r[4], r[3]) in letters.get(KINDS[r[1]], ())) for r in rows]
    with open(f'{out}/named-places.json', 'w', encoding='utf8') as f:
        json.dump({'kinds': KINDS, 'places': at, 'named': rows}, f, ensure_ascii=False, separators=(',', ':'))
