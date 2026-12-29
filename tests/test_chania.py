"""Chania: exact widths from the municipality's mobility plan, checked against its other layers, and a page that shows them as such."""
from conftest import choose, find, stretch, views, details
import csv, json, re, sys
import town_files
from collections import Counter
from pathlib import Path
import pytest
from shapely.geometry import LineString
from shapely.strtree import STRtree
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_chania as build, map_layer as ml, pack

load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('chania.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
RAMPS = [f['properties'] for f in load('chania-access.geojson')['features']]
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
TOWN = town_files.towns(ROOT / 'data')['chania']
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
    assert town_files.published(ROOT / 'data')['sources'][TOWN['source']]['url'].startswith('https://data.europa.eu/data/datasets/gis-chania-')
    assert not bad(lambda p: p['clear_passage_m'] is None and p['survey_date'] in (None, '2019'))
    inventory = lambda p: any(p[k] is not None for k in ('survey_road_width_m', 'survey_sidewalk_left_min_m', 'survey_sidewalk_right_min_m', 'survey_marks_left', 'survey_marks_right', 'survey_parked_on_sidewalk_left', 'survey_parked_on_sidewalk_right'))
    assert not bad(lambda p: p['survey_date'] == '2019' if inventory(p) else True) and sum(p['survey_date'] is None for p in ROWS) > 2000       # the plan's report dates its inventory, and nothing dates the other streets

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

def test_which_side_is_wider_is_checked_and_never_changed():
    wide, thin, same = (3, 3), (1, 1), (3, 3)
    assert build.sides([*wide, *thin], [(3.2, .9)]) == 'agrees'
    assert build.sides([*wide, *thin], [(.9, 3.2)]) == 'contradicted'
    assert build.sides([*wide, *thin], [(3.2, .9), (.9, 3.2)]) == 'contradicted'       # one layer against is enough to say so
    assert build.sides([*wide, *thin], [(1.9, 2.1)]) == build.sides([*wide, *thin], [(9, 3)]) == build.sides([*wide, *thin], []) == 'unchecked'
    assert build.sides([*wide, None, None], []) == 'unchecked' and build.sides([*wide, 0, 0], []) == 'agrees'
    assert build.sides([*wide, *same], [(.9, 3.2)]) is build.sides([None] * 4, []) is None

def test_every_stretch_whose_sides_differ_says_whether_they_were_checked():
    differ = lambda p: not p['survey_pedestrian_street'] and [p[k] for k in SIDES[0]] != [p[k] for k in SIDES[1]]
    assert not bad(lambda p: (p['side_check'] is not None) == differ(p))
    n = Counter(p['side_check'] for p in ROWS); told = TEXT['read.chania_sides']['en']
    assert [int(x) for x in re.findall(r'\d+', told)] == [len(ROWS) - n[None], n['agrees'], n['contradicted'], n['unchecked']]

def test_ramps_keep_the_rating_of_the_plan_and_claim_nothing_more():
    ids = {p['id'] for p in ROWS}
    assert len({o['id'] for o in RAMPS}) == len(RAMPS) and f'{len(RAMPS)} places' in TEXT['from.chania_ramps']['en']
    for o in RAMPS:
        assert set(o) == {'id', 'kind', 'settlement', 'source', 'date', 'rating', 'stretches'}
        assert o['rating'] in ('adequate', 'not_adequate') and o['date'] == '2019' and set(o['stretches']) <= ids
    assert sum(bool(o['stretches']) for o in RAMPS) > .99 * len(RAMPS)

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
    assert {'walk', 'fix', 'road', 'plan', 'steps'} <= views(page) and page.inner_text('#m-steps') == 'Crossings, ramps'
    assert page.locator('#walk').is_visible() and page.locator('#about-chania').is_visible() and page.locator('#about-athens').is_hidden()
    page.click('#m-road'); assert colours(page) > 2
    page.click('#m-plan'); assert colours(page) > 2 and 'km that could be compared' in page.inner_text('#pl-lead')
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('surveyed streets')")
    assert page.locator('#about-chania').is_hidden() and not page.problems

def test_a_card_gives_both_ends_of_a_width_its_source_and_no_invented_date(visit):
    p = next(p for p in ROWS if p['id'] == 'cha-2')
    page = ready(visit()); choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Chania')")
    stretch(page, 'chania', lambda o: o['id'] == p['id'])
    card = details(page)
    assert 'summer to autumn 2019' in card and '9 m, kerb to kerb' in card and 'on average' not in card and '2020' not in card
    assert page.locator('#card a[href*="gis.dimosagn.gr"]').count() == 0 and page.locator('#card a[href*="gis-chania-wms"]').count() == 1
    a, b = (p[k] for k in SIDES[0])
    assert (f'{a:.2f} m' if a == b else f'{a:.2f}–{b:.2f} m') in card

def opened(visit):
    page = ready(visit()); choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Chania')")
    return page

def street(page, name):
    find(page, name); page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=name)
    return details(page)

def with_ramps(page, wanted):
    stretch(page, 'chania', lambda p: p['street_name'] and wanted(p['id'])); ready(page); page.click('#m-steps'); page.locator('#card .t:has-text("Crossings and ramps here")').first.wait_for()
    return details(page)

def test_ramps_show_the_rating_and_that_it_does_not_make_a_street_accessible(visit):
    page = opened(visit); page.click('#m-steps'); page.wait_for_function("document.getElementById('few').textContent.includes('mobility plan')")
    n = Counter(o['rating'] for o in RAMPS); note = page.inner_text('#steps')
    assert f"at {len(RAMPS)} places" in note and f"{n['not_adequate']} of them, {round(100 * n['not_adequate'] / len(RAMPS))}%" in note
    assert 'An adequate ramp does not mean that the street is accessible' in note and 'No ramp or crossing drawn means unknown' in note
    assert 'were made in 2019. The plan does not state by whom, or what counts as adequate' in note and 'Athens' not in note and 'OpenStreetMap' not in note
    assert page.locator('#k-ped b').last.inner_text() == str(n['adequate']) and page.locator('#k-w1 b').last.inner_text() == str(n['not_adequate'])
    with_adequate = {i for o in RAMPS if o['rating'] == 'adequate' for i in o['stretches']}
    card = with_ramps(page, lambda i: i in with_adequate)
    assert 'Ramp, rated adequate by the mobility plan' in card and 'does not mean that this street is accessible' in card
    any_ramp = {i for n in ('access', 'crossings') for f in load(f'chania-{n}.geojson')['features'] for i in f['properties']['stretches']}
    assert 'means unknown, not that there is none' in with_ramps(page, lambda i: i not in any_ramp)
    with page.expect_download() as d: page.click('#steps-save')
    assert json.loads(Path(d.value.path()).read_text(encoding='utf8'))['features'] == load('chania-access.geojson')['features'] + load('chania-crossings.geojson')['features']      # one file, as the view shows them
    choose(page, 'athens'); page.wait_for_function("document.getElementById('few').textContent.includes('places to cross')")
    assert page.inner_text('#steps-title') == 'Crossings and ramps' and 'Ramp in good condition' in page.inner_text('#keys') and not page.problems

def test_a_card_says_where_left_and_right_are_not_confirmed(visit):
    page = ready(visit()); kept = []
    for state in ('contradicted', 'unchecked', 'agrees', None):
        kept.append(next(p for p in ROWS if p['side_check'] == state and p['survey_road_width_m'] and p['street_name'] and p['street_name'] not in [k['street_name'] for k in kept]))
    ids = {p['id'] for p in kept}       # only these four are sent, so that a search opens the right stretch of a long street
    few = [{**{k: v for k, v in f['properties'].items() if v is not None}, 'xy': f['geometry']['coordinates']} for f in json.loads((ROOT / 'data/chania.geojson').read_text(encoding='utf8'))['features'] if f['properties']['id'] in ids]
    page.route('**/chania.json', lambda r: r.fulfill(json=pack.rows(few)))
    choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Chania')")
    for p, words in zip(kept, ('The two sides may be swapped here', 'Which side is which is not confirmed', None, None)):
        card = street(page, p['street_name'])
        assert words in card if words else 'swapped' not in card, (p['id'], card)

@pytest.mark.parametrize('width', [360, 1280])
def test_chania_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR'))
    choose(page, 'chania'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Χανιά')")
    for mode in ('road', 'plan', 'steps', 'walk'):
        page.click(f'#m-{mode}'); page.wait_for_function(f"document.getElementById('m-{mode}').getAttribute('aria-pressed') == 'true'"); ready(page)
        assert not english(page) - {'CC', 'BY'}
        assert page.evaluate('document.documentElement.scrollWidth') <= width
    assert not page.problems
