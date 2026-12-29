"""Reads the works that the accessibility plan of Xanthi proposes from the municipality's two public maps, and writes data/proposed/xanthi.json.
Usage: python scripts/read_xanthi_plan.py <lines.kml> <points.kml> data

The maps are linked on the consultation page of the municipality (page in PLAN). To save them again:
  https://www.google.com/maps/d/kml?mid=1x_f_XNNcShFv3E5cxA9PggVl92sPjT4&forcekml=1      the lines
  https://www.google.com/maps/d/kml?mid=1A5Fs_Bt6SeJXaobck7gR_hF6dejQSK4&forcekml=1      the points

Every line and point stays as the source draws it, with its own colour: the municipality's terms (CC BY-ND 4.0) allow no altered version. Left out as a whole are only the kinds in OTHER, which are no works
on sidewalks and crossings.

streets is what this map adds beside them, for the letter about a street: which kinds of line run along it, and how many new ramps the source gives it by name. A line names no street, so it belongs to
one only when at least SHARE of its length runs within NEAR metres of that street and in its direction. Any other line belongs to none: too few is better than a work that is not meant for the street.
"""
import collections, json, math, sys
import xml.etree.ElementTree as ET
from build_proposed import metres

PLAN = {'approved': '2024-12-19', 'decision': '424/2024', 'due': '2026-12-19', 'shown': '2024-12-11', 'licence': 'CC BY-ND 4.0',
        'url': 'https://www.cityofxanthi.gr/enimerosi/nea/press/oloklerose-schediou-astikes-prosbasimotetas-demou-xanthes',
        'page': 'https://www.cityofxanthi.gr/dimotes/diav/peite-mas-ten-apopse-sas-gia-to-schedio-astikes-prosbasimotetas-tou-demou-xanthes',
        'lines': 'https://www.google.com/maps/d/viewer?mid=1x_f_XNNcShFv3E5cxA9PggVl92sPjT4', 'points': 'https://www.google.com/maps/d/viewer?mid=1A5Fs_Bt6SeJXaobck7gR_hF6dejQSK4'}
LINES = {'Κατασκευή Νέου Πεζοδρομίου': 'new', 'Βελτίωση Υφιστάμενου Πεζοδρομίου με Ο.Ο.Τ.': 'improve', 'Ήπια Κυκλοφορία με Συνύπαρξη Πεζών και Οχημάτων': 'shared', 'Βελτίωση Βατότητας': 'surface', 'Πεζοδρόμιο Χωρίς Παρέμβαση': 'nothing'}
POINTS = {'Νέα Ράμπα ΑμεΑ': 'ramp', 'Βελτίωση Υφιστάμενης Ράμπας ΑμεΑ': 'ramp_improve', 'Νέα Διάβαση Πεζών': 'crossing', 'Βελτίωση Υφιστάμενης Διάβασης Πεζών': 'crossing_improve'}
OTHER = {'Βελτίωση Προσβασιμότητας Κοινόχρηστων Χώρων', 'Κατασκευή Υποδομών Πρόσβασης σε Εισόδους-Εξόδους Δημόσιων Κτιρίων', 'Κοινόχρηστος Χώρος Προτεινόμενος ως Χώρος Εκτόνωσης σε Περίπτωση Έκτακτης Ανάγκης',
         'Προτεινόμενο Σημείο Καταφυγής σε Περίπτωση Έκτακτης Ανάγκης', 'Υπαίθριος Κοινόχρηστος Χώρος που θα Λειτουργεί ως Σημείο Περίθαλψης'}
# streets that the plan writes in another way than OpenStreetMap, by eye. The national road to Komotini is left out, because it has other names inside the city
SAME = {'Σάρδεων': 'Σαρδέων', 'Σταύρου Βλαχόπουλου': 'Βλαχοπούλου Σταύρου', 'Τριαντάφυλλου Μιχαηλίδη': 'Μιχαηλίδη Τριαντάφυλλου', 'Αθανάσιου Διάκου': 'Αθανασίου Διάκου', 'Μπρωκούμη': 'Δήμαρχου Χριστόδουλου Μπρωκούμη', 'Βασ. Σοφίας': 'Βασιλίσσης Σοφίας'}
SHARE, NEAR, TURN, STEP = .8, 20, 20, 5      # of the length, metres, degrees, metres
K = '{http://www.opengis.net/kml/2.2}'

def marks(path):
    """Every line and point of a map: (kind as the source calls it, colour, what is written with it, coordinates)."""
    root = ET.parse(path).getroot(); colours = {s.get('id'): next(c.text for c in s.iter(f'{K}color')) for s in root.iter(f'{K}Style')}
    for folder in root.iter(f'{K}Folder'):
        for p in folder.findall(f'{K}Placemark'):
            abgr = colours[p.find(f'{K}styleUrl').text[1:] + '-normal']; more = {d.get('name'): d.find(f'{K}value').text or '' for d in p.iter(f'{K}Data')}
            yield folder.find(f'{K}name').text, f'#{abgr[6:8]}{abgr[4:6]}{abgr[2:4]}', more, [[float(v) for v in c.split(',')[:2]] for c in p.find(f'.//{K}coordinates').text.split()]

def flat(xy): return [(x * 111320 * math.cos(math.radians(41.13)), y * 111050) for x, y in xy]

def street_of(xy, streets):
    """The name of the street that this line runs along, or None."""
    votes, n, q = collections.Counter(), 0, flat(xy)
    for a, b in zip(q, q[1:]):
        turn, steps = math.atan2(b[1] - a[1], b[0] - a[0]), max(1, round(math.dist(a, b) / STEP))
        for i in range(steps):
            t = (i + .5) / steps; x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]); best = (NEAR, None); n += 1
            for c, d, name in streets:
                dx, dy = d[0] - c[0], d[1] - c[1]; long = dx * dx + dy * dy
                if not long or abs((math.degrees(math.atan2(dy, dx) - turn) + 90) % 180 - 90) > TURN: continue
                s = max(0, min(1, ((x - c[0]) * dx + (y - c[1]) * dy) / long)); best = min(best, (math.hypot(x - c[0] - s * dx, y - c[1] - s * dy), name), key=lambda v: v[0])
            votes[best[1]] += 1
    name, k = votes.most_common(1)[0]; return name if name and k / n >= SHARE else None

def main(lines, points, data):
    with open(f'{data}/xanthi.geojson', encoding='utf8') as f: rows = json.load(f)['features']
    streets = [(*pair, r['properties']['street_name']) for r in rows for q in [flat(r['geometry']['coordinates'])] for pair in zip(q, q[1:])]; names = {s[2] for s in streets if s[2]}
    kinds, drawn, works = {}, [], collections.defaultdict(lambda: {'kinds': set(), 'ramps': 0})
    for kind, colour, _, xy in marks(lines):
        k = LINES[kind]; kinds[k] = {'el': kind, 'colour': colour}; drawn.append({'k': k, 'xy': xy})
        if name := street_of(xy, streets): works[name]['kinds'].add(k)
    spots = {}
    for kind, colour, more, xy in marks(points):
        if kind in OTHER: continue
        k = POINTS[kind]; kinds[k] = {'el': kind, 'colour': colour}; spots.setdefault(k, []).append(xy[0]); name = SAME.get(more.get('odos'), more.get('odos'))
        if k == 'ramp' and more.get('oikismos') == 'Ξάνθη' and name in names: works[name]['ramps'] += 1
    order = [*LINES.values(), *POINTS.values()]; dump = lambda v: json.dumps(v, ensure_ascii=False)
    # a street where the plan proposes nothing has nothing to ask about
    asked = {n: {'kinds': [k for k in order if k in w['kinds'] and k != 'nothing'], 'ramps': w['ramps']} for n, w in sorted(works.items()) if w['kinds'] - {'nothing'} or w['ramps']}
    with open(f'{data}/proposed/xanthi.json', 'w', encoding='utf8') as f:
        f.write('{\n "plan": ' + dump(PLAN) + ',\n "kinds": {\n  ' + ',\n  '.join(f'"{k}": {dump(kinds[k])}' for k in order) + '\n },\n "streets": {\n  ' + ',\n  '.join(f'{dump(n)}: {dump(w)}' for n, w in asked.items())
                + '\n },\n "lines": [\n  ' + ',\n  '.join(dump(x) for x in drawn) + '\n ],\n "points": {\n  ' + ',\n  '.join(f'"{k}": {dump(spots[k])}' for k in POINTS.values()) + '\n }\n}\n')
    print({k: round(sum(metres(x['xy']) for x in drawn if x['k'] == k) / 1000, 1) for k in LINES.values()}, {k: len(v) for k, v in spots.items()}, len(asked), 'streets')

if __name__ == '__main__': main(*sys.argv[1:])
