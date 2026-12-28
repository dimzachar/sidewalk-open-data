"""The neighbourhoods, squares and villages that the search box finds by name, <out_dir>/neighbourhoods.json. scripts/build_site.py runs it with every build.

They are the points of data/neighbourhoods.csv (OpenStreetMap, see fetch_neighbourhoods.py) with a mapped street within REACH m.
A point says where the middle is and nothing about the borders, so the page only moves the map there. Its town is that of the nearest street.
In a town with districts it goes to the one with the most street length within AROUND m, because the page shows one district and Παγκράτι lies where two meet.
Left out: a name without Greek letters, which repeats a Greek one, a town's own name, and a second point of the same name within SAME m.
So is "Συνοικία Παγκρατίου" (quarter of Pagrati) beside Παγκράτι.

Each one is [name, English name or "", 1 for a suburb, town in "places" as a number, longitude, latitude, the districts within AROUND m
when there are several, for site/features/around-here.js, and the municipality {el, en} where that is not the town's own], the largest kinds first.
Those last ones (data/neighbourhoods_next_town.json, see fetch_next_towns.py) are found and lead to the map, but get no figure: the streets on their own side of the boundary are not measured here. Everybody gets the same file, so what is typed is never sent.
"""
import csv, json, re
from shapely import STRtree
from shapely.geometry import LineString, Point
from near_ramps import metres

REACH, AROUND, SAME = 250, 400, 2000      # metres
SIZES = ('town', 'suburb', 'village', 'quarter', 'neighbourhood', 'hamlet')
GREEK = re.compile('[α-ωά-ώΑ-Ω]')

def read(data):
    with open(f'{data}/neighbourhoods.csv', encoding='utf8') as f: return list(csv.DictReader(f))

def find(data, towns, texts):
    """Each neighbourhood with mapped streets: its row of the data, its name, its town, its district or None, and every district within AROUND m."""
    streets = []
    for file in dict.fromkeys(t.get('file') for t in towns.values()):
        with open(f'{data}/{file or "segments"}.geojson', encoding='utf8') as f: streets += json.load(f)['features']
    lines = [metres(LineString(x['geometry']['coordinates'])) for x in streets]; tree = STRtree(lines)
    called = {a: set(texts[f'area.{a}'].values()) for a in towns}; seen = {}
    for r in sorted(read(data), key=lambda r: SIZES.index(r['kind'])):
        name = ' '.join(re.sub('^I(?=[α-ωά-ώ])', 'Ι', re.sub("^'Α", 'Ά', r['name'])).split())      # a mark or a Latin letter typed for a Greek one
        at = metres(Point(float(r['lon']), float(r['lat']))); i = tree.nearest(at)
        if at.distance(lines[i]) > REACH or not GREEK.search(name) or name.lower() == 'πλατεία': continue
        town = streets[i]['properties']['settlement']
        if name in called[town] or any(at.distance(o) < SAME for o in seen.get((name, town), ())): continue
        quarter = name.removeprefix('Συνοικία ')
        if quarter != name and any(a == town and quarter[:5] in n and at.distance(o) < SAME for (n, a), ps in seen.items() for o in ps): continue
        seen.setdefault((name, town), []).append(at); part, near = None, ()
        if towns[town].get('parts'):
            ring, long = at.buffer(AROUND), {}
            for n in tree.query(ring):
                p = streets[n]['properties']
                if p['settlement'] == town: long[p['district']] = long.get(p['district'], 0) + lines[n].intersection(ring).length
            part = max(sorted(long), key=long.get); near = sorted(n for n in long if long[n])
        yield r, name, town, part, near

def build(data, out, towns, texts):
    places, rows = {}, []
    with open(f'{data}/neighbourhoods_next_town.json', encoding='utf8') as f: border = json.load(f)['towns']
    for r, name, town, part, near in find(data, towns, texts):
        rows.append([name, r['name_en'], int(r['kind'] == 'suburb'), places.setdefault((town, part) if part else (town,), len(places)), float(r['lon']), float(r['lat']), *([near] if len(near) > 1 or r['osm'] in border.get(town, ()) else []), *([border[town][r['osm']]] if r['osm'] in border.get(town, ()) else [])])
    with open(f'{out}/neighbourhoods.json', 'w', encoding='utf8') as f:
        json.dump({'places': list(places), 'named': rows}, f, ensure_ascii=False, separators=(',', ':'))
