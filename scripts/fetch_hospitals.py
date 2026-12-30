"""Write data/hospitals_outside.json: the hospitals and clinics near the towns on the map that lie outside its streets, for the search by name.

Usage : python scripts/fetch_hospitals.py      (run it again for newer names. A town gets no new hospital by itself: add its number to OUTSIDE)

People look for "νοσοκομείο Χανίων", and it stands 2.6 km from the nearest street of the map. The search then says so, instead of finding nothing (build_places.py).
OUTSIDE was read from OpenStreetMap, through the copy in Overture Maps, on 2026-12-30: each named hospital or clinic that is drawn as an area, more than 100 m and at most 6 km from a mapped
street. Overture leaves out those that are only a point, so a small clinic may be missing. Left out are single buildings and departments of a hospital, and hospitals that have closed.
One that is within 100 m of a street belongs to data/places/<town>.json (fetch_town_places.py), which the page /health reads too.
"""
import datetime, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import fetch_town_places as F

OUTSIDE = '''way/767604691 way/119788131 way/567745219 way/245520872 way/961590499 way/274565872 way/852524246 way/188308553 way/1016744477 way/1078117375 way/387594143 way/273086058
way/597715053 way/964946992 way/159957343 way/207894345 way/209859488 way/502870991 way/1268132783 way/148221730 way/160973695 way/564458688 way/547207727 way/492656907 way/205119137
way/235508188 way/31658943 way/381523212 way/717755431 way/121785298 way/243332943 way/148318150 way/865159836 relation/13109226 way/162505355 way/162505984 way/243482382 way/1238027631
way/380555086 way/640061775 way/387025478 way/308434127 way/380273299 way/295135916 way/138268336 way/457698737 way/1235108544 way/738147681 way/511513465 way/937814366 way/137650355
way/137011554 way/282495984 way/282495999 way/21894810 way/1473618535'''.split()
SAID = {'way/243482382': ['ΠΑΓΝΗ']}      # what everybody calls it, and OpenStreetMap does not have
NAMES = ('name:el', 'alt_name', 'short_name', 'official_name', 'int_name', 'name:en')

def one(cache, i):
    path = f'{cache}/{i.replace("/", "-")}.xml'
    subprocess.run(['curl', '-sSf', '--retry', '3', '--compressed', '-m', '60', '-A', 'sidewalk-width-map', '-o', path, f'https://api.openstreetmap.org/api/0.6/{i}/full'], check=True)
    if i not in (found := F.read(path)): sys.exit(f'{i} is no hospital or clinic in OpenStreetMap any more: look why, and take it out of OUTSIDE')
    tags, parts = found[i]; g = F.shape_of(parts); also = [n.strip() for k in NAMES for n in tags.get(k, '').split(';') if n.strip()] + SAID.get(i, [])
    return {'name': tags['name'], 'also': [n for n in dict.fromkeys(also) if n != tags['name']], 'osm': i, 'xy': [round(v, 6) for v in F.to_ll(*g.representative_point().coords[0])],
            'outline': [[round(v, 5) for v in F.to_ll(*c)] for c in g.simplify(10).exterior.coords]}

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as cache, ThreadPoolExecutor(2) as pool: places = list(pool.map(lambda i: one(cache, i), OUTSIDE))
    with open(f'{F.DATA}/hospitals_outside.json', 'w', encoding='utf8') as f:
        f.write('{"read_on": "%s", "places": [\n' % datetime.date.today() + ',\n'.join(json.dumps(p, ensure_ascii=False) for p in places) + '\n]}\n')
    print(len(places))
