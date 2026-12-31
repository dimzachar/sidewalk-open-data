"""A walk from a street to a nearby school: the two routes the map compares, with a school as the end. What the visitor types stays in the browser."""
import json, re
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point
import build_to_school as B, near_ramps, town_files
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = {n: t for n, t in town_files.towns(ROOT / 'data').items() if 'routes' in t['tools']}
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
schools = lambda town: json.loads((ROOT / f'_site/{town}-schools.json').read_text(encoding='utf8'))

def opened(page):
    page.wait_for_function("document.querySelector('#wk-names option')"); return page

def places_too(page, name):
    """The first press on a field brings the lists of the search box, the same ones whatever is typed."""
    page.focus('#wk-from'); page.wait_for_function("n => [...document.querySelectorAll('#wk-names option')].some(o => o.value.includes(n))", arg=name)

def start(page, street):
    page.fill('#wk-from', street); page.press('#wk-from', 'Enter')

def choose(page, n=1):
    page.select_option('#wk-near', index=n); page.locator('#wk-out').wait_for(); return page.input_value('#wk-to')

def test_every_school_offered_is_within_reach_of_a_street():
    for town, t in TOWNS.items():
        rows = json.loads((ROOT / f"data/{t.get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']
        near = near_ramps.STRtree(lines := [near_ramps.metres(LineString(x['geometry']['coordinates'])) for x in rows if 'file' in t or x['properties']['settlement'] == town])
        for name, lon, lat, *was in schools(town):
            for at in ((lon, lat), *(was[0] if was else [])): p = near_ramps.metres(Point(at)); assert p.distance(lines[near.nearest(p)]) < B.REACH, (town, name)
    assert len(schools('athens')) > 200 and set(B.towns(ROOT / '_site')) == {n for n in TOWNS if schools(n)}

def test_a_large_school_ends_at_the_edge_of_its_grounds_and_a_far_one_is_left_out():
    deg = lambda x, y: list(near_ramps._deg(476000 + x, 4204000 + y))
    street = {'geometry': {'coordinates': [deg(0, 0), deg(500, 0)]}}
    ground = lambda y: {'kind': 'school', 'name': 'x', 'osm': 'way/1', 'xy': deg(200, y + 150), 'outline': [deg(100, y), deg(300, y), deg(300, y + 300), deg(100, y + 300), deg(100, y)]}
    (name, *at), = B.schools([ground(10)], [street]); assert near_ramps.metres(Point(at)).distance(near_ramps.metres(LineString(street['geometry']['coordinates']))) == pytest.approx(10, abs=.5)
    assert B.schools([ground(120)], [street]) == []

@pytest.mark.parametrize('town, street', [('athens-1', 'Αχαρνών'), ('agios-nikolaos', 'Λατούς'), ('lamia', 'Αχιλλέως'), ('chaidari', 'Αφροδίτης')])
def test_a_street_and_a_school_give_two_routes(visit, town, street):
    page = ready(visit(town=town)); page.click('#walk summary'); opened(page)
    box = page.locator('#wk-near'); assert box.is_disabled() and box.locator('option').all_inner_texts() == [TEXT['route.school_first']['en']]
    start(page, street); offered = box.locator('option').all_inner_texts()[1:]; assert 0 < len(offered) <= 12
    metres = [float(re.search(r'([\d.,]+) m$', o)[1].replace(',', '')) if 'under' not in o else 0 for o in offered]; assert metres == sorted(metres)
    name = choose(page); assert offered[0].startswith(name + ', ')
    said, note = page.inner_text('#wk-sum'), page.inner_text('#wk-note')
    assert 'Sidewalk or pedestrian street: ' in said and 'Unknown: ' in said
    assert TEXT['route.school_gate']['en'] in note and TEXT['route.middle']['en'] in note and not page.problems

def test_the_figures_add_up_to_the_whole_route(visit):
    page = ready(visit(town='athens-1')); page.click('#walk summary'); opened(page); start(page, 'Αχαρνών'); choose(page, 3)
    whole = int(re.search(r'(\d+) m', page.locator('#wk-tab .sum td').first.inner_text())[1])
    rows = {r.locator('th').inner_text(): int(re.search(r'\d+', r.locator('td').first.inner_text())[0]) for r in page.locator('#wk-tab tbody tr:not(.sum):not(.cr)').all()}
    walk = int(re.search(r'pedestrian street: (\d+) m', page.inner_text('#wk-sum'))[1])
    other = sum(v for k, v in rows.items() if k in {TEXT[f'route.kind.{x}']['en'] for x in ('none_here', 'unknown', 'steps', 'path')})
    assert abs(walk + other - whole) <= 10 * len(rows)

def test_a_house_number_and_a_typed_school_are_understood(visit):
    page = ready(visit(town='athens-1')); page.click('#walk summary'); opened(page); start(page, 'Αχαρνών 25')
    assert page.input_value('#wk-from') == 'Acharnon' and page.inner_text('#wk-msg') == TEXT['route.press_to']['en']
    page.fill('#wk-to', '36ο Δημοτικό'); page.press('#wk-to', 'Enter'); page.locator('#wk-out').wait_for()
    assert page.input_value('#wk-to').startswith('36') and TEXT['route.school_gate']['en'] in page.inner_text('#wk-note')
    page.click('#wk-clear'); assert page.locator('#wk-near').is_disabled()

def test_what_is_typed_stays_in_the_browser(visit):
    page = ready(visit(town='athens-1'), False)      # with the other groups closed, because the lists of problems fetch files of their own
    page.click('#walk summary'); opened(page); places_too(page, 'Evangelismos'); page.wait_for_load_state('networkidle')
    sent = []; page.on('request', lambda r: sent.append(r.url)); before = page.evaluate('JSON.stringify(localStorage)')
    start(page, 'Αχαρνών 25'); choose(page); page.wait_for_timeout(300)
    # a route into another district fetches the streets of that whole district, and its file name is all that the site learns
    assert all(re.fullmatch(re.escape(page.site) + r'athens-[1-7]\.json', u) for u in sent), sent
    assert page.evaluate('JSON.stringify(localStorage)') == before and page.url.endswith('#athens-1')

@pytest.mark.parametrize('locale, lang, width', [('en-GB', 'en', 1280), ('el-GR', 'el', 360)])
def test_the_schools_page_leads_to_the_walk(visit, locale, lang, width):
    page = visit(width, 780, locale=locale); page.goto(page.site + 'schools'); main = page.locator('main:visible')
    main.locator('details[data-town="athens"] > summary').click(); main.locator('a', has_text=TEXT['schools.walk_here'][lang]).first.click()
    opened(page); page.wait_for_function("document.querySelector('#wk-to').value")
    assert page.inner_text('#wk-msg') == TEXT['route.school_start'][lang] and page.inner_text('#msg') == ''
    top = page.locator('#wk-from').bounding_box()['y']; assert (0 if width > 680 else 780 * .42) < top < 780 - 44      # not behind the map
    start(page, 'Πατησίων'); page.locator('#wk-out').wait_for()
    assert TEXT['route.school_gate'][lang] in page.inner_text('#wk-note') and page.evaluate('document.documentElement.scrollWidth') == width and not page.problems
    page.click('#lang'); other = 'el' if lang == 'en' else 'en'; assert TEXT['route.school_choose'][other] == page.locator('#wk-near option').first.inner_text()

def test_every_town_of_the_schools_page_opens_its_routes(visit):
    page = visit(); page.goto(page.site + 'schools'); fold = page.locator('main:visible .fold', has_text=TEXT['schools.walk']['en'])
    links = [a.get_attribute('href') for a in fold.locator('a').all()]; assert links and len(links) == len(B.towns(ROOT / '_site'))
    for href in ('./#lamia/to-school', './#elounda/to-school'):
        assert href in links; page.goto('about:blank'); page.goto(page.site + href[2:]); opened(page)
        assert page.locator('#wk-near').is_visible() and page.inner_text('#wk-msg') == TEXT['route.school_start']['en'] and not page.problems

def test_a_town_without_schools_and_a_wrong_link_do_no_harm(visit):
    page = visit(town='kos/to-school'); opened(page); assert page.locator('#wk-school').is_hidden()
    page.goto('about:blank'); page.goto(page.site + '#athens-1/to-school/1,2'); opened(page)
    assert page.input_value('#wk-to') == '' and page.locator('#wk-school').is_visible() and not page.problems

def test_a_town_without_districts_asks_for_nothing_while_one_types(visit):
    page = ready(visit(town='thessaloniki')); page.click('#walk summary'); opened(page); places_too(page, 'ACHEPA'); page.wait_for_load_state('networkidle')
    sent = []; page.on('request', lambda r: sent.append(r.url)); start(page, 'Εγνατία 25'); choose(page); page.wait_for_timeout(300); assert sent == []

def test_no_walk_is_called_safe():
    for k, v in TEXT.items():
        if k.startswith(('route.school', 'schools.walk')) or k in ('route.middle', 'route.sum.walk'): assert not re.search(r'\bsafe|ασφαλ', v['en'] + v['el']), k
