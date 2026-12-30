"""Chaidari: classes read from a small picture, in which the colours of the two sides of a street mix."""
import csv, json, random, sys
from collections import Counter
from pathlib import Path
import numpy as np
from shapely.geometry import LineString
from conftest import choose, details
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import read_sides

load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
ROWS = [f['properties'] for f in load('data/chaidari.geojson')['features']]
TOWN = load('data/towns/chaidari.json')
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')

def metres(rows=ROWS):
    m = Counter()
    for p in rows:
        for k in WALKS: m[p[k]] += p['length_m']
    return m

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/chaidari.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_the_plan_gives_its_own_sidewalk_classes_and_no_other_width():
    ids = [p['id'] for p in ROWS]
    assert len(set(ids)) == len(ids)
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *WALKS, 'clear_passage_m'}
    assert {p[k] for p in ROWS for k in WALKS} == {None, 'none', '<1.0', '1.0-1.5', '1.6-2.0', '>2.0'}
    assert all(p['clear_passage_m'] is None for p in ROWS)
    source = TOWN['sources'][TOWN['map']['source']]
    assert source['url'].startswith('https://www.haidari.gr/') and 'PDF pages 21 and 22' in source['title']

def test_what_could_not_be_read_is_unknown():
    for p in ROWS:
        known = any(p[k] for k in WALKS) or p['survey_pedestrian_street']
        assert (p['best_evidence'], p['confidence'], bool(p['survey_date'])) == (('survey', 'medium', True) if known else ('unknown', None, False)), p['id']
        assert not (p['survey_pedestrian_street'] and any(p[k] for k in WALKS)), p['id']
    assert 10000 < sum(v for k, v in metres().items() if k) < 16000

def test_known_streets_have_their_class():
    """Read by eye on the map. The plan names the two pedestrian streets on page 20."""
    main = lambda name: metres(p for p in ROWS if p['street_name'] == name).most_common(1)[0][0]
    assert main('Συνταγματάρχου Δαβάκη') == main('Σάμου') == '<1.0' and main('Δόξης') == '1.0-1.5'
    walkers = {p['street_name'] for p in ROWS if p['survey_pedestrian_street']}
    assert {'Στρ. Καραϊσκάκη', 'Ηρώων Πολυτεχνείου'} <= walkers

def test_colours_that_mix_are_told_apart():
    """A made-up map with 5 m pixels: streets 100 m apart, each with a random pair of classes, a little out of place, stored as JPEG."""
    classes = {'<1.0': (250, 0, 68), '1.0-1.5': (255, 118, 0), '1.6-2.0': (116, 230, 0)}; pick = random.Random(4)
    ground = np.full((160, 160, 3), 232, np.uint8); A = np.array([[5, 0], [0, 5], [0, 800]]); stored = dict(quality=90, subsampling=2)
    lines = [LineString([(x, y), (x + 55, y + pick.randint(-20, 20))]) for x in range(60, 700, 80) for y in range(60, 760, 60)]
    truth = [(pick.choice(list(classes)), pick.choice(list(classes))) for _ in lines]
    rgb = read_sides.redraw(ground, classes, A, lines, truth, 1.8, 8.7, stored, [pick.uniform(-3, 3) for _ in lines])
    assert all(read_sides.lined(rgb, list(classes.values()), A, l) for l in lines)
    got, *_ = read_sides.compare(rgb, classes, A, lines, 1.8, 8.7, 9, stored)
    pairs = [(a, b) for t, g in zip(truth, got) for a, b in zip(t, g) if b]
    assert len(pairs) > 1.4 * len(lines) and sum(a == b for a, b in pairs) > .94 * len(pairs)
    assert not read_sides.lined(ground, list(classes.values()), A, lines[0])

def test_a_single_line_between_the_two_sides_is_seldom_put_on_the_wrong_one():
    """The picture can be 3 m out of place, so a line on the left and one on the right look much the same. A side counts only when the mirrored drawing is clearly worse,
    and a street without an answer still counts as one that shows a line."""
    classes = {'<1.0': (250, 0, 68), '1.0-1.5': (255, 118, 0), '1.6-2.0': (116, 230, 0)}; pick = random.Random(5); names = list(classes)
    ground = np.full((160, 160, 3), 232, np.uint8); A = np.array([[5, 0], [0, 5], [0, 800]]); stored = dict(quality=90, subsampling=2)
    lines = [LineString([(x, y), (x + 55, y + pick.randint(-20, 20))]) for x in range(60, 700, 80) for y in range(60, 760, 60)]
    truth = [(names[n % 3], None) if n % 2 else (None, names[n % 3]) for n in range(len(lines))]
    rgb = read_sides.redraw(ground, classes, A, lines, truth, 1.8, 8.7, stored, [pick.uniform(-3, 3) for _ in lines])
    got, _, shows = read_sides.compare(rgb, classes, A, lines, 1.8, 8.7, 9, stored)
    assert sum(any(a and not b for a, b in zip(g, t)) for g, t in zip(got, truth)) < .2 * len(lines) and sum(shows) > .9 * len(lines)      # a third without the rule

def test_a_visitor_opens_the_town(visit):
    page = ready(visit()); choose(page, 'chaidari'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Chaidari')"); ready(page)
    m = metres(p for p in ROWS if not p['survey_pedestrian_street']); del m[None]
    assert f"{round(100 * (m['none'] + m['<1.0'] + m['1.0-1.5']) / sum(m.values()))}%" in page.inner_text('#ttl') and colours(page) > 2
    assert '1.6–2.0 m' in page.inner_text('#keys') and 'not clear passage' in page.inner_text('#about-chaidari')
    # the plan's class goes up to 1.5 m, and the next one starts at 1.6 m
    worst = (ROOT / '_site/worst/chaidari.html').read_text(encoding='utf8'); question = (ROOT / '_site/chaidari-question.json').read_text(encoding='utf8')
    assert '1.5 m wide or less' in page.inner_text('#ttl') and 'wider than 1.5 m on either side' in worst and 'under 1.5 m' not in worst and 'κάτω από 1,5 μ.' not in worst + question
    assert 'obility plan' in details(page, 'obility plan') and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit):
    page = ready(visit(360, 780, locale='el-GR')); choose(page, 'chaidari'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Χαϊδαρίου')"); ready(page)
    assert not english(page) - {'PDF', 'CC', 'BY', 'Lever', 'JPEG'}, english(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
