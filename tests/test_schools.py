"""The page of the schools with only narrow or missing sidewalks: every street beside a school counts, and what is unknown is never listed."""
import json, re
from pathlib import Path
import pytest
import build_schools as B, town_files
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
    script = (ROOT / 'scripts/build_schools.py').read_text(encoding='utf8')
    for k in TEXT:
        if k.startswith('schools.') and k != 'schools.link': assert k.removeprefix('schools.') in script or f"'{k.split('.')[-1]}'" in script, k

@pytest.mark.parametrize('locale, lang, width', [('en-GB', 'en', 1280), ('el-GR', 'el', 390)])
def test_visitors_reach_it_from_the_map_and_open_a_street(visit, locale, lang, width):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="schools.link"]'); page.wait_for_selector('main:visible h1')
    assert page.inner_text('main:visible h1') == TEXT['schools.title'][lang] and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('main:visible details[data-town="athens"] > summary'); link = page.locator('main:visible details[data-town="athens"] li a').first; name = link.inner_text()
    link.click(); page.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=name)
    assert page.get_attribute('#town', 'data-town') == 'athens' and page.problems == []
