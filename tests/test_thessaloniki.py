"""Thessaloniki: widths measured on the municipality's base map, which is neither a survey of widths nor dated."""
import again
from conftest import choose, views, details, find
import csv, sys
import town_files
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_thessaloniki as build
from test_map import colours, english, ready

load = lambda n: again.read(ROOT / 'data' / n)
FEATURES = load('thessaloniki.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['thessaloniki']
WALKS = ('basemap_sidewalk_left', 'basemap_sidewalk_right')
WIDTHS = ('basemap_road_width_m', *(f'{k}_m' for k in WALKS))
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_ids_are_unique_and_places_are_inside_the_municipality():
    assert len(ROWS) > 11000 and len({p['id'] for p in ROWS}) == len(ROWS)
    assert not bad(lambda p: p['id'].startswith(f"the-{p['osm_way']}-") and len(p['id']) <= 20 and p['settlement'] == 'thessaloniki')
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (22.89 < x < 23.0 and 40.58 < y < 40.67)]

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/thessaloniki.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in f['properties'].items()} for f in again.read(ROOT / 'data/thessaloniki.geojson', as_published=True)['features']]

def test_every_width_is_from_the_base_map_and_has_enough_readings():
    """A new *_m column fails here until it gets a source of its own."""
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {*WIDTHS, 'length_m', 'clear_passage_m'}
    source = town_files.published(ROOT / 'data')['sources'][TOWN['source']]
    assert source['url'].startswith('https://data.europa.eu/data/datasets/')
    road = lambda p: (p['basemap_road_width_m'] is None) == (p['basemap_road_readings'] is None) and (p['basemap_road_width_m'] is None or build.NARROWEST <= p['basemap_road_width_m'] <= 2 * build.REACH and p['basemap_road_readings'] >= build.FEWEST)
    assert not bad(road)
    for k in WALKS:
        assert not bad(lambda p: p[f'{k}_m'] is None or build.THIN <= p[f'{k}_m'] <= build.WIDEST and p[f'{k}_readings'] >= build.FEWEST and p[f'{k}_to'] in ('wall', 'building'))
        assert not bad(lambda p: p[f'{k}_m'] is not None or p[f'{k}_readings'] is None and p[f'{k}_to'] is None)

def test_it_is_never_called_a_survey_and_unknown_stays_blank():
    assert not bad(lambda p: not any(k.startswith(('survey', 'need')) for k in p) and p['clear_passage_m'] is None)
    assert not bad(lambda p: (p['best_evidence'], p['confidence']) == (('basemap', 'medium') if any(p[k] for k in WIDTHS) else ('unknown', None)))
    assert not bad(lambda p: not any(v in ('', 0, '?', 'none') for v in p.values()))         # nothing says that a sidewalk is missing
    assert not bad(lambda p: p['road_class'] not in ('pedestrian', 'steps') or not any(p[k] for k in WIDTHS))
    assert 'surveyed' not in TOWN and TOWN['tools'] == ['routes'] and 'plan' not in TOWN['views']

STREET = LineString([(0, 0), (60, 0)])
def measure(*drawn, streets=(STREET,), beside=()):
    """(road, left, right) for a street along the x axis; drawn: (kind, y) of lines along it"""
    edges = [LineString([(-5, y), (65, y)]) for _, y in drawn]; kinds = [k for k, _ in drawn]
    road, walk, n = build.readings(STREET, 0, list(streets), STRtree(list(streets)), edges, kinds, STRtree(edges))
    return build.settle(road, n, build.ROAD_SPREAD)[0], build.front(walk[1], n, beside)[0], build.front(walk[-1], n)[0]

KERBS = (('kerb', 3), ('kerb', -4))
def test_measures_from_kerb_to_kerb_and_from_kerb_to_wall():
    assert measure(*KERBS, ('wall', 5), ('building', 8), ('building', -5.2)) == (7, 2, 1.2)
    assert measure(*KERBS, ('kerb', 3.1), ('wall', 5), ('building', -5.2)) == (7, 2, 1.2)     # a kerb stone drawn with two lines

def test_leaves_unclear_places_blank():
    assert measure(('building', 5), ('building', -5)) == (None, None, None)                   # no kerb: missing, or not drawn
    assert measure(*KERBS, ('other', 4), ('building', 5), ('building', -11)) == (7, None, None)     # a planted bed; a deep yard
    assert measure(*KERBS, ('kerb', 5), ('building', 7), ('building', -5)) == (7, None, 1)    # a traffic island, not a sidewalk
    assert measure(*KERBS, ('building', 5), ('building', -5), streets=(STREET, LineString([(0, 2), (60, 2)]))) == (None, None, 1)      # another street comes first

def test_a_building_behind_the_neighbours_wall_is_a_yard():
    walls = [(1.5, 'wall')] * 3
    assert measure(*KERBS, ('building', 7), ('building', -5)) == (7, 4, 1)
    assert measure(*KERBS, ('building', 7), ('building', -5), beside=walls) == (7, None, 1)
    assert measure(*KERBS, ('building', 4.8), ('building', -5), beside=walls) == (7, 1.8, 1)

def test_a_building_behind_the_block_line_of_the_plan_has_a_yard():
    """No wall is drawn: kerb at 3 m, block line at 5, building at 8. The reading of 5 m holds 3 m of the plot."""
    way = lambda front: [(Point(x, 0), (x, front)) for x in (10, 20, 30)]; line = [LineString([(-5, 5), (65, 5)])]; tree = STRtree(line)
    behind = lambda front: build.behind_plan(way(front), line, tree)
    assert behind(8) == pytest.approx(3) and behind(4) == pytest.approx(-1) and behind(-8) is None and build.behind_plan([], line, tree) is None
    assert build.is_yard(5, behind(8), None, []) and not build.is_yard(2.2, behind(5.2), None, []) and not build.is_yard(5, None, None, [])
    assert not build.is_yard(5, 3, None, [(5, 'wall')] * 2) and build.is_yard(5, 3, None, [(5, 'wall'), (2, 'wall')])     # walls that stand as far back, and one that stands nearer
    whole = build.plan_lines([box(0, 0, 10, 10), box(10, 0, 20, 10)])                         # a block cut by the edge of a tile
    assert len(whole) == 1 and whole[0].distance(Point(10, 5)) > 4

def test_a_side_stays_blank_where_the_plan_leaves_doubt():
    """behind: how far the building stands behind the block line; across: the same on the other side of the street."""
    yard = lambda w, behind, across: build.is_yard(w, behind, across, [])
    assert yard(3.5, .7, 1) and not yard(3.5, .7, 0) and not yard(3.5, .3, 1)                 # both sides stand back from their lines
    assert yard(3.5, 1.2, None) and not yard(3.5, .9, None) and yard(3.5, 1.2, 0)             # nothing shows that the plan is off its place
    assert not yard(3.5, 1.2, -1.2) and not yard(3, 3, 0)                                     # drawn off its place; the line lies on the kerb
    assert not yard(1.9, 1.2, 1.2)                                                            # too narrow to hold a yard and a sidewalk
    assert yard(3.5, 1.6, -1.2)                                                               # far behind the line, whatever stands across

def test_a_side_that_is_no_sidewalk_on_the_drawing_stays_blank():
    """Looked at by eye: planted strips between carriageways, strips beside the ring road's barrier, flower beds, fenced front yards, the roadway."""
    rows = {p['id']: p for p in ROWS}
    for name in build.NOT_WALKS: assert rows[f'the-{name[:-1]}'][f"{WALKS['LR'.index(name[-1])]}_m"] is None, name

# --- the page

def opened(page, name='Thessaloniki'):
    choose(page, 'thessaloniki'); page.wait_for_function(f"document.getElementById('ttl').textContent.includes('{name}')")
    return ready(page)

def test_a_visitor_sees_measured_widths_and_how_much_is_unknown(visit):
    page = opened(ready(visit()))
    sides = [(p['length_m'], p[f'{k}_m']) for p in town_files.inside(ROOT / 'data', ROWS) if p['road_class'] not in ('pedestrian', 'steps') for k in WALKS]
    read = sum(m for m, w in sides if w); share = round(100 * sum(m for m, w in sides if w and w < 1.5) / read)
    assert f'{share}%' in page.inner_text('#ttl') and 'could be measured' in page.inner_text('#ttl')
    assert f'{read / 1000:.1f} km' in page.inner_text('#share') and f'{sum(m for m, _ in sides) / 1000:.1f} km' in page.inner_text('#share')
    assert 'not a survey' in page.inner_text('#lead') and colours(page) > 4
    assert {'walk', 'fix', 'road'} <= views(page) and 'No sidewalk' not in page.inner_text('#keys')
    for hidden in ('#about-crete', '#about-chalandri', '#parts'): assert page.locator(hidden).is_hidden(), hidden
    assert page.locator('#walk').is_visible()
    find(page, 'Τσιμισκή'); card = details(page)
    assert 'Real widths, measured by this site on the municipality’s undated map' in card and 'kerb to' in card and 'undefined' not in card and '{' not in card
    page.click('#m-road')
    assert colours(page) > 4 and not page.problems

def test_a_link_opens_thessaloniki_and_the_downloads_are_its_data(visit):
    page = ready(visit()); page.goto('about:blank'); page.goto(page.site + '#thessaloniki')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Thessaloniki')")
    page.click('#g-town > summary'); page.click('#g-sources > summary')
    for button, name in (('#csv', 'thessaloniki.csv'), ('#geo', 'thessaloniki.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (ROOT / 'data' / name).read_bytes()

@pytest.mark.parametrize('width', [360, 1280])
def test_thessaloniki_is_all_greek_and_fits(visit, width):
    page = opened(ready(visit(width, 780, locale='el-GR')), 'Θεσσαλονίκη')
    assert not english(page) - {'CC', 'BY'} and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
