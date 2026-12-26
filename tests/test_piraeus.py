"""Piraeus: the plan's own readings on the blocks it inspected, and a page that never turns them into more than that."""
from conftest import choose
import csv, json
import town_files
from pathlib import Path
import pytest
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
table = lambda n: list(csv.DictReader(open(ROOT / 'data' / n, encoding='utf-8-sig', newline='')))
FEATURES = load('piraeus.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
READ = table('piraeus_readings.csv')
TOWN = town_files.towns(ROOT / 'data')['piraeus']
SIDES = ('left', 'right')
number = lambda s: float(s) if s else None
key = lambda r: (int(r['page']), r['street'], f"{r['start']} – {r['end']}")
BLOCKS = {(p['street_name'], p[f'survey_block_{k}'], k): p[f'survey_at_obstacles_{k}_m'] for p in ROWS for k in SIDES if p[f'survey_block_{k}']}
MEASURED = [w for w in BLOCKS.values() if w is not None]

# --- the data

def test_csv_and_geojson_hold_the_same_data():
    assert table('piraeus.csv') == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_stretches_are_in_piraeus_and_their_ids_are_their_own():
    ids = [p['id'] for p in ROWS]
    assert len(set(ids)) == len(ids) and all(i.startswith('pir-') for i in ids) and {p['settlement'] for p in ROWS} == {'piraeus'}
    (south, west), (north, east) = TOWN['bounds']
    assert all(west < x < east and south < y < north for f in FEATURES for x, y in f['geometry']['coordinates'])

def test_every_width_is_a_reading_in_the_plan_for_that_block():
    """Each side of each stretch repeats one row of the plan's tables, found again by page, street, block and widths."""
    printed = {(*key(r), number(r['sidewalk_min_m']), number(r['sidewalk_max_m']), number(r['narrowest_m'])) for r in READ}
    used = set()
    for p in ROWS:
        for k in SIDES:
            row = (p[f'survey_page_{k}'], p['street_name'], p[f'survey_block_{k}'], p[f'survey_sidewalk_{k}_min_m'], p[f'survey_sidewalk_{k}_max_m'], p[f'survey_at_obstacles_{k}_m'])
            if row[0]: assert row in printed, p['id']; used.add(row)
            else: assert row[2:] == (None,) * 4, p['id']
    assert len(printed - used) <= 3                 # the rows whose block could not be placed
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'clear_passage_m', 'survey_road_width_min_m', 'survey_road_width_max_m',
        *(f'survey_{n}_m' for k in SIDES for n in (f'sidewalk_{k}_min', f'sidewalk_{k}_max', f'at_obstacles_{k}'))}
    assert town_files.published(ROOT / 'data')['sources'][TOWN['source']]['url'].startswith('https://piraeus.gov.gr/')

def test_a_width_at_an_obstacle_is_only_there_when_the_plan_gives_one():
    for r in READ:
        assert 60 <= int(r['page']) <= 181 and r['side'] in ('north', 'south', 'east', 'west')
        assert not r['narrowest_m'] or r['at_obstacles'], r
        if r['narrowest_m'] and r['sidewalk_max_m']: assert float(r['narrowest_m']) <= float(r['sidewalk_max_m']), r

def test_a_reading_at_an_obstacle_is_not_called_clear_passage():
    assert all(p['clear_passage_m'] is None for p in ROWS)

# --- the page

def opened(page, name='Piraeus'):
    choose(page, 'piraeus'); page.wait_for_function(f"document.getElementById('ttl').textContent.includes('{name}')")
    return ready(page)

def test_a_visitor_sees_the_width_left_at_obstacles(visit):
    page = opened(ready(visit()))
    assert page.get_attribute('#m-obstacles', 'aria-pressed') == 'true'
    assert page.locator('.views button:visible').all_inner_texts() == ['Sidewalks', 'Fix first', 'Roads', 'At obstacles']
    assert page.inner_text('#ttl') == f'In Piraeus, {sum(w < 1.5 for w in MEASURED)} of {len(MEASURED)} measured sidewalks narrow to under 1.5 m at an obstacle'
    assert f'On {MEASURED.count(0)} of them' in page.inner_text('#share') and 'rest of Piraeus is unknown' in page.inner_text('#share')
    assert page.locator('#keys .k').count() == 5 and colours(page) > 4
    for part in ('#sum', '#walk', '#about-crete', '#about-athens', '#parts'): assert page.locator(part).is_hidden(), part
    for mode in ('walk', 'road'):
        page.click(f'#m-{mode}'); assert colours(page) > 2, mode
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('1.5 m wide')")
    assert page.locator('.views button:visible').count() == 6 and not page.problems

def test_a_card_keeps_total_width_and_width_at_obstacles_apart(visit):
    page = opened(ready(visit()))
    page.fill('#q', 'Ξενοκράτους'); page.press('#q', 'Enter')
    page.wait_for_function("document.querySelector('#card h3').textContent.includes('Ξενοκράτους')")
    card = page.inner_text('#card')
    assert 'Total width' in card and 'nothing left' in card and '0.8 m' in card and 'PDF page 175' in card
    assert page.locator('#card dt:text-is("Clear passage") + dd').inner_text() == 'measured only at the obstacles above, not along the whole block'
    page.fill('#q', 'Ηρώων Πολυτεχνείου'); page.press('#q', 'Enter')
    page.wait_for_function("document.querySelector('#card h3').textContent.includes('Ηρώων')")
    assert 'does not mean no obstacle' in page.inner_text('#card') and not page.problems

def test_a_wide_reading_is_not_presented_as_a_street_that_passes(visit):
    page = opened(ready(visit()))
    assert 'at each obstacle measured' in page.inner_text('#k-w3') and 'does not show that the block meets the rule' in page.inner_text('#about-piraeus')

@pytest.mark.parametrize('width', [360, 1280])
def test_piraeus_is_all_greek_and_fits(visit, width):
    page = opened(ready(visit(width, 780, locale='el-GR')), 'Πειραι')
    for mode in ('obstacles', 'walk', 'road'):
        page.click(f'#m-{mode}')
        assert not english(page) - {'VMC', 'PDF'}
        assert page.evaluate('document.documentElement.scrollWidth') <= width
    assert not page.problems
