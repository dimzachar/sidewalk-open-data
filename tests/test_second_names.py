"""Streets that people know by a second name."""
import csv
from pathlib import Path
import pytest
from test_find import load, look, rows
from test_map import TEXT, ready

ROOT = Path(__file__).parent.parent
SECOND = list(csv.DictReader((ROOT / 'data/second_names.csv').open(encoding='utf8')))

def test_every_second_name_is_of_a_street_that_we_have_and_has_a_source():
    assert SECOND and all(r['osm'][0] == 'w' and r['osm'][1:].isdigit() and r['kind'] in ('alternate', 'official', 'short') for r in SECOND)
    for town in {r['town'] for r in SECOND}:
        assert {r['street'] for r in SECOND if r['town'] == town} <= {p['street_name'] for p in rows(town)}, town
    assert load('street-names.json')['also'] == [[r['town'], r['street'], r['name']] for r in SECOND]

@pytest.mark.parametrize('typed, street, town', [('28ης Οκτωβρίου Αθήνα', 'Πατησίων', 'athens'), ('28 οκτωβριου αθηνα', 'Πατησίων', 'athens'), ('28is oktovriou athina', 'Πατησίων', 'athens'), ('Πλατεία Κουμουνδούρου', 'Πλατεία Ελευθερίας', 'athens'),
    ('Λιονταριών', 'Πλατεία Ελευθερίου Βενιζέλου', 'heraklion'), ('Ακαδημίας Ηράκλειο', 'Παπανδρέου Ανδρ.', 'heraklion'), ('Αλεξάνδρας Βόλος', '28ης Οκτωβρίου', 'volos')])
def test_a_street_is_found_by_its_second_name(visit, typed, street, town):
    page = ready(visit(town='')); got = [s[:2] for s in look(page, typed)]; assert [street, town] in got, got[:5]
    second = next(r['name'] for r in SECOND if r['town'] == town and r['street'] == street)
    assert f'{street} ({second})' in page.locator(f'#town-list li[data-street="{street}"][data-in={town}]').first.inner_text() and not page.problems

def test_the_street_itself_is_listed_once_and_without_its_second_name(visit):
    page = ready(visit(town='')); got = look(page, 'Πατησίων'); assert got[0][:2] == ['Πατησίων', 'athens'] and len({tuple(s) for s in got}) == len(got)
    assert '(' not in page.locator('#town-list li').first.inner_text()
    got = look(page, 'Κανάρη Αγία Παρασκευή'); assert got.count(['Κανάρη', 'agia-paraskevi', '']) == 1      # Κωνσταντίνου Κανάρη is its second name
    assert '(' not in page.locator('#town-list li[data-street="Κανάρη"]').first.inner_text() and not page.problems

def test_a_street_with_the_name_itself_goes_first(visit):
    page = ready(visit(town='')); assert look(page, 'Ελευθερίου Βενιζέλου')[0][0] == 'Ελευθερίου Βενιζέλου'

def test_a_second_name_opens_the_street(visit):
    page = ready(visit(town='')); look(page, '28ης Οκτωβρίου Αθήνα'); page.locator('#town-list li[data-street="Πατησίων"]').first.click()
    page.wait_for_function("document.querySelector('#card h3')?.textContent === 'Πατησίων'"); assert page.get_attribute('#town', 'data-town') == 'athens' and not page.problems

def test_half_of_a_double_name_leads_to_the_town(visit):
    """"Παπάγου" is also a street in many towns, and "Νεάπολη" a neighbourhood. The town, or its neighbourhood of that name, is among the first three all the same."""
    page = ready(visit(town='')); doubles = {k[5:]: v for k, v in TEXT.items() if k.startswith('area.') and '-' in v['el']}; assert 'papagou-cholargos' in doubles
    for town, names in doubles.items():
        for half in names['el'].split('-'):
            look(page, half); first = page.locator('#town-list li').evaluate_all('x => x.slice(0, 3).map(e => [e.dataset.town, e.innerText])')
            assert any(t == town or names['el'] in said or names['en'] in said for t, said in first), (half, first)
