"""Chania: exact widths from the municipality's mobility plan, checked against its other layers, and a page that shows them as such."""
from conftest import choose
import csv, json, sys
from pathlib import Path
import pytest
from shapely.geometry import LineString
from shapely.strtree import STRtree
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_chania as build, map_layer as ml

load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('chania.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = load('towns.json')['chania']
SIDES = [(f'survey_sidewalk_{s}_min_m', f'survey_sidewalk_{s}_max_m') for s in ('left', 'right')]
WIDTHS = ['survey_road_width_m', *(k for s in SIDES for k in s)]
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def share():
    """Percentage of the street sides measured whose narrowest point is under 1.5 m, or that have no sidewalk."""
    sides = [(p['length_m'], p[a]) for p in ROWS if not p['survey_pedestrian_street'] for a, _ in SIDES if p[a] is not None]
    return round(100 * sum(m for m, w in sides if w < 1.5) / sum(m for m, _ in sides))

# --- the data

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/chania.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_stretches_are_inside_the_town_and_their_ids_are_unique():
    assert len(ROWS) > 3000 and len({p['id'] for p in ROWS}) == len(ROWS)
    assert not bad(lambda p: p['id'].startswith('cha-') and len(p['id']) <= 20 and p['settlement'] == 'chania')
    (south, west), (north, east) = TOWN['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

def test_every_width_has_a_source_and_a_new_one_needs_its_own_test():
    today = {'today_street_width_min_m', 'today_street_width_max_m', 'plan_gap_min_m', 'plan_gap_max_m'}
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'clear_passage_m', 'city_plan_street_width_m', *WIDTHS, *today}
    assert load('published_widths.json')['sources'][TOWN['source']]['url'].startswith('https://data.europa.eu/data/datasets/gis-chania-')
    assert not bad(lambda p: p['clear_passage_m'] is None and p['survey_date'] is None)       # the source states no date

def test_widths_are_possible_and_unknown_stays_blank():
    assert not bad(lambda p: p['survey_road_width_m'] is None or 3 <= p['survey_road_width_m'] <= 15)
    for a, b in SIDES:
        assert not bad(lambda p: (p[a] is None) == (p[b] is None))
        assert not bad(lambda p: p[a] is None or p[a] == p[b] == 0 or 0 < p[a] <= p[b] <= 9)       # a zero is a sidewalk that is not there
    known = lambda p: p['survey_pedestrian_street'] or any(p[k] is not None for k in WIDTHS)
    assert not bad(lambda p: p['best_evidence'] == ('survey' if known(p) else 'unknown') and (p['confidence'] in ('low', 'medium')) == bool(known(p)))
    assert not bad(lambda p: '"' not in (p['street_name'] or '') and p['street_name'] not in ('', *build.NAMELESS, build.UNOPENED))

def test_the_plan_is_compared_only_where_every_part_is_known():
    def ok(p):
        if p['city_plan_street_width_m'] is None: return p['plan_state'] is None and p['today_basis'] is None
        if not p['today_basis']: return p['plan_state'] in ('unknown', 'unclear', 'pedestrian') and p['plan_gap_min_m'] is None
        assert None not in [p[k] for k in WIDTHS] and p['plan_readings'] >= ml.FEWEST
        gap = p['plan_gap_min_m'], p['plan_gap_max_m']
        return p['plan_state'] == ('narrower' if gap[0] > 0 else 'wider' if gap[1] < 0 else 'overlap')
    assert not bad(ok) and len({p['plan_state'] for p in ROWS}) >= 5

def test_contradictions_are_left_blank():
    assert build.walk(1.2, 1.8, False) == (1.2, 1.8, None)
    assert build.walk(2.6, 1.8, False)[:2] == (None, None)       # the narrowest point above the widest
    assert build.walk(1.5, 1.5, True)[:2] == (None, None)        # a width where the obstacle layer says there is no sidewalk
    assert build.walk(0, 0, False)[:2] == (None, None)           # a zero alone may mean that nothing was entered
    assert build.walk(0, 0, True) == (0, 0, None)

# --- the shared steps for map servers

def test_a_layer_that_came_only_in_part_is_refused():
    answer = {'numberMatched': 2, 'features': [{}], 'crs': {'properties': {'name': 'urn:ogc:def:crs:EPSG::2100'}}}
    with pytest.raises(SystemExit, match='holds 2 features and sent 1'): ml.check(answer, 'streets')
    assert ml.check({**answer, 'numberMatched': 1}, 'streets') == [{}]
    with pytest.raises(SystemExit, match='not in EPSG:2100'): ml.check({**answer, 'numberMatched': 1, 'crs': {'properties': {'name': 'EPSG::4326'}}}, 'streets')

def measure(*lines):
    pieces = ml.segments(LineString(c) for c in lines); return ml.settle(*ml.facing(LineString([(0, 0), (60, 0)]), pieces, STRtree(pieces)))

def test_the_distance_between_facing_lines():
    assert measure([(0, 4), (60, 4)], [(0, -3), (60, -3)]) == 7.0
    assert measure([(0, 4), (60, 4)]) is None                              # nothing on the other side
    assert measure([(0, 4), (60, 40)], [(0, -3), (60, -3)]) is None        # not parallel to the street
    line = LineString([(0, 0), (60, 0)])
    assert (ml.side(line, 1), ml.side(line, -1)) == ('north', 'south')     # the line runs east

# --- the page

def test_a_visitor_opens_chania(visit):
    page = ready(visit()); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Chania')"); ready(page)
    assert 'chania.json' in asked and f'{share()}%' in page.inner_text('#ttl') and colours(page) > 4
    assert page.locator('.views button:visible').all_inner_texts() == ['Sidewalks', 'Roads', 'Against the plan']
    assert page.locator('#sum').is_hidden() and page.locator('#walk').is_hidden() and page.locator('#about-chania').is_visible() and page.locator('#about-athens').is_hidden()
    page.click('#m-road'); assert colours(page) > 2
    page.click('#m-plan'); assert colours(page) > 2 and 'km that could be compared' in page.inner_text('#pl-lead')
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('surveyed streets')")
    assert page.locator('#about-chania').is_hidden() and not page.problems

def test_a_card_gives_both_ends_of_a_width_its_source_and_no_invented_date(visit):
    p = next(p for p in ROWS if p['id'] == 'cha-2')
    page = ready(visit()); choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Chania')")
    page.fill('#q', p['street_name']); page.press('#q', 'Enter')
    page.wait_for_function("n => document.querySelector('#card h3').textContent === n", arg=p['street_name'])
    card = page.inner_text('#card')
    assert 'survey date not stated' in card and '9 m, kerb to kerb' in card and 'on average' not in card and '2020' not in card
    assert page.locator('#card a[href*="gis.dimosagn.gr"]').count() == 0 and page.locator('#card a[href*="gis-chania-wms"]').count() == 1
    first = next(r for r in ROWS if r['street_name'] == p['street_name'])
    a, b = (first[k] for k in SIDES[0])
    assert (f'{a:.2f} m' if a == b else f'{a:.2f}–{b:.2f} m') in card

@pytest.mark.parametrize('width', [360, 1280])
def test_chania_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR'))
    choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Χανιά')")
    for mode in ('road', 'plan', 'walk'):
        page.click(f'#m-{mode}')
        assert not english(page) - {'CC', 'BY'}
        assert page.evaluate('document.documentElement.scrollWidth') <= width
    assert not page.problems
