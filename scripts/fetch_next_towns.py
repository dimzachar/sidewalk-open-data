"""Find the schools and health services beside a town's streets that stand in the next municipality, and write data/places_next_town.json: {read_on, towns: {town: {place: {el, en}}}}, each with its
OpenStreetMap id and the name of the municipality it is in. A survey ends at the boundary, so /school and /hospital count only the streets on the town's own side, and have to say so. The search
names the municipality too (build_places.py).
It does the same for the points of data/neighbourhoods.csv and writes data/neighbourhoods_next_town.json. No figure is given for the streets around those (build_neighbourhoods.py).
And for the places of data/landmarks.csv it writes data/landmarks_next_town.json, with "town" where that municipality is on the map too (build_landmarks.py).

pip install pyarrow, then python scripts/fetch_next_towns.py [<release>]        run it again after scripts/fetch_town_places.py, scripts/fetch_neighbourhoods.py and scripts/fetch_landmarks.py. A new town needs nothing here.
The boundaries are OpenStreetMap's, read from the "divisions" part of Overture Maps, where one place has all of Greece. fetch_second_names.py says more about its releases.
A town's own municipality is the one with most of its streets.

The streets themselves go in data/streets_next_town.json: {read_on, municipalities: {number: {el, en, town}}, towns: {town: {"in": {number: [stretches]}, "edge": {number: [stretches]}}}}.
in    all of the stretch lies more than CLEAR m inside the next municipality, so it is that one's street. The page says so, and the letter goes there
edge  not so, but at least half of the stretch is within ALONG m of the next municipality, or in it. Such a street often belongs to both, and the line on the map may be off by some metres.
      It stays with the town, and the page says that the boundary is here
No stretch is taken out or gets another id: links, printed codes and the presses on "I can't pass here" have them.
"""
import datetime, json, os, re, subprocess, sys
from collections import Counter, defaultdict
from shapely import STRtree, wkb
from shapely.geometry import LineString, Point, Polygon
import again, build_landmarks, build_neighbourhoods, near_ramps, town_files
from fetch_second_names import RELEASE

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
# A school that carries the town's name is the town's, also where it stands a few metres outside. The name of the municipality is looked for by itself; these are what else schools are called after
NAMED = {'athens': ('Αθηνών',), 'ilioupoli': ('Ηλιούπολη', 'Ηλιουπόλεως'), 'irakleio': ('Ηρακλείου',), 'stavroupoli': ('Σταυρούπολης', 'Πολίχνης')}

CLEAR, ALONG = 30, 10      # metres

def municipalities(release):
    """The number of its relation in OpenStreetMap, its Greek name and its area, for each municipality."""
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region='us-west-2', proxy_options=os.environ.get('HTTPS_PROXY'))
    rows = ds.dataset(f'overturemaps-us-west-2/release/{release}/theme=divisions/type=division_area/', filesystem=s3).to_table(
        filter=(pc.field('country') == 'GR') & (pc.field('subtype') == 'county'), columns=['names', 'geometry', 'sources']).to_pylist()
    if len(rows) < 320: sys.exit(f'only {len(rows)} municipalities: Greece has 332')
    return [(re.match(r'r(\d+)', x['sources'][0]['record_id'])[1], x['names']['primary'], wkb.loads(x['geometry'])) for x in rows]

def called(numbers):
    """The Greek and English names of these relations."""
    got = subprocess.run(['curl', '-sSf', '--compressed', '-m', '60', '-A', 'sidewalk-width-map', f'https://api.openstreetmap.org/api/0.6/relations.json?relations={",".join(sorted(numbers))}'], capture_output=True, check=True).stdout
    return {str(r['id']): {'el': r['tags']['name'], 'en': r['tags']['name:en']} for r in json.loads(got)['elements']}

def streets_across(rows, own, all_of, tree):
    """The stretches of one town that lie in the next municipality or along the boundary with it."""
    area = {m[0]: m[2] for m in all_of}[own]; found = {'in': defaultdict(list), 'edge': defaultdict(list)}
    for x, line in rows:
        near = [all_of[i] for i in tree.query(line, 'dwithin', ALONG) if all_of[i][0] != own]
        if not near: continue
        most, m = max(((line.intersection(m[2]).length, m) for m in near), key=lambda k: k[0])
        if area.distance(line) > CLEAR and most > .5 * line.length: found['in'][m[0]].append(x['properties']['id']); continue
        long, m = max(((line.intersection(m[2].buffer(ALONG)).length, m) for m in near), key=lambda k: k[0])
        if long >= .5 * line.length: found['edge'][m[0]].append(x['properties']['id'])
    return {k: v for k, v in found.items() if v}

def write_streets(found, own, known):
    town_of = {n: t for t, n in own.items() if t not in ('agios-nikolaos', 'elounda')}; used = sorted({n for x in found.values() for k in x.values() for n in k})
    part = lambda x: ',\n'.join(f'  {json.dumps(k)}: {{\n' + ',\n'.join(f'   {json.dumps(n)}: {json.dumps(sorted(ids))}' for n, ids in sorted(v.items())) + '\n  }' for k, v in x.items())
    with open(f'{DATA}/streets_next_town.json', 'w', encoding='utf8') as f:
        f.write('{"read_on": "%s", "municipalities": {\n' % datetime.date.today() + ',\n'.join(f' {json.dumps(n)}: {json.dumps({**known[n], **({"town": town_of[n]} if n in town_of else {})}, ensure_ascii=False)}' for n in used)
                + '\n}, "towns": {\n' + ',\n'.join(f' {json.dumps(t)}: {{\n{part(x)}\n }}' for t, x in found.items() if x) + '\n}}\n')

def write(file, out):
    with open(f'{DATA}/{file}.json', 'w', encoding='utf8') as f:
        f.write('{"read_on": "%s", "towns": {\n' % datetime.date.today() + ',\n'.join(f'{json.dumps(t)}: {{\n' + ',\n'.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in sorted(x.items())) + '\n}' for t, x in out.items() if x) + '\n}}\n')

def main():
    all_of = municipalities(sys.argv[1] if len(sys.argv) > 1 else RELEASE); tree = STRtree([m[2] for m in all_of]); where = lambda p: next((all_of[i] for i in tree.query(p, 'within')), None)
    towns = {t: x['map'] for t, x in town_files.files(DATA).items()}; long = {t: Counter() for t in towns}; streets = defaultdict(list)
    flat = [(n, name, near_ramps.metres(area)) for n, name, area in all_of]; flat_tree = STRtree([m[2] for m in flat])
    for file in dict.fromkeys(t.get('file') for t in towns.values()):
        for x in again.read(f'{DATA}/{file or "segments"}.geojson')['features']:
            line = LineString(x['geometry']['coordinates']); m = where(line.interpolate(.5, normalized=True))
            line = near_ramps.metres(line); streets[x['properties']['settlement']].append((x, line))
            if m: long[x['properties']['settlement']][m[0]] += line.length
    own = {t: max(n, key=n.get) for t, n in long.items()}
    across = {t: streets_across(rows, own[t], flat, flat_tree) for t, rows in sorted(streets.items())}
    areas, places, marks = ({t: {} for t in sorted(towns)} for _ in range(3)); texts = town_files.texts(DATA, os.path.join(DATA, '..', 'site'))
    for r, name, town, *_ in build_neighbourhoods.find(DATA, towns, texts):
        m = where(Point(float(r['lon']), float(r['lat'])))
        if m and m[0] != own[town]: areas[town][r['osm']] = m[0]
    for r, town, at, *_ in build_landmarks.find(DATA, towns, texts):
        m = where(Point(at)) or where(Point(float(r['lon']), float(r['lat'])))      # a jetty in the sea lies in none
        if m and m[0] != own[town]: marks[town][r['osm']] = m[0]
    greek = {n: name for n, name, _ in all_of}
    for town in places:
        if not os.path.exists(path := f'{DATA}/places/{town}.json'): continue      # Agios Nikolaos and Elounda, far from any boundary
        names = '|'.join(map(re.escape, (*re.split(r'\s+[-–]\s+|(?<=\w)-(?=\w)', greek[own[town]].removeprefix('Δήμος ')), *NAMED.get(town, ()))))
        with open(path, encoding='utf8') as f: near = [p for p in json.load(f)['places'] if p['kind'] in ('school', 'health')]
        for p in near:
            m = where(Polygon(p['outline']).buffer(0).representative_point() if 'outline' in p else Point(p['xy']))
            if m and m[0] != own[town] and not (p['kind'] == 'school' and re.search(names, p['name'] or '')): places[town][p['osm']] = m[0]
        if places[town]: print(town, len(places[town]), 'of', len(near))
    known = called({n for x in (*areas.values(), *places.values(), *marks.values()) for n in x.values()} | {n for x in across.values() for k in x.values() for n in k})
    write_streets(across, own, known); print({t: {k: sum(map(len, v.values())) for k, v in x.items()} for t, x in across.items() if x})
    for file, found in (('neighbourhoods_next_town', areas), ('places_next_town', places)): write(file, {t: {k: known[n] for k, n in x.items()} for t, x in found.items()})
    town_of = {n: t for t, n in own.items() if t not in ('agios-nikolaos', 'elounda')}
    write('landmarks_next_town', {t: {k: {**known[n], **({'town': town_of[n]} if n in town_of else {})} for k, n in x.items()} for t, x in marks.items()})

if __name__ == '__main__': main()
