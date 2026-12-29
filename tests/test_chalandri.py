"""Chalandri: the classes of the municipality's own map, read from a picture, and for some blocks of Kato Chalandri widths measured on its sidewalk outlines."""
from conftest import choose, find, views, details
import csv, json, random, sys
from collections import Counter
import town_files
from pathlib import Path
import numpy as np
import pytest
from shapely.geometry import LineString
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_chalandri, read_pairs

load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('chalandri.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['chalandri']
USUAL = ('outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m')
WIDEST = ('outline_sidewalk_left_widest_m', 'outline_sidewalk_right_widest_m')
CLASS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
CLASSES = {'none', '<1.0', '1.0-1.5', '1.5-2.0', '2.0-2.5', '>2.5'}
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/chalandri.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_the_whole_municipality_is_in_the_data_and_the_first_blocks_keep_their_names():
    ids = [p['id'] for p in ROWS]
    assert len(set(ids)) == len(ids) > 3000 and max(map(len, ids)) <= 20 and all(i.startswith('chal-') for i in ids)
    (south, west), (north, east) = TOWN['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]
    # links to these streets were shared before the rest of the town came
    assert {'chal-16945471-0'} <= set(ids) and sum(any(p[k] for k in USUAL) for p in ROWS) > 220

def test_every_width_has_one_source():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *USUAL, *WIDEST, *CLASS, 'clear_passage_m'}
    assert {p[k] for p in ROWS for k in CLASS} == CLASSES | {None}
    for usual, widest, read in zip(USUAL, WIDEST, CLASS):
        assert not bad(lambda p: (p[usual] is None) == (p[widest] is None))
        assert not bad(lambda p: p[usual] is None or 0 < p[usual] <= p[widest] + .02 and p[widest] <= 5.93)      # the largest the layer gives
        assert not bad(lambda p: p[usual] is None or p[read] is None)
    assert TOWN['layer'].startswith('https://services.chalandri.gr/geoserver/Dimos_Chalandriou/')
    source = town_files.published(ROOT / 'data')['sources'][TOWN['source']]
    assert source['url'].endswith('/SAP_Xalandriou_P1.pdf') and 'PDF page 111' in source['title']
    outlined = [f for f in FEATURES if any(f['properties'][k] for k in USUAL)]      # the layer ends at 23.7901-23.8008 E, 38.0107-38.0179 N; a street may run on for one stretch
    assert not [f['properties']['id'] for f in outlined for x, y in f['geometry']['coordinates'] if not (23.789 < x < 23.802 and 38.010 < y < 38.019)]

def test_unknown_stays_unknown():
    drawn, read = (lambda p: any(p[k] for k in USUAL)), (lambda p: any(p[k] for k in CLASS) or bool(p['survey_pedestrian_street']))
    assert not bad(lambda p: (p['best_evidence'], p['confidence']) == (('outline', 'medium') if drawn(p) else ('survey', 'medium') if read(p) else ('unknown', None)))
    assert not bad(lambda p: p['survey_date'] == ('2018' if read(p) else None) and p['clear_passage_m'] is None)
    assert not bad(lambda p: not any(v in ('', 0, '?') for v in p.values()))
    assert not bad(lambda p: not (p['survey_pedestrian_street'] and any(p[k] for k in CLASS)))
    assert not bad(lambda p: p['road_class'] not in ('pedestrian', 'steps') or not any(p[k] for k in (*USUAL, *CLASS)))
    assert TOWN['surveyed'] == '2018' and TOWN['views'] == ['walk', 'fix'] and TOWN['tools'] == ['routes']

def classes(street, *sides):
    m = Counter()
    for p in ROWS:
        for k, lies in zip(CLASS, ('left_side_is', 'right_side_is')):
            if p['street_name'] == street and p[k] and (not sides or p[lies] in sides): m[p[k]] += p['length_m']
    return m

def test_known_streets_have_their_class():
    """The plan describes these streets from visits too (PDF pages 244 to 293), and gives the widths of their sidewalks from the narrowest to the widest."""
    visited = {'Κωστή Παλαμά': (1.5, 1.7), 'Ζαν Μωρεάς': (2, 2), 'Μεταμορφώσεως': (1.8, 4.8), 'Παπάγου': (1.5, 1.5), 'Δαναΐδων': (1.7, 2.9), 'Μαραθώνος': (3, 3), 'Ανδρέα Παπανδρέου': (1.7, 5),
               'Σολωμού': (1.5, 2), 'Αριστοφάνους': (1.4, 2), 'Ήβης': (1.5, 1.7), 'Κώστα Βάρναλη': (1.5, 4), 'Ροδόπης': (1.2, 1.8)}
    span = {'none': (0, 0), '<1.0': (.01, 1), '1.0-1.5': (1, 1.5), '1.5-2.0': (1.5, 2), '2.0-2.5': (2, 2.5), '>2.5': (2.5, 99)}; fits = Counter()
    for street, (low, high) in visited.items():
        read = classes(street); assert read, street
        for c, m in read.items(): fits[span[c][0] <= high and low <= span[c][1]] += m
    assert fits[True] > 9000 and fits[True] > .97 * sum(fits.values())
    main = lambda *a: classes(*a).most_common(1)[0][0]
    assert main('Γιασεμιών') == '>2.5' and main('Επιδαύρου') == '1.5-2.0' and not {'none', '<1.0'} & set(classes('Ανδρέα Παπανδρέου'))

def test_only_streets_with_the_same_class_on_both_sides_are_told():
    """The picture shows which classes a street has, but not which side has which. One side stands alone only beside an outline, or where the other is the middle of a divided road."""
    assert build_chalandri.alike(('none', 'none')) and not any(map(build_chalandri.alike, ((None, None), ('none', None), ('>2.5', '1.5-2.0'))))
    assert not bad(lambda p: not (p[CLASS[0]] and p[CLASS[1]]) or p[CLASS[0]] == p[CLASS[1]])
    alone = [p for p in ROWS if bool(p[CLASS[0]]) != bool(p[CLASS[1]])]
    assert all(any(p[k] for k in USUAL) for p in alone if 'none' not in (p[CLASS[0]], p[CLASS[1]]))
    # taken out by eye, and still there as unread
    left = [p for p in ROWS if p['id'].removeprefix('chal-') in build_chalandri.UNCLEAR]
    assert len(left) == len(build_chalandri.UNCLEAR) and not [p['id'] for p in left if any(p[k] for k in CLASS) or p['survey_pedestrian_street']]

def test_lines_that_run_together_are_told_apart():
    """A made-up map with 6.5 m pixels: streets 80 m apart, each with a random pair of classes and its own distance between the lines, a little out of place."""
    paint = {'none': (222, 8, 17), '1.0-1.5': (246, 246, 12), '1.5-2.0': (40, 243, 0), '>2.5': (0, 14, 200)}; wide = dict.fromkeys(paint, 4); pick = random.Random(4)
    ground = np.full((70, 90, 3), 225, np.uint8); A = np.array([[6.5, 0], [0, 6.5], [0, 455]])
    lines = [LineString([(x, y), (x + 95, y + pick.randint(-20, 20))]) for x in range(40, 450, 130) for y in range(50, 420, 80)]
    truth = [((pick.choice(list(paint)), pick.choice(list(paint))), pick.uniform(3.5, 7), pick.uniform(-2, 2)) for _ in lines]
    rgb = (read_pairs.draw(ground, A, lines, truth, paint, wide) + np.random.default_rng(2).normal(0, 6, ground.shape)).clip(0, 255).astype(np.uint8)
    found, answers = read_pairs.fit(rgb, A, lines, paint, wide, rounds=(True, False)); usual = read_pairs.usual(found, answers)
    pairs = [(a, b) for t, l, f in zip(truth, lines, found) for a, b in zip(t[0], read_pairs.settle(l, f, usual)) if b]
    assert len(pairs) > len(lines) and sum(a == b for a, b in pairs) > .94 * len(pairs)
    assert read_pairs.settle(lines[0], read_pairs.fit(ground, A, lines[:1], paint, wide, rounds=(True,))[0][0], usual) == (None, None)

def opened(visit, *size, **more):
    page = ready(visit(*size, **more)); choose(page, 'chalandri')
    page.wait_for_function("document.getElementById('town').dataset.town == 'chalandri'")
    return ready(page)

def test_the_page_counts_both_sources_and_says_so(visit):
    page = opened(visit); m = Counter()
    for p in ROWS:
        if p['survey_pedestrian_street'] or p['road_class'] in ('pedestrian', 'steps'): continue
        for metres, read in zip(USUAL, CLASS):
            if p[metres] or p[read]: m[p[metres] < 1.5 if p[metres] else p[read] in ('none', '<1.0', '1.0-1.5')] += p['length_m']
    assert page.inner_text('#ttl').startswith(f'In Chalandri, {round(100 * m[True] / sum(m.values()))}%') and colours(page) > 4
    assert '53 city blocks of Kato Chalandri' in page.inner_text('#lead') and {'walk', 'fix'} <= views(page)
    for hidden in ('#about-crete', '#about-athens', '#parts'): assert page.locator(hidden).is_hidden()
    keys = page.inner_text('#keys')
    assert '1.5–2.0 m' in keys and 'No sidewalk' in keys and not page.problems

def test_a_card_of_the_plan_names_the_plan(visit):
    page = opened(visit); find(page, 'Γιασεμιών')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Γιασεμιών')")
    card = details(page)
    assert 'Mobility plan of 2018' in card and 'over 2.5 m' in card and 'undated' not in card and 'undefined' not in card and '{' not in card
    assert page.locator('#card a[href$="SAP_Xalandriou_P1.pdf"]').count()

def test_a_card_shows_the_usual_and_the_widest_width_and_no_date(visit):
    page = opened(visit); find(page, 'Μπιζανίου')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Μπιζανίου')")
    card = details(page)
    assert 'Municipal sidewalk outlines, undated' in card and 'at the widest point' in card and 'not measured' in card
    assert page.get_attribute('#card a[href*="services.chalandri.gr"]', 'href') == TOWN['layer']
    assert '2018' not in card and 'undefined' not in card and '{' not in card

def test_a_link_opens_chalandri_and_the_downloads_are_its_data(visit):
    page = ready(visit()); page.goto('about:blank'); page.goto(page.site + '#chalandri')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Chalandri')")
    page.click('#g-town > summary'); page.click('#g-sources > summary')
    for button, name in (('#csv', 'chalandri.csv'), ('#geo', 'chalandri.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (ROOT / 'data' / name).read_bytes()

@pytest.mark.parametrize('width', [360, 1280])
def test_chalandri_is_all_greek_and_fits(visit, width):
    page = opened(visit, width, 780, locale='el-GR')
    assert 'Στο Χαλάνδρι' in page.inner_text('#ttl')
    assert not english(page) - {'URBACT', 'Hydro', 'Heritage', 'Cities', 'CC', 'BY', 'PDF', 'Consulting', 'Lever'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
