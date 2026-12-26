"""Dafni-Ymittos: widths from the table of street sections in the municipality's mobility plan, placed by the names of the streets."""
from conftest import choose
import csv, json, sys
import town_files
from pathlib import Path
import pytest
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_dafni_ymittos as build

FEATURES = json.loads((ROOT / 'data/dafni-ymittos.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['dafni-ymittos']
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
SIDES = [(f'survey_sidewalk_{s}_min_m', f'survey_sidewalk_{s}_max_m') for s in ('left', 'right')]
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/dafni-ymittos.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_sections_are_in_the_town_and_each_is_there_once():
    assert len({p['id'] for p in ROWS}) == len(ROWS) == 881 and not bad(lambda p: len(p['id']) <= 20)
    (south, west), (north, east) = TOWN['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]
    assert f'{len(ROWS)} of its' in TEXT['lead.dafni-ymittos']['en'] and f'{len(ROWS)} από τα' in TEXT['lead.dafni-ymittos']['el']
    pieces = [frozenset(map(tuple, e)) for f in FEATURES for e in zip(f['geometry']['coordinates'], f['geometry']['coordinates'][1:])]
    assert len(set(pieces)) == len(pieces)       # no stretch of street has two widths

def test_every_width_comes_from_the_table_and_says_on_which_page():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'survey_road_width_m', *(k for s in SIDES for k in s), 'clear_passage_m'}
    assert not bad(lambda p: p['survey_page'] in build.PAGES and p['id'].startswith(f"daf-{p['survey_page']}-") and p['survey_date'] == build.DATE)
    assert town_files.published(ROOT / 'data')['sources'][TOWN['source']]['url'] == build.PLAN
    assert not bad(lambda p: p['survey_road_width_m'] is None or 3 <= p['survey_road_width_m'] <= 19)
    for a, b in SIDES: assert not bad(lambda p: p[a] == p[b] and (p[a] is None or 0 <= p[a] <= 10))

def test_unknown_stays_blank_and_so_does_what_the_map_of_the_plan_contradicts():
    assert not bad(lambda p: p['clear_passage_m'] is None and '' not in p.values())
    column = {'l': SIDES[0][0], 'r': SIDES[1][0], 'w': 'survey_road_width_m'}
    assert len(build.CONTRADICTED) > 60 and not bad(lambda p: all(p[column[c]] is None for c in build.CONTRADICTED.get(p['id'][4:], '')))
    assert not bad(lambda p: not p['survey_pedestrian_street'] or all(p[k] is None for k in column.values()))
    assert build.figure('2,5') == 2.5 and build.figure('0,0') == 0 and build.figure('7/7') is build.figure('ήπιας') is build.figure('') is None

def test_a_name_in_the_table_finds_its_street():
    names = ['ΕΘΝΑΡΧΟΥ ΜΑΚΑΡΙΟΥ', 'ΠΑΥΛΟΥ ΜΕΛΑ', 'ΜΕΛΑΝΤΙΑΣ', 'ΠΡΟΥΣΗΣ', 'ΠΡΟΥΣΣΗΣ', 'ΚΥΠΡΟΥ']
    assert build.called('ΕΘΝ.ΜΑΚΑΡΙΟΥ', names) == {'ΕΘΝΑΡΧΟΥ ΜΑΚΑΡΙΟΥ'} and build.called('ΜΕΛΑ', names) == {'ΠΑΥΛΟΥ ΜΕΛΑ'}
    assert build.called('ΠΡΟΥΣΗΣ', names) == {'ΠΡΟΥΣΗΣ', 'ΠΡΟΥΣΣΗΣ'} and build.called('Λ. ΚΥΠΡΟΥ', names) == {'ΚΥΠΡΟΥ'}
    build.known.clear()

def grid():
    """Two long streets, 100 m apart, and two cross streets, 80 m apart."""
    where = {'a': (0, 0), 'b': (80, 0), 'c': (0, 100), 'd': (80, 100), 'e': (200, 0)}
    return build.Streets({'1': ({'name': 'Άλφα'}, '', ['a', 'b', 'e']), '2': ({'name': 'Βήτα'}, '', ['a', 'c']), '3': ({'name': 'Γάμμα'}, '', ['b', 'd']), '4': ({'name': 'Δέλτα'}, '', ['c', 'd'])}, where)

@pytest.mark.parametrize('length, reason', [(78, None), (None, None), (140, 'length')])
def test_a_section_is_placed_only_where_its_length_fits(length, reason):
    build.known.clear()
    spot, why = grid().place(dict(street='ΑΛΦΑ', start='ΒΗΤΑ', end='ΓΑΜΜΑ', length=length))
    assert why == reason and (spot is None or spot[1] == ('a', 'b'))       # drawn from the first cross street to the second, so left is left
    assert grid().place(dict(street='ΑΛΦΑ', start='ΒΗΤΑ', end='ΔΕΛΤΑ', length=80))[1] == 'crossing'
    build.known.clear()

def test_the_page_shows_metres_and_says_where_they_come_from(visit):
    page = ready(visit()); choose(page, 'dafni-ymittos')
    page.wait_for_function("document.getElementById('town').dataset.town == 'dafni-ymittos'"); ready(page)
    sides = [(p['length_m'], p[a]) for p in ROWS for a, _ in SIDES if p[a] is not None and not p['survey_pedestrian_street']]
    share = round(100 * sum(m for m, w in sides if w < 1.5) / sum(m for m, _ in sides))
    assert page.inner_text('#ttl').startswith(f'In Dafni-Ymittos, {share}%') and colours(page) > 4
    assert page.locator('.views button:visible').count() == 2
    page.fill('#q', 'Παπαναστασίου'); page.press('#q', 'Enter')
    page.wait_for_function("document.querySelector('#card h3').textContent.includes('Παπαναστασίου')")
    card = page.inner_text('#card')
    assert 'Mobility plan, February 2021' in card and 'kerb to kerb' in card and 'undefined' not in card and '{' not in card
    page.click('#m-road'); assert '7.5–11 m' in page.inner_text('#keys') and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR')); choose(page, 'dafni-ymittos')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Δάφνη-Υμηττό')")
    assert not english(page) - {'PDF'} and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
