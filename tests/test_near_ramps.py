"""Schools and bus stops of Athens with no recorded ramp nearby: worked out again here, by plain arithmetic, and compared with what the build writes and the page shows."""
import json, math
from collections import Counter
from pathlib import Path
import pytest
import near_ramps
from conftest import choose
from test_map import english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
PLACES, ACCESS, STREETS = load('places/athens.json'), load('athens-access.geojson')['features'], load('athens.geojson')['features']
FOUND = near_ramps.find(PLACES, STREETS, ACCESS)
LISTED, STOPS = ([o for o in FOUND['places'] if o['kind'] == k] for k in ('school', 'bus_stop'))
COUNT, STOP_COUNT = FOUND['count']['school'], FOUND['count']['bus_stop']
KX, KY = 111412.88 * math.cos(math.radians(37.99)) - 93.5 * math.cos(3 * math.radians(37.99)), 111132.95 - 559.85 * math.cos(2 * math.radians(37.99))
flat = lambda c: (c[0] * KX, c[1] * KY)

def apart(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; n = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def inside(p, ring):
    return sum((a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(ring, ring[1:])) % 2 == 1

def distance(shape, line):
    """Metres between a school, a point or the ring of its grounds, and a crossing or ramp."""
    if len(shape) > 2 and inside(line[0], shape): return 0
    A, B = list(zip(shape, shape[1:])) or [(shape[0],) * 2], list(zip(line, line[1:])) or [(line[0],) * 2]
    return min([apart(p, *b) for p in shape for b in B] + [apart(p, *a) for p in line for a in A])

MARKS = [(x['properties'], [flat(c) for c in (x['geometry']['coordinates'] if x['geometry']['type'] == 'LineString' else [x['geometry']['coordinates']])]) for x in ACCESS]
BY_ID = {o['osm']: o for o in PLACES['places']}

def around(o, metres):
    shape = [flat(c) for c in o.get('outline', [o['xy']])]; x, y = flat(o['xy']); far = max(math.dist((x, y), c) for c in shape) + metres + 100
    return [p for p, line in MARKS if abs(line[0][0] - x) < far and abs(line[0][1] - y) < far and distance(shape, line) <= metres]

def test_no_listed_place_has_a_recorded_ramp_nearby_and_the_reason_is_right():
    assert (len(LISTED), len(STOPS)) == (18, 122)
    for o in LISTED + STOPS:
        near = around(BY_ID[o['osm'][0]], 99.5); wide = around(BY_ID[o['osm'][0]], 100.5)       # the outlines are rounded to about a metre
        assert not [p for p in near if p['kind'] == 'ramp' or p['ramps'] in ('one_end', 'both_ends')], o['name']
        assert len(near) <= o['crossings'] <= len(wide) and sum(p['ramps'] is None for p in near) <= o['blank'] <= sum(p['kind'] == 'crossing' and p['ramps'] is None for p in wide)
        assert o['state'] == ('no_crossing' if not o['crossings'] else 'blank' if o['blank'] else 'none')

def test_every_school_left_out_of_the_list_has_a_recorded_ramp_or_lies_outside_the_survey():
    listed, points = {i for o in LISTED for i in o['osm']}, [flat(c) for x in STREETS for c in x['geometry']['coordinates']]
    walked = [flat(c) for x in STREETS if any('sidewalk' in k and not k.startswith('planned') and v is not None for k, v in x['properties'].items()) for c in x['geometry']['coordinates']]      # where the survey was
    left = [o for o in PLACES['places'] if o['kind'] == 'school' and o['osm'] not in listed and o['osm'] not in near_ramps.NO_SCHOOLS]; bare = [o for o in left if not [p for p in around(o, 100.5) if p.get('ramps') in ('one_end', 'both_ends') or p['kind'] == 'ramp']]
    own = lambda o: [g for g in PLACES['places'] if g['kind'] == 'school' and 'outline' in g and 'outline' not in o and distance([flat(c) for c in g['outline']], [flat(o['xy'])]) < 2]       # a point in the grounds of a school counts with the grounds
    outside = lambda o: min(math.dist(flat(o['xy']), p) for p in points) > near_ramps.BORDER or min(math.dist(flat(c), p) for c in o.get('outline', [o['xy']]) for p in walked) > 150
    assert not [o['name'] for o in bare if not own(o) and not outside(o) and not level(o, 100.5)]

def level(o, metres):
    """Crossings that the survey calls "level with the street, or at a pedestrian street" and gives no ramp record: its legend says that they need none."""
    return [p for p in around(o, metres) if p['kind'] == 'crossing' and p['ramps'] is None and p['place'] == 'pedestrian_street']

def test_no_place_is_listed_for_a_crossing_that_needs_no_ramp():
    """24 schools and 45 bus stops once stood in the lists because such a crossing has no ramp record."""
    assert len([p for p, _ in MARKS if p['kind'] == 'crossing' and p['ramps'] is None and p['place'] == 'pedestrian_street']) == 2054
    assert not [o['name'] for o in LISTED + STOPS if level(BY_ID[o['osm'][0]], 99.5)]

def test_the_counts():
    """18 of 236: the survey says that no crossing has a ramp. Another 23 have a crossing nearby that needs none."""
    total = sum(COUNT.values(), Counter())
    assert total == {'ramp': 195, 'none': 18, 'level': 23} and set(COUNT) == set('1234567')
    assert Counter((o['part'], o['state']) for o in LISTED) == Counter({(p, s): n for p, c in COUNT.items() for s, n in c.items() if s not in ('ramp', 'level')})
    ids = [i for o in LISTED for i in o['osm']]; assert len(set(ids)) == len(ids) and set(ids) <= {o['osm'] for o in PLACES['places'] if o['kind'] == 'school'}

def test_the_counts_of_the_bus_stops():
    """107 of 952 have crossings but neither a recorded ramp nor a level crossing, and 15 have no recorded crossing. The 2 blank ones are footbridges."""
    assert sum(STOP_COUNT.values(), Counter()) == {'ramp': 785, 'none': 105, 'level': 45, 'blank': 2, 'no_crossing': 15}
    assert Counter((o['part'], o['state']) for o in STOPS) == Counter({(p, s): n for p, c in STOP_COUNT.items() for s, n in c.items() if s not in ('ramp', 'level')})

def test_a_bus_stop_left_out_of_the_list_has_a_recorded_ramp_or_lies_outside_the_survey():
    listed, points = {i for o in STOPS for i in o['osm']}, [flat(c) for x in STREETS for c in x['geometry']['coordinates']]
    left = [o for o in PLACES['places'] if o['kind'] == 'bus_stop' and o['osm'] not in listed and not [p for p in around(o, 100.5) if p['kind'] == 'ramp' or p['ramps'] in ('one_end', 'both_ends')] and not level(o, 100.5)]
    assert not [o['name'] for o in left if min(math.dist(flat(o['xy']), p) for p in points) <= near_ramps.BORDER]

def test_a_bus_stop_mapped_twice_counts_once_but_the_two_sides_of_a_street_are_two():
    stop = lambda name, i, metres: {'kind': 'bus_stop', 'name': name, 'osm': f'node/{i}', 'xy': [23.73, 37.98 + metres / KY]}
    found = [o['osm'] for o, _ in near_ramps.sites([stop('A', 1, 0), stop('A', 2, 3), stop('A', 3, 12), stop('B', 4, 1), stop(None, 5, 0), stop(None, 6, 1)], 'bus_stop')]
    assert found == [['node/1', 'node/2'], ['node/3'], ['node/4'], ['node/5'], ['node/6']]

def test_schools_on_one_site_count_once():
    square = [[23.73, 37.98], [23.731, 37.98], [23.731, 37.981], [23.73, 37.981], [23.73, 37.98]]
    school = lambda name, osm, xy, **more: {'kind': 'school', 'name': name, 'osm': osm, 'xy': xy, **more}
    found = [o for o, _ in near_ramps.sites([school(None, 'way/1', [23.7305, 37.9805], outline=square), school('A', 'node/1', [23.7302, 37.9802]), school('B', 'node/2', [23.7308, 37.9808]), school('C', 'node/3', [23.74, 37.99])], 'school')]
    assert [(o['name'], o['osm']) for o in found] == [('A, B', ['way/1', 'node/1', 'node/2']), ('C', ['node/3'])]

def test_a_blank_and_a_missing_crossing_are_told_apart_from_no_ramp():
    street = lambda y: {'properties': {'id': 's', 'street_name': 'S', 'district': '1'}, 'geometry': {'coordinates': [[23.73, y], [23.75, y]]}}
    crossing = lambda x, ramps, place='junction': {'properties': {'kind': 'crossing', 'ramps': ramps, 'place': place, 'stretches': []}, 'geometry': {'coordinates': [[x, 37.98], [x, 37.9801]]}}
    places = {'read_on': '2026-12-26', 'places': [{'kind': 'school', 'name': n, 'osm': f'node/{n}', 'xy': [x, 37.98]} for n, x in (('1', 23.731), ('2', 23.735), ('3', 23.740), ('4', 23.745), ('5', 23.749))]}
    got = near_ramps.find(places, [street(37.98), street(37.981)], [crossing(23.731, 'none'), crossing(23.735, 'none'), crossing(23.7351, None), crossing(23.745, 'one_end'), crossing(23.749, 'none'), crossing(23.7491, None, 'pedestrian_street'), {'properties': {'kind': 'ramp'}, 'geometry': {'coordinates': [23.7451, 37.98]}}])
    assert {o['name']: o['state'] for o in got['places']} == {'1': 'none', '2': 'blank', '3': 'no_crossing'} and got['count']['school']['1'] == {'none': 1, 'blank': 1, 'no_crossing': 1, 'ramp': 1, 'level': 1}

# --- the page

def opened(page, part='1', kind='school'):
    page.goto('about:blank'); page.goto(f'{page.site}#athens-{part}'); page.wait_for_function("p => document.querySelector('#part')?.value === p", arg=part); ready(page)
    page.click(f'#near-{kind} summary'); page.wait_for_selector(f'#near-{kind} .go'); return page

@pytest.mark.parametrize('part', ['2', '5'])
def test_the_page_lists_the_schools_of_the_district(visit, part):
    page = opened(visit(), part); here, c = [o for o in LISTED if o['part'] == part], COUNT[part]; text = page.inner_text('#near-school')
    assert f"Of the {sum(c.values())} schools in or beside district {part}, {len(here)} have" in text and '18 of 236' in text
    assert f"No crossing has a ramp in the survey ({c['none']})" in text and 'left blank' not in text and 'need no ramp in the survey' in text
    assert page.locator('#near-school .go b').all_inner_texts() == [o['name'] or 'School without a name on the map' for o in here]
    assert f"street: {page.evaluate('s => latin(s)', here[0]['street'])}." in text
    assert 'may still exist' in text and 'does not mean that a wheelchair can reach it' in text and '{' not in text and 'accessible' not in text
    assert page.locator('.leaflet-near-pane path').count() == len(here) and not page.problems

def test_a_school_is_shown_on_the_map_and_leaves_with_the_view(visit):
    page = opened(visit(), '5'); row = page.locator('#near-school .go').first; before = page.locator('.leaflet-near-pane path').count()
    row.click(); assert row.get_attribute('aria-pressed') == 'true' and page.locator('.leaflet-near-pane path').count() == before + 2       # its grounds, and the line around them
    assert page.locator('#near-school a').first.get_attribute('href') == 'https://www.openstreetmap.org/' + next(o for o in LISTED if o['part'] == '5')['osm'][0]
    row.click(); assert row.get_attribute('aria-pressed') == 'false' and page.locator('.leaflet-near-pane path').count() == before
    page.click('#m-walk'); page.wait_for_function("!document.querySelector('.leaflet-near-pane path')"); assert not row.is_visible()
    page.click('#near-school summary'); row.wait_for(); choose(page, 'agios-nikolaos'); page.wait_for_function("location.hash === '#agios-nikolaos'"); ready(page)
    assert page.locator('#near-school').is_hidden() and page.locator('.leaflet-near-pane path').count() == 0 and not page.problems

def test_the_bus_stops_have_a_list_of_their_own(visit):
    page = opened(visit(), '3', 'bus_stop'); here, c = [o for o in STOPS if o['part'] == '3'], STOP_COUNT['3']; text = page.inner_text('#near-bus_stop')
    assert f"Of the {sum(c.values())} bus stops in or beside district 3, {c['none'] + c['blank']} have" in text and '107 of 952' in text and f"No crossing is recorded ({c['no_crossing']})" in text and '{' not in text and 'chool' not in text.split('Of the', 1)[1]
    assert page.locator('#near-bus_stop .go b').all_inner_texts() == [o['name'] or 'Bus stop without a name on the map' for o in here]
    before = page.locator('.leaflet-near-pane path').count(); assert before == len(here)
    page.locator('#near-bus_stop .go').first.click(); assert page.locator('.leaflet-near-pane path').count() == before + 1       # the circle
    page.select_option('#part', '5'); page.get_by_text('bus stops in or beside district 5').wait_for()       # the list stays open
    page.click('#near-school summary'); page.wait_for_selector('#near-school .go'); assert page.locator('#near-school .go').count() == sum(o['part'] == '5' for o in LISTED)
    both = page.locator('.leaflet-near-pane path').count(); page.click('#near-bus_stop summary'); page.wait_for_function('n => document.querySelectorAll(".leaflet-near-pane path").length < n', arg=both)       # each takes its own marks along
    assert page.locator('.leaflet-near-pane path').count() == sum(o['part'] == '5' for o in LISTED) and not page.problems

def test_the_list_is_fetched_late_and_may_fail_alone(visit):
    page = visit(block='-near-ramps.json', height=400); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    page.goto('about:blank'); page.goto(page.site + '#athens-3'); page.wait_for_function("document.querySelector('#part')?.value === '3'"); ready(page)
    assert not {'athens-near-ramps.json', 'near-ramps.js'} & set(asked)
    page.click('#near-school summary'); page.locator('#near-school').get_by_text('did not load').wait_for()
    assert 'athens-near-ramps.json' in asked and 'drew' in page.inner_text('#few')

@pytest.mark.parametrize('width', [360, 1280])
def test_it_is_greek_and_fits(visit, width):
    page = opened(visit(width, 780, locale='el-GR'), '4'); page.locator('#near-school .go').first.click()
    page.click('#near-bus_stop summary'); page.wait_for_selector('#near-bus_stop .go'); assert 'Στάσεις χωρίς καταγεγραμμένη ράμπα κοντά' in page.inner_text('#near-bus_stop')
    assert 'Σχολεία χωρίς καταγεγραμμένη ράμπα κοντά' in page.inner_text('#near-school') and not english(page) - {'Walkable', 'Athens'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

def test_every_place_leads_to_a_street_with_a_crossing_that_has_no_ramp_there():
    """18 of 18 schools and 98 of 107 stops. Elsewhere those crossings lie on no street with a name and a letter, and where no crossing is recorded there is none to write about."""
    built = json.loads((ROOT / '_site/athens-near-ramps.json').read_text(encoding='utf8'))['places']; of = {x['properties']['id']: x['properties'] for x in STREETS}
    for o in built:
        bare = {i for p in around(BY_ID[o['osm'][0]], 100.5) if p.get('ramps') == 'none' and p['place'] != 'footbridge' for i in p['stretches']}
        if o['letter']: i, name, part = o['letter']; assert i in bare and (of[i]['street_name'], of[i]['district']) == (name, part), o['name']
    assert Counter((o['kind'], o['state'] == 'no_crossing') for o in built if o['letter']) == {('school', False): 18, ('bus_stop', False): 98}
    assert all(o['page'].startswith('school#athens/' if o['kind'] == 'school' else 'stop#athens/') for o in built if 'page' in o) and {o['kind'] for o in built if 'page' in o} == {'school', 'bus_stop'}

@pytest.mark.parametrize('part', list('1234567'))
def test_the_button_opens_the_letter_that_names_the_crossings(visit, part):
    page = opened(visit(), part, 'bus_stop'); built = [o for o in json.loads((ROOT / '_site/athens-near-ramps.json').read_text(encoding='utf8'))['places'] if o['kind'] == 'bus_stop' and o['part'] == part]
    own = [i for i, o in enumerate(built) if o['letter'] and o['letter'][2] == part]; next_door = [i for i, o in enumerate(built) if o['letter'] and o['letter'][2] != part]
    for i in own[:6] + next_door[:1]:       # the last one changes the open district
        row = page.locator(f'#near-bus_stop .go[data-i="{i}"]')
        if row.get_attribute('aria-pressed') == 'false': row.click()
        page.click('#near-bus_stop .write'); page.wait_for_function("([, n, part]) => document.getElementById('part').value === part && document.querySelector('#card h3')?.textContent === n && document.getElementById('feature-street-ask-town')?.open", arg=built[i]['letter'])
        page.wait_for_function("document.getElementById('feature-street-ask-town').querySelector('textarea')?.value.includes('χωρίς καταγεγραμμένη ράμπα σε καμία άκρη')")
    assert not page.problems
