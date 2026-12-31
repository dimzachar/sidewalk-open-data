"""The streets for which "I can't pass here" can be pressed (site/cant-pass.js, worker/cant-pass.ts). A press counts for the whole street, by its name.

cant-pass/names/<town>.json   {name: [spot, ...]}: every street name of the town. The Worker counts nothing else.
                              Under '' are the spots of the streets without a name
cant-pass/<town>.json         {name: {spot: [id of each stretch]}}: only the names that several streets have, about 3 in 100, so that the page knows which one is open.
                              Under '|', which is in no name, are the old names of streets, {old: new}, because a browser may have pressed under one
cant-pass/unnamed/<town>.json {spot: {ids, at, how}}: the streets without a name and where they are (nameless.py), for the page (site/nameless.js)

Stretches with the same name at most 300 m apart are one street, as in city_streets.py. A name that only one street has needs no spot. Otherwise the spot is
the middle of the street, "lat,lon" to about 100 m. The presses are stored under name and spot, so a street that is moved in the data starts again at nothing.
A street that is renamed starts at nothing too, unless data/renamed_streets.csv or data/accents.csv has its old name (one_alphabet.read_moved): the Worker then moves its presses to the new one.
"""
from collections import defaultdict
import json, math, os
from shapely.geometry import LineString
import again, nameless, one_alphabet
from city_streets import pieces

def streets(rows):
    """{name: {spot: [ids]}} of the rows (id, name, line) of one town. The spot of a name that only one street has is ''."""
    by, out = defaultdict(list), {}
    for i, name, line in rows:
        if name: by[name].append((i, line))
    for name, on in sorted(by.items()):
        k = math.cos(math.radians(on[0][1][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in line]) for _, line in on]
        groups = pieces(range(len(on)), flat); out[name] = {}
        for g in groups:
            points = [c for n in g for c in on[n][1]]; mean = lambda axis: sum(c[axis] for c in points) / len(points)
            out[name]['' if len(groups) == 1 else f'{mean(1):.3f},{mean(0):.3f}'] = [on[n][0] for n in g]
        assert len(out[name]) == len(groups), f'two streets called {name} have the same middle'
    return out

def build(data, out, towns):
    def read(name): return again.read(f'{data}/{name}')
    def write(name, x):
        with open(f'{out}/cant-pass/{name}.json', 'w', encoding='utf8') as f: json.dump(x, f, ensure_ascii=False, separators=(',', ':'))
    renamed = one_alphabet.read_moved(data)
    os.makedirs(f'{out}/cant-pass/names'); os.makedirs(f'{out}/cant-pass/unnamed')
    for town, t in towns.items():
        names = read(t['names'] + '.json') if 'names' in t else {}; rows = [(f['properties'], f['geometry']['coordinates']) for f in read(t.get('file', 'segments') + '.geojson')['features']]
        here = [(p['id'], p.get('street_name') or names.get(p['id']), line) for p, line in rows if p['settlement'] == town]; found, blocks = streets(here), nameless.streets(here)
        write(f'names/{town}', {**{n: [s for s in spots if s] for n, spots in found.items()}, **({'': list(blocks)} if blocks else {})}); write(f'unnamed/{town}', blocks); write(town, {**{n: spots for n, spots in found.items() if len(spots) > 1}, **({'|': renamed[town]} if town in renamed else {})})
