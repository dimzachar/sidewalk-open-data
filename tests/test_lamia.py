"""Lamia: the classes of the accessibility plan on the right side of each street, and nothing the plan does not say."""
from conftest import choose, find, views, details
import csv, json
import town_files
from collections import Counter
from pathlib import Path
import pytest
from pyproj import Geod
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('lamia.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['lamia']
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def metres():
    km = Counter()
    for p in ROWS:
        for k in WALKS: km[p[k]] += p['length_m']
        if p['survey_pedestrian_street']: km['pedestrian'] += 2 * p['length_m']; km[None] -= 2 * p['length_m']
    return km

# --- the data

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/lamia.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_ids_are_unique_and_the_lines_are_in_lamia():
    ids = [p['id'] for p in ROWS]
    assert len(set(ids)) == len(ids) == 400 and all(i.startswith('lam-') and len(i) <= 20 for i in ids)
    (south, west), (north, east) = TOWN['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]
    geod = Geod(ellps='GRS80')
    assert not [f['properties']['id'] for f in FEATURES if abs(geod.line_length(*zip(*f['geometry']['coordinates'])) - f['properties']['length_m']) > .5]

def test_the_plan_gives_sidewalk_classes_and_no_other_width():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *WALKS, 'clear_passage_m'}
    assert not bad(lambda p: all(p[k] in (None, 'none', '<1.5', '1.5-2.1', '2.1-3.0', '>3.0') for k in WALKS))
    assert not bad(lambda p: p['clear_passage_m'] is None and p['best_evidence'] == 'survey')
    assert not bad(lambda p: bool(p['survey_pedestrian_street']) != any(p[k] for k in WALKS))       # one or the other, never both
    source = town_files.published(ROOT / 'data')['sources'][TOWN['source']]
    assert source['url'].startswith('https://www.lamia.gr/') and '152' in source['title']

def test_a_side_with_nothing_facing_it_lies_across_from_its_street():
    """Anastasiou runs east of the block whose sidewalk is drawn, so that sidewalk is the western one."""
    p = next(p for p in ROWS if p['id'] == 'lam-116')
    assert {p['left_side_is']: p[WALKS[0]], p['right_side_is']: p[WALKS[1]]} == {'west': '<1.5', 'east': None}

def test_the_lengths_are_those_drawn_on_the_map():
    """Metres of line per colour on map 10. Ends that reach into a junction are left out, so the data has a little less, never more."""
    km = metres()
    for c, drawn in (('none', 1423), ('<1.5', 12464), ('1.5-2.1', 9652), ('2.1-3.0', 7594), ('>3.0', 4293), ('pedestrian', 3224)):
        assert .87 * drawn < km[c] <= drawn, c

def test_the_shares_are_close_to_the_plans_own_chart():
    """Chart 15 of the plan counts block sides: 3, 32, 25, 18, 10 and 12%. Here they are weighed by length."""
    km = metres(); del km[None]
    for c, published in (('none', 3), ('<1.5', 32), ('1.5-2.1', 25), ('2.1-3.0', 18), ('>3.0', 10), ('pedestrian', 12)):
        assert abs(100 * km[c] / sum(km.values()) - published) < 4, c

def test_known_streets_have_their_classes_on_the_right_side():
    """Read by eye on map 10: the street of line 66 (west, under 1.5 m) and line 591 (east, 1.5 to 2.1 m)."""
    p = next(f['properties'] for f in FEATURES if f['properties']['length_m'] == 140.4)
    assert {p['left_side_is']: p[WALKS[0]], p['right_side_is']: p[WALKS[1]]} == {'east': '1.5-2.1', 'west': '<1.5'}

def test_the_names_are_kept_apart_from_the_widths():
    names = load('lamia-names.json')
    assert set(names) <= {p['id'] for p in ROWS} and len(names) > 350 and all(names.values())
    assert not any('street_name' in p for p in ROWS)

# --- the page

def open_lamia(page):
    choose(page, 'lamia'); page.wait_for_function("/Lamia|Λαμίας/.test(document.getElementById('ttl').textContent)")
    return ready(page)

def test_a_visitor_opens_lamia(visit):
    page = open_lamia(ready(visit()))
    km = metres(); poor = km['none'] + km['<1.5']
    assert f"{round(100 * poor / sum(v for k, v in km.items() if k not in (None, 'pedestrian')))}%" in page.inner_text('#ttl')
    assert colours(page) > 4 and {'walk', 'fix'} <= views(page)
    for part in ('#parts', '#about-athens', '#about-crete'): assert page.locator(part).is_hidden()
    assert page.locator('#about-lamia').is_visible() and 'non-commercial' in page.inner_text('#credits')
    card = details(page, 'recorded by June 2023')
    assert 'recorded by June 2023' in card and 'not measured' in card and page.locator('#card a[href*="lamia.gr"]').count() == 1
    assert page.locator('#card dt:text-is("Road") + dd').inner_text() == 'No width found'
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('1.5 m')")
    assert {'walk', 'fix', 'road', 'plan', 'src', 'steps'} <= views(page) and not page.problems

def test_a_street_of_lamia_is_found_by_name(visit):
    page = open_lamia(ready(visit()))
    find(page, 'Αγίας Παρασκευής')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Αγίας Παρασκευής')")
    assert not page.problems

def test_the_downloads_are_the_lamia_data(visit):
    page = open_lamia(ready(visit()))
    for button, name in (('#csv', 'lamia.csv'), ('#geo', 'lamia.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (ROOT / 'data' / name).read_bytes()

@pytest.mark.parametrize('width', [360, 1280])
def test_lamia_is_all_greek_and_fits(visit, width):
    page = open_lamia(ready(visit(width, 780, locale='el-GR')))
    assert not english(page) - {'PDF'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
