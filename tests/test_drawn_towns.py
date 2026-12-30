"""Kalamaria and Stavroupoli: widths measured on the lines of the town's own map server, which are neither a survey of widths nor dated."""
import csv, json, sys
from pathlib import Path
import pytest
import town_files
from conftest import choose, details
from shapely.geometry import LineString
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_drawn_towns as build
from build_thessaloniki import FEWEST, NARROWEST, REACH, THIN, WIDEST

NAMES = {'kalamaria': ('In Kalamaria', 'Στην Καλαμαριά'), 'stavroupoli': ('In Stavroupoli', 'Στη Σταυρούπολη')}
FEATURES = {t: json.loads((ROOT / f'data/{t}.geojson').read_text(encoding='utf8'))['features'] for t in build.TOWNS}
ROWS = {t: [f['properties'] for f in fs] for t, fs in FEATURES.items()}
WALKS = ('basemap_sidewalk_left', 'basemap_sidewalk_right')
WIDTHS = ('basemap_road_width_m', *(f'{k}_m' for k in WALKS))
towns = pytest.mark.parametrize('town', build.TOWNS)
bad = lambda town, test: [p['id'] for p in ROWS[town] if not test(p)][:10]

@towns
def test_the_two_files_hold_the_same_streets_inside_the_town(town):
    rows, (key, (south, west), (north, east)) = ROWS[town], (build.TOWNS[town]['key'], *town_files.towns(ROOT / 'data')[town]['bounds'])
    with open(ROOT / f'data/{town}.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in rows]
    assert len(rows) > 2500 and len({p['id'] for p in rows}) == len(rows) and not bad(town, lambda p: p['id'].startswith(f"{key}-{p['osm_way']}-") and p['settlement'] == town)
    assert not [1 for f in FEATURES[town] for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

@towns
def test_every_width_is_measured_on_the_town_s_map_with_enough_readings(town):
    assert {k for p in ROWS[town] for k in p if k.endswith('_m')} == {*WIDTHS, 'length_m', 'clear_passage_m'}
    source = town_files.published(ROOT / 'data')['sources'][town]['url']
    assert build.TOWNS[town]['layers'][0][0].startswith(source + '/')
    assert not bad(town, lambda p: p['basemap_road_width_m'] is None or NARROWEST <= p['basemap_road_width_m'] <= 2 * REACH and p['basemap_road_readings'] >= FEWEST)
    for k in WALKS:
        assert not bad(town, lambda p: p[f'{k}_readings'] is None and p[f'{k}_to'] is None if p[f'{k}_m'] is None else THIN <= p[f'{k}_m'] <= WIDEST and p[f'{k}_readings'] >= FEWEST and p[f'{k}_to'] in ('wall', 'building'))

@towns
def test_unknown_stays_blank_and_nothing_is_called_a_survey(town):
    assert not bad(town, lambda p: not any(k.startswith(('survey', 'need')) for k in p) and p['clear_passage_m'] is None and not any(v in ('', 0, 'none') for v in p.values()))
    assert not bad(town, lambda p: p['road_class'] not in ('pedestrian', 'steps') or not any(p[k] for k in WIDTHS))
    assert not bad(town, lambda p: (p['best_evidence'], p['confidence']) == (('basemap', 'medium') if any(p[k] for k in WIDTHS) else ('unknown', None)))
    assert 'surveyed' not in town_files.towns(ROOT / 'data')[town]

def street(**drawn):
    """((road, readings), left, right) of one street along the x axis, 60 m long, with lines along it at these heights"""
    found = {k: [LineString([(-5, y), (65, y)]) for y in drawn.get(k, ())] for k in ('kerb', 'wall', 'building', 'other', 'block')}
    found['block'] = [LineString([(-5, y), (65, y), (65, y + (20 if y > 0 else -20)), (-5, y + (20 if y > 0 else -20)), (-5, y)]) for y in drawn['block']]
    got, = build.measure([('1', {'highway': 'residential'}, '', 0, LineString([(0, 0), (60, 0)]))], found)
    return got[0][0], got[1][0], got[2][0]

def test_a_building_counts_only_on_the_line_of_its_block():
    assert street(kerb=(3, -3), building=(5, -8), block=(5.2, -5)) == (6, 2, None)          # the right one has a yard in front
    assert street(kerb=(3, -3), wall=(-5,), building=(8, -8), block=(5, -5)) == (6, None, 2)

def test_a_kerb_behind_a_city_block_is_that_of_the_next_street():
    """Two stretches of Kalamaria were once 24.6 and 27.2 m wide, because the kerb on their own side is not drawn. The plan's blocks reach some metres into real streets."""
    assert street(kerb=(3, -22), block=(-2,)) == (None, None, None) and street(kerb=(3, -7), block=(-2,))[0] == 10
    assert not [p['id'] for p in ROWS['kalamaria'] if p['id'] in ('kma-16769176-2', 'kma-164629436-0') and p['basemap_road_width_m']]

def test_a_side_that_is_the_roadway_on_the_drawing_stays_blank():
    """Looked at by eye: the kerb that was read belongs to the sidewalk across the street."""
    rows = {p['id']: p for ps in ROWS.values() for p in ps}
    assert build.NOT_WALKS
    for name in build.NOT_WALKS: assert rows[name[:-1]][f"basemap_sidewalk_{'left' if name[-1] == 'L' else 'right'}_m"] is None, name

def test_a_line_that_is_not_for_publication_is_not_used(tmp_path):
    shape = {'paths': [[[0, 0], [1, 1]]]}
    rows = [dict(attributes={'Eidos': k, 'Koinopoiisi': p}, geometry=shape) for k, p in (('Κράσπεδο', 'Ναι'), ('Κράσπεδο', 'Όχι'), ('Μανδρότοιχος', None), ('Φρεάτιο', 'Ναι'))]
    (tmp_path / 'layer_0.json').write_text(json.dumps(rows), encoding='utf8')
    found = build.drawing(tmp_path, [('', None)])
    assert {k: len(v) for k, v in found.items() if v} == {'kerb': 1, 'wall': 1}

def opened(page, town, name):
    choose(page, town); page.wait_for_function("n => document.getElementById('ttl').textContent.includes(n)", arg=name)
    return ready(page)

@towns
def test_a_visitor_sees_measured_widths_and_how_much_is_unknown(visit, town):
    page = opened(ready(visit()), town, NAMES[town][0])
    sides = [(p['length_m'], p[f'{k}_m']) for p in ROWS[town] if p['road_class'] not in ('pedestrian', 'steps') for k in WALKS]
    read = sum(m for m, w in sides if w); share = round(100 * sum(m for m, w in sides if w and w < 1.5) / read)
    assert f'{share}%' in page.inner_text('#ttl') and f'{read / 1000:.1f} km' in page.inner_text('#share') and 'not a survey' in page.inner_text('#lead')
    assert colours(page) > 3 and 'undefined' not in details(page) and '{' not in details(page)
    page.click('#m-road'); assert colours(page) > 3 and not page.problems

@towns
@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, town, width):
    page = opened(ready(visit(width, 780, locale='el-GR')), town, NAMES[town][1])
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
