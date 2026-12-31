"""Fetch the well-known places of Greece that people name when they look for a street, for the search box: museums, stations, harbours, town halls and so on.

Usage : pip install pyarrow, then python scripts/fetch_landmarks.py [<release>]     (writes data/landmarks.csv; run it again for newer names, and then fetch_next_towns.py)

They are OpenStreetMap's, read from the "base" and "buildings" parts of Overture Maps, because there one place has the whole country. fetch_neighbourhoods.py says more about its releases.
Overture leaves out a museum or a town hall that is mapped only as a point. A new town needs nothing here: build_landmarks.py picks the places that have mapped streets.

name        as OpenStreetMap has it in Greek. A place without a Greek name is left out
name_en     its English name there, blank when it has none
also        its other Greek names and its short ones, with ";" between them, and those of SAID
kind        what it is: metro, train, old_train (a station without trains), bus (the long-distance coaches), harbour, town_hall, university, museum, theatre, stadium, beach, park, square or sight
osm         the OpenStreetMap element, such as w24353997
lon, lat    the middle of the place, and wide, high: its size in degrees, blank for a point

KINDS says which places of Overture belong to a kind. Its classes also hold night clubs beside museums and ferry companies beside harbours, so most kinds ask for a word in the name too.
"""
import csv, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from fetch_neighbourhoods import RELEASE
from one_alphabet import english, greek

BOX = 19.3, 34.7, 28.4, 41.9
GREEK = re.compile('[α-ωά-ώΑ-ΩΆ-Ώ]')
SQUARE = r'^(πλατε[ιί]α|πλ\.)\s'
# what everybody says, and OpenStreetMap does not have
SAID = {'Εθνικό Μετσόβιο Πολυτεχνείο - Πολυτεχνειούπολη': 'ΕΜΠ', 'Οικονομικό Πανεπιστήμιο Αθηνών': 'ΟΠΑ;ΑΣΟΕΕ', 'Εθνικό και Καποδιστριακό Πανεπιστήμιο Αθηνών': 'ΕΚΠΑ', 'Παναθηναϊκό Στάδιο': 'Καλλιμάρμαρο', 'Κέντρο Πολιτισμού Ίδρυμα Σταύρος Νιάρχος': 'ΚΠΙΣΝ',
        'Αψίδα Γαλερίου (Καμάρα)': 'Καμάρα', 'Εθνική Πινακοθήκη - Μουσείο Αλέξανδρου Σούτσου': 'Εθνική Πινακοθήκη', 'ΚΤΕΛ - Σταθμός Υπεραστικών Λεωφορείων (Κηφισού)': 'ΚΤΕΛ Κηφισού', 'Παγκρήτιο Στάδιο': 'Παγκρήτιο'}
# kind: Overture's type, subtype and classes (None for all), and what the name must have (None for anything). The first one that fits counts
KINDS = [('metro', 'infrastructure', 'transit', ('subway_station',), None),
         ('train', 'infrastructure', 'transit', ('railway_station', 'railway_halt'), None), ('train', 'building', 'transportation', None, r'^σιδηροδρομικ[οό]ς σταθμ[οό]ς'),
         ('bus', 'infrastructure', 'transit', ('bus_station',), r'κτελ|κ\.τ\.ε\.λ|υπεραστικ'), ('bus', 'building', 'transportation', None, r'κτελ|κ\.τ\.ε\.λ|υπεραστικ'),
         ('harbour', 'infrastructure', 'transit', ('ferry_terminal',), None), ('harbour', 'land_use', 'recreation', ('marina',), None),
         *(('harbour', *where, r'^(?!.*(βιομηχανικ|αρχαι)).*\b(λιμάνι|λιμένας|πορθμείο)\b') for where in (('land_use', 'developed', None), ('infrastructure', 'pier', None), ('building', None, None))),
         ('town_hall', 'building', None, None, r'^(νέο |δημοτικό κατάστημα / )?δημαρχε[ιί]ο(?! (του )?δ\.ε)'),
         ('university', 'land_use', 'education', ('university',), None),
         ('theatre', 'building', 'entertainment', None, r'θ[εέ]ατρο|μέγαρο μουσικής|ωδείο ηρώδου'), ('museum', 'building', 'entertainment', None, r'μουσε[ιί]ο|πινακοθήκη|γλυπτοθήκη|πλανητάριο'),
         ('stadium', 'land_use', 'recreation', ('stadium',), None), ('beach', 'land', 'sand', ('beach',), None),
         ('square', 'land_use', 'park', None, SQUARE), ('square', 'land_use', 'pedestrian', None, SQUARE),
         ('park', 'land_use', 'park', None, r'πάρκο|παρκο|άλσος|αλσος|κήπος|κτήμα|λόφος|πεδίον|σπιανάδα|αλκαζάρ|κέντρο πολιτισμού|αρχαιολογικ[οό]ς χώρος|ακρόπολη'),
         *(('sight', *where, r'^(λευκός πύργος|κάστρο|(ενετικό |νέο |παλαιό |το )?(κάστρο|φρούριο)|φορτέτζα|επταπύργιο|ροτόντα|αψίδα (γαλερίου|του αδριανού)|πύλη του αδριανού|παρθενών|ερέχθειο|ναός (ηφαίστου|του ολυμπίου)|ζάππειο|παλαμήδι|ακροναυπλία|μπούρτζι|λυκαβηττός|φάρος αλεξ|πύργος του οτε|παλάτι του μεγάλου|ενετικά νεώρια|(κεντρική |δημοτική |βαρβάκειος |νέα )?(λαϊκή )?αγορά|καπάνι|ρωμαϊκή αγορά|αρχαία αγορά|βουλή των ελλήνων|ανεμόμυλ|δικαστικό μέγαρο|διοικητήριο)')
           for where in (('building', None, None), ('land_use', 'developed', None), ('infrastructure', 'barrier', None), ('land', None, None)))]
BARE = re.compile(r'^(το |δημοτικό )?(πάρκο|παρκο|κήπος|άλσος|αλσος|παιδική χαρά|πλατεία|παρκάκι|αγορά)$', re.I)      # says only what it is, and not which
MIXED = re.compile('[A-Za-z][α-ωά-ώΑ-Ω]|[α-ωά-ώΑ-Ω][A-Za-z]')      # what greek() could not put right, as a Greek letter in an English name
# what OpenStreetMap says of a place and is not so, or not so any more. Overture does not tell that a place is closed or being built. Looked up on 31 December 2026
GONE = {'w179579431': 'Θέατρο Badminton, pulled down in 2026', 'w308927765': 'a stadium in Evosmos that was never finished', 'w279408568': 'the new town hall of Chalandri, still being built', 'w344670353': 'a restaurant called Το Λιμάνι',
        'w556550468': 'the coast guard of Igoumenitsa', 'w550933373': 'an events hall called Νέο Κάστρο', 'n2706024761': 'the quay of a company', 'n11186522012': 'a company with launches', 'n3780689833': 'the garage of the city buses of Larissa',
        'r8404688': 'the whole Messenian Gulf, as a beach', 'w176783561': 'the halls of residence in Patras'}
KIND = {'w933605132': 'sight',      # the lake of Agios Nikolaos, mapped as a marina
        **dict.fromkeys(('w98651223', 'w920233327', 'w122991715', 'n13951071525', 'n13951071535'), 'old_train')}      # Argos, Tripoli and Kalamata: the regular trains stopped in 2010 and 2011 and had not come back (To Vima, 8 June 2026)
ENGLISH = {'n525511598': 'KTEL - Athens Intercity Bus Station Terminal B (Liosion)', 'w256889678': 'KTEL Attikis', 'w1069616183': 'Firka Fortress'}      # they had the name of another place
SLIPS = {'Παρακσευής': 'Παρασκευής', 'Αρχαιολογκό': 'Αρχαιολογικό', 'Λεοφορείων': 'Λεωφορείων', 'Λεωφορείω': 'Λεωφορείων', 'Λεωφορέων': 'Λεωφορείων', 'Νοελληνικης': 'Νεοελληνικής', 'ΒΕΝΙΧΕΛΟΥ': 'ΒΕΝΙΖΕΛΟΥ', 'Ορεστάδας': 'Ορεστιάδας', 'ΠαλΑιός': 'Παλαιός',
         'Unevrsity': 'University', 'Archaelogical': 'Archaeological', 'Forum, Thessaloni': 'Forum, Thessaloniki'}
def spelt(s):
    s = ' '.join(s.replace('´Ο', 'Ό').replace('`', '').split())
    for wrong, right in SLIPS.items(): s = re.sub(rf'\b{re.escape(wrong)}\b', right, s)
    return s
OTHER = re.compile('ΧΥΤΑ|Φυλακών|Αστεροσκοπείου|Eat & Meet')      # called a government house or a market, and neither

def table(theme, kind, release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region='us-west-2', proxy_options=os.environ.get('HTTPS_PROXY')); at = lambda side: pc.field('bbox', side)
    return ds.dataset(f'overturemaps-us-west-2/release/{release}/theme={theme}/type={kind}/', filesystem=s3).to_table(
        filter=(at('xmin') > BOX[0]) & (at('ymin') > BOX[1]) & (at('xmax') < BOX[2]) & (at('ymax') < BOX[3]) & pc.field('names', 'primary').is_valid(), columns=['names', 'subtype', 'class', 'bbox', 'sources']).to_pylist()

def kind_of(what, x, name):
    return next((k for k, t, sub, classes, word in KINDS if t == what and sub in (None, x['subtype']) and (classes is None or x['class'] in classes) and (word is None or re.search(word, name.lower()))), None)

def rows(what, found):
    for x in found:
        source, names, common = x['sources'][0], x['names'], dict(x['names']['common'] or []); osm = source['record_id'].split('@')[0]
        name = spelt(greek(next((n for n in (common.get('el'), names['primary']) if n and GREEK.search(n)), '')))
        if source['dataset'] != 'OpenStreetMap' or osm in GONE or not name or BARE.match(name) or OTHER.search(name) or MIXED.search(name) or not (kind := kind_of(what, x, name)): continue
        also = [spelt(greek(n)) for n in (names['primary'], *(r['value'] for r in names['rules'] or [] if r['variant'] in ('short', 'alternate', 'official')), *SAID.get(name, '').split(';')) if n and GREEK.search(n) and not MIXED.search(greek(n))]
        b = x['bbox']; wide, high = b['xmax'] - b['xmin'], b['ymax'] - b['ymin']
        yield {'name': name, 'name_en': ENGLISH.get(osm) or spelt(english(common.get('en', ''))), 'also': ';'.join(n for n in dict.fromkeys(also) if n != name), 'kind': KIND.get(osm, kind), 'osm': osm,
               'lon': round((b['xmin'] + b['xmax']) / 2, 5), 'lat': round((b['ymin'] + b['ymax']) / 2, 5), 'wide': round(wide, 5) or '', 'high': round(high, 5) or ''}

if __name__ == '__main__':
    release = (sys.argv[1:] or [RELEASE])[0]; parts = [('base', 'infrastructure'), ('base', 'land_use'), ('base', 'land'), ('buildings', 'building')]
    with ThreadPoolExecutor(4) as pool: found = [r for what, t in zip(parts, pool.map(lambda p: table(*p, release), parts)) for r in rows(what[1], t)]
    found.sort(key=lambda r: (r['kind'], r['name'], r['osm']))
    with open(os.path.join(os.path.dirname(__file__), '..', 'data', 'landmarks.csv'), 'w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, found[0], lineterminator='\n'); w.writeheader(); w.writerows(found)
    print(len(found), 'places')
