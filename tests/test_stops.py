"""The page of the bus stops with narrow or missing sidewalks: what counts, and that every stop on it follows from the town's own file."""
import json, re
from pathlib import Path
import pytest
from conftest import greek_name
import build_stops as B, town_files
from pyproj import Transformer

ROOT = Path(__file__).parent.parent
TOWNS, CLOSED, _, _ = B.load(ROOT / 'data', ROOT / '_site')
FILES, TEXT = town_files.files(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
PAGE = (ROOT / '_site/stops.html').read_text(encoding='utf8')
to_ll = Transformer.from_crs(2100, 4326, always_xy=True).transform
at = lambda x, y: list(to_ll(476000 + x, 4203000 + y))      # metres from a point in Athens

CLASS = {'none': (0, 0, 'none'), '<1.0': (None, 1.0, 'class'), '<1.5': (None, 1.5, 'class'), '1.0-2.0': (1.0, 2.0, 'class'), '>1.5': (1.5, None, 'class')}
def street(id, a, b, left, right, name='A', on_foot=None):
    widths = [dict(part='sidewalk', side=side, state='existing', kind='surveyed', source='s', as_published=c, **dict(zip(('min_m', 'max_m', 'figure'), CLASS[c]))) for side, c in (('left', left), ('right', right)) if c]
    return dict(id=id, street_name=name, on_foot=on_foot, line=[at(*a), at(*b)], left_faces='north', right_faces='south', widths=widths)
def found(streets, *stops):
    return B.town_stops(streets, [{'kind': 'bus_stop', 'name': n, 'xy': at(x, y)} for n, x, y in stops])

@pytest.mark.parametrize('left, right, state', [('none', 'none', 'listed'), ('none', '<1.5', 'listed'), ('<1.5', '<1.5', 'listed'), ('<1.5', None, 'unknown'), ('none', None, 'unknown'), (None, None, 'unknown'),
                                                ('<1.5', '>1.5', 'fine'), ('none', '>1.5', 'fine'), (None, '>1.5', 'fine')])
def test_missing_is_not_unknown_and_both_sides_must_be_bad(left, right, state):
    got = found([street('a', (0, 0), (60, 0), left, right)], ('x', 30, 3))
    assert got['count'] == {'listed': 0, 'fine': 0, 'unknown': 0, state: 1} and len(got['listed']) == (state == 'listed')

def test_the_limit_follows_the_towns_own_classes():
    got = found([street('a', (0, 0), (60, 0), '1.0-2.0', '<1.0'), street('b', (0, 99), (60, 99), '<1.0', '<1.0', 'B')], ('x', 30, 3), ('y', 30, 97))
    assert got['limit'] == 1.0 and [x['name'] for x in got['listed']] == ['y'] and got['count']['fine'] == 1

def test_a_stop_belongs_to_the_nearest_street_even_when_nobody_read_it():
    got = found([street('a', (0, 0), (60, 0), None, None), street('b', (0, 14), (60, 14), 'none', 'none', 'B')], ('x', 30, 3), ('far', 30, 40))
    assert got['count'] == {'listed': 0, 'fine': 0, 'unknown': 1}

def test_at_a_corner_both_streets_must_be_bad():
    for other, state in (('>1.5', 'unknown'), ('none', 'listed')):
        assert found([street('a', (0, 0), (60, 0), 'none', 'none'), street('b', (64, 3), (64, 60), other, other, 'B')], ('x', 60, 3))['count'][state] == 1

def test_the_middle_of_a_divided_road_is_not_a_side():
    """Two carriageways, drawn in opposite directions: the left side of each faces the other."""
    for outer, state in (('>1.5', 'fine'), ('<1.5', 'listed'), (None, 'unknown')):
        assert found([street('a', (60, 0), (0, 0), 'none', outer), street('b', (0, -12), (60, -12), 'none', '<1.5')], ('x', 30, 3))['count'][state] == 1

def test_pedestrian_streets_are_left_out_and_a_stop_entered_twice_counts_once():
    assert sum(found([street('a', (0, 0), (60, 0), None, None, on_foot='steps')], ('x', 30, 3))['count'].values()) == 0
    assert found([street('a', (0, 0), (60, 0), 'none', 'none')], ('x', 30, 3), ('x', 32, 3), ('x', 30, -9))['count']['listed'] == 2

def test_every_listed_stop_follows_from_the_towns_own_columns():
    """Read again from the dataset, not through the open dataset. A divided road has its two sides on two rows, so the row of the stop needs one of them."""
    assert sum(len(t['listed']) for t in TOWNS.values()) > 50
    for n, t in TOWNS.items():
        rows = {f['properties']['id']: f['properties'] for f in json.loads((ROOT / f"data/{FILES[n]['map'].get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']}
        def bad(p, side):
            c, high = p.get(f'survey_sidewalk_{side}_class_m'), p.get(f'survey_sidewalk_{side}_max_m')
            if p.get(f'existing_sidewalk_{side}_max_m') is not None: c, high = None, p[f'existing_sidewalk_{side}_max_m']
            if c: return c == 'none' or c[0] not in '>≥' and float(re.findall(r'[\d.]+', c)[-1]) <= t['limit']
            return high is not None and high < t['limit']
        for x in t['listed']:
            sides = [bad(rows[x['stretch']['id']], s) for s in ('left', 'right')]
            assert any(sides) and x['missing'] == sum(v == 'none' for _, v, _ in x['sides']), (n, x['name'])
            assert all(v in ('none', 'narrow') and w for _, v, w in x['sides'])

def test_terms_keep_some_towns_out():
    assert {'lamia', 'larissa'} <= set(CLOSED) and not set(CLOSED) & set(TOWNS)
    for n in CLOSED: assert not FILES[n]['open_data']['town']['in_combined_file'] and f'data-town="{n}"' not in PAGE

def test_the_page_has_every_town_and_stop_in_both_languages():
    for lang in ('en', 'el'):
        main = re.search(rf'<main lang="{lang}".*?</main>', PAGE, re.S)[0]
        for n, t in TOWNS.items(): assert f'data-town="{n}"' in main and main.count(f'href="./#{n}/') + len(re.findall(rf'href="\./#{n}-\d/', main)) == len(t['listed']), n
        assert '{' not in main and 'None' not in main
    assert not re.search('accessible|προσβάσιμ', PAGE)
    script = (ROOT / 'scripts/build_stops.py').read_text(encoding='utf8')
    for k in TEXT:
        if k.startswith('stops.'): assert k.removeprefix('stops.') in script or k.split('.')[1] == 'side' or f"'{k.split('.')[-1]}'" in script, k

@pytest.mark.parametrize('locale, title, width', [('en-GB', 'at bus stops', 1280), ('el-GR', 'στις στάσεις', 390)])
def test_visitors_reach_it_from_the_map_and_a_stop_opens_its_street(visit, locale, title, width):
    page = visit(locale=locale, width=width); lang = locale[:2]
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="panel.places"]'); page.click(f'main[lang={lang}] .tabs a[href$="stops"]'); page.wait_for_url('**/stops'); page.wait_for_selector(f'main[lang={lang}] h1')
    assert title in page.locator('main:visible h1').inner_text() and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('main:visible details[data-town="athens"] > summary'); row = page.locator('main:visible details[data-town="athens"] li a').first; name = greek_name(row.locator('> span'))
    row.click(); page.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=name)
    assert page.get_attribute('#town', 'data-town') == 'athens' and page.problems == []

def test_a_stop_leads_to_the_button_for_who_cannot_pass(visit):
    """Every row is about a narrow or missing sidewalk, so the map opens with "I can't pass here" in sight and the letter after it."""
    links = re.findall(r'<li data-missing="\d"><a href="([^"]+)"><b>.*?</b><span>(?:<span[^>]*>)?([^<]+)', PAGE); assert links and all(l.endswith('/here') for l, n in links) and not {n for _, n in links} & set(TEXT['stops.street'].values())      # a street without a name says where it is
    page = visit(width=390, height=844); page.goto('about:blank'); page.goto(page.site + next(l for l, n in links if l.endswith('/here'))[2:]); page.locator('#cant.asked #cant-press').wait_for()
    assert page.locator('#cant p').count() == 1 and page.locator('#cant-press').bounding_box()['y'] < 700 and not re.search('here$', page.url) and page.problems == []
