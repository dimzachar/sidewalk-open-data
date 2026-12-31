"""Eleousa: sidewalk widths and planned street widths, both measured on one drawing and never mixed."""
import csv, json, sys
import town_files
from pathlib import Path
import pytest
from conftest import choose, views, details
from shapely.geometry import LineString, box
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_eleousa as build

FEATURES = json.loads((ROOT / 'data/eleousa.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['eleousa']
USUAL = ('outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m')
WIDEST = ('outline_sidewalk_left_widest_m', 'outline_sidewalk_right_widest_m')
PLAN = 'city_plan_street_width_m'
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_the_two_files_hold_the_same_streets_inside_the_drawing():
    with open(ROOT / 'data/eleousa.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]
    assert len({p['id'] for p in ROWS}) == len(ROWS) == 782 and not bad(lambda p: p['id'].startswith('ele-') and p['settlement'] == 'eleousa')
    west, south, east, north = build.AREA
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west - .005 < x < east + .005 and south - .005 < y < north + .005)]

def test_every_width_is_measured_on_the_drawing():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *USUAL, *WIDEST, PLAN, 'clear_passage_m'}
    assert town_files.published(ROOT / 'data')['sources'][TOWN['source']]['url'] == build.URL
    for usual, widest in zip(USUAL, WIDEST):
        assert not bad(lambda p: (p[usual] is None) == (p[widest] is None))
        assert not bad(lambda p: p[usual] is None or 0 < p[usual] <= build.ml.SLACK * p[widest] and p[widest] < 12)

def test_a_planned_width_is_never_evidence_of_today():
    assert not bad(lambda p: (p[PLAN] is None) == (p['plan_readings'] is None) and (p[PLAN] is None or 3 < p[PLAN] <= 2 * build.plans.REACH and p['plan_readings'] >= build.plans.FEWEST))
    assert not bad(lambda p: p['plan_state'] == (None if p[PLAN] is None else 'pedestrian' if p['road_class'] in ('pedestrian', 'steps') else 'unknown'))
    assert not bad(lambda p: (p['best_evidence'], p['confidence']) == (('outline', 'medium') if any(p[k] for k in USUAL) else ('unknown', None)))

def test_unknown_stays_blank_and_nothing_is_called_a_survey():
    assert not bad(lambda p: p['clear_passage_m'] is None and not any(k.startswith(('survey', 'need')) for k in p) and not any(v in ('', 0, '?', 'none') for v in p.values()))
    assert not bad(lambda p: p['road_class'] not in ('pedestrian', 'steps') or not any(p[k] for k in USUAL))
    assert 'surveyed' not in TOWN

def test_the_widest_point_is_that_of_the_part_beside_the_street():
    wide_far_away = box(0, 0, 100, 2).union(box(80, 0, 100, 10))
    assert build.circle(wide_far_away) == pytest.approx(10, abs=.1) and build.circle(wide_far_away.intersection(box(0, 0, 50, 15))) == pytest.approx(2, abs=.05)
    assert build.circle(LineString([(0, 0), (1, 1)])) == 0

def test_the_grid_of_the_drawing_gives_the_place(tmp_path):
    """A line from the marked cross to the next one, 200 m to the south, on a page made here."""
    import pymupdf
    doc = pymupdf.open(); doc.new_page(); page = doc.new_page(width=1000, height=1000); layer = doc.add_ocg(build.WALKS)
    x, y = build.CROSS; page.draw_line((x, y), (x, y + 283.4646), oc=layer); doc.save(tmp_path / 'sheet.pdf')
    line, = build.drawing(tmp_path / 'sheet.pdf')[build.WALKS]
    assert [round(v, 1) for c in line.coords for v in c] == [224200, 4400400, 224200, 4400200]

def opened(page, name):
    choose(page, 'eleousa'); page.wait_for_function("n => document.getElementById('ttl').textContent.includes(n)", arg=name)
    return ready(page)

def test_the_page_shows_sidewalks_and_the_plan_apart(visit):
    page = opened(ready(visit()), 'In Eleousa')
    sides = [(p['length_m'], p[k]) for p in ROWS for k in USUAL if p[k]]
    share = round(100 * sum(m for m, w in sides if w < 1.5) / sum(m for m, _ in sides))
    assert f'{share}%' in page.inner_text('#ttl') and 'All other sides are unknown' in page.inner_text('#lead') and {'walk', 'plan'} <= views(page)
    assert colours(page) > 3 and 'No sidewalk' not in page.inner_text('#keys')
    card = details(page, 'at the widest point')
    assert 'Real widths, measured by this site on the base map of a study of July 2021' in card and 'at the widest point' in card and 'undefined' not in card and '{' not in card
    assert page.locator(f'#card a[href="{build.URL}"]').count()
    assert page.inner_text('#m-plan') == 'Planned widths'
    page.click('#m-plan')
    assert 'Planned 6 to under 9 m' in page.inner_text('#keys') and page.locator('#plan').is_hidden() and colours(page) > 3 and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, width):
    page = opened(ready(visit(width, 780, locale='el-GR')), 'Στην Ελεούσα')
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
