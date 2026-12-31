"""The well-known places that the search box finds by name, <out_dir>/landmarks.json: museums, stations, harbours, town halls and so on. scripts/build_site.py runs it with every build.

They are the places of data/landmarks.csv (OpenStreetMap, see fetch_landmarks.py) that reach within REACH m of a mapped street. The page only moves the map there, as for a neighbourhood
(build_neighbourhoods.py), and says what kind of place it is. A large one, such as a harbour, is a few hundred metres wide: where its middle is further than REACH m from every mapped street,
the map goes to the side nearest to a street. Its town is that of the nearest street, or the municipality it stands in, when that is on the map too and has a street within ACROSS m
(data/landmarks_next_town.json, see fetch_next_towns.py), and that of a harbour is the town it is named after. The harbour of Piraeus is otherwise one of Keratsini.
Those of BIG are kept up to FAR m from the mapped streets, as the stadium Karaiskakis, and the list says how far.

Left out: the same place mapped twice, a metro station that is a railway station too, a square or park that is found already as a neighbourhood, and a square that is a street with that name.

Each one is [name, English name or "", number in "kinds", town in "places" as a number, longitude, latitude, its other names, the districts within AROUND m when there are several,
the municipality {el, en} where that is not the town's own, and the metres to the nearest mapped street where they are more than REACH]. What is missing at the end is left out, and 0 stands for nothing in between. Everybody gets the same file, so what is typed is never sent.
"""
import csv, json, unicodedata
from collections import defaultdict
from shapely import STRtree
from shapely.geometry import LineString, Point, box
from shapely.ops import nearest_points
from pyproj import Transformer
import again
from build_neighbourhoods import AROUND
from near_ramps import metres

REACH, FAR, ACROSS, SAME, TWICE = 250, 1000, 1100, 1000, 500      # metres
BIG = {'metro', 'train', 'harbour', 'bus', 'town_hall', 'university', 'museum', 'stadium'}      # looked for by name also where no mapped street is near
KINDS = ('metro', 'train', 'harbour', 'bus', 'town_hall', 'university', 'museum', 'stadium', 'sight', 'theatre', 'beach', 'park', 'square', 'old_train')      # of two that fit equally well, the first goes first
STATION = ('metro', 'train', 'old_train')
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform
plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if not unicodedata.combining(c)).replace('ς', 'σ').strip()

def read(data):
    with open(f'{data}/landmarks.csv', encoding='utf8') as f: return list(csv.DictReader(f))

def find(data, towns, texts, own=None):
    """Each place with mapped streets: its row of the data, its town, its point as (lon, lat), its district or None, every district within AROUND m, and how far the nearest street is.
    own: {town: {place: the municipality it stands in}}, where that is not the town's own."""
    streets = []
    for file in dict.fromkeys(t.get('file') for t in towns.values()): streets += again.read(f'{data}/{file or "segments"}.geojson')['features']
    lines = [metres(LineString(x['geometry']['coordinates'])) for x in streets]; tree = STRtree(lines); of, named = defaultdict(list), defaultdict(list)
    for i, x in enumerate(streets):
        of[x['properties']['settlement']].append(i)
        if x['properties'].get('street_name'): named[x['properties']['settlement'], plain(x['properties']['street_name'])].append(lines[i])
    trees = {}; seen = defaultdict(list); stems = {plain(texts[f'area.{t}']['el'])[:-2]: t for t in of}; to = lambda t, at: lines[of[t][trees.setdefault(t, STRtree([lines[n] for n in of[t]])).nearest(at)]]
    for r in sorted(read(data), key=lambda r: (KINDS.index(r['kind']), -float(r['wide'] or 0) * float(r['high'] or 0))):      # of two with one name the larger stays, as a harbour and not its jetty
        lon, lat, w, h = (float(r[k] or 0) for k in ('lon', 'lat', 'wide', 'high')); at = metres(Point(lon, lat)); i = tree.nearest(at); town = streets[i]['properties']['settlement']
        whole = metres(box(lon - w / 2, lat - h / 2, lon + w / 2, lat + h / 2)) if w else at; line = lines[i]; name = plain(r['name'])
        if at.distance(line) > REACH: i = tree.nearest(whole); line = lines[i]; town = streets[i]['properties']['settlement']
        called = r['kind'] == 'harbour' and next((t for s, t in stems.items() if len(s) > 4 and s in name and whole.distance(to(t, whole)) <= ACROSS), None)
        if called and called != town: town = called; line = to(town, whole)
        far = whole.distance(line)
        if far > REACH and not called and (r['kind'] not in BIG or far > FAR): continue
        if w and at.distance(line) > REACH and far <= REACH: at = nearest_points(whole, line)[0]; lon, lat = (round(v, 5) for v in to_ll(at.x, at.y))
        far = round(tree.geometries[tree.nearest(at)].distance(at))
        if far > ACROSS: continue
        other = ((own or {}).get(town, {}).get(r['osm']) or {}).get('town')
        if not called and other in of and at.distance(to(other, at)) <= ACROSS: town = other
        kind = 'station' if r['kind'] in STATION else r['kind']; itself = [plain(texts[f'area.{town}'][l]) for l in ('el', 'en')]
        bare = name in itself; near = lambda n: SAME * 2 if name == n or (bare and kind == 'harbour' and itself[0][:-2] in n) else TWICE if bare else 0
        if any(at.distance(p) < near(n) for n, p in seen[town, kind]): continue      # "Ραφήνα", one of ten jetties, beside the harbour itself. The metro station Περιστέρι is a place of its own
        if any(at.distance(p) < TWICE and (name in n or n in name) and min(len(n), len(name)) > 5 for n, p in seen[town, kind]): continue
        if kind == 'square' and any(at.distance(l) < SAME / 2 for l in named[town, name]): continue
        seen[town, kind].append((name, at)); part, near = None, ()
        if towns[town].get('parts'):
            ring, long = at.buffer(AROUND), {}
            for n in tree.query(ring):
                p = streets[n]['properties']
                if p['settlement'] == town: long[p['district']] = long.get(p['district'], 0) + lines[n].intersection(ring).length
            if any(long.values()): part = max(sorted(long), key=long.get); near = sorted(n for n in long if long[n])
            else: part = streets[min(of[town], key=lambda n: lines[n].distance(at))]['properties']['district']      # far from its streets: the district nearest to it
        yield r, town, (lon, lat), part, near, far

def build(data, out, towns, texts):
    """Runs after build_neighbourhoods.py, whose file it reads."""
    places, rows = {}, []; flat = lambda lon, lat: metres(Point(lon, lat)); known = defaultdict(list)
    with open(f'{out}/neighbourhoods.json', encoding='utf8') as f: file = json.load(f)
    for name, _, _, i, lon, lat, *_ in file['named']: known[file['places'][i][0], plain(name)].append(flat(lon, lat))
    with open(f'{data}/landmarks_next_town.json', encoding='utf8') as f: border = json.load(f)['towns']
    for r, town, (lon, lat), part, near, far in find(data, towns, texts, border):
        if r['kind'] in ('square', 'park') and any(flat(lon, lat).distance(p) < SAME for p in known[town, plain(r['name'])]): continue
        next_to = next((x[r['osm']] for x in border.values() if r['osm'] in x), None); beside = next_to and next_to.get('town') != town and {k: next_to[k] for k in ('el', 'en')}
        row = [r['name'], r['name_en'], KINDS.index(r['kind']), places.setdefault((town, part) if part else (town,), len(places)), lon, lat, r['also'].split(';') if r['also'] else 0, near if len(near) > 1 else 0, beside or 0, far if far > REACH else 0]
        while not row[-1] and len(row) > 6: row.pop()
        rows.append(row)
    with open(f'{out}/landmarks.json', 'w', encoding='utf8') as f: json.dump({'kinds': KINDS, 'places': list(places), 'named': rows}, f, ensure_ascii=False, separators=(',', ':'))
