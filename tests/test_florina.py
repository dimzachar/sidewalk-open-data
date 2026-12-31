"""Florina: the centre, read from a picture that draws a street as a strip with a coloured line on each edge."""
import csv, json, random, sys
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString
from conftest import choose, find, details
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_florina as build

load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
ROWS = [f['properties'] for f in load('data/florina.geojson')['features']]
TOWN = load('data/towns/florina.json')
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')

def metres(rows=ROWS):
    m = Counter()
    for p in rows:
        for k in WALKS: m[p[k]] += p['length_m']
    return m

def wide(rows):
    m = metres(rows); del m[None]
    return (m['1.6-2.0'] + m['>2.0']) / sum(m.values())

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/florina.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_the_plan_gives_its_own_sidewalk_classes_and_no_other_width():
    ids = [p['id'] for p in ROWS]
    assert len(set(ids)) == len(ids)
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *WALKS, 'clear_passage_m'}
    assert {p[k] for p in ROWS for k in WALKS} == {None, *(name for name, _ in build.COLOURS)}
    assert all(p['clear_passage_m'] is None for p in ROWS)
    source = TOWN['sources'][TOWN['map']['source']]
    assert source['url'] == build.PLAN and f'PDF pages {build.PAGE} and 52' in source['title']      # the second is the map of obstacles

def test_the_survey_date_is_left_blank_because_the_plan_does_not_state_it():
    assert {p['survey_date'] for p in ROWS} == {None} and TOWN['map']['surveyed'] == 'undated'

def test_what_could_not_be_read_is_unknown():
    for p in ROWS:
        assert (p['best_evidence'], p['confidence']) == (('survey', 'medium') if any(p[k] for k in WALKS) else ('unknown', None)), p['id']
    assert 13000 < sum(v for k, v in metres().items() if k) < 18000

def test_a_side_that_is_the_edge_of_the_next_street_stays_blank():
    """Compared with the map by eye."""
    for name, side in build.MISREAD.items():
        assert [p[WALKS[0 if side == 1 else 1]] for p in ROWS if p['id'] == f'flo-{name}'] == [None], name

def test_on_the_river_road_the_side_of_the_river_is_the_one_drawn():
    """Compared with both maps by eye: the first 52 m of Ελευθερίας have one coloured line, beside the river. The road runs on with the same mark on that side."""
    assert build.MOVED == {'87704013-1'}
    first, after = (next(p for p in ROWS if p['id'] == f'flo-87704013-{n}') for n in (1, 2))
    assert first['left_side_is'] == after['left_side_is'] == 'north'
    for k in (WALKS[0], 'survey_sidewalk_left_obstacles'): assert first[k] == after[k] is not None, k
    assert first[WALKS[1]] is None and first['survey_sidewalk_right_obstacles'] is None

def test_the_reading_agrees_with_what_the_plan_says_in_words():
    """Page 50: the shopping streets are mostly over 1.5 m wide. Page 49: most of the others are narrower."""
    shops = {'Μεγάλου Αλεξάνδρου', 'Νικολάου Χάσου', '25ης Μαρτίου', 'Στέφανου Δραγούμη'}
    assert all(wide([p for p in ROWS if p['street_name'] == s]) > .5 for s in shops)
    assert wide([p for p in ROWS if p['street_name'] not in shops]) < .5

# --- the reading

A = np.array([[.755, 0], [0, .755], [0, 600]])

def drawn(streets, truth, moved):
    """A made-up map: each street a white strip on grey, with a black line on each edge or a line in the colour of its class."""
    im = Image.new('RGB', (800, 800), (205, 205, 205)); pen = ImageDraw.Draw(im); names = dict(build.COLOURS)
    for line, answer, away in zip(streets, truth, moved):
        xy = lambda d: [tuple(q) for q in build.read_sides.pixels(np.array(line.offset_curve(away + d).coords), A)]
        pen.line(xy(0), fill=(255, 255, 255), width=16)
        for side, name in zip((1, -1), answer): pen.line(xy(side * 6), fill=names[name] if name else (0, 0, 0), width=3)
    return np.array(im)

def test_the_colour_of_each_edge_is_read_even_where_the_strip_is_out_of_place():
    pick = random.Random(2); names = [n for n, _ in build.COLOURS]
    streets = [LineString([(x, y), (x + 60, y + pick.randint(-15, 15))]) for x in range(30, 500, 80) for y in range(40, 560, 45)]
    truth = [(pick.choice(names), pick.choice(names)) for _ in streets]; right = seen = 0
    ink, classes, _ = build.layers(drawn(streets, truth, [pick.uniform(-6, 6) for _ in streets]))
    for line, answer in zip(streets, truth):
        found = build.strip(*build.across(ink, A, line)); got = build.read(line, A, ink, classes, found) if found else {}
        for side, name in zip((1, -1), answer):
            k = got.get(side); seen += k is not None; right += k is not None and names[k] == name
    assert seen > .9 * 2 * len(streets) and right > .95 * seen

def test_a_black_edge_and_a_place_without_a_strip_say_nothing():
    street = LineString([(100, 300), (200, 300)])
    ink, classes, _ = build.layers(drawn([street], [(None, '>2.0')], [0])); found = build.strip(*build.across(ink, A, street))
    got = build.read(street, A, ink, classes, found)
    assert got[1] is None and build.COLOURS[got[-1]][0] == '>2.0'
    assert build.strip(*build.across(ink, A, LineString([(100, 100), (200, 100)]))) is None

def test_two_streets_in_one_strip_are_not_told_apart():
    a, b, far = (LineString([(0, y), (100, y)]) for y in (0, 4, 80))
    assert build.shared({0: (2, 6), 1: (-2, 6), 2: (0, 6)}, [a, b, far]) == {(0, 1), (0, -1), (1, 1), (1, -1)}
    side_by_side = [LineString([(0, 0), (100, 0)]), LineString([(0, 12), (100, 12)])]
    assert build.shared({0: (0, 6), 1: (0, 6)}, side_by_side) == {(0, 1), (1, -1)}

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = ready(visit()); choose(page, 'florina'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Florina')"); ready(page)
    assert f'{round(100 * (1 - wide(ROWS)))}%' in page.inner_text('#ttl') and colours(page) > 2
    assert '1.6–2.0 m' in page.inner_text('#keys') and 'not clear passage' in page.inner_text('#about-florina')
    assert 'Real widths, recorded by September 2021' in details(page, 'Real widths') and 'undated' not in details(page) and not page.problems

def test_a_street_with_two_narrow_sides_says_so_without_a_year(visit):
    page = ready(visit()); choose(page, 'florina'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Florina')"); ready(page)
    find(page, 'Ταγματάρχη Ναούμ')
    page.wait_for_function("document.getElementById('card').textContent.includes('Neither sidewalk is wider than 1.5 m')")
    assert 'undated' not in details(page) and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit):
    page = ready(visit(360, 780, locale='el-GR')); choose(page, 'florina'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Φλώρινας')"); ready(page)
    assert not english(page) - {'PDF'}, english(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
