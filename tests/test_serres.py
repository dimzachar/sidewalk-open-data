"""Serres: classes of sidewalk width from the text of the municipality's accessibility plan, placed by the names of the streets."""
import csv, json, sys
from pathlib import Path
import pytest
import town_files
from conftest import choose
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_serres as build
from shapely.geometry import LineString

FEATURES = json.loads((ROOT / 'data/serres.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['serres']
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
SIDES = ['survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m']
CLASSES = ('none', build.THIN, build.MID, build.WIDE)

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/serres.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_every_row_is_a_sentence_of_the_plan():
    assert len(ROWS) == len(build.SECTIONS) and town_files.published(ROOT / 'data')['sources'][TOWN['source']]['url'] == build.PLAN
    assert f'covers {len(ROWS)} street sections' in TEXT['lead.serres']['en'] and f'{len(ROWS)} οδικά τμήματα' in TEXT['lead.serres']['el']
    for p, (page, street, _, _, widths) in zip(ROWS, build.SECTIONS):
        assert p['survey_page'] == page in range(14, 73) and build.plain(p['street_name']) == street and p['survey_date'] == build.DATE
        want = [widths] * 2 if isinstance(widths, str) else widths.values()
        assert sorted(want) == sorted(p[k] for k in SIDES if p[k]) and set(want) <= set(CLASSES), p['id']

def test_unknown_stays_blank_and_no_other_width_is_there():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *SIDES, 'clear_passage_m'}
    assert not [p['id'] for p in ROWS if p['clear_passage_m'] is not None or '' in p.values()]
    assert sum(p[k] is None for p in ROWS for k in SIDES) == sum(len(w) == 1 for *_, w in build.SECTIONS if isinstance(w, dict))

def test_sections_are_in_the_town_and_do_not_overlap():
    (south, west), (north, east) = TOWN['bounds']; points = [f['geometry']['coordinates'] for f in FEATURES]
    assert all(west < x < east and south < y < north for line in points for x, y in line)
    pieces = [frozenset(map(tuple, e)) for line in points for e in zip(line, line[1:])]
    assert len(set(pieces)) == len(pieces)

def test_the_side_that_the_text_names_is_the_side_on_the_map():
    row = next(p for p in ROWS if p['street_name'] == 'Ραιδεστού' and p[SIDES[0]] != p[SIDES[1]])
    assert {p.split('-')[0]: c for p, c in ((row['left_side_is'], row[SIDES[0]]), (row['right_side_is'], row[SIDES[1]]))} == {'north': build.WIDE, 'south': build.MID}
    east = LineString([(0, 0), (100, 10)])         # walking east, north is on the left
    assert build.within(east, 'left', 'north') and build.within(east, 'right', 'south') and not build.within(east, 'left', 'south')

def test_pieces_of_a_street_are_joined_only_across_a_junction():
    where = {'a': (0, 0), 'b': (100, 0), 'c': (130, 0), 'd': (200, 0), 'e': (400, 0), 'f': (500, 0), 'x': (0, 50), 'y': (200, 40)}
    ways = {'1': ({'name': 'Άλφα'}, '', ['a', 'b']), '2': ({'name': 'Άλφα'}, '', ['c', 'd']), '3': ({'name': 'Άλφα'}, '', ['e', 'f']), '4': ({'name': 'Βήτα'}, '', ['a', 'x']), '5': ({'name': 'Γάμμα'}, '', ['y'])}
    town = build.Streets(ways, where)
    assert build.place(town, 'ΑΛΦΑ', 'ΒΗΤΑ', 'ΓΑΜΜΑ') == (200, ('a', 'b', 'c', 'd')) and 'f' not in build.walk(build.graph(town, 'ΑΛΦΑ'), 'a')

def test_the_page_shows_the_classes_and_what_the_plan_covers(visit):
    page = ready(visit()); choose(page, 'serres')
    page.wait_for_function("document.getElementById('town').dataset.town == 'serres'"); ready(page)
    sides = [(p['length_m'], p[k]) for p in ROWS for k in SIDES if p[k]]
    share = round(100 * sum(m for m, c in sides if c in ('none', build.THIN)) / sum(m for m, _ in sides))
    assert page.inner_text('#ttl').startswith(f'In Serres, {share}%') and colours(page) > 2
    assert '1.5–2.05 m' in page.inner_text('#keys') and 'Over 2.05 m' in page.inner_text('#keys')
    page.fill('#q', 'Κισσάβου'); page.press('#q', 'Enter')
    page.wait_for_function("document.querySelector('#card h3').textContent.includes('Κισσάβου')")
    card = page.inner_text('#card')
    assert 'Accessibility plan, 2023' in card and 'over 2.05 m' in card and 'under 1.5 m' in card and 'undefined' not in card and '{' not in card and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR')); choose(page, 'serres')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Σέρρες')")
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
