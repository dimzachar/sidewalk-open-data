"""A town or an island that is not on the map: the search says so before the streets with its name, says why or that nobody looked yet, and counts it."""
import json
from pathlib import Path
import pytest
import town_files
from test_find import look
from test_map import TEXT, english, ready
from test_misses import counted, counting      # noqa: F401, the page and what it counts
from test_towns import TOWNS

ROOT = Path(__file__).parent.parent
GREECE = json.loads((ROOT / 'data/municipalities.json').read_text(encoding='utf8'))
FILE = json.loads((ROOT / '_site/missing-towns.json').read_text(encoding='utf8')); MORE = FILE['more']
missing = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li')].map(e => e.dataset.missing || null)")

def test_all_of_greece_is_there_and_every_checked_municipality_is_one_of_them():
    checked = {town_files.municipality_id(m['municipality']) for f in (ROOT / 'data/inventory').glob('*.json') for m in json.loads(f.read_text(encoding='utf8'))}
    assert len(GREECE['municipalities']) == 332 and {n for n, m in GREECE['municipalities'].items() if 'inventory' in m} == checked, 'run python scripts/fetch_municipalities.py'
    counted_ones = set(town_files.all_municipalities(ROOT / 'data')); assert {n for _, _, n, *_ in GREECE['places']} <= set(GREECE['municipalities']) and set(GREECE['municipalities']) - counted_ones == {'athens', 'heraklion'}
    assert set(MORE['of']) | set(FILE['names']) <= counted_ones      # the Worker counts every one that the search can name

def test_every_missing_place_has_the_reason_of_its_municipality_and_no_town_of_the_map_is_missing():
    for en, el, n, *_ in MORE['places']:
        name, why, *town = MORE['of'][n]
        if town: assert el not in TEXT[f'area.{town[0]}'].values() and TEXT[f'area.{town[0]}']['en'] in why[0], el
        else: assert why == FILE['why'][FILE['reason'][n]], el

ASKED = {'Σκιάθος': 'skiathos', 'Λαύριο': 'lavreotiki', 'Αίγινα': 'aegina', 'Βουλιαγμένη': 'vari-voula-vouliagmeni', 'Σούδα': 'chania', 'Μοίρες': 'festos', 'Ιεράπετρα': 'ierapetra', 'Σητεία': 'sitia', 'Μάλια': 'hersonissos',
    'Λεωνίδιο': 'south-kynouria', 'Καλαμπάκα': 'meteora', 'Πάργα': 'parga', 'Παιανία': 'paiania', 'Κορωπί': 'kropia', 'Πάρος': 'paros', 'Ζωγράφου': 'zografou', 'lavrio': 'lavreotiki', 'Aegina': 'aegina', 'Λαυρεωτική': 'lavreotiki', 'δήμος Σκιάθου': 'skiathos'}

def test_a_town_that_is_not_on_the_map_is_said_before_the_streets_of_that_name(visit):
    page = ready(visit(360, 780, locale='el-GR', town='')); page.route('**/api/miss', lambda r: r.fulfill(status=204))
    for typed, town in ASKED.items():
        if town not in {**MORE['of'], **FILE['names']}: continue      # its municipality is whole on the map by now
        look(page, typed); assert missing(page)[0] == town and not english(page), typed
    for typed in ('Σκιάθος', 'Αίγινα', 'Νάουσα'): look(page, typed); assert page.locator('#town-list li').first.inner_text().startswith(TEXT['street.town_missing']['el'].replace('{town}', typed)), typed      # and not Δήμος Σκιάθου
    look(page, 'Λαύριο'); assert page.locator('#town-list li[data-street="Λαυρίου"]').count() and page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems

def test_streets_neighbourhoods_and_towns_that_are_here_keep_their_place(visit):
    page = ready(visit(town=''))
    for typed in ('Σκιάθου', 'Αίγινας', 'Κηφισίας', 'Χανιά', 'Ερμού', 'Πικέρμι', 'Μύκονος', 'Qwrtzp'): look(page, typed); assert not any(missing(page)), typed      # the street, and not the island
    look(page, 'Πλάκα'); assert missing(page)[0] is None and page.locator('#town-list li').first.get_attribute('data-area') == 'Πλάκα'      # of Athens, and then the one on Milos
    look(page, 'Νάουσα'); assert missing(page)[:2] == ['naousa', 'paros'] and 'Paros' in page.locator('#town-list li').nth(1).inner_text() and not page.problems      # two towns with one name

def test_one_beside_a_mapped_town_opens_that_town_and_counts(counting):      # noqa: F811
    if 'chania' not in MORE['of']: pytest.skip('Souda is on the map now')
    page = counting(town=''); look(page, 'Σούδα'); first = page.locator('#town-list li').first.inner_text(); assert 'Souda is not on the map' in first and 'Open Chania' in first
    page.press('#town', 'Enter'); page.wait_for_function("document.getElementById('town').dataset.town === 'chania'"); assert counted(page) == [{'kind': 'town', 'place': 'chania'}] and not page.problems

def test_one_counts_and_the_page_of_missing_towns_opens_at_it(counting):      # noqa: F811
    if 'skiathos' not in FILE['reason']: pytest.skip('Skiathos is on the map now')
    reason = FILE['reason']['skiathos']; page = counting(town=''); look(page, 'Skiathos'); assert FILE['why'][reason][0] in page.locator('#town-list li').first.inner_text()
    page.press('#town', 'Enter'); page.wait_for_url('**/coverage#skiathos')
    assert counted(page) == [{'kind': 'town', 'place': 'skiathos'}] and page.input_value('main:visible input') == 'Skiathos' and not page.inner_text('main:visible .none')
    assert page.locator('main:visible section:visible').get_attribute('data-group') == reason and TEXT[f'coverage.{reason}.text']['en'] in page.inner_text('main:visible section:visible')
    page.fill('main:visible input', 'Δήμος Σκιάθου'); assert page.locator('main:visible [data-find]:visible').count() == 1

def test_a_street_named_after_a_person_is_not_taken_for_a_municipality_with_that_name(visit):
    page = ready(visit(locale='el-GR', town=''))
    for typed in ('Σκουφά', 'Καραϊσκάκη', 'Παππά', 'Αριστοτέλη', 'Ρήγα Φεραίου', 'Εμμανουήλ Παππά', 'Φεραίου', 'Παλαμά'): look(page, typed); assert not any(missing(page)), typed

def test_a_visitor_who_leaves_after_typing_it_counts_too(counting):      # noqa: F811
    page = counting(); page.fill('#town', 'Λαύριο'); page.press('#town', 'Tab'); assert counted(page) == [{'kind': 'town', 'place': 'lavreotiki'}]

def test_the_whole_name_of_every_municipality_finds_its_town_or_says_that_it_is_missing(visit):
    """Δήμος Πατρέων and Δήμος Πάρου found nothing, because the municipalities of missing() did not have this name."""
    page = ready(visit(1000, 900, locale='el-GR', town='')); look(page, 'Σκιάθος'); names = {m['el']: n for n, m in GREECE['municipalities'].items()}
    first = page.evaluate("""names => names.map(n => { const box = document.getElementById('town'); box.value = n; box.dispatchEvent(new Event('input')); const e = document.querySelector('#town-list li'); return e && [e.dataset.missing || null, e.dataset.town || null]; })""", list(names))
    for (name, n), got in zip(names.items(), first):
        of = MORE['called'].get(name, n); assert got and (got[1] in of if isinstance(of, list) else got[0] == of == n), (name, got)
    assert MORE['called']['Δήμος Πατρέων'] == ['patras'] and MORE['called']['Δήμος Αθηναίων'] == ['athens'] and MORE['called']['Δήμος Πάρου'] == 'paros' and not page.problems
    look(page, 'Χανίων'); assert page.locator('#town-list li').first.get_attribute('data-street')      # by itself it is a street, as before


def test_streets_named_after_it_with_another_ending_follow_below(visit):
    page = ready(visit(360, 780, locale='el-GR', town=''))
    for typed, street in (('Σκιάθος', 'Σκιάθου'), ('Πάρος', 'Πάρου')):
        look(page, typed); page.locator('#town-list [data-street]').first.wait_for()
        assert page.locator('#town-list li').first.get_attribute('data-missing') and page.locator('#town-list li').first.get_attribute('aria-selected') == 'true'
        assert street in page.locator('#town-list [data-street]').first.inner_text() and not page.locator('#town-list').get_attribute('data-lead')


def test_of_two_names_that_sound_the_same_the_one_that_was_typed_comes_first(visit, counting):      # noqa: F811
    page = ready(visit(360, 780, locale='el-GR', town='')); top = lambda: page.evaluate("[...document.querySelectorAll('#town-list li')].slice(0, 2).map(e => e.dataset.missing || e.dataset.town || null)")
    for typed, first in (('Πύλη', ['pyli', 'kos']), ('Πυλί', ['kos', 'pyli']), ('Ηράκλεια', ['irakleia', 'naxos-and-small-cyclades']), ('Ηρακλειά', ['naxos-and-small-cyclades', 'irakleia'])): look(page, typed); assert top() == first, typed
    # the same when one of them is on the map. Μυτιληνιοί is a village on Samos
    look(page, 'Μυτιλήνη'); assert top() == ['mytilene', 'east-samos']
    look(page, 'Μυτιληνιοί'); assert top() == ['east-samos', 'mytilene'] and not page.problems
    page = counting(town=''); look(page, 'Μυτιλήνη'); page.press('#town', 'Enter'); page.wait_for_function("document.getElementById('town').dataset.town === 'mytilene'"); assert counted(page) == []
