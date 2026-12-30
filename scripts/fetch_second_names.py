"""Fetch the second names of our streets, so that the search box finds Πατησίων as 28ης Οκτωβρίου too.

Usage : pip install pyarrow, then python scripts/fetch_second_names.py [<release>]     (writes data/second_names.csv; run it again for newer names or a new town)

They are the tags alt_name, official_name and short_name of OpenStreetMap, read from the "transportation" part of Overture Maps, because one place there has the whole country and says
which name is of which part of a way. A release stays online for about two months: https://docs.overturemaps.org/release/latest/ names the newest.
Left out are names in other alphabets, names of roads between towns, such as "Κέρκυρα - Αχίλλειο", and a name on less than SHARE of the street's length in the town.
So is a second name with no word of its own: the search finds "Γ. Ολυμπίου" without help.

town, street    a street of our data, with its name there
name            its second name
kind            alternate, official or short, as Overture calls the three tags
osm             a way of OpenStreetMap that has it, such as w23863166
"""
import csv, os, re, sys, unicodedata
from collections import defaultdict
from shapely import STRtree
from shapely.geometry import LineString, box
import again, near_ramps, town_files
RELEASE = '2026-12-16.0'
KINDS = 'alternate', 'official', 'short'
SHARE = .5      # of the street's length in the town that must lie beside ways with the second name
NEAR = 15       # metres between a stretch and the way with its name
DATA = os.path.join(os.path.dirname(__file__), '..', 'data')

plain = lambda s: ' '.join(re.findall(r'\w+', ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).lower().replace('ς', 'σ')))

def own_word(value, name):
    """Whether the second name has a word that is neither a word of the name nor cut from one."""
    known = plain(name).split() + ['οδοσ', 'λεωφοροσ', 'και']
    return any(not any(k.startswith(w) or w.startswith(k) for k in known) for w in plain(value).split())

def segments(release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region='us-west-2', proxy_options=os.environ.get('HTTPS_PROXY'))
    inside = (pc.field('bbox', 'xmin') > 19.3) & (pc.field('bbox', 'xmax') < 28.4) & (pc.field('bbox', 'ymin') > 34.7) & (pc.field('bbox', 'ymax') < 41.9)
    return ds.dataset(f'overturemaps-us-west-2/release/{release}/theme=transportation/type=segment/', filesystem=s3).to_table(
        filter=inside & (pc.field('subtype') == 'road') & pc.field('names').is_valid(), columns=['names', 'geometry', 'sources']).to_pylist()

def second(rows):
    """[name, second name, kind, way, line] of every part of a way that has one."""
    from shapely import wkb
    for x in rows:
        rules = [r for r in x['names']['rules'] or [] if not r['language']]
        extra = [r for r in rules if r['variant'] in KINDS and re.search('[α-ω]', plain(r['value'])) and ' - ' not in r['value']]
        if not extra: continue
        span = lambda r: r['between'] or [0, 1]; shared = lambda a, b: min(a[1], b[1]) - max(a[0], b[0])
        own = [r for r in rules if r['variant'] == 'common'] or [{'value': x['names']['primary'], 'between': None}]
        way = next((s['record_id'].split('@')[0] for s in x['sources'] if s['dataset'] == 'OpenStreetMap' and s['record_id'][0] == 'w'), None)
        for r in extra:
            # several ways can be one segment there, each with its own names, so the two names must be of the same part
            name = max(own, key=lambda o: shared(span(o), span(r)))
            if shared(span(name), span(r)) <= 0: continue
            for value in re.split(r'\s*;\s*', r['value']):
                if own_word(value, name['value']) and plain(value) != 'παραπλευρη οδοσ': yield name['value'], value, r['variant'], way, near_ramps.metres(wkb.loads(x['geometry']))

def find(found, data=DATA):
    lines = [f[4] for f in found]; tree = STRtree(lines); long, beside, ways = defaultdict(float), defaultdict(float), {}
    for town, t in town_files.towns(data).items():
        names = again.read(f"{data}/{t['names']}.json") if 'names' in t else {}
        for x in again.read(f"{data}/{t.get('file', 'segments')}.geojson")['features']:
            p = x['properties']; name = names.get(p['id']) or p.get('street_name')
            if p['settlement'] != town or not name: continue
            line = near_ramps.metres(LineString(x['geometry']['coordinates'])); middle = line.interpolate(.5, normalized=True); long[town, name] += line.length; had = set()
            for i in tree.query(middle, predicate='dwithin', distance=NEAR):
                own, value, kind, way, _ = found[i]
                if plain(own) != plain(name) or plain(value) in had: continue
                had.add(plain(value)); key = town, name, value, kind; beside[key] += line.length; ways.setdefault(key, way)
    if os.environ.get('ALL'): print(*((*k, round(beside[k]), round(long[k[:2]])) for k in sorted(beside) if beside[k] < SHARE * long[k[:2]]), sep='\n')
    return [dict(zip(('town', 'street', 'name', 'kind', 'osm'), (*k, ways[k]))) for k in sorted(beside) if beside[k] >= SHARE * long[k[:2]]]

if __name__ == '__main__':
    found = find(list(second(segments(*(sys.argv[1:] or [RELEASE])))))
    with open(f'{DATA}/second_names.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, found[0], lineterminator='\n'); w.writeheader(); w.writerows(found)
    print(len(found), 'second names')
