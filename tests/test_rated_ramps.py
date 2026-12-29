"""Schools and bus stops of Chania where every ramp marked nearby is rated not adequate: worked out again here, by plain arithmetic, and compared with what the build writes and the page shows."""
import json, math
from collections import Counter
from pathlib import Path
import pytest
import near_ramps
from conftest import choose
from test_map import english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
PLACES, RAMPS, STREETS = load('places/chania.json'), load('chania-access.geojson')['features'], load('chania.geojson')['features']
FOUND = near_ramps.find(PLACES, STREETS, RAMPS)
BUILT = json.loads((ROOT / '_site/chania-near-ramps.json').read_text(encoding='utf8'))
LISTED = {k: [o for o in BUILT['places'] if o['kind'] == k] for k in ('school', 'bus_stop')}
BY_ID, STREET = {o['osm']: o for o in PLACES['places']}, {x['properties']['id']: x['properties'] for x in STREETS}
KX, KY = 111320 * math.cos(math.radians(35.51)), 110950
flat = lambda c: (c[0] * KX, c[1] * KY)

def apart(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; n = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def around(o, metres):
    """The ratings within so many metres of a place, a point or the edge of its grounds."""
    shape = [flat(c) for c in o.get('outline', [o['xy']])]; out = []
    for x in RAMPS:
        line = [flat(c) for c in x['geometry']['coordinates']]
        if min([apart(p, *b) for p in shape for b in zip(line, line[1:])] + [apart(p, *a) for p in line for a in zip(shape, shape[1:])]) <= metres: out.append(x['properties']['rating'])
    return out

def test_every_listed_place_has_ramps_nearby_and_none_rated_adequate():
    for o in LISTED['school'] + LISTED['bus_stop']:
        near, wide = (around(BY_ID[o['osm'][0]], m) for m in (99, 101))
        assert o['state'] == 'rated' and set(near) == {'not_adequate'} and len(near) <= o['ramps'] <= len(wide), o['name']

def test_a_place_left_out_has_an_adequate_ramp_or_none_marked_or_lies_outside():
    """No ramp marked means unknown, so such a place is counted and never listed."""
    listed, points = {i for v in LISTED.values() for o in v for i in o['osm']}, [flat(c) for x in STREETS for c in x['geometry']['coordinates']]
    left = [o for o in PLACES['places'] if o['kind'] in LISTED and o['osm'] not in listed]
    only_poor = [o for o in left if set(around(o, 99)) == {'not_adequate'} and min(math.dist(flat(o['xy']), p) for p in points) <= near_ramps.BORDER]
    inside = {i for k in LISTED for s, _ in near_ramps.sites(PLACES['places'], k) for i in s['osm'] if len(s['osm']) > 1}      # a point in the grounds of a school counts with them
    assert not [o['name'] for o in only_poor if o['osm'] not in inside]

def test_the_counts():
    assert FOUND['count'] == {'school': {None: Counter(ramp=15, rated=2, unmarked=1)}, 'bus_stop': {None: Counter(ramp=86, rated=20, unmarked=19)}}
    assert {k: len(v) for k, v in LISTED.items()} == {'school': 2, 'bus_stop': 20}

def test_every_place_leads_to_a_letter():
    """To its own page where it has one, and always to a street beside its ramps whose card has the letter."""
    schools, stops = ({f"{kind}#chania/{p['at'][0]:.5f},{p['at'][1]:.5f}" for p in json.loads((ROOT / f'_site/{kind}/chania.json').read_text(encoding='utf8'))['places'] if p['streets']} for kind in ('school', 'stop'))
    assert all(o['page'] in schools for o in LISTED['school']) and {o['page'] for o in LISTED['bus_stop'] if 'page' in o} <= stops and any('page' in o for o in LISTED['bus_stop'])
    beside = {s for x in RAMPS if x['properties']['rating'] == 'not_adequate' for s in x['properties']['stretches']}
    for o in LISTED['school'] + LISTED['bus_stop']:
        i, name, _ = o['letter']; assert i in beside and STREET[i]['street_name'] == name

# --- the page

def opened(page, kind):
    page.goto('about:blank'); page.goto(f'{page.site}#chania'); ready(page)
    page.click(f'#near-{kind} summary'); page.wait_for_selector(f'#near-{kind} .go'); return page

@pytest.mark.parametrize('kind, says', [('school', '17 of the 18 schools'), ('bus_stop', '106 of the 125 bus stops')])
def test_the_page_lists_them_in_the_words_of_the_source(visit, kind, says):
    page = opened(visit(), kind); text = page.inner_text(f'#near-{kind}')
    assert says in text and 'every marked ramp nearby is rated not adequate' in text and 'unknown, not that there is no ramp' in text and 'rated the ramps in 2019, and does not say who did it' in text
    assert page.locator(f'#near-{kind} .go b').count() == len(LISTED[kind]) == page.locator('.leaflet-near-pane path').count()
    assert not any(w in text for w in ('{', 'survey', '2022', 'Athens', 'recorded', 'undefined')) and not page.problems

def test_a_stop_with_a_page_leads_to_it(visit):
    page = opened(visit(), 'bus_stop'); i = next(i for i, o in enumerate(LISTED['bus_stop']) if 'page' in o)
    page.locator('#near-bus_stop .go').nth(i).click(); page.get_by_role('link', name='Picture and letter for this stop').click()
    page.wait_for_url('**/stop**'); page.get_by_text(LISTED['bus_stop'][i]['name']).first.wait_for(); assert not page.problems

def test_every_stop_opens_the_letter_about_a_street_beside_its_ramps(visit):
    page = opened(visit(), 'bus_stop')
    for i, o in enumerate(LISTED['bus_stop']):
        row = page.locator(f'#near-bus_stop .go[data-i="{i}"]')
        if row.get_attribute('aria-pressed') == 'false': row.click()
        page.click('#near-bus_stop .write'); page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n && document.getElementById('feature-street-ask-town')?.open", arg=o['letter'][1])
        page.wait_for_function("document.getElementById('feature-street-ask-town').querySelector('textarea')?.value.includes('επαρκείς')")      # the letter names the ramps
        page.click('#street-close')
    assert not page.problems

def test_athens_keeps_its_own_words_and_a_town_without_ratings_has_no_such_list(visit):
    page = opened(visit(), 'school'); choose(page, 'athens'); page.wait_for_function("document.getElementById('town').dataset.town === 'athens'"); ready(page)
    page.locator('#near-school').get_by_text('Schools with no recorded ramp nearby').wait_for(); page.get_by_text('in or beside district 1').first.wait_for()
    choose(page, 'rafina'); page.wait_for_function("document.getElementById('town').dataset.town === 'rafina'"); ready(page); assert page.locator('#near-school').is_hidden() and not page.problems

@pytest.mark.parametrize('width', [320, 1280])
def test_it_is_greek_and_fits(visit, width):
    page = opened(visit(width, 780, locale='el-GR'), 'bus_stop'); page.locator('#near-bus_stop .go').first.click(); page.locator('#near-bus_stop .write').wait_for()
    assert 'Στάσεις όπου κάθε σημειωμένη ράμπα κοντά κρίθηκε μη επαρκής' in page.inner_text('#near-bus_stop') and not english(page) - {'Walkable', 'Athens', 'CC', 'BY'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
