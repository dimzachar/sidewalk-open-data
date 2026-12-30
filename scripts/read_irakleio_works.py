"""Reads the sidewalks and ramps that the accessibility plan of Irakleio (Attica) proposes, and writes data/works/irakleio.json.
Usage: python scripts/read_irakleio_works.py <P2.pdf> data        (needs pdftotext and pdfimages)

The source is the plan's final proposal, deliverable P2 of March 2023, linked on the municipality's page (PLAN). From it come
  tables 1 and 2 (PDF pages 21 to 24)   the parts of streets for new and for rebuilt sidewalks, by street and cross streets: TABLES below, in the plan's words
  table 3 (pages 25 to 27)              the places for ramps, with their coordinates in the Greek Grid. A * marks a ramp that is there and is to be improved
  the maps (pages 40 and 41)            where along the street a work runs. They are pictures: the plan's grid numbers at their edge place them (MAPS)

A line follows a street of OpenStreetMap that tables 1 and 2 name, where the map has the colour of the work within NEAR metres of it. The plan draws some works on one side and some on both, "on at least one side", so a
line here is of the street and not of a side. The lengths that the page gives are the plan's own sums. They are proposals, never today's state, and are in no file of the open dataset.
"""
import collections, json, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import LineString
from shapely.ops import linemerge, substring

PLAN = {'page': 'https://iraklio.gr/el/node/2393', 'dated': '2023-03', 'metres': {'new': 256, 'rebuild': 4143}, 'pages': '21–27, 40–41'}
TABLES = {'new': [('Ελευθερίου Βενιζέλου', 'Μουσσών', 'Πολυτεχνείου'), ('Ευτυχίας', 'Αγίας Λαύρας', 'Μανιακίου'), ('Ευτυχίας', 'Βαλτετσίου', 'Διστόμου')],
          'rebuild': [('Δημ. Μητρόπουλου', 'Λογοθετίδη', 'Μαρίνου Αντύπα'), ('Μαρίνου Αντύπα', 'Ανάφης', ''), ('Μαρίνου Αντύπα', 'Πάρνηθος', 'Παναγιώτη Μικρόπουλου'), ('Ηρακλείου', 'Ευριπίδου', 'Ζεφύρου'),
                      ('Ελευθερίου Βενιζέλου', 'Μελίνας Μερκούρη', 'Πολυτεχνείου'), ('Πρασίνου Λόφου', 'Κατσούλη', 'Μουσών'), ('Πρασίνου Λόφου', 'Κύμης', 'Τριπόλεως'), ('Ελευθερίου Βενιζέλου', 'Μουσών', 'Βελεστίνου'),
                      ('Πεύκων', 'Κύπρου', 'Βελεστίνου'), ('Πρασίνου Λόφου', 'Βεργίνας', 'Μαινάλου'), ('Ευτυχίας', 'Διστόμου', 'Κολοκοτρώνη'), ('Πλαπούτα', 'Κορυτσάς', ''), ('Πλαπούτα', 'Ακτίου', '')]}
# the picture, a point of its grid in pixels and in metres, and pixels to a metre
MAPS = {0: ((597.5, 460), (480000, 4212000), .841), 1: ((592.5, 388.5), (479000, 4211000), .685)}
COLOURS = {'new': lambda r, g, b: (r > 220) & (g > 100) & (g < 155) & (b < 70), 'rebuild': lambda r, g, b: (r > 170) & (g < 75) & (b < 90)}
NEAR, STEP, GAP, LEAST = 10, 3, 35, 12      # metres: from the street, between points, a gap that a sign or a dash leaves, and the shortest piece
metric, back = Transformer.from_crs(4326, 2100, always_xy=True).transform, Transformer.from_crs(2100, 4326, always_xy=True).transform

def ramps(pdf):
    text = subprocess.run(['pdftotext', '-layout', '-f', '25', '-l', '30', pdf, '-'], capture_output=True, text=True, check=True).stdout; text = text[text.index('Πίνακας 3'):text.index('Για τις υφιστάμενες ράμπες')]
    lines, out = [l.strip() for l in text.split('\n') if l.strip()], {'ramp': [], 'ramp_improve': []}
    for i, l in enumerate(lines):
        if m := re.search(r'^(.*?)\s*(4[78]\d{4}|480\d{3})\s+(42\d{5})$', l):
            star = '*' in m[1] or (m[1] == 'Ελευθερίου' and lines[i + 1] == 'Βενιζέλου*'); out['ramp_improve' if star else 'ramp'].append([round(v, 6) for v in back(int(m[2]), int(m[3]))])
    return out

def painted(pdf):
    out = collections.defaultdict(list)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['pdfimages', '-f', '40', '-l', '41', '-j', pdf, f'{d}/m'], check=True)
        for n, ((px, py), (x, y), k) in MAPS.items():
            a = np.array(Image.open(f'{d}/m-{n:03}.jpg').convert('RGB')).astype(int); a[:60] = a[1445:] = 255; a[:, :50] = a[:, 2080:] = 255; a[1035:, 1265:] = 255      # the frame and the key
            for kind, of in COLOURS.items(): ys, xs = np.nonzero(of(a[..., 0], a[..., 1], a[..., 2])); out[kind] += [(x + (i - px) / k, y - (j - py) / k) for i, j in zip(xs, ys)]
    return {k: cKDTree(v) for k, v in out.items()}

def main(pdf, data):
    net = collections.defaultdict(list)
    for path, name in (('links/irakleio', 'name'), ('irakleio', 'street_name')):
        with open(f'{data}/{path}.geojson', encoding='utf8') as f:
            for x in json.load(f)['features']: net[x['properties'][name]].append(LineString([metric(*c) for c in x['geometry']['coordinates']]))
    ink, drawn = painted(pdf), []
    for kind, rows in TABLES.items():
        for name in dict.fromkeys(r[0] for r in rows):
            whole = linemerge(net[name]) if len(net[name]) > 1 else net[name][0]
            for line in getattr(whole, 'geoms', [whole]):
                n = max(1, round(line.length / STEP)); at = [(i + .5) / n * line.length for i in range(n)]; d, _ = ink[kind].query([line.interpolate(v).coords[0] for v in at]); runs = []
                for v in (v for v, off in zip(at, d) if off < NEAR):
                    if runs and v - runs[-1][1] < GAP: runs[-1][1] = v
                    else: runs.append([v, v])
                for a, b in runs:
                    if b - a >= LEAST: drawn.append({'k': kind, 'street': name, 'xy': [[round(v, 6) for v in back(*c)] for c in substring(line, max(0, a - STEP), min(line.length, b + STEP)).coords]})
    spots = ramps(pdf); dump = lambda v: json.dumps(v, ensure_ascii=False); lines = lambda v: ',\n  '.join(map(dump, v))
    with open(f'{data}/works/irakleio.json', 'w', encoding='utf8') as f:
        f.write('{\n "plan": ' + dump(PLAN) + ',\n "parts": [\n  ' + lines([{'k': k, 'street': s, 'from': a, 'to': b} for k, v in TABLES.items() for s, a, b in v]) + '\n ],\n "lines": [\n  ' + lines(drawn) + '\n ],\n "points": {\n  ' + ',\n  '.join(f'"{k}": {dump(v)}' for k, v in spots.items()) + '\n }\n}\n')
    print({k: len(v) for k, v in spots.items()}, collections.Counter((x['k'], x['street']) for x in drawn))
    for x in drawn: print(x['k'], x['street'], round(LineString([metric(*c) for c in x['xy']]).length))

if __name__ == '__main__': main(*sys.argv[1:])
