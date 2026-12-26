"""Athens: what the survey says and nothing more, and a page that loads one district at a time."""
import csv, json, re
from collections import Counter
from pathlib import Path
import pytest
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('athens.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWNS = load('towns.json')
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
judged = lambda p: not p['survey_pedestrian_street'] and not p['survey_steps']
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def share(rows):
    """Percentage of the street sides read where the sidewalk is missing or under 1 m."""
    sides = [(p['length_m'], p[k]) for p in rows if judged(p) for k in WALKS if p[k]]
    return round(100 * sum(m for m, c in sides if c in ('none', '<1.0')) / sum(m for m, _ in sides))

# --- the data

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/athens.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_stretches_are_inside_athens_and_their_ids_are_unique_everywhere():
    ids = [p['id'] for p in ROWS] + [f['properties']['id'] for f in load('segments.geojson')['features']]
    assert len(set(ids)) == len(ids) and max(map(len, ids)) <= 20       # the Worker cuts an id at 20 characters
    assert len(ROWS) > 13000 and {p['district'] for p in ROWS} == set(TOWNS['athens']['parts']) and {p['settlement'] for p in ROWS} == {'athens'}
    (south, west), (north, east) = TOWNS['athens']['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

def test_every_width_comes_from_the_survey_in_its_own_classes():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'survey_road_width_m', *WALKS, 'clear_passage_m'}
    assert not bad(lambda p: all(p[k] in (None, 'none', '<1.0', '1.0-2.0', '>2.0') for k in WALKS))
    assert not bad(lambda p: p['survey_road_width_m'] is None or 0 < p['survey_road_width_m'] <= 36)      # the largest the survey gives
    assert not bad(lambda p: p['clear_passage_m'] is None)
    source = load('published_widths.json')['sources'][TOWNS['athens']['source']]
    assert source['url'] == 'https://walkable.cityofathens.gr/'

def test_unknown_stays_unknown():
    said = lambda p: any(p[k] for k in ('survey_road_width_m', *WALKS, 'survey_pedestrian_street', 'survey_steps'))
    assert not bad(lambda p: (p['best_evidence'], p['confidence'], p['survey_date']) == (('survey', 'medium', '2022') if said(p) else ('unknown', None, None)))
    assert not bad(lambda p: judged(p) or not any(p[k] for k in WALKS))
    assert not bad(lambda p: not any(v in ('', 0, '?', 'unknown') for k, v in p.items() if k != 'best_evidence'))

def test_the_shares_are_close_to_those_the_project_published():
    """Walkable Athens strategy, table 1: 706, 619 and 476 km of sidewalk under 1 m, 1 to 2 m and over 2 m. The streets here leave out pedestrian streets."""
    km = Counter()
    for p in ROWS:
        for k in WALKS: km[p[k]] += p['length_m']
    total = sum(km[c] for c in ('<1.0', '1.0-2.0', '>2.0'))
    for c, published in (('<1.0', 706), ('1.0-2.0', 619), ('>2.0', 476)):
        assert abs(km[c] / total - published / (706 + 619 + 476)) < .08, c

# --- the page

def test_a_visitor_opens_athens_and_changes_district(visit):
    page = ready(visit())
    asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    page.click('#a-athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Athens')")
    ready(page)
    assert 'athens-1.json' in asked and not [u for u in asked if re.match(r'athens-[2-7]|athens\.', u)]
    first = [p for p in ROWS if p['district'] == '1']
    assert f'{share(first)}%' in page.inner_text('#ttl') and colours(page) > 4
    assert page.locator('.views button:visible').all_inner_texts() == ['Sidewalks', 'Roads']
    assert page.locator('#sum').is_hidden() and page.locator('#walk').is_hidden() and page.locator('#about-crete').is_hidden()
    card = page.inner_text('#card')
    assert 'Surveyed from street images, 2022' in card and 'kerb to kerb' in card and 'April 2020' not in card and 'not measured' in card
    page.click('#m-road')
    assert page.locator('#keys .k').count() == 5 and colours(page) > 2
    page.select_option('#part', '6'); page.wait_for_function("document.getElementById('ttl').textContent.includes('district 6')")
    assert f"{share([p for p in ROWS if p['district'] == '6'])}%" in page.inner_text('#ttl') and page.url.endswith('#athens-6')
    page.click('#a-agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('1.5 m')")
    assert page.locator('.views button:visible').count() == 6 and page.locator('#sum').is_visible() and page.locator('#parts').is_hidden()
    assert not page.problems

def test_a_street_is_found_in_any_district_and_town(visit):
    page = ready(visit())
    find = lambda q: (page.fill('#q', q), page.press('#q', 'Enter'))
    find('Φωκίωνος Νέγρη'); page.wait_for_function("document.querySelector('#card h3').textContent.includes('Φωκίωνος Νέγρη')")
    assert page.input_value('#part') == '6'
    find('Κυδαθηναίων'); page.wait_for_function("document.querySelector('#card h3').textContent.includes('Κυδαθηναίων')")
    find('Πλαστήρα'); page.wait_for_function("document.querySelector('#card h3').textContent.includes('Πλαστήρα')")
    find('Εργατικής Εστίας'); page.wait_for_function("document.querySelector('#card h3').textContent.includes('Εργατικής Εστίας')")
    assert page.get_attribute('#a-agios-nikolaos', 'aria-pressed') == 'true' and not page.problems

def test_a_link_opens_a_district_and_the_downloads_are_the_athens_data(visit):
    page = ready(visit())
    page.goto('about:blank'); page.goto(page.site + '#athens-4')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('district 4')")
    for button, name in (('#csv', 'athens.csv'), ('#geo', 'athens.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (ROOT / 'data' / name).read_bytes()

def test_a_district_that_does_not_load_leaves_the_map_as_it_was(visit):
    page = ready(visit(block='athens-1.json'))
    title = page.inner_text('#ttl'); page.click('#a-athens')
    page.wait_for_function("document.getElementById('msg').textContent.includes('did not load')")
    assert page.inner_text('#ttl') == title and page.get_attribute('#a-agios-nikolaos', 'aria-pressed') == 'true'

def test_a_visitor_can_report_a_width_in_athens(visit, site):
    page = ready(visit(390, 844))
    page.click('#a-athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Athens')")
    page.click('.rep summary'); page.fill('#rn', 'Athens test'); page.click('.rep form button')
    page.get_by_text('The report is saved').wait_for()
    assert site.sql('reports', "SELECT segment_id FROM reports WHERE note = 'Athens test'")[0]['segment_id'].startswith('ath-')

@pytest.mark.parametrize('width', [360, 1280])
def test_athens_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR'))
    page.click('#a-athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Αθήνας')")
    for mode in ('road', 'walk'):
        page.click(f'#m-{mode}')
        assert not english(page) - {'Walkable', 'Athens'}
        assert page.evaluate('document.documentElement.scrollWidth') <= width
    assert not page.problems
