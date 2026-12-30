"""The hospitals that no street of the map is near: the search finds them and says so."""
import json, re
from pathlib import Path
import pytest
import build_places, town_files
from conftest import find
from test_find import look
from test_map import english, ready

ROOT = Path(__file__).parent.parent
DATA = json.loads((ROOT / '_site/named-places.json').read_text(encoding='utf8'))
SOURCE = json.loads((ROOT / 'data/hospitals_outside.json').read_text(encoding='utf8'))
rows = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li[data-place]')].map(e => [e.dataset.place, e.dataset.in, e.innerText])")
LAMIA, CHANIA = 'Γενικό Νοσοκομείο Λαμίας', 'Γενικό Νοσοκομείο Χανίων - Άγιος Γεώργιος'

def test_each_one_has_its_source_and_no_mapped_street_beside_it():
    assert re.fullmatch(r'\d{4}-\d\d-\d\d', SOURCE['read_on']) and all(re.fullmatch(r'(way|relation)/\d+', p['osm']) and p['name'] for p in SOURCE['places'])
    listed = {r[0] for r in DATA['named']} | {r[0] for r in DATA['outside']}
    assert {LAMIA, CHANIA} <= {r[0] for r in DATA['outside']} and {p['name'] for p in SOURCE['places']} <= listed
    towns = town_files.towns(ROOT / 'data')
    for name, at, lon, lat, street, far, also, beside in DATA['outside']:
        assert DATA['places'][at][0] in towns and build_places.REACH < far <= build_places.AROUND and name not in also and all(DATA['places'][i][0] in towns for i in beside), name

@pytest.mark.parametrize('name, town', [('Γενικό Νοσοκομείο Θεσσαλονίκης Άγιος Παύλος', 'kalamaria'), ('Ιασώ', 'maroussi'), ('404 Γενικό Στρατιωτικό Νοσοκομείο Λάρισας', 'larissa'),
    ('Euromedica Κυανούς Σταυρός', 'thessaloniki'), ('251 Γενικό Νοσοκομείο Αεροπορίας', 'athens')])
def test_a_hospital_beside_a_street_without_a_width_is_listed_like_any_other(name, town):
    assert any(r[0] == name and DATA['places'][r[2]][0] == town and r[6] <= build_places.REACH for r in DATA['named'])

@pytest.mark.parametrize('text, place', [('νοσοκομείο Χανίων', CHANIA), ('chania hospital', CHANIA), ('νοσοκομείο Λαμίας', LAMIA), ('ΓΝ Λαμίας', LAMIA), ('ΠΑΓΝΗ', 'Πανεπιστημιακό Γενικό Νοσοκομείο Ηρακλείου'),
    ('Παπαγεωργίου νοσοκομείο Θεσσαλονίκη', 'Γενικό Νοσοκομείο Παπαγεωργίου'), ('Τζάνειο', 'Τζάνειο Γενικό Νοσοκομείο Πειραιά')])
def test_it_is_found_and_the_list_says_that_it_is_outside(visit, text, place):
    page = ready(visit(town='')); look(page, text); row = next(r for r in rows(page) if r[0] == place)
    assert re.search(r'Outside the streets on this map\. The nearest one is [\d.]+ k?m away \(.+\)', row[2]) and not page.problems

@pytest.mark.parametrize('size', [(360, 780), (1280, 800)])
def test_choosing_it_opens_its_town_and_no_street(visit, size):
    page = ready(visit(*size, locale='el-GR', town='')); look(page, 'νοσοκομείο Χανίων')
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= size[0]
    page.locator(f'#town-list li[data-place="{CHANIA}"]').click(); page.locator('#near-note').wait_for(); note = page.inner_text('#near-note')
    assert CHANIA in note and '2,6 χλμ.' in note and 'δεν ξέρουμε' in note and page.evaluate("document.activeElement.id") == 'near-note'
    assert page.get_attribute('#town', 'data-town') == 'chania' and page.locator('#card h3').count() == 0 and page.url.endswith('#chania')
    dot, shown = page.locator('.you').bounding_box(), page.locator('#map').bounding_box()      # the hospital is in sight, also beyond the edge of the town
    assert shown['x'] < dot['x'] < shown['x'] + shown['width'] and shown['y'] < dot['y'] < shown['y'] + shown['height']
    page.click('#lang'); page.wait_for_function("document.documentElement.lang === 'en'"); assert '2.6 km' in page.inner_text('#near-note') and 'Chanion' in page.inner_text('.at-place')
    find(page, 'Ερμού'); assert page.locator('.you').count() == 0 and page.locator('#near-note').count() == 0 and not page.problems

def test_it_does_not_count_as_looked_for_in_vain(visit):
    page = ready(visit(town='')); sent = []; page.on('request', lambda r: sent.append(r.url) if 'api/miss' in r.url else None)
    look(page, 'νοσοκομείο Λαμίας'); page.wait_for_timeout(2500); page.locator('#ttl').click(); assert sent == []
