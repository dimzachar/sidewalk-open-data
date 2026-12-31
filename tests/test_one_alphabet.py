"""A Greek name has Greek letters only: "Kύκνων" with a Latin K is another street for a computer. If a name of a new town fails here, run python scripts/one_alphabet.py."""
import csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
import pytest
import town_files
import accents
from one_alphabet import english, greek, read_moved, read_renamed
from test_find import look
from test_map import ready

ROOT = Path(__file__).parent.parent; DATA = ROOT / 'data'
TOWNS, RENAMED = town_files.towns(DATA), read_renamed(DATA)
load = lambda path: json.loads(path.read_text(encoding='utf8'))
table = lambda name: list(csv.DictReader((DATA / name).open(encoding='utf8')))
MIXED = re.compile(r'(?=\w*[\u0370-\u03ff\u1f00-\u1fff])(?=\w*[A-Za-zµ\u00c0-\u024f])\w+')
BRANDS = {'Πlaton', 'Δiagnosis'}      # a sign that is written so

def streets(town):
    """The names of a town's streets."""
    t = TOWNS[town]; names = load(DATA / f"{t['names']}.json") if 'names' in t else {}
    return {n for p in (f['properties'] for f in load(DATA / f"{t.get('file', 'segments')}.geojson")['features']) if p['settlement'] == town and (n := p.get('street_name') or names.get(p['id']))}

@pytest.mark.parametrize('name, now', [('Kύκνων', 'Κύκνων'), ('Διαλiνομιχάλη', 'Διαλινομιχάλη'), ('Κοµνηνών', 'Κομνηνών'), ('Οδóς Ψαρών', 'Οδός Ψαρών'), ('ΟΥΡΑΝΗ KΩΝ.', 'ΟΥΡΑΝΗ ΚΩΝ.'), ('Νικολάου K.', 'Νικολάου Κ.'), ("Πατριάρχου Καλλίνικου B'", "Πατριάρχου Καλλίνικου Β'"),
    ('1H ΠΑΡΟΔΟΣ ΑΡΚΑΔΙΟΥ', '1Η ΠΑΡΟΔΟΣ ΑΡΚΑΔΙΟΥ'), *((n, n) for n in ('Κύκνων (Kiknon)', 'Πεσόντων Αεροπόρων C130', 'Διάδρομος Parking TAXI', 'Φροντιστήριο "A&P"', 'Πlaton Δiagnosis', 'K. Smith', 'Πάροδος AZ 56'))])
def test_only_letters_that_look_greek_in_a_greek_word_change(name, now):
    assert greek(name) == now == greek(now)

def test_an_english_name_has_latin_letters(): assert [english(n) for n in ('Αlmyrida', 'Lyttοs', 'Kato Dris', 'Λύττος')] == ['Almyrida', 'Lyttos', 'Kato Dris', 'Λύττος']

def test_no_name_mixes_two_alphabets():
    found = defaultdict(set)
    for town, t in TOWNS.items():
        for n in streets(town): found[town].add(n)
        if (f := DATA / f"places/{t.get('file', 'segments')}.json").exists(): found[town] |= {p['name'] for p in load(f)['places'] if p.get('name')}
    for name, columns in (('neighbourhoods.csv', ('name', 'name_en')), ('landmarks.csv', ('name', 'also')), ('second_names.csv', ('street', 'name'))): found[name] = {r[c] for r in table(name) for c in columns}
    wrong = {(where, n) for where, all_ in found.items() for n in all_ if set(MIXED.findall(n)) - BRANDS or (greek(n) != n and where in TOWNS)}
    assert not wrong, f'run python scripts/one_alphabet.py: {sorted(wrong)[:20]}'

def test_both_files_of_a_town_have_the_same_names():
    for town in RENAMED:
        file = TOWNS[town].get('file', 'segments')
        if 'names' not in TOWNS[town]: assert Counter(r['street_name'] for r in table(f'{file}.csv')) == Counter(f['properties'].get('street_name') or '' for f in load(DATA / f'{file}.geojson')['features']), town

def test_every_old_name_leads_to_a_street_of_today():
    assert set(RENAMED) <= set(TOWNS) and load(ROOT / 'worker/miss-places.json')['renamed'] == read_moved(DATA)
    for town, names in RENAMED.items():
        now = streets(town); assert set(names.values()) <= now and not set(names) & now, town
        assert names.items() <= {k: v for k, v in load(ROOT / f'_site/cant-pass/{town}.json')['|'].items() if k in names}.items() | {(k, v) for k, v in names.items() if v in accents.table().get(town, {})}

@pytest.mark.parametrize('typed, street, town', [('Κύκνων', 'Κύκνων', 'kastoria'), ('Διαλινομιχάλη', 'Διαλινομιχάλη', 'heraklion'), ('Ευζώνων', 'Ευζώνων', 'maroussi'), ('Βεργίνας Πεντέλη', 'Βεργίνας', 'penteli'), ('Κεραμεικού', 'Κεραμεικού', 'ilioupoli')])
def test_such_a_street_is_found_and_only_once(visit, typed, street, town):
    page = ready(visit(town=town)); got = [s for s in look(page, typed) if s[1] == town]; assert got == [[street, town, '']] and not page.problems

@pytest.mark.parametrize('typed, first', [('Crete', {'agios-nikolaos', 'chania', 'elounda', 'heraklion', 'rethymno'}), ('Κρήτη', {'agios-nikolaos', 'chania', 'elounda', 'heraklion', 'rethymno'}), ('Salonica', {'thessaloniki'}), ('Σαλονίκη', {'thessaloniki'}), ('Lesvos', {'mytilene'})])
def test_a_town_is_found_by_another_name_or_its_island(visit, typed, first):
    page = ready(visit(town='')); page.fill('#town', typed); page.wait_for_function("n => document.querySelectorAll('#town-list li[data-town]').length >= n", arg=len(first))
    assert set(page.eval_on_selector_all('#town-list li', 'l => l.map(e => e.dataset.town)')[:len(first)]) == first and not page.problems

def test_a_street_named_after_the_island_goes_before_its_towns(visit):
    page = ready(visit(town='')); assert look(page, 'Κρήτης')[0][0] == 'Κρήτης' and not page.locator('#town-list li[data-town]').count()

def test_a_street_is_found_with_the_other_name_of_its_town(visit):
    page = ready(visit(town='')); assert look(page, 'Tsimiski Salonica') == look(page, 'Tsimiski Thessaloniki') != []
