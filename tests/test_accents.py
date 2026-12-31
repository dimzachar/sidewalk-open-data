"""Street names whose source left out an accent (scripts/accents.py): the site shows them with it, the open dataset as they are. If a test fails after a new town, run python scripts/accents.py."""
import csv, json, unicodedata
from pathlib import Path
import pytest
import accents, again, town_files
from one_alphabet import read_moved, read_renamed
from test_find import look
from test_map import ready

ROOT = Path(__file__).parent.parent; DATA = ROOT / 'data'; TOWNS = town_files.towns(DATA)
load = lambda path: json.loads((ROOT / path).read_text(encoding='utf8'))
table = lambda name: list(csv.DictReader((DATA / f'{name}.csv').open(encoding='utf8')))
SHOWN = table('accents'); STREETS, OTHERS = accents.names(), accents.places()

def test_the_tables_are_those_that_the_script_makes():
    done, left = accents.find(STREETS, OTHERS)
    assert {(r['town'], r['source']): (r['shown'], r['seen']) for r in SHOWN} == done and {(r['town'], r['source']): r['words'] for r in table('accents_open')} == left

def test_only_accents_change():
    plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s) if c not in accents.ACCENTS)
    for r in SHOWN:
        a, b = plain(r['source']), plain(r['shown']); assert r['source'] != r['shown'] and len(a) == len(b), r
        assert all(x == y or (x, y) == ('σ', 'ς') and not b[i + 1:i + 2].isalpha() for i, (x, y) in enumerate(zip(a, b))), r

def test_every_word_with_a_new_accent_stands_so_elsewhere():
    known = {unicodedata.normalize('NFC', w).lower() for n in [*STREETS, *OTHERS] for w in accents.WORD.findall(n)}
    for r in SHOWN:
        for was, now in zip(accents.WORD.findall(r['source']), accents.WORD.findall(r['shown'])): assert was == now or now.lower() in known, r

@pytest.mark.parametrize('others, name, shown', [
    (['Οδός Κύπρου', 'Κύπρου'], 'Κυπρου', 'Κύπρου'), (['Σιδηράς Μεραρχίας'], 'Σιδηρας Μεραρχιας', 'Σιδηράς Μεραρχίας'),      # a word, and a whole name
    (['Κώστα Μαντζάρου', 'Νίκου Μάντζαρου'], 'Μαντζαρου', None), (['Νίκου Σαλούτση'], 'Οδος Πέτρου Σαλουτση', None),      # two spellings, and one that is another person's
    (['Σεφέρη Γεώρ'], 'Γεωρ. Σεφέρη', None), (['Κύπρου', 'Οδός Κύπρου'], 'ΚΥΠΡΟΥ', None), ([], 'Τιμανθους', None)])      # cut short, capitals, and nothing to go by
def test_an_accent_is_never_guessed(others, name, shown):
    done, left = accents.find({name: {'here': 100}, **{n: {'there': 100} for n in others}}); assert done.get(('here', name), (None,))[0] == shown

def test_the_open_dataset_keeps_the_name_of_the_source():
    for town in {r['town'] for r in SHOWN}:
        mine = [r for r in SHOWN if r['town'] == town and town in STREETS[r['source']] and STREETS[r['source']][town]]
        given = {s['street_name'] for s in load(f'_site/data/v1/towns/{town}.json')['stretches']}; site = {s['street_name'] for s in again.read(f'{ROOT}/_site/data/v1/towns/{town}.json')['stretches']}
        for r in mine: assert r['source'] in given and r['source'] not in site and r['shown'] in site, r

def test_presses_under_the_old_name_go_to_the_shown_one():
    moved = read_moved(DATA); assert load('worker/miss-places.json')['renamed'] == moved
    for r in SHOWN: assert moved[r['town']][r['source']] == r['shown']
    for town, names in read_renamed(DATA).items():
        for old, new in names.items(): assert moved[town][old] == accents.table().get(town, {}).get(new, new)
    names = load('_site/cant-pass/names/pyli.json'); assert 'Σιδηράς Μεραρχίας' in names and 'Σιδηρας Μεραρχιας' not in names

@pytest.mark.parametrize('typed', ['Σιδηρας Μεραρχιας', 'Σιδηράς Μεραρχίας', 'sidiras merarchias'])
def test_both_spellings_find_the_street(visit, typed):
    page = ready(visit(town='pyli')); assert ['Σιδηράς Μεραρχίας', 'pyli', ''] in look(page, typed) and not page.problems

def test_an_old_link_opens_the_street_and_its_letter_has_the_accent(visit):
    s = next(s for s in load('_site/data/v1/towns/pyli.json')['stretches'] if s['street_name'] == 'Σιδηρας Μεραρχιας'); lon, lat = s['line'][0]
    page = visit(town='', locale='el-GR'); page.goto('about:blank'); page.goto(f'{page.site}pyli?street={s["id"]}&at={lat},{lon}&lang=el'); page.locator('#card h3').wait_for()
    assert page.inner_text('#card h3') == 'Σιδηράς Μεραρχίας' and not page.problems
