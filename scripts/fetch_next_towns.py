"""Find the schools and health services beside a town's streets that stand in the next municipality, and write data/places_next_town.json: {read_on, towns: {town: {place: {el, en}}}}, each with its
OpenStreetMap id and the name of the municipality it is in. A survey ends at the boundary, so /school and /hospital count only the streets on the town's own side, and have to say so.
It does the same for the points of data/neighbourhoods.csv and writes data/neighbourhoods_next_town.json. No figure is given for the streets around those (build_neighbourhoods.py).

python scripts/fetch_next_towns.py            run it again after scripts/fetch_town_places.py and scripts/fetch_neighbourhoods.py. A town at a boundary needs a line in TOWNS.
The boundaries are OpenStreetMap's, and so are the places.
"""
import datetime, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union
import build_neighbourhoods, town_files

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
# the relation of the town's own municipality, and those of the municipalities around it with a school, health service or neighbourhood near its streets
TOWNS = {'athens': (1370736, 1400416, 1401607, 1391435, 1391564, 2190342, 2334891, 4478076, 1400434, 1392944, 1394354), 'ilioupoli': (1400220, 1385659, 1413793, 2682709, 1397547, 1400416), 'elliniko-argyroupoli': (1413793, 1400220, 1385659),
         'lykovrysi-pefki': (2075881, 1385823, 2080716, 2075040), 'irakleio': (2075040, 2075881, 2075665, 1386318, 1385823), 'thessaloniki': (1770680, 2348441, 2348444, 2348451, 2348442),
         'dafni-ymittos': (2682709, 1397547, 1400416, 1400220, 1370736, 1391564), 'kalamaria': (2348442, 1770680, 2348451),
         'agioi-anargyroi-kamatero': (2965467, 1844465, 2190342, 2075979, 1389824, 1370736, 2077371), 'stavroupoli': (2348445, 2348441, 2348443, 2348444, 1770680)}

# a school that carries the town's name is the town's, also where it stands a few metres outside
NAMED = {'athens': 'Αθηνών', 'ilioupoli': 'Ηλιούπολη|Ηλιουπόλεως', 'elliniko-argyroupoli': 'Ελληνικού|Αργυρούπολης', 'lykovrysi-pefki': 'Λυκόβρυσης|Πεύκης', 'irakleio': 'Ηρακλείου', 'thessaloniki': 'Θεσσαλονίκης', 'dafni-ymittos': 'Δάφνης|Υμηττού', 'kalamaria': 'Καλαμαριάς',
         'agioi-anargyroi-kamatero': 'Αγίων Αναργύρων|Καματερού', 'stavroupoli': 'Σταυρούπολης|Πολίχνης'}

def municipality(number):
    """Its names and its area."""
    got = subprocess.run(['curl', '-sSf', '--compressed', '-m', '90', '-A', 'sidewalk-width-map', f'https://api.openstreetmap.org/api/0.6/relation/{number}/full'], capture_output=True, check=True).stdout
    root = ET.fromstring(got); node = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    way = {w.get('id'): LineString([node[n.get('ref')] for n in w.iter('nd')]) for w in root.iter('way')}; relation = next(r for r in root.iter('relation') if r.get('id') == str(number))
    tags = {t.get('k'): t.get('v') for t in relation.iter('tag')}
    if tags.get('admin_level') != '7': sys.exit(f'{number} is no municipality')
    return {'el': tags['name'], 'en': tags['name:en']}, unary_union(list(polygonize(unary_union([way[m.get('ref')] for m in relation.iter('member') if m.get('type') == 'way' and m.get('role') != 'inner']))))

def write(file, out):
    with open(f'{DATA}/{file}.json', 'w', encoding='utf8') as f:
        f.write('{"read_on": "%s", "towns": {\n' % datetime.date.today() + ',\n'.join(f'{json.dumps(t)}: {{\n' + ',\n'.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in sorted(x.items())) + '\n}' for t, x in out.items()) + '\n}}\n')

def main():
    known = {n: municipality(n) for n in sorted({n for numbers in TOWNS.values() for n in numbers})}; out, areas = {}, {town: {} for town in TOWNS}
    for r, name, town, *_ in build_neighbourhoods.find(DATA, {t: x['map'] for t, x in town_files.files(DATA).items()}, town_files.texts(DATA, os.path.join(DATA, '..', 'site'))):
        if town not in TOWNS: continue
        at = Point(float(r['lon']), float(r['lat'])); where = next((n for n in TOWNS[town][1:] if known[n][1].contains(at)), None)
        if where: areas[town][r['osm']] = known[where][0]
        elif not known[TOWNS[town][0]][1].contains(at): print(town, r['osm'], name, 'is in none of the municipalities given')
    write('neighbourhoods_next_town', areas); print({t: len(x) for t, x in areas.items()})
    for town, (own, *others) in TOWNS.items():
        with open(f'{DATA}/places/{town}.json', encoding='utf8') as f: places = [p for p in json.load(f)['places'] if p['kind'] in ('school', 'health')]
        found = {}
        for p in places:
            at = Polygon(p['outline']).buffer(0).representative_point() if 'outline' in p else Point(p['xy'])
            if known[own][1].contains(at) or p['kind'] == 'school' and re.search(NAMED[town], p['name'] or ''): continue
            where = next((n for n in others if known[n][1].contains(at)), None)
            if where: found[p['osm']] = known[where][0]
            else: print(town, p['osm'], p['name'], 'is in none of the municipalities given')
        out[town] = found; print(town, len(found), 'of', len(places))
    write('places_next_town', out)

if __name__ == '__main__': main()
