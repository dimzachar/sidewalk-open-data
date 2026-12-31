"""Fetch the names of all neighbourhoods and villages of Greece, for the search box.

Usage : pip install pyarrow, then python scripts/fetch_neighbourhoods.py [<release>]     (writes data/neighbourhoods.csv; run it again for newer names, and scripts/one_alphabet.py after it)

They are points of OpenStreetMap (place=suburb, quarter, neighbourhood, village and so on), read from the "divisions" of Overture Maps, because one file there
has the whole country. A release stays online for about two months: https://docs.overturemaps.org/release/latest/ names the newest. Points that Overture has from elsewhere are left out.
A new town needs nothing here: build_neighbourhoods.py picks the points that have mapped streets.

name        as OpenStreetMap has it, nearly always Greek
name_en     its English name there, blank when it has none
kind        suburb, quarter or neighbourhood (from large to small), town, village or hamlet
osm         the OpenStreetMap element, such as n6451400978. Several with "+" between them: a place that OpenStreetMap has only in parts (PARTS), at the middle of them
"""
import csv, json, os, subprocess, sys
RELEASE = '2026-12-16.0'
MISSED = ('n2096026721',)      # Ψυρρή, a neighbourhood that Overture leaves out, perhaps because it is mapped as a sight too. Asked for by itself
PARTS = {('Παλιά Πόλη', 'Old Town', 'quarter'): ('n1410373774', 'n2530100171', 'n2530100205', 'n293123934')}      # the old town of Chania: Σπλάντζια, Εβραϊκή, Τοπανάς and Καστέλλι
KIND = {'macrohood': 'suburb', 'neighborhood': 'quarter', 'microhood': 'neighbourhood'}      # Overture's word: OpenStreetMap's

def rows(release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region='us-west-2', proxy_options=os.environ.get('HTTPS_PROXY'))
    box = pc.field('bbox', 'xmin') > 19.3, pc.field('bbox', 'xmax') < 28.4, pc.field('bbox', 'ymin') > 34.7, pc.field('bbox', 'ymax') < 41.9
    table = ds.dataset(f'overturemaps-us-west-2/release/{release}/theme=divisions/type=division/', filesystem=s3).to_table(
        filter=box[0] & box[1] & box[2] & box[3] & (pc.field('country') == 'GR'), columns=['names', 'subtype', 'class', 'bbox', 'sources'])
    for x in table.to_pylist():
        kind = KIND.get(x['subtype']) or (x['subtype'] == 'locality' and x['class']); source = x['sources'][0]
        if not kind or kind == 'city' or source['dataset'] != 'OpenStreetMap': continue
        b = x['bbox']
        yield {'name': x['names']['primary'], 'name_en': dict(x['names']['common'] or []).get('en', ''), 'kind': kind, 'osm': source['record_id'].split('@')[0],
               'lon': round((b['xmin'] + b['xmax']) / 2, 5), 'lat': round((b['ymin'] + b['ymax']) / 2, 5)}

def missed():
    for i in MISSED:
        x = json.loads(subprocess.run(['curl', '-sSf', '--compressed', '-m', '60', '-A', 'sidewalk-width-map', f'https://api.openstreetmap.org/api/0.6/node/{i[1:]}.json'], capture_output=True, check=True).stdout)['elements'][0]; tags = x['tags']
        yield {'name': tags['name'], 'name_en': tags.get('name:en', ''), 'kind': tags['place'], 'osm': i, 'lon': round(x['lon'], 5), 'lat': round(x['lat'], 5)}

def whole(found):
    """The places of PARTS. A part that is gone from OpenStreetMap stops the script, so that nobody gets a middle of what is left."""
    at = {r['osm']: r for r in found}
    for (name, english, kind), parts in PARTS.items():
        middle = {k: round(sum(at[i][k] for i in parts) / len(parts), 5) for k in ('lon', 'lat')}
        yield {'name': name, 'name_en': english, 'kind': kind, 'osm': '+'.join(parts), **middle}

if __name__ == '__main__':
    found = [*rows(*(sys.argv[1:] or [RELEASE])), *missed()]
    found = sorted([*found, *whole(found)], key=lambda r: (r['name'], r['osm']))
    with open(os.path.join(os.path.dirname(__file__), '..', 'data', 'neighbourhoods.csv'), 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, found[0], lineterminator='\n'); w.writeheader(); w.writerows(found)
    print(len(found), 'names')
