"""Reads the street works that the accessibility plan of Papagou-Cholargos proposes, and writes data/works/papagou-cholargos.json.
Usage: python scripts/read_papagou_works.py <sap_desirelines.geojson> data

The source is a layer of the municipality's own map server, "ΣΑΠ - Προτεινόμενες Γραμμικές Παρεμβάσεις" (PLAN), 38 lines, each with a street and a description. Save it from
  https://services.dpapxol.gov.gr/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&srsName=EPSG:2100&outputFormat=application/json&typeNames=papxol_vec:sap_desirelines

CLAUSES has every phrase of the descriptions, and one that is not there stops the script: nothing is left out unseen. A line has several works and one colour, that of the first of KINDS that it has.
The layer draws one line for a street and not for each side. `street` and `at` are the street of this map and its longest stretch under the line. They are proposals, never today's state, and are in no file of the open dataset.
A second layer, with works at 39 schools, squares and public buildings, is not used.
"""
import collections, json, re, sys
from pyproj import Transformer
from shapely.geometry import LineString, shape

PLAN = {'page': 'https://data.europa.eu/data/datasets/gis-papagou-cholargou-wms-papxol_vec-sap_desirelines', 'read': '2026-12-31', 'licence': 'CC BY 4.0'}
AT = r'(?: ΣΤΙΣ ΠΡΟΕΞΟΧΕΣ ΤΩΝ ΠΕΖΟΔΡΟΜΙΩΝ)'
CLAUSES = [(r'ΔΙΑΠΛΑΤΥΝΣΗ ΠΕΖΟΔΡΟΜΙΟΥ', ['widen']), (r'ΔΙΑΠΛΑΤΥΝΣΗ ΠΕΖΟΔΡΟΜΙΟΥ & ΣΤΑΘΜΕΥΣΗ ΑΠΟ ΤΗ ΑΡΙΣΤΕΡΗ ΠΛΕΥΡΑ ΤΗΣ ΟΔΟΥ', ['widen', 'parking_left']), (r'ΑΝΑΠΛΑΣΗ ΠΕΖΟΔΡΟΜΙΟΥ', ['renew']),
           (r'ΜΕΤΑΤΟΠΙΣΗ ΕΜΠΟΔΙΩΝ', ['move']), (r'ΜΕΤΑΤΟΠΙΣΗ Ή ΑΠΟΜΑΚΡΥΝΣΗ ΕΜΠΟΔΙΩΝ', ['move_or_remove']), (r'ΕΚΡΙΖΩΣΗ ΔΕΝΤΡΩΝ ΚΑΙ ΜΕΤΑΤΟΠΙΣΗ ΑΣΤΙΚΟΥ ΕΞΟΠΛΙΣΜΟΥ', ['uproot', 'furniture']),
           (r'ΕΚΡΙΖΩΣΗ ΔΕΝΤΡΩΝ ΣΤΗ ΣΥΜΒΟΛΗ ΜΕ 25ης ΜΑΡΤΙΟΥ', ['uproot_junction']), (r'ΠΕΖΟΔΡΟΜΟΣ', ['pedestrian']), (r'ΑΠΑΓΟΡΕΥΣΗ ΣΤΑΘΜΕΥΣΗΣ ΑΠΟ ΤΗΝ ΜΙΑ ΠΛΕΥΡΑ', ['no_parking']),
           (r'(?:ΡΑΜΠΕΣ|(?:ΔΗΜΙΟΥΡΓΙΑ )?(?:Ή |& |ΚΑΙ )?ΔΙΑΜΟΡΦΩΣΗ ΡΑΜΠΩΝ)' + AT, ['ramps']), (r'ΔΙΑΜΟΡΦΩΣΗ ΡΑΜΠΩΝ \(ΟΠΟΥ ΑΠΑΙΤΕΙΤΑΙ\)' + AT, ['ramps_needed']),
           (r'ΡΑΜΠΕΣ ΣΤΗΝ ΜΙΑ ΠΛΕΥΡΑ' + AT, ['ramps_one_side']), (r'ΡΑΜΠΕΣ' + AT + ' ΑΠΟ ΤΗΝ ΠΛΕΥΡΑ ΤΟΥ 4ου ΔΗΜΟΤΙΚΟΥ', ['ramps_school']),
           (r'ΟΔΗΓΟ[ΣΥ] ΟΔΕΥΣΗΣ ΤΥΦΛΩΝ', ['guide']), (r'ΟΔΗΓΟΣ ΟΔΕΥΣΗΣ ΤΥ?ΦΛΩΝ (?:ΑΠΟ ΤΗ ΜΙΑ ΠΛΕΥΡΑ|ΣΤΟ ΡΕΥΜΑ .+)', ['guide_one_side'])]
KINDS = {'widen': ['widen'], 'renew': ['renew'], 'clear': ['move', 'move_or_remove', 'uproot', 'furniture', 'uproot_junction'], 'pedestrian': ['pedestrian'], 'other': ['ramps', 'ramps_needed', 'ramps_one_side', 'ramps_school', 'guide', 'guide_one_side']}
# the cross streets that the source's name gives, as this map spells them
PAPAGOU = 'Στρατάρχου Αλέξανδρου Παπάγου'
CROSS = {'ΛΕΩΦ. ΜΕΣΟΓΕΙΩΝ': 'Μεσογείων', 'ΠΑΠΑΓΟΥ': PAPAGOU, 'ΛΕΩΦ. ΠΑΠΑΓΟΥ': PAPAGOU, 'ΚΥΠΡΟΥ': 'Κύπρου', 'ΑΡΓΥΡΟΚΑΣΤΡΟΥ': 'Αργυροκάστρου', 'ΙΩΝΙΑΣ': 'Ιωνίας', 'ΠΙΝΔΟΥ': 'Πίνδου', 'ΕΥΡΥΠΙΔΟΥ': 'Ευριπίδου',
         'ΦΑΝΕΡΩΜΕΝΗΣ': 'Φανερωμένης', 'ΚΟΡΥΤΣΑΣ': 'Κορυτσάς', 'ΑΝΑΣΤΑΣΕΩΣ': 'Αναστάσεως', '8ης ΜΕΡΑΡΧΙΑΣ': '8ης Μεραρχίας', 'ΚΑΡΑΪΣΚΑΚΗ': 'Καραισκάκη', 'ΜΑΚΕΔΟΝΙΑΣ': 'Μακεδονίας'}
NEAR = 14      # metres from the line to a stretch that it runs along
metric, back = Transformer.from_crs(4326, 2100, always_xy=True).transform, Transformer.from_crs(2100, 4326, always_xy=True).transform

def works(text):
    out = []
    for part in text.split(', '):
        found = [w for pattern, w in CLAUSES if re.fullmatch(pattern, part.strip())]
        if len(found) != 1: sys.exit(f'Unknown work: {part}')
        out += found[0]
    return out

def main(source, data):
    with open(f'{data}/papagou-cholargos.geojson', encoding='utf8') as f: rows = [(x['properties'], LineString([metric(*c) for c in x['geometry']['coordinates']])) for x in json.load(f)['features']]
    with open(source, encoding='utf8') as f: features = json.load(f)['features']
    lines = []
    for x in sorted(features, key=lambda x: x['properties']['id']):
        p, line = x['properties'], shape(x['geometry']); near, along = line.buffer(NEAR), collections.defaultdict(list)
        for r, g in rows:
            n = g.intersection(near).length
            if r['street_name'] and n > .6 * g.length and n > 12: along[r['street_name']].append((n, r['id']))
        street = max(along, key=lambda s: sum(n for n, _ in along[s])); w = works(p['descr']); cross = re.search(r'\((.+) ΜΕ (.+)\)', p['name'])
        lines.append({'n': p['id'], 'k': next(k for k, v in KINDS.items() if set(v) & set(w)), 'street': street, **({'from': CROSS[cross[1]], 'to': CROSS[cross[2]]} if cross else {}), **({'service': True} if 'ΠΑΡΑΔΡΟΜΟΣ' in p['name'] else {}), 'works': w, 'at': max(along[street])[1],
                      'm': round(line.length), 'xy': [[[round(v, 6) for v in back(*c[:2])] for c in part.coords] for part in line.geoms]})
    with open(f'{data}/works/papagou-cholargos.json', 'w', encoding='utf8') as f:
        f.write('{"plan": ' + json.dumps(PLAN, ensure_ascii=False) + ',\n "lines": [\n  ' + ',\n  '.join(json.dumps(x, ensure_ascii=False) for x in lines) + '\n]}\n')

if __name__ == '__main__': main(*sys.argv[1:])
