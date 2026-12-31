"""The region and the island or prefecture of each town, because people write them behind its name: "Ηράκλειο Κρήτης", "Chalkida, Evia", "Κόρινθος Κορινθίας".
They come from "regional_unit" in data/inventory/, so a new town of a municipality that is listed there needs nothing. UNLISTED has the municipalities on the map that are not in it."""
import functools, glob, json, os

UNLISTED = {'athens': 'Central Athens', 'heraklion': 'Heraklion'}
# {region: (its names, {regional unit: its names})}. Each in the nominative: the search makes "of Crete" of it. The names of a unit are left out where people do not use them
REGIONS = {
    'Crete': ('Κρήτη Kriti Crete', {'Chania': 'Χανιά Chania', 'Rethymno': 'Ρέθυμνο Rethymno', 'Heraklion': 'Ηράκλειο Heraklion', 'Lasithi': 'Λασίθι Lasithi'}),
    'Attica': ('Αττική Attiki Attica', dict.fromkeys(('Central Athens', 'North Athens', 'South Athens', 'West Athens', 'East Attica', 'West Attica', 'Piraeus', 'Islands'), '')),
    'Evia': ('Εύβοια Evia Euboea Evvia', dict.fromkeys(('Evia', ), '')),
    'Central Greece': ('Στερεά', {'Viotia': 'Βοιωτία Viotia Boeotia', 'Fthiotida': 'Φθιώτιδα Fthiotida', 'Fokida': 'Φωκίδα Fokida', 'Evrytania': 'Ευρυτανία Evrytania'}),
    'Peloponnese': ('Πελοπόννησος Peloponnese Peloponnisos', {'Achaia': 'Αχαΐα Achaia Achaea', 'Ileia': 'Ηλεία Ileia Ilia Elis', 'Corinthia': 'Κορινθία Corinthia', 'Argolida': 'Αργολίδα Argolida Argolis', 'Arcadia': 'Αρκαδία Arcadia', 'Laconia': 'Λακωνία Laconia Lakonia', 'Messinia': 'Μεσσηνία Messinia Messenia'}),
    'Western Greece': ('', {'Aitoloakarnania': 'Αιτωλοακαρνανία Aitoloakarnania'}),
    'Epirus': ('Ήπειρος Epirus', {'Ioannina': 'Ιωάννινα Ioannina', 'Arta': 'Άρτα Arta', 'Preveza': 'Πρέβεζα Preveza', 'Thesprotia': 'Θεσπρωτία Thesprotia'}),
    'Thessaly': ('Θεσσαλία Thessaly', {'Larissa': 'Λάρισα Larissa', 'Magnisia': 'Μαγνησία Magnisia Magnesia', 'Trikala': 'Τρίκαλα Trikala', 'Karditsa': 'Καρδίτσα Karditsa', 'Sporades': 'Σποράδες Sporades'}),
    'Macedonia': ('Μακεδονία Macedonia', {'Thessaloniki': 'Θεσσαλονίκη Thessaloniki', 'Chalkidiki': 'Χαλκιδική Chalkidiki Halkidiki', 'Imathia': 'Ημαθία Imathia', 'Pella': 'Πέλλα Pella', 'Pieria': 'Πιερία Pieria', 'Kilkis': 'Κιλκίς Kilkis', 'Serres': 'Σέρρες Serres',
        'Drama': 'Δράμα Drama', 'Kavala': 'Καβάλα Kavala', 'Thasos': 'Θάσος Thasos', 'Kozani': 'Κοζάνη Kozani', 'Grevena': 'Γρεβενά Grevena', 'Kastoria': 'Καστοριά Kastoria', 'Florina': 'Φλώρινα Florina'}),
    'Thrace': ('Θράκη Thrace', {'Evros': 'Έβρος Evros', 'Rhodope': 'Ροδόπη Rhodope Rodopi', 'Xanthi': 'Ξάνθη Xanthi'}),
    'Ionian Islands': ('Ιόνιο Ionian', {'Corfu': 'Κέρκυρα Corfu', 'Kefalonia': 'Κεφαλονιά Kefalonia Κεφαλληνία', 'Ithaca': 'Ιθάκη Ithaca', 'Lefkada': 'Λευκάδα Lefkada', 'Zakynthos': 'Ζάκυνθος Zakynthos'}),
    'North Aegean': ('', {'Lesvos': 'Λέσβος Lesvos Lesbos', 'Lemnos': 'Λήμνος Lemnos', 'Chios': 'Χίος Chios', 'Samos': 'Σάμος Samos', 'Ikaria': 'Ικαρία Ikaria'}),
    'Cyclades': ('Κυκλάδες Cyclades', {'Andros': 'Άνδρος Andros', 'Kea-Kythnos': '', 'Milos': 'Μήλος Milos', 'Mykonos': 'Μύκονος Mykonos', 'Naxos': 'Νάξος Naxos', 'Paros': 'Πάρος Paros', 'Syros': 'Σύρος Syros', 'Thira': 'Θήρα Σαντορίνη Thira Santorini', 'Tinos': 'Τήνος Tinos'}),
    'Dodecanese': ('Δωδεκάνησα Dodecanese', {'Kalymnos': 'Κάλυμνος Kalymnos', 'Karpathos': 'Κάρπαθος Karpathos', 'Kos': 'Κως Kos', 'Rhodes': 'Ρόδος Rhodes'}),
}
UNITS = {unit: [*own.split(), *names.split()] for names, units in REGIONS.values() for unit, own in units.items()}

@functools.cache
def _inventory(data):
    out = {}
    for path in sorted(glob.glob(os.path.join(data, 'inventory', '*.json'))):
        with open(path, encoding='utf8') as f: out.update({m['municipality']: m['regional_unit'] for m in json.load(f)})
    return out

def of(data, town, municipality=None):
    """The names of the regions of a town, as [Λασίθι, Lasithi, Κρήτη, Kriti, Crete, Ελλάδα, Greece]."""
    from build_coverage import home      # here, because it needs town_files, which needs this file
    known = _inventory(str(data)); at = home(town, municipality, list(known))
    unit = known[at] if at else UNLISTED.get(town)
    return [*UNITS.get(unit, ()), 'Ελλάδα', 'Greece']
