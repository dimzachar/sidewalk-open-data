"""Read all 332 municipalities of Greece with their main towns and islands, and write data/municipalities.json, so that the search box can say of each that it is not on the map (build_coverage.py):

municipalities  {id: {osm, el, en, inventory}}: id is the one of town_files.municipality_id(), and inventory its name in data/inventory/, where it was checked
places          [Greek name, English name, id of the municipality, OpenStreetMap id, longitude, latitude]: every place that OpenStreetMap calls a town, the seat of each municipality, a place whose name
                is a part of its municipality's, as Βουλιαγμένη, and those of MORE. And each island that lies in one municipality and has a village, with its west, south, east and north ends
                instead of the point

pip install pyarrow, then python scripts/fetch_municipalities.py [<release>]        run it again when a municipality is added to data/inventory/. A new town of a municipality that is there needs nothing.
The boundaries and islands are OpenStreetMap's, read from Overture Maps as in fetch_next_towns.py. The towns are those of data/neighbourhoods.csv.
"""
import csv, datetime, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from shapely import STRtree, wkb
from shapely.geometry import Point
import build_coverage, fetch_landmarks, fetch_next_towns, town_files
from one_alphabet import english, greek
from fetch_second_names import RELEASE

DATA = fetch_next_towns.DATA
# names of the inventory that are not the ones of OpenStreetMap
CALLED = {'Maroussi': 'Marousi', 'Egaleo': 'Aigaleo', 'Marathon': 'Marathonas', 'Irakleio (Attica)': 'Iraklio Attikis', 'Papagou-Cholargos': 'Papagos Cholargos', 'Zografou': 'Zografos',
          'Nea Filadelfeia-Nea Chalkidona': 'Nea Philadelfia Chalkidona', 'Lykovrysi-Pefki': 'Likovrisi Pefki', 'Messolonghi': 'Mesolongi', 'Livadeia': 'Livadia', 'Delphi (Amfissa)': 'Delphi', 'Alonissos': 'Alonnisos',
          'Ampelokipoi-Menemeni': 'Ampelokipi Menemeni', 'Pella (Giannitsa)': 'Pella', 'Oraiokastro': 'Oreokastro', 'Alexandreia': 'Alexandria', 'Eordaia (Ptolemaida)': 'Eordaia', 'Lagkadas': 'Lagadas', 'Thasos': 'Thassos',
          'Rethymno': 'Rethymnon', 'Naxos and Small Cyclades': 'Naxos and the Lesser Cyclades', 'West Lesvos': 'Western Lesvos', 'East Samos': 'Eastern Samos', 'Ikaria': 'Icaria', 'Hersonissos': 'Chersonissos',
          'Xylokastro-Evrostini': 'Xylokastro Evrostina', 'Kymi-Aliveri': 'Kymi Aliveri Anna'}
# villages and second names that people know better than the seat: the place as it is in the source, and what else it is called
MORE = {('Οία', 'thira-santorini'): None, ('Γαλαξίδι', 'delphi-amfissa'): None, ('Μεγίστη', 'meyisti'): ('Καστελλόριζο', 'Kastellorizo'), ('Πάνω Κουφονήσι', 'naxos-and-small-cyclades'): ('Κουφονήσια', 'Koufonisia'), ('Παξός', 'paxos'): ('Παξοί', 'Paxi')}
LEFT_OUT = 'Χώρα', 'Χωριό', 'Παραλία', 'Ευαγγελισμός'      # somebody who types these means something else
KINDS = ('town', 'village', 'suburb', 'quarter', 'hamlet')      # of two places with one name, the seat is the first of these

def relations(numbers):
    get = lambda some: json.loads(subprocess.run(['curl', '-sSf', '--compressed', '-m', '60', '-A', 'sidewalk-width-map', f'https://api.openstreetmap.org/api/0.6/{some}'], capture_output=True, check=True).stdout)['elements']
    found = [r for i in range(0, len(numbers), 100) for r in get('relations.json?relations=' + ','.join(numbers[i:i + 100]))]
    seats = {str(r['id']): m['ref'] for r in found for m in r['members'] if m['role'] == 'admin_centre' and m['type'] == 'node'}
    nodes = {n['id']: n for n in get('nodes.json?nodes=' + ','.join(str(n) for n in sorted(set(seats.values()))))}
    return {str(r['id']): (r['tags'], nodes.get(seats.get(str(r['id'])))) for r in found}

def islands(release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region='us-west-2', proxy_options=os.environ.get('HTTPS_PROXY')); at = lambda side: pc.field('bbox', side); west, south, east, north = fetch_landmarks.BOX
    return ds.dataset(f'overturemaps-us-west-2/release/{release}/theme=base/type=land/', filesystem=s3).to_table(
        filter=(at('xmin') > west) & (at('ymin') > south) & (at('xmax') < east) & (at('ymax') < north) & (pc.field('class') == 'island') & pc.field('names', 'primary').is_valid(), columns=['names', 'sources', 'geometry']).to_pylist()

def inventory():
    return [m['municipality'] for n in sorted(os.listdir(f'{DATA}/inventory')) for m in json.load(open(f'{DATA}/inventory/{n}', encoding='utf8'))]

def main():
    release = (sys.argv[1:] or [RELEASE])[0]
    with ThreadPoolExecutor(2) as pool: areas, isles = pool.submit(fetch_next_towns.municipalities, release), pool.submit(islands, release); areas, isles = areas.result(), isles.result()
    assert len(areas) == 332, len(areas)
    tags = relations([m[0] for m in areas]); short = {n: re.sub('^Municipality of | Municipality$', '', english(t['name:en'])).strip() for n, (t, _) in tags.items()}
    checked, wanted = {}, {n: build_coverage.words(name) - {'and'} for n, name in short.items()}
    for name in inventory():
        own = build_coverage.words(CALLED.get(name, name)) - {'and'}; fit = [n for n, w in wanted.items() if w == own] or [n for n, w in wanted.items() if own <= w] or [n for n, w in wanted.items() if w <= own]
        if len(fit) != 1: print('no single match:', name, [short[n] for n in fit]); continue
        assert fit[0] not in checked, (name, checked[fit[0]]); checked[fit[0]] = name
    ids = {n: town_files.municipality_id(checked.get(n, short[n])) for n in short}; assert len(set(ids.values())) == 332
    tree = STRtree([m[2] for m in areas]); where = lambda p: next((areas[i][0] for i in tree.query(p, 'within')), None); places = {}
    with open(f'{DATA}/neighbourhoods.csv', encoding='utf8') as f: rows = [(r, Point(float(r['lon']), float(r['lat']))) for r in csv.DictReader(f)]
    def add(el, en, n, osm, at):
        if not el or not n or el in LEFT_OUT: return
        places.setdefault((el, ids[n]), [el, en, ids[n], osm, *(round(v, 5) for v in at)]); second = MORE.get((el, ids[n]))
        if second: places.setdefault((second[0], ids[n]), [*second, *places[el, ids[n]][2:]])
    parts = {n: {part for name in (short[n], checked.get(n, '')) for part in map(frozenset, map(build_coverage.words, re.split(' and |[-(]', name))) if part} for n in short}
    for r, p in rows:
        if r['kind'] not in KINDS or not re.search('[α-ωά-ώ]', r['name'].lower()): continue
        n = where(p)
        if n and (r['kind'] == 'town' or (r['name'], ids[n]) in MORE or len(parts[n]) > 1 and frozenset(build_coverage.words(r['name_en'])) in parts[n]): add(r['name'], r['name_en'], n, r['osm'], (p.x, p.y))
    for n, (_, seat) in tags.items():
        if seat and 'name' in seat['tags']: add(greek(seat['tags'].get('name:el', seat['tags']['name'])), english(seat['tags'].get('name:en', '')), n, f"n{seat['id']}", (seat['lon'], seat['lat']))
        else: print('no seat:', short[n])
    inhabited = STRtree([p for r, p in rows if r['kind'] in KINDS])
    for x in isles:
        shape = wkb.loads(x['geometry'])
        if not len(inhabited.query(shape, 'contains')): continue
        share = {areas[i][0]: areas[i][2].intersection(shape).area for i in tree.query(shape, 'intersects')}; most = max(share, key=share.get, default=None)
        common = dict(x['names']['common'] or []); el = greek(common.get('el', x['names']['primary']))
        if most and share[most] > .95 * sum(share.values()) and re.search('[α-ωά-ώ]', el.lower()): add(el, english(common.get('en', '')), most, x['sources'][0]['record_id'].split('@')[0], shape.bounds)
    with open(f'{DATA}/municipalities.json', 'w', encoding='utf8') as f:
        f.write('{"read_on": "%s", "municipalities": {\n' % datetime.date.today() + ',\n'.join(f' {json.dumps(ids[n])}: ' + json.dumps({'osm': f'r{n}', 'el': tags[n][0]['name'], 'en': f'Municipality of {short[n]}', **({'inventory': checked[n]} if n in checked else {})}, ensure_ascii=False) for n in sorted(ids, key=ids.get))
                + '\n}, "places": [\n' + ',\n'.join(' ' + json.dumps(v, ensure_ascii=False) for _, v in sorted(places.items())) + '\n]}\n')
    print(len(checked), 'checked,', len(places), 'places')

if __name__ == '__main__': main()
