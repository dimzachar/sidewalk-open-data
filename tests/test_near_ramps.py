"""Schools of Athens with no recorded ramp nearby: worked out again here, by plain arithmetic, and compared with what the build writes and the page shows."""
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
LISTED, COUNT = FOUND['places'], FOUND['count']['school']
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

def test_no_listed_school_has_a_recorded_ramp_nearby_and_the_reason_is_right():
    assert len(LISTED) == 43
    for o in LISTED:
        near = around(BY_ID[o['osm'][0]], 99.5); wide = around(BY_ID[o['osm'][0]], 100.5)       # the outlines are rounded to about a metre
        assert not [p for p in near if p['kind'] == 'ramp' or p['ramps'] in ('one_end', 'both_ends')], o['name']
        assert len(near) <= o['crossings'] <= len(wide) and sum(p['ramps'] is None for p in near) <= o['blank'] <= sum(p['kind'] == 'crossing' and p['ramps'] is None for p in wide)
        assert o['state'] == ('no_crossing' if not o['crossings'] else 'blank' if o['blank'] else 'none')

def test_every_school_left_out_of_the_list_has_a_recorded_ramp_or_lies_outside_the_survey():
    listed, points = {i for o in LISTED for i in o['osm']}, [flat(c) for x in STREETS for c in x['geometry']['coordinates']]
    left = [o for o in PLACES['places'] if o['kind'] == 'school' and o['osm'] not in listed]; bare = [o for o in left if not [p for p in around(o, 100.5) if p.get('ramps') in ('one_end', 'both_ends') or p['kind'] == 'ramp']]
    own = lambda o: [g for g in PLACES['places'] if g['kind'] == 'school' and 'outline' in g and 'outline' not in o and distance([flat(c) for c in g['outline']], [flat(o['xy'])]) < 2]       # a point in the grounds of a school counts with the grounds
    outside = lambda o: min(math.dist(flat(o['xy']), p) for p in points) > near_ramps.BORDER
    assert not [o['name'] for o in bare if not own(o) and not outside(o)]

def test_the_counts():
    """43 of 245: at 19 the survey says that no crossing has a ramp, at 24 it left at least one blank."""
    total = sum(COUNT.values(), Counter())
    assert total == {'ramp': 202, 'none': 19, 'blank': 24} and set(COUNT) == set('1234567')
    assert Counter((o['part'], o['state']) for o in LISTED) == Counter({(p, s): n for p, c in COUNT.items() for s, n in c.items() if s != 'ramp'})
    ids = [i for o in LISTED for i in o['osm']]; assert len(set(ids)) == len(ids) and set(ids) <= {o['osm'] for o in PLACES['places'] if o['kind'] == 'school'}

def test_schools_on_one_site_count_once():
    square = [[23.73, 37.98], [23.731, 37.98], [23.731, 37.981], [23.73, 37.981], [23.73, 37.98]]
    school = lambda name, osm, xy, **more: {'kind': 'school', 'name': name, 'osm': osm, 'xy': xy, **more}
    found = [o for o, _ in near_ramps.sites([school(None, 'way/1', [23.7305, 37.9805], outline=square), school('A', 'node/1', [23.7302, 37.9802]), school('B', 'node/2', [23.7308, 37.9808]), school('C', 'node/3', [23.74, 37.99])], 'school')]
    assert [(o['name'], o['osm']) for o in found] == [('A, B', ['way/1', 'node/1', 'node/2']), ('C', ['node/3'])]

def test_a_blank_and_a_missing_crossing_are_told_apart_from_no_ramp():
    street = lambda y: {'properties': {'street_name': 'S', 'district': '1'}, 'geometry': {'coordinates': [[23.73, y], [23.75, y]]}}
    crossing = lambda x, ramps: {'properties': {'kind': 'crossing', 'ramps': ramps}, 'geometry': {'coordinates': [[x, 37.98], [x, 37.9801]]}}
    places = {'read_on': '2026-12-26', 'places': [{'kind': 'school', 'name': n, 'osm': f'node/{n}', 'xy': [x, 37.98]} for n, x in (('1', 23.731), ('2', 23.735), ('3', 23.740), ('4', 23.745))]}
    got = near_ramps.find(places, [street(37.98), street(37.981)], [crossing(23.731, 'none'), crossing(23.735, 'none'), crossing(23.7351, None), crossing(23.745, 'one_end'), {'properties': {'kind': 'ramp'}, 'geometry': {'coordinates': [23.7451, 37.98]}}])
    assert {o['name']: o['state'] for o in got['places']} == {'1': 'none', '2': 'blank', '3': 'no_crossing'} and got['count']['school']['1']['ramp'] == 1

# --- the page

def opened(page, part='1'):
    page.goto('about:blank'); page.goto(f'{page.site}#athens-{part}'); page.wait_for_function("p => document.querySelector('#part')?.value === p", arg=part); ready(page)
    page.click('#m-steps'); page.wait_for_selector('#near-ramps .go'); return page

@pytest.mark.parametrize('part', ['2', '5'])
def test_the_page_lists_the_schools_of_the_district(visit, part):
    page = opened(visit(), part); here, c = [o for o in LISTED if o['part'] == part], COUNT[part]; text = page.inner_text('#near-ramps')
    assert f"Of the {sum(c.values())} schools in or beside district {part}, {len(here)} have" in text and '43 of 245' in text
    assert f"No crossing has a ramp in the survey ({c['none']})" in text and f"some crossings were left blank ({c['blank']})" in text
    assert page.locator('#near-ramps .go b').all_inner_texts() == [o['name'] or 'School without a name on the map' for o in here]
    assert 'may still exist' in text and 'does not mean that a wheelchair can reach it' in text and '{' not in text and 'accessible' not in text
    assert page.locator('.leaflet-near-pane path').count() == len(here) and not page.problems

def test_a_school_is_shown_on_the_map_and_leaves_with_the_view(visit):
    page = opened(visit(), '5'); row = page.locator('#near-ramps .go').first; before = page.locator('.leaflet-near-pane path').count()
    row.click(); assert row.get_attribute('aria-pressed') == 'true' and page.locator('.leaflet-near-pane path').count() == before + 2       # its grounds, and the line around them
    assert page.locator('#near-ramps a').first.get_attribute('href') == 'https://www.openstreetmap.org/' + next(o for o in LISTED if o['part'] == '5')['osm'][0]
    row.click(); assert row.get_attribute('aria-pressed') == 'false' and page.locator('.leaflet-near-pane path').count() == before
    page.click('#m-walk'); assert page.locator('.leaflet-near-pane path').count() == 0 and page.locator('#near-ramps').is_hidden()
    page.click('#m-steps'); page.wait_for_selector('#near-ramps .go'); choose(page, 'agios-nikolaos'); page.wait_for_function("location.hash === '#agios-nikolaos'"); ready(page)
    assert page.locator('#near-ramps').is_hidden() and page.locator('.leaflet-near-pane path').count() == 0 and not page.problems

def test_the_list_is_fetched_only_with_the_view_and_may_fail_alone(visit):
    page = visit(block='-near-ramps.json'); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    page.goto('about:blank'); page.goto(page.site + '#athens-3'); page.wait_for_function("document.querySelector('#part')?.value === '3'"); ready(page)
    assert not {'athens-near-ramps.json', 'near-ramps.js'} & set(asked)
    page.click('#m-steps'); page.locator('#near-ramps').get_by_text('did not load').wait_for()
    assert 'athens-near-ramps.json' in asked and 'drew' in page.inner_text('#few')

@pytest.mark.parametrize('width', [360, 1280])
def test_it_is_greek_and_fits(visit, width):
    page = opened(visit(width, 780, locale='el-GR'), '4'); page.locator('#near-ramps .go').first.click()
    assert 'Σχολεία χωρίς καταγεγραμμένη ράμπα κοντά' in page.inner_text('#near-ramps') and not english(page) - {'Walkable', 'Athens'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
