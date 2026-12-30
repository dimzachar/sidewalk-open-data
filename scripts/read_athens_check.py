"""Puts the City of Athens' own check of its sidewalks, from the draft of its accessibility plan, on the map: data/checks/athens.csv is the table, this writes data/checks/athens.json.
Usage: python scripts/read_athens_check.py <lines.kml> data

data/checks/athens.csv holds the 1,145 rows of the draft's Annex B in its own words (first deliverable, files of May 2026, PDF pages 376 to 549), one for each side of a street from one cross street to
another. row is its place in the table, page the PDF page, n the number inside its route. free is "minimum width of 1.50 m, free of any obstacle". ramps_* and crossings_* count what the city calls accessible or not.
The lines are those of the city's public map (LINES), drawn on the sidewalks themselves, with a street and two cross streets as their text. To save it again: https://www.google.com/maps/d/kml?mid=1FU6D05_lnnBXBgsQLGEWh060LNN6mfk&forcekml=1

A row gets a line only when two things agree: the names, and the side of the street, which the table gives in a word and the line by its place. Any other row is left out: too few is better than a wrong side.
A row about a pedestrian street has no side and belongs to all its lines. A side of a stretch gets the row (city_check_left and city_check_right in athens.geojson and athens.csv) when lines of the same street run beside at least COVER of its length. It can have several rows.

The words of the table differ between the two teams that filled it in, so said() below brings them to one. A row that says yes and no is "part". Nothing here is a measured width, and no width column is filled from it.
"""
import collections, csv, json, math, re, sys, unicodedata
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from pyproj import Transformer
from shapely.geometry import LineString
from shapely.strtree import STRtree

PLAN = {'page': 'https://www.cityofathens.gr/schedio-astikis-prosvasimotitas/', 'lines': 'https://www.google.com/maps/d/viewer?mid=1FU6D05_lnnBXBgsQLGEWh060LNN6mfk', 'dated': '2026-05-15', 'pages': '376–549'}
ALIKE, STREET, NAMED = .7, .82, .7           # how alike two names must be: of cross streets, of the street in the table and on the city's map, and of that street and ours
FAR, TURN, SIDE, STEP, COVER, SOME = 25, .9, .3, 4, .6, .3      # metres, cosine, how far a line must look to the side that the table names, metres, and shares of a stretch: all rows together, and each one
SAME = {'28ΗΣ ΟΚΤΩΒΡΙΟΥ': ['Πατησίων'], 'ΤΣΑΛΔΑΡΗ Π.': ['Παναγή Τσαλδάρη'], 'ΧΑΤΖΗΔΑΚΗ ΓΕΩΡΓΙΟΥ': ['Γεωργίου Χατζηδάκη'], 'ΣΥΓΓΡΟΥ ΑΝΔΡΕΑ ΛΕΩΦ.': ['Ανδρέα Συγγρού'], 'ΣΥΡΡΑΚΟΥ': ['Πλατεία Πανταζοπούλου'],
        'ΠΛ. ΚΑΝΑΡΗ': ['Πλατεία Κυψέλης'], 'ΛΑΜΠΡΟΥ ΣΠΥΡΙΔΩΝ': ['Λάμπρου']}      # two names of one street, by eye
TOWARDS = {'Β': (0, 1), 'Ν': (0, -1), 'Α': (1, 0), 'Δ': (-1, 0)}
# what the city's comment names, for readers of English. The comment itself stays in its own words
NAMED_THERE = {'vehicles': r'σταθμευμ|μοτοσ[υι]κλ|(?<![α-ωά-ώ])οχήμα', 'plants': r'φύτευσ|(?<![α-ωά-ώ])φυτ[άοώ]|φυτεύσ|δ[εέ]ν[δτ]ρ|κλαδι', 'poles': r'στύλ|κολών|κολωνάκι', 'shops': r'καταστ[ηή]μ|τραπεζοκ|περίπτερ',
               'equipment': r'εξοπλισμ[όο](?!.{0,2} καταστ)|καφ[αά]ο|κιγκλιδ|κάγκελ', 'stops': r'στάσ(?:η|εις) (?:μμμ|οασα|λεωφ)', 'steps': r'σκαλ[ιοά]|(?<![α-ωά-ώ])κλίμακ', 'damage': r'φθορ|λ[αά]κκ?ο|κακοτεχν|φθαρμ[εέ]νο'}
K, metric = '{http://www.opengis.net/kml/2.2}', Transformer.from_crs(4326, 2100, always_xy=True).transform

def bare(s):
    s = ''.join(c for c in unicodedata.normalize('NFD', s.upper()) if not unicodedata.combining(c))
    return re.sub(r'[^Α-Ω0-9]+', ' ', re.sub(r'\b(ΛΕΩΦ?|Λ|ΠΛ|ΟΔΟΣ|ΑΓ|ΛΕΩΦΟΡΟΣ|ΠΛΑΤΕΙΑ)\b\.?', ' ', s)).strip()
def ends(s): return [bare(x) for x in re.split(r'\s*[-–]\s*|\s+[εέ]ως\s+', s) if bare(x)]
def like(a, b): return SequenceMatcher(None, a, b).ratio()

def said(r):
    """The words of a row, brought to one: free over, under or part; walk <1.50, 1.50-2.05, >2.05, none, part or street (a pedestrian street); floor good, fair or poor, with a word of its own for the two rows that name a place; guide and high yes, no or part."""
    free, walk, floor = r['free'].lower(), r['walk'].lower(), r['floor'].lower()
    free = None if free in ('', '-') else 'over' if free in ('ναι', '>1.50', '>1.50μ') else 'under' if free in ('όχι', '<1.50', '<1.51') else 'part'
    many = 'τμηματικά' in walk or 'εκτός' in walk or 'φτάνει' in walk or 'κυμαιν' in walk or 'με τμήμα' in walk
    walk = 'none' if 'ανύπαρκτο' in walk else 'street' if 'πεζόδρομος' in walk else 'part' if many else '1.50-2.05' if re.match(r'1\.50', walk) else '<1.50' if walk.startswith('<') else '>2.05' if walk.startswith('>') else None
    floor = None if floor in ('', '-') else 'part' if 'στην αρχή' in floor else 'gate' if 'στην πύλη' in floor else 'poor' if floor.startswith('ακατάλληλ') else 'fair' if floor.startswith('μέτρι') else 'good'
    some = lambda v: None if v in ('', '-') else 'part' if v.startswith('τμημα') or 'σε όλο' in v else {'ναι': 'yes', 'όχι': 'no', 'οχι': 'no'}[v]
    return {'free': free, 'walk': walk, 'floor': floor, 'guide': some(r['guide'].lower()), 'high': some(r['high'].lower())}

def heading(line, at):
    a, b = line.interpolate(max(at - 2, 0)), line.interpolate(min(at + 2, line.length)); d = a.distance(b) or 1; return (b.x - a.x) / d, (b.y - a.y) / d

class Streets:
    def __init__(self, rows):
        self.lines = [LineString([metric(*c) for c in r['geometry']['coordinates']]) for r in rows]; self.names = [r['properties']['street_name'] for r in rows]; self.tree = STRtree(self.lines)
    def beside(self, name, line):
        """For points along a line of the city: (stretch, metres along it, how far the point looks east and north of it, whether the street has this name)."""
        n = max(3, round(line.length / STEP))
        for i in range(n):
            at = (i + .5) / n * line.length; p, h, best = line.interpolate(at), heading(line, at), None
            for j in self.tree.query(p.buffer(FAR)):
                s = self.lines[j]; q = s.project(p); g, e = heading(s, q), s.interpolate(q); d = p.distance(e)
                if abs(g[0] * h[0] + g[1] * h[1]) < TURN or not .5 < d <= FAR: continue
                ours = self.names[j]; own = bool(ours) and (ours in SAME.get(name, ()) or like(bare(name), bare(ours)) > NAMED)
                if best is None or (not own, d) < best[0]: best = (not own, d), j, q, ((p.x - e.x) / d, (p.y - e.y) / d), g
            if best: yield best[1], best[2], best[3], best[4], not best[0][0]

def drawn(path):
    """The lines of the city's map: (street, from - to, coordinates)"""
    folder = next(f for f in ET.parse(path).iter(f'{K}Folder') if f.findtext(f'{K}name') == 'Διαδρομές ΣΑΠ')
    return [(p.findtext(f'{K}name'), p.findtext(f'{K}description') or '', [[float(v) for v in c.split(',')[:2]] for c in p.find(f'.//{K}coordinates').text.split()]) for p in folder.iter(f'{K}Placemark')]

def match(table, lines, streets):
    """{row: numbers of its lines}, and why the others have none."""
    known, looks = collections.defaultdict(list), []
    for i, (name, part, xy) in enumerate(lines):
        v = [o for *_, o, _, _ in streets.beside(name, LineString([metric(*c) for c in xy]))]; looks.append(tuple(sum(o[k] for o in v) / len(v) for k in (0, 1)) if v else None); known[bare(name)].append((i, ends(part)))
    out, why = {}, collections.Counter()
    for r in table:
        street, to, found = bare(r['street']), ends(r['part']), []
        for name in known:
            if like(name, street) <= STREET and not (len(street) > 4 and (street in name or name in street)): continue
            for i, e in known[name]:
                q = max(min(like(e[0], to[0]), like(e[-1], to[-1])), min(like(e[0], to[-1]), like(e[-1], to[0]))) if len(e) > 1 and len(to) > 1 else like(' '.join(e), ' '.join(to))
                if q > ALIKE: found.append((q, i))
        most = max((q for q, _ in found), default=0); found = [i for q, i in found if q > most - .08]; side = TOWARDS.get(bare(r['side'])[:1]) if ' και ' not in r['side'] else None
        if not found: why['no line with these names'] += 1; continue
        if side: found = [i for i in found if looks[i] and looks[i][0] * side[0] + looks[i][1] * side[1] > SIDE]
        if found: out[r['row']] = found
        else: why['its line lies on another side'] += 1
    return out, why

def page(path, table):
    """The file that the page fetches: how many rows the table has, and those on the map, with places to the nearest 10 cm. Decimals get the comma of Greek here, as on the whole site; the table keeps the city's points."""
    with open(path, encoding='utf8') as f: d = json.load(f)
    with open(table, encoding='utf8', newline='') as f: n = sum(1 for _ in csv.DictReader(f))
    keep = lambda s: {k: v for k, v in s.items() if v not in (None, 0, '') and k not in ('page', 'street', 'side')}
    return {'plan': d['plan'], 'all': n, 'sides': [{**keep(s), **({'note': re.sub(r'(?<!\d)(\d)\.(\d{1,2})(?!\d)', r'\1,\2', s['note'])} if s['note'] else {}), 'lines': [[[round(v, 6) for v in c] for c in l] for l in s['lines']]} for s in d['sides']]}

def counted(d, features):
    """{district, and "all": [rows on the map, those that answer "under 1.50 m"]}. A row belongs to the district of the street next to the middle of its lines. d: athens.json. The answer goes in "city_check" of data/towns/athens.json, for the
    question, the proposals of the districts and the report, and tests/test_city_check.py works it out again."""
    shapes = [LineString([metric(*c) for c in x['geometry']['coordinates']]) for x in features]; tree, out = STRtree(shapes), collections.defaultdict(lambda: [0, 0])
    for s in d['sides']:
        middle = LineString([metric(*c) for c in max(s['lines'], key=len)]).interpolate(.5, normalized=True)
        for k in ('all', str(features[tree.nearest(middle)]['properties']['district'])): out[k][0] += 1; out[k][1] += s['free'] == 'under'
    return dict(sorted(out.items()))

def main(kml, data):
    with open(f'{data}/checks/athens.csv', encoding='utf8', newline='') as f: table = [{**r, 'row': int(r['row']), 'page': int(r['page'])} for r in csv.DictReader(f)]
    with open(f'{data}/athens.geojson', encoding='utf8') as f: town = json.load(f)
    streets, lines = Streets(town['features']), drawn(kml); found, why = match(table, lines, streets); owners = collections.defaultdict(list)
    for r, v in found.items():
        for i in v: owners[i].append(r)
    over = collections.defaultdict(lambda: collections.defaultdict(set))
    for i, rows in owners.items():
        for j, at, look, g, own in streets.beside(lines[i][0], LineString([metric(*c) for c in lines[i][2]])):
            if own:
                for r in rows: over[j, 'left' if g[0] * look[1] - g[1] * look[0] > 0 else 'right'][r].add(int(at / STEP))
    on = {}
    for (j, d), v in over.items():
        cells = max(1, streets.lines[j].length / STEP)
        if len(set().union(*v.values())) / cells >= COVER: on[j, d] = sorted(r for r, x in v.items() if len(x) / cells >= SOME) or [max(v, key=lambda r: len(v[r]))]
    for j, x in enumerate(town['features']):
        p = {k: v for k, v in x['properties'].items() if not k.startswith('city_check_')}; keys = list(p); at = keys.index('clear_passage_m')
        x['properties'] = {**{k: p[k] for k in keys[:at]}, **{f'city_check_{d}': ';'.join(map(str, on[j, d])) if (j, d) in on else None for d in ('left', 'right')}, **{k: p[k] for k in keys[at:]}}
    dump = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':')); whole = lambda v: int(v) if v else None
    rows = [{'row': r['row'], 'page': r['page'], 'street': r['street'], 'part': r['part'], 'side': r['side'], **said(r), **{k: whole(r[k]) for k in ('ramps_ok', 'ramps_bad', 'crossings_ok', 'crossings_bad')},
             'note': r['note'], 'names': [k for k, w in NAMED_THERE.items() if re.search(w, r['note'].lower())], 'lines': [lines[i][2] for i in found[r['row']]]} for r in table if r['row'] in found]
    with open(f'{data}/checks/athens.json', 'w', encoding='utf8') as f: f.write('{\n "plan": ' + dump(PLAN) + ',\n "sides": [\n  ' + ',\n  '.join(map(dump, rows)) + '\n ]\n}\n')
    with open(f'{data}/athens.geojson', 'w', encoding='utf8') as f: f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(map(dump, town['features'])) + '\n]}\n')
    with open(f'{data}/athens.csv', encoding='utf8', newline='') as f: end = '\r\n' if '\r\n' in f.readline() else '\n'
    with open(f'{data}/athens.csv', 'w', encoding='utf-8-sig', newline='') as f: w = csv.DictWriter(f, town['features'][0]['properties'], lineterminator=end); w.writeheader(); w.writerows(x['properties'] for x in town['features'])
    print('city_check in data/towns/athens.json:', dump(counted({'sides': rows}, town['features'])))
    print(len(rows), 'rows on the map,', len({r for v in on.values() for r in v}), 'on a stretch,', len(on), 'sides of', len({j for j, _ in on}), 'stretches;', dict(why))

if __name__ == '__main__': main(*sys.argv[1:])
