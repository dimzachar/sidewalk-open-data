"""Finding a neighbourhood, a square or a village by its name in the search box."""
import csv, json, math
from pathlib import Path
import pytest
from test_find import look
from test_map import TEXT, english, ready
from test_towns import TOWNS

ROOT = Path(__file__).parent.parent
FILE = json.loads((ROOT / '_site/neighbourhoods.json').read_text(encoding='utf8'))
AREAS = [dict(name=n, en=en, town=FILE['places'][i][0], part=(FILE['places'][i] + [None])[1], at=(lat, lon)) for n, en, _, i, lon, lat, *_ in FILE['named']]
shown = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li')].map(e => e.dataset.area ? [e.dataset.area, e.dataset.in, e.dataset.part] : null)")

def test_every_name_is_a_point_of_openstreetmap_beside_a_mapped_street():
    source = {(float(r['lat']), float(r['lon'])) for r in csv.DictReader((ROOT / 'data/neighbourhoods.csv').open(encoding='utf8')) if all(i[0] in 'nwr' and i[1:].isdigit() for i in r['osm'].split('+'))}
    assert len(AREAS) > 800 and {a['at'] for a in AREAS} <= source
    for town in ('athens', 'thessaloniki', 'lamia'):
        points = [c for x in json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features'] for c in x['geometry']['coordinates']]
        for a in (a for a in AREAS if a['town'] == town):
            assert min(math.hypot((x - a['at'][1]) * 88000, (y - a['at'][0]) * 111320) for x, y in points) < 350, a      # 250 m to the street, and a little more to its corner

def test_a_place_in_parts_stands_in_the_middle_of_points_of_openstreetmap():
    rows = list(csv.DictReader((ROOT / 'data/neighbourhoods.csv').open(encoding='utf8'))); point = {r['osm']: (float(r['lon']), float(r['lat'])) for r in rows}; whole = [r for r in rows if '+' in r['osm']]
    assert ('Παλιά Πόλη', 'Old Town') in {(r['name'], r['name_en']) for r in whole}
    for r in whole:
        parts = [point[i] for i in r['osm'].split('+')]; assert len(parts) > 1
        for at, seen in zip(point[r['osm']], zip(*parts)): assert abs(at - sum(seen) / len(seen)) < 0.00001, r

def test_a_town_is_not_its_own_neighbourhood_and_has_no_name_twice_in_one_place():
    assert not [a for a in AREAS if a['name'] in TEXT[f"area.{a['town']}"].values()] and {a['town'] for a in AREAS} <= set(TOWNS)
    assert len({(a['name'], a['town'], a['at']) for a in AREAS}) == len(AREAS)
    assert [a['name'] for a in AREAS if a['town'] == 'athens' and 'αγκρατ' in a['name'].lower().replace('ά', 'α')] == ['Παγκράτι']

@pytest.mark.parametrize('typed, area, town, part', [('Παγκράτι', 'Παγκράτι', 'athens', '2'), ('pagrati', 'Παγκράτι', 'athens', '2'), ('Pangrati', 'Παγκράτι', 'athens', '2'), ('Κυψέλη', 'Κυψέλη', 'athens', '6'),
    ('πλ. Αμερικής', 'Πλατεία Αμερικής', 'athens', '6'), ('Syntagma Square', 'Πλατεία Συντάγματος', 'athens', '1'), ('Λαδάδικα', 'Λαδάδικα', 'thessaloniki', ''), ('Κυψέλη Πάτρα', 'Κυψέλη', 'patras', '')])
def test_a_neighbourhood_is_first_however_it_is_typed(visit, typed, area, town, part):
    page = ready(visit(town='')); look(page, typed); assert shown(page)[0] == [area, town, part] and not page.problems

def test_streets_towns_and_schools_keep_their_place(visit):
    page = ready(visit(town=''))
    for typed in ('Ερμού', 'Κυψέλης', 'Αλεξάνδρας'): look(page, typed); assert shown(page)[0] is None and page.locator('#town-list li').first.get_attribute('data-street'), typed
    look(page, 'Άγιος Νικόλαος'); assert page.locator('#town-list li').first.get_attribute('data-town') == 'agios-nikolaos'
    assert sum(bool(a) for a in shown(page)) <= 8 and page.locator('#town-list li[data-street]').count()
    look(page, '7 δημοτικό'); assert page.locator('#town-list li').first.get_attribute('data-place')

@pytest.mark.parametrize('locale, size, label', [('el-GR', (360, 780), 'Παγκράτι'), ('en-GB', (1280, 800), 'Pangrati')])
def test_the_map_moves_there_and_the_address_keeps_the_town(visit, locale, size, label):
    page = ready(visit(*size, locale=locale)); look(page, 'Παγκράτι'); assert locale == 'en-GB' or not english(page)
    page.press('#town', 'Enter'); page.locator('.at-place').wait_for()
    assert page.inner_text('.at-place') == label and page.url.endswith('#athens-2/area/37.96895,23.74643') and page.input_value('#part') == '2'
    seen, name = page.locator('#map').bounding_box(), page.locator('.at-place').bounding_box()      # the label lies on the neighbourhood, in the middle of the map
    for start, long in (('x', 'width'), ('y', 'height')): assert abs(seen[start] + seen[long] / 2 - name[start] - name[long] / 2) < 12
    assert page.locator('#card h3').count() == 0
    assert page.evaluate('document.documentElement.scrollWidth') <= size[0]
    look(page, 'Κυψέλη Πάτρα'); page.press('#town', 'Enter'); page.wait_for_function("document.getElementById('town').dataset.town == 'patras'")
    page.wait_for_function("document.querySelectorAll('.at-place').length == 1"); assert not page.problems

def test_the_search_works_when_the_names_do_not_load(visit):
    page = ready(visit(block='neighbourhoods.json')); assert any(s == 'Ερμού' for s, _, _ in look(page, 'Ερμού')) and not any(shown(page))

def test_a_copied_address_opens_the_same_neighbourhood(visit):
    page = ready(visit(town='')); look(page, 'Κυψέλη'); page.press('#town', 'Enter'); page.locator('.at-place').wait_for(); address = page.url
    page.click('#lang'); page.wait_for_function("document.querySelector('.at-place').textContent == 'Κυψέλη'")      # the name follows the language
    other = visit(town=address.split('#')[1]); other.locator('.at-place').wait_for()
    assert other.inner_text('.at-place') == 'Kypseli' and other.url == address and other.input_value('#part') == '6' and other.locator('#card h3').count() == 0
    seen, name = other.locator('#map').bounding_box(), other.locator('.at-place').bounding_box()
    assert abs(seen['x'] + seen['width'] / 2 - name['x'] - name['width'] / 2) < 12 and other.inner_text('#msg') == ''
    page.reload(); page.locator('.at-place').wait_for(); assert page.inner_text('.at-place') == 'Κυψέλη'
    assert not page.problems and not other.problems

def test_an_address_far_from_every_neighbourhood_opens_the_town_and_says_so(visit):
    page = visit(town='athens-2/area/37.5,23.1'); page.wait_for_function("t => document.getElementById('msg').textContent == t", arg=TEXT['hood.gone']['en'])
    assert page.get_attribute('#town', 'data-town') == 'athens' and page.locator('.at-place').count() == 0 and not page.problems

@pytest.mark.parametrize('locale, says', [('en-GB', 'Athens, district 6'), ('el-GR', 'Αθήνα, 6η κοινότητα')])
def test_a_result_in_athens_gives_the_number_of_its_district_and_not_its_neighbourhoods(visit, locale, says):
    page = ready(visit(390, 844, locale=locale, town='')); look(page, 'Κυψέλη'); first = page.locator('#town-list li').first.inner_text(); assert first.endswith(says), first
    look(page, 'Φωκίωνος Νέγρη'); assert page.locator('#town-list li').first.inner_text().endswith(says) and not page.problems
