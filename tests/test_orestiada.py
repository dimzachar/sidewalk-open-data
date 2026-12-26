"""Orestiada: width classes of the accessibility plan's site survey, one line per sidewalk, joined to the side of the street it lies on."""
import csv, json, sys
from collections import Counter
from pathlib import Path
import pytest
from shapely.geometry import LineString
from shapely.strtree import STRtree
from conftest import choose
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_orestiada as build

load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
FEATURES = load('data/orestiada.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = load('data/towns/orestiada.json')
SIDES = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')

def metres():
    m = Counter()
    for p in ROWS:
        for k in SIDES: m[p[k]] += p['length_m']
    del m[None]
    return m

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/orestiada.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_only_the_classes_of_the_survey_and_no_other_width():
    assert len({p['id'] for p in ROWS}) == len(ROWS)
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *SIDES, 'clear_passage_m'}
    assert set(metres()) == set(build.CLASSES.values()) and all(p['clear_passage_m'] is None for p in ROWS)
    assert TOWN['sources'][TOWN['map']['source']]['url'] == build.MAP and TOWN['pages']['Orestiada accessibility plan'] == build.PLAN

def test_no_more_sidewalk_than_was_surveyed_and_no_date_that_is_not_stated():
    assert 10500 < sum(metres().values()) < 13000                  # the survey has 11.4 km between the junctions
    assert all(any(p[k] for k in SIDES) and p['best_evidence'] == 'survey' for p in ROWS)
    assert {p['survey_date'] for p in ROWS} == {None} and TOWN['map']['surveyed'] == 'undated'

def test_the_streets_are_in_the_town():
    (south, west), (north, east) = TOWN['map']['bounds']
    assert all(west < x < east and south < y < north for f in FEATURES for x, y in f['geometry']['coordinates'])

# --- the reading

def read(streets, walks, me=0):
    met = build.beside(streets[me], me, streets, STRtree(streets), walks, STRtree(walks))
    return {s: {i for i in v if i is not None} for s, v in met.items()}

STREET = LineString([(0, 0), (100, 0)])

def test_a_line_counts_for_the_side_it_lies_on():
    assert read([STREET], [LineString([(5, 5), (95, 5)])]) == {1: {0}, -1: set()}
    assert read([STREET], [LineString([(95, -5), (5, -5)])]) == {1: set(), -1: {0}}

def test_a_line_on_the_middle_across_or_far_away_says_nothing():
    for walk in ([(5, .5), (95, .5)], [(50, 2), (50, 12)], [(5, 20), (95, 20)]): assert read([STREET], [LineString(walk)]) == {1: set(), -1: set()}

def test_a_line_between_two_streets_belongs_to_the_nearer_one():
    streets, walk = [STREET, LineString([(0, 12), (100, 12)])], [LineString([(5, 4), (95, 4)])]
    assert read(streets, walk)[1] == {0} and read(streets, walk, 1) == {1: set(), -1: set()}

def test_a_side_needs_enough_places_that_agree():
    assert build.settle(['>2.05'] * 6 + [None] * 4) == '>2.05'
    assert build.settle(['>2.05'] * 4 + [None] * 6) is None and build.settle(['>2.05'] * 5 + ['none'] * 5) is None and build.settle(['none'] * 3) is None

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = ready(visit()); choose(page, 'orestiada'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Orestiada')"); ready(page)
    m = metres(); share = round(100 * (m['none'] + m['<1.0'] + m['1.0-1.65']) / sum(m.values()))
    assert f'{share}%' in page.inner_text('#ttl') and colours(page) > 2
    assert '1.0–1.65 m' in page.inner_text('#keys') and 'not clear passage' in page.inner_text('#about-orestiada')
    assert 'undated' not in page.inner_text('#card') and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR')); choose(page, 'orestiada'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Ορεστιάδας')"); ready(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems and not english(page) - {'Lever'}, english(page)
