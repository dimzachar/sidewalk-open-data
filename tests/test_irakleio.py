"""Irakleio in Attica: widths from the survey of the main streets in the municipality's mobility plan, placed by street names and by the plan's own drawing."""
import csv, json, sys
from pathlib import Path
import pytest
import town_files
from conftest import choose, views
from shapely.geometry import Point
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_dafni_ymittos, build_irakleio as build

FEATURES = json.loads((ROOT / 'data/irakleio.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['irakleio']
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
SIDES = [f'survey_sidewalk_{s}_{m}_m' for s in ('left', 'right') for m in ('min', 'max')]
PAIR = ['survey_sidewalk_narrower_m', 'survey_sidewalk_wider_m']
both = lambda p: [p[SIDES[0]]] * 2 if p[SIDES[0]] is not None else [p[k] for k in PAIR]
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]
km = lambda test: sum(p['length_m'] for p in ROWS if test(p)) / 1000

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/irakleio.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_sections_are_in_the_town_and_each_is_there_once():
    assert len({p['id'] for p in ROWS}) == len(ROWS)
    (south, west), (north, east) = TOWN['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]
    pieces = [frozenset(map(tuple, e)) for f in FEATURES for e in zip(f['geometry']['coordinates'], f['geometry']['coordinates'][1:])]
    assert len(set(pieces)) == len(pieces)       # no stretch of street has two widths

def test_every_width_comes_from_the_table_and_says_on_which_page():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'survey_road_width_m', *SIDES, *PAIR, 'clear_passage_m'}
    assert not bad(lambda p: p['survey_page'] in build.PAGES and p['id'].startswith(f"ira-{p['survey_page']}-") and p['survey_date'] == build.DATE and p['clear_passage_m'] is None)
    assert town_files.published(ROOT / 'data')['sources'][TOWN['source']]['url'] == build.FOLDER
    assert not bad(lambda p: p['survey_road_width_m'] is None or 3 <= p['survey_road_width_m'] <= 20)
    assert not bad(lambda p: all(w is None or 0 <= w <= 12 for w in both(p)) and '' not in p.values())

def test_a_side_is_named_only_when_both_sidewalks_are_the_same():
    assert not bad(lambda p: len({p[k] for k in SIDES}) == 1)
    assert not bad(lambda p: p[PAIR[0]] is p[PAIR[1]] is None or p[PAIR[0]] < p[PAIR[1]] and p[SIDES[0]] is None)

def test_the_texts_give_the_figures_in_the_data():
    for lang in ('en', 'el'):
        assert str(len(ROWS)) in TEXT['lead.irakleio'][lang] and '378' in TEXT['lead.irakleio'][lang] and f'{378 - len(ROWS)} ' in TEXT['read.irakleio_place'][lang]
        assert f'{round(km(lambda p: p[PAIR[0]] is not None))} ' in TEXT['read.irakleio_sides'][lang]
        assert f'{round(km(lambda p: True))} ' in town_files.open_data(ROOT / 'data')['towns']['irakleio']['coverage'][lang]

def test_a_dash_is_no_sidewalk_and_an_empty_cell_is_unknown():
    assert [build.width(s) for s in ('-', '1,5', '', '2,2 / 1')] == [0, 1.5, None, None]

def grid():
    """Two long streets, 100 m apart, and two cross streets, 80 m apart."""
    where = {'a': (0, 0), 'b': (80, 0), 'c': (0, 100), 'd': (80, 100), 'e': (200, 0)}
    return build.Town({'1': ({'name': 'Άλφα'}, '', ['a', 'b', 'e']), '2': ({'name': 'Βήτα'}, '', ['a', 'c']), '3': ({'name': 'Γάμμα'}, '', ['b', 'd']), '4': ({'name': 'Δέλτα'}, '', ['c', 'd'])}, where)

SECTION = dict(page=41, street='ΑΛΦΑ', start='ΒΗΤΑ', end='ΓΑΜΜΑ', road=6., island=None, walks={'ΑΡ.': 1.5, 'ΔΕΞ.': 0.})

@pytest.mark.parametrize('section, figures, nodes, reason', [
    ({}, [([1.5, 6, 0], Point(40, 2))], ('a', 'b'), 'both cross streets'),
    ({}, [([1.6, 6.4, 0], Point(40, 2))], None, 'no place with its figures'),                                      # the drawing has other figures there
    ({'end': 'ΟΜΕΓΑ'}, [([1.5, 6, 0], Point(140, 2))], ('b', 'e'), 'one block'),                                   # a cross street that the map does not have
    ({'end': 'ΟΜΕΓΑ'}, [([1.5, 6, 0], Point(40, 2)), ([1.5, 6, 0], Point(140, 2))], None, 'two places')])
def test_a_section_is_placed_only_where_the_drawing_has_its_figures(section, figures, nodes, reason):
    build_dafni_ymittos.known.clear()
    placed, why = build.place(grid(), [{**SECTION, **section}], figures); build_dafni_ymittos.known.clear()
    assert [nd for _, nd, _ in placed] == ([nodes] if nodes else []) and dict(why) == {reason: 1}

def open_irakleio(page):
    choose(page, 'irakleio'); page.wait_for_function("document.getElementById('town').dataset.town == 'irakleio'")
    return ready(page)

def test_the_page_shows_metres_and_names_no_side(visit):
    page = open_irakleio(ready(visit())); sides = [(p['length_m'], w) for p in ROWS for w in both(p) if w is not None]
    share = round(100 * sum(m for m, w in sides if w < 1.5) / sum(m for m, _ in sides))
    assert f'Irakleio, Attica, {share}%' in page.inner_text('#ttl') and colours(page) > 4 and {'walk', 'fix', 'road'} <= views(page)
    assert page.locator('#about-irakleio').count() == 1 and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, width):
    page = open_irakleio(ready(visit(width, 780, locale='el-GR')))
    assert 'Ηρακλείου Αττικής' in page.inner_text('#ttl')
    assert not english(page) - {'PDF'} and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
