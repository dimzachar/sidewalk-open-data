"""The schools and health services that the search box finds by name, <out_dir>/named-places.json. scripts/build_site.py runs it with every build.

They are the kinds "school" and "health" of data/places/ and data/places.json, all from OpenStreetMap. Bus stops are left out, because most are named after their street.
Left out as well: a place without a name, the practice of one person (build_health.py), and a place with no mapped street within REACH m of its grounds.
Several names on the same grounds are one place (near_ramps.py). A place in the files of two towns is listed once, in the town of the nearer street,
and so are two of the same name within REACH m of each other.

Each place is [name, kind, town and district as a number in "places", longitude, latitude, id of the nearest stretch, metres from the grounds to it], and a 1 at the end where the
page /school or /hospital has a picture and a letter for it (build_school.py, build_hospital.py).

Where a place stands in the municipality next door (fetch_next_towns.py), "next" has the number of its row and that of its municipality in "towns", each as [English, Greek].

A hospital further from every mapped street is in data/hospitals_outside.json (fetch_hospitals.py). It goes in "outside", so that the search can say where it lies and that the map has no
street around it: [name, town and district of the nearest mapped street, longitude, latitude, id of that street, metres to it, its other names, the towns within AROUND m].
There are no widths in the file, so the terms of a town's widths do not matter here. Everybody gets the same file, so what is typed is never sent.
"""
import json, math, os
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
import again, build_health, build_to_school, near_ramps

REACH = 100      # metres, as for the schools of the walking routes
AROUND = 6000    # metres: people may type any of these towns beside the name of the hospital
KINDS = ('school', 'health')
GENERIC = {build_to_school.UNNAMED, 'Health service'}      # what the older file of Agios Nikolaos and Elounda calls a place without a name

def named(places, streets, lines, tree):
    """The named places of one data file, each with its nearest street. places and streets as in the data files, lines and tree the streets in metres."""
    places = [{**p, 'osm': p.get('osm'), 'name': None if p['name'] in GENERIC else p['name']} for p in places]
    for kind in KINDS:
        for o, ground in near_ramps.sites(build_health.services(places), kind):
            if not o['name']: continue
            i = tree.nearest(ground); far = ground.distance(lines[i])
            if far <= REACH: yield {'name': o['name'], 'kind': kind, 'xy': o['xy'], 'osm': o['osm'], 'far': far, 'street': streets[i]['properties']}

def find(data, towns):
    """Where they lie, the row of each: [name, kind, where it lies as a number, longitude, latitude, id of the nearest street, metres to it], and the rows of the hospitals outside the streets."""
    found = []; path = f'{data}/hospitals_outside.json'; away = []
    with open(f'{data}/places_next_town.json', encoding='utf8') as f: border = json.load(f)['towns']
    if os.path.exists(path):
        with open(path, encoding='utf8') as f: away = [(h, near_ramps.metres(Polygon(h['outline']) if 'outline' in h else Point(h['xy'])), []) for h in json.load(f)['places']]
    for file in dict.fromkeys(t.get('file') for t in towns.values()):
        streets = again.read(f'{data}/{file or "segments"}.geojson')['features']; lines = [near_ramps.metres(LineString(x['geometry']['coordinates'])) for x in streets]; tree = STRtree(lines)
        has_parts = {a for a, t in towns.items() if t.get('parts')}; where = lambda p: (p['settlement'], p['district']) if p['settlement'] in has_parts else (p['settlement'],)
        for _, ground, near in away:
            i = tree.nearest(ground); near.append((ground.distance(lines[i]), where(streets[i]['properties']), streets[i]['properties']['id']))
        path = f'{data}/places/{file}.json' if file else f'{data}/places.json'
        if not os.path.exists(path): continue
        with open(path, encoding='utf8') as f: places = json.load(f)
        for o in named(places['places'] if file else places, streets, lines, tree): found.append({**o, 'at': where(o['street']), 'next': next((border[file][i] for i in o['osm'] if i in border.get(file, ())), None)})
    found.sort(key=lambda o: o['far']); seen, rows, at, beside = set(), [], {}, {}
    for o in found:
        ids = {i for i in o['osm'] if i}
        twin = any(r[:3] == [o['name'], KINDS.index(o['kind']), at.get(o['at'])] and math.dist(near_ramps._m(*r[3:5]), near_ramps._m(*o['xy'])) < REACH for r in rows)
        if ids & seen or twin: continue
        x, y = (round(v, 5) for v in o['xy']); seen |= ids
        rows.append([o['name'], KINDS.index(o['kind']), at.setdefault(o['at'], len(at)), x, y, o['street']['id'], round(o['far'])])
        if o['next']: beside[tuple(rows[-1])] = [o['next']['en'], o['next']['el']]
    outside = []
    for h, _, near in away:
        near.sort(); far, town, street = near[0]
        if h['osm'] in seen: continue
        row = [h['name'], at.setdefault(town, len(at)), *(round(v, 5) for v in h['xy']), street, round(far)]
        if far <= REACH: rows.append([row[0], KINDS.index('health'), *row[1:]])      # a newer town has streets around it
        else: outside.append([*row, h.get('also', []), [at.setdefault(t, len(at)) for m, t, _ in near[1:] if m <= AROUND]])
    return list(at), sorted(rows), outside, beside

def build(out, found, letters={}):
    """found: what find() gave. letters: for each kind, the places with a picture and a letter, as (town, lat, lon). Their rows end in a 1."""
    at, rows, outside, beside = found; names = sorted({tuple(n) for n in beside.values()}); nearby = {i: names.index(tuple(beside[tuple(r)])) for i, r in enumerate(rows) if tuple(r) in beside}; rows = [r + [1] * ((at[r[2]][0], r[4], r[3]) in letters.get(KINDS[r[1]], ())) for r in rows]
    with open(f'{out}/named-places.json', 'w', encoding='utf8') as f:
        json.dump({'kinds': KINDS, 'places': at, 'named': rows, 'outside': outside, 'towns': names, 'next': nearby}, f, ensure_ascii=False, separators=(',', ':'))
