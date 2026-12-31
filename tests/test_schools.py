"""The page of the schools with only narrow or missing sidewalks: every street beside a school counts, and what is unknown is never listed."""
import json, re
from pathlib import Path
import pytest
from conftest import greek_name
from shapely.geometry import Point, Polygon
import build_health, build_school, build_schools as B, near_ramps, town_files
from test_stops import at, street

ROOT = Path(__file__).parent.parent
TOWNS, CLOSED, _, _ = B.load(ROOT / 'data', ROOT / '_site')
FILES, TEXT = town_files.files(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
PAGE = (ROOT / '_site/schools.html').read_text(encoding='utf8')

GROUNDS = {'kind': 'school', 'name': 'x', 'osm': 'way/1', 'xy': at(30, 20), 'outline': [at(5, 6), at(55, 6), at(55, 40), at(5, 40), at(5, 6)]}
front = lambda left='none', right='<1.5': street('a', (0, 0), (60, 0), left, right)
back = lambda left, right, on_foot=None: street('b', (0, 46), (60, 46), left, right, 'B', on_foot)
def state(streets, *schools):
    count = B.town_schools(streets, list(schools or [GROUNDS]))['count']; assert sum(count.values()) <= 1
    return next((k for k, n in count.items() if n), None)

@pytest.mark.parametrize('left, right, on_foot, says', [('<1.5', 'none', None, 'listed'), ('<1.5', '>1.5', None, 'fine'), (None, None, None, 'unknown'), ('none', None, None, 'unknown'),
                                                        (None, None, 'pedestrian street', 'fine'), (None, None, 'steps', 'listed')])
def test_every_street_beside_the_grounds_counts(left, right, on_foot, says):
    assert state([front(), back(left, right, on_foot)]) == says

def test_a_street_that_only_passes_a_corner_or_is_further_away_does_not_count():
    assert state([front(), street('c', (62, -2), (62, -60), '>1.5', '>1.5', 'C'), street('d', (0, 64), (60, 64), '>1.5', '>1.5', 'D')]) == 'listed'
    assert state([street('d', (0, 80), (60, 80), 'none', 'none')]) is None

def test_a_school_drawn_as_a_point_and_several_in_the_same_grounds():
    point = {'kind': 'school', 'name': 'y', 'osm': 'node/1', 'xy': at(30, 20)}
    assert state([front()], point) == 'listed'
    got = B.town_schools([front()], [GROUNDS, point])
    assert got['count']['listed'] == 1 and got['listed'][0]['name'] == 'x, y'

def test_two_schools_at_one_point_are_one_place():
    """The point is the address of a school's page: with two there, the second opened the page of the first, and the MCP server could not tell them apart."""
    two = [{'kind': 'school', 'name': n, 'osm': None, 'xy': at(30, 20)} for n in ('x', 'y', 'x')]; got = B.town_schools([front()], two)
    assert got['count']['listed'] == 1 and got['listed'][0]['name'] == 'x, y'
    grounds = [{**GROUNDS, 'osm': 'way/2', 'name': 'z'}, {**GROUNDS, 'osm': 'relation/3', 'name': 'w'}, {'kind': 'school', 'name': 'y', 'osm': 'node/1', 'xy': at(30, 20)}]
    got = B.town_schools([front()], grounds); assert got['count']['listed'] == 1 and got['listed'][0]['name'] == 'z, w, y'
    for page in ('school', 'hospital', 'stop'):
        for f in (ROOT / '_site' / page).glob('*.json'):
            found = [tuple(s['at']) for s in json.loads(f.read_text(encoding='utf8'))['places']]; assert len(found) == len(set(found)), f

def test_a_school_drawn_in_several_pieces_is_one_place_with_all_its_grounds():
    """OpenStreetMap has the 10th primary school of Chania as three yards. Another school between them, and one of the same name further away, stay apart."""
    yard = lambda x, name, osm: {'kind': 'school', 'name': name, 'osm': osm, 'xy': at(x + 10, 20), 'outline': [at(x, 10), at(x + 20, 10), at(x + 20, 30), at(x, 30), at(x, 10)]}
    pieces = [yard(110, '10ο  ΔΗΜΟΤΙΚΟ', 'way/2'), yard(0, '10ο Δημοτικό', 'way/1'), yard(55, '11ο Δημοτικό', 'way/3'), yard(400, '10ο Δημοτικό', 'way/4')]
    (one, ground), (other, _), (far, _) = sorted(near_ramps.sites(pieces, 'school'), key=lambda s: s[0]['xy']); assert (one['xy'], one['was'], sorted(one['osm'])) == (at(10, 20), [at(120, 20)], ['way/1', 'way/2'])
    assert ground.geom_type == 'MultiPolygon' and ground.area == pytest.approx(800, rel=.02) and Polygon(near_ramps.ring(ground)).buffer(.01).area == pytest.approx(800, rel=.02), 'the way between two pieces takes no room'
    assert 'was' not in other and 'was' not in far
    found = build_school.town_schools([front()], [pieces[0], pieces[1]])['places']; assert len(found) == 1 and found[0]['was'] == [at(120, 20)] and len(found[0]['ground']) > 16

def test_a_health_service_is_there_once_under_a_longer_name_or_in_capitals():
    place = lambda x, name: {'kind': 'health', 'name': name, 'osm': f'node/{x}', 'xy': at(x, 20)}
    kept = build_health.services([place(0, 'Βιοϊατρική - Κέντρο'), place(2, 'Βιοιατρική'), place(60, 'Βιοιατρική'), place(150, 'ΒΙΟΪΑΤΡΙΚΗ')]); assert [p['xy'] for p in kept] == [at(2, 20), at(60, 20)] and kept[0]['was'] == [at(0, 20)] and kept[1]['was'] == [at(150, 20)]
    assert kept[0]['name'] == 'Βιοιατρική', 'the name of the whole, not of a part, whichever comes first'

def test_the_eye_hospital_is_not_named_after_its_new_building():
    places = json.loads((ROOT / '_site/hospital/athens.json').read_text(encoding='utf8'))['places']; found = [p for p in places if (p['name'] or '').startswith('Οφθαλμιατρείο Αθηνών')]
    assert [(p['name'], p['at'], p['was']) for p in found] == [('Οφθαλμιατρείο Αθηνών', [37.97933, 23.7342], [[37.97941, 23.73438]])]

def test_no_name_is_listed_twice_for_one_place():
    """On all the pages of one place, and the points that a joined one had before lead to it only."""
    for page in ('school', 'hospital'):
        for f in (ROOT / '_site' / page).glob('*.json'):
            places = json.loads(f.read_text(encoding='utf8'))['places']; points = [tuple(p) for s in places for p in (s['at'], *s.get('was', []))]; assert len(points) == len(set(points)), f
            for i, a in enumerate(places):
                for b in places[:i]:
                    same = {near_ramps.same_name(n) for n in (a['name'] or '').split(', ')} & {near_ramps.same_name(n) for n in (b['name'] or '').split(', ')} - {''}
                    assert not same or near_ramps.metres(Point(a['at'][::-1])).distance(near_ramps.metres(Point(b['at'][::-1]))) > near_ramps.SAME, (f.name, same)

def test_no_listed_school_has_a_wide_side_in_the_towns_own_columns():
    """Read again from the dataset, not through the open dataset."""
    assert sum(len(t['listed']) for t in TOWNS.values()) > 20
    for n, t in TOWNS.items():
        rows = {f['properties']['id']: f['properties'] for f in json.loads((ROOT / f"data/{FILES[n]['map'].get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']}
        for x in t['listed']:
            assert x['streets']
            for s, sides in x['streets']:
                p = rows[s['id']]; assert all(v in ('none', 'narrow') for _, v, _ in sides)
                classes = [p.get(f'survey_sidewalk_{side}_class_m') for side in ('left', 'right')]
                if p.get('existing_source'): continue      # a study goes before the survey
                assert not any(c and c != 'none' and (c[0] in '>≥' or float(re.findall(r'[\d.]+', c)[-1]) > t['limit']) for c in classes), (n, x['name'], classes)

def test_the_page_has_every_town_and_school_in_both_languages():
    for lang in ('en', 'el'):
        main = re.search(rf'<main lang="{lang}".*?</main>', PAGE, re.S)[0]
        for n, t in TOWNS.items(): assert (f'data-town="{n}"' in main) == bool(sum(t['count'].values())), n
        assert main.count('<li data-missing') == sum(len(t['listed']) for t in TOWNS.values()) and '{' not in main and 'None' not in main
        for link in ('href="stops"', 'href="./#athens"', *(f'href="./#{n}"' for n in CLOSED)): assert link in main
    assert not re.search('accessible|προσβάσιμ', PAGE) and '/schools"' in PAGE
    script = ''.join((ROOT / f'scripts/{n}.py').read_text(encoding='utf8') for n in ('build_schools', 'build_stops'))      # counted() is there
    for k in TEXT:
        if k.startswith('schools.'): assert k.removeprefix('schools.') in script or f"'{k.split('.')[-1]}'" in script, k

@pytest.mark.parametrize('locale, lang, width', [('en-GB', 'en', 1280), ('el-GR', 'el', 390)])
def test_visitors_reach_it_from_the_map_and_open_a_street(visit, locale, lang, width):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="panel.places"]'); page.wait_for_url('**/schools')
    assert page.inner_text('main:visible h1') == TEXT['schools.heading'][lang] and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('main:visible details[data-town="athens"] > summary'); link = page.locator('main:visible details[data-town="athens"] li a').first; name = greek_name(link)
    link.click(); page.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=name)
    assert page.get_attribute('#town', 'data-town') == 'athens' and page.problems == []
