"""Chalandri: the classes of the municipality's own map, read from a picture, for some streets the widths that its accessibility plan gives after visits, and for some blocks of Kato Chalandri widths measured on its sidewalk outlines."""
from conftest import choose, find, views, details, stretch
import csv, json, random, re, sys
from collections import Counter
import town_files
from latin import latin
from pathlib import Path
import numpy as np
import pytest
from shapely.geometry import LineString
from test_who_fits import judge as tool
from test_map import colours, english, ready
from test_report import report

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_chalandri, plan_visits, read_pairs

load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('chalandri.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['chalandri']
USUAL = ('outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m')
WIDEST = ('outline_sidewalk_left_widest_m', 'outline_sidewalk_right_widest_m')
CLASS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
VISIT = [(f'visit_sidewalk_{d}_min_m', f'visit_sidewalk_{d}_max_m', f'visit_page_{d}') for d in ('left', 'right')]
FIGURES = 79, 18, 66      # parts with a figure, those where nothing is left, and those with less than a wheelchair needs
AT = ('visit_at_obstacles_left_m', 'visit_at_obstacles_right_m')      # beside the widths: what the narrowest obstacle of a whole part of a street leaves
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
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *USUAL, *WIDEST, *CLASS, 'clear_passage_m', *(k for v in VISIT for k in v[:2]), *AT}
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
    seen = lambda p: any(p[page] for *_, page in VISIT)
    assert not bad(lambda p: (p['best_evidence'], p['confidence']) == (('outline', 'medium') if drawn(p) else ('survey', 'medium') if read(p) or seen(p) else ('unknown', None)))
    assert not bad(lambda p: p['survey_date'] == ('2018' if read(p) else None) and p['clear_passage_m'] is None)
    assert not bad(lambda p: not any(v in ('', '?') or v == 0 and not k.startswith(('visit_sidewalk', 'visit_at_obstacles')) for k, v in p.items()))
    assert not bad(lambda p: not (p['survey_pedestrian_street'] and any(p[k] for k in CLASS)))
    assert not bad(lambda p: p['road_class'] not in ('pedestrian', 'steps') or not any(p[k] for k in (*USUAL, *CLASS)))
    assert TOWN['surveyed'] == '2018' and TOWN['views'] == ['walk', 'fix'] and TOWN['tools'] == ['routes']

def test_a_visit_has_its_page_and_takes_the_place_of_the_picture_only():
    for (low, high, page), usual, read in zip(VISIT, USUAL, CLASS):
        assert not bad(lambda p: len({p[k] is None for k in (low, high, page)}) == 1)
        assert not bad(lambda p: p[page] is None or 0 <= p[low] <= p[high] <= 10 and 244 <= p[page] <= 293 and p[usual] is None and p[read] is None)
        # one colour of the map for the whole range, so that no block is called narrow or wide by guess
        colour = lambda w: 0 if w == 0 else 1 if w < 1 else 2 if w < 1.5 else 3 if w < 2 else 4
        assert not bad(lambda p: p[page] is None or colour(p[low]) == colour(p[high]) or (p[low], p[high]) == (.7, 1) or colour(p[low]) == 3 and p[high] == 2)
    assert not bad(lambda p: p['visit_date'] in ((None, '2023-12/2024-01') if not any(p[page] for *_, page in VISIT) else ('2023-12/2024-01',)))
    assert not bad(lambda p: p['road_class'] not in ('pedestrian', 'steps') or not any(p[page] for *_, page in VISIT))
    assert 25_000 < sum(p['length_m'] for p in ROWS for *_, page in VISIT if p[page]) < 28_000
    source = town_files.published(ROOT / 'data')['sources'][TOWN['visits']]
    assert source['url'].endswith('/SAP_Xalandriou_P1.pdf') and 'pages 244 to 293' in source['title']

def visited(street, *sides):
    return {(p[low], p[high], p[page]) for p in ROWS if p['street_name'] == street for (low, high, page), lies in zip(VISIT, ('left_side_is', 'right_side_is')) if p[page] and (not sides or any(s in p[lies] for s in sides))}

def test_visits_stand_on_the_side_that_the_plan_names():
    """Read again from the plan by hand."""
    assert visited('Σολωμού', 'west') == {(2, 2, 265)} and visited('Σολωμού', 'east') == {(1.5, 1.5, 265)}
    assert visited('Ήβης', 'south') == {(1.5, 1.5, 278)} and visited('Ήβης', 'north') == {(1.7, 1.7, 278)}
    assert visited('Πλούτωνος', 'north') == {(1.2, 1.2, 293)} and visited('Πλούτωνος', 'south') == {(1.6, 1.6, 293)}
    assert visited('Ζαν Μωρεάς') == {(2, 2, 254)} and visited('Παπάγου') == {(1.5, 1.5, 277)}
    assert {w[:2] for w in visited('Εθνικής Αντιστάσεως', 'east')} == {(7, 7), (6, 6), (1, 1), (2, 2), (1.5, 2)}
    assert visited('Χαραυγής', 'west') == {(2.5, 2.5, 274), (1.7, 1.7, 274)} and visited('Χαραυγής', 'east') == {(2.5, 2.5, 274), (0, 0, 274)}
    assert not visited('Επίκουρου') and not visited('Πολύδροσου')      # the text does not say which part or side is narrow

def test_where_the_plan_names_an_obstacle_a_wide_sidewalk_is_not_called_wide_enough(visit):
    """By the rule for every town: on the card, in the tool and in the drawing, also where the width is from another source. What the text measured at the narrowest point decides."""
    described = [p for p in ROWS if p['visit_date'] and p['id'] not in town_files.rebuilt(ROOT / 'data')]; assert {'Επίκουρου', 'Πολύδροσου', 'Δαναΐδων', 'Σαρανταπόρου'} <= {p['street_name'] for p in described if not any(p[page] for *_, page in VISIT)}
    page = ready(visit(town='chalandri', locale='en-GB'), False); judge = lambda some: page.evaluate('rows => rows.map(p => [Fit.card(p, .9), ...[.9, 1.5, 2].map(n => Fit.judge(p, n))])', some)
    said = judge(described); assert [s[1:] for s in said] == [[tool(p, n) for n in (.9, 1.5, 2)] for p in described] and {'wide', 'wide_part', 'squeezed', 'squeezed_one', 'squeezed_some', 'narrow', 'none'} <= {s[0] for s in said}
    # the card never says more than the tool
    for card, wheelchair, *_ in said: assert (card in ('fits', 'wide_part', 'free_here')) == (wheelchair == 'fits') and (card == 'narrow' or card == 'none') == (wheelchair == 'narrow'), (card, wheelchair)
    assert any('fits' in s for s in judge([p for p in ROWS if not p['visit_date']]))
    stretch(page, 'chalandri', lambda p: p['street_name'] == 'Κωστή Παλαμά' and p['visit_page_left'] == 256 and p['visit_date'])
    text = page.inner_text('#fits'); assert text.startswith('Wide enough for a wheelchair, but something is in the way.')
    page.click('#feature-street-to-scale > summary'); drawn = page.locator('#feature-street-to-scale img'); page.wait_for_function("document.querySelector('#feature-street-to-scale img')?.alt")
    assert 'wide enough, but something in the way' in drawn.get_attribute('alt') and not re.search('wide enough(?!, but)', drawn.get_attribute('alt'))
    page.click('#m-who-fits'); page.locator('#feature-map-who-fits .un').first.wait_for(); assert 'same in every town' in page.locator('#feature-map-who-fits').text_content() and not page.problems

def test_each_part_says_what_its_row_says():
    """The table read against the data: every part is on the map, on the sides that the plan describes, with its own figures."""
    table = plan_visits.obstacle_rows(ROOT / 'data/visits/chalandri-obstacles.csv'); words = {'excellent', 'good', 'fair', 'poor'}
    assert len({r['item'] for r in table}) == 89 and [r['page'] for r in table] == sorted(r['page'] for r in table) and all(244 <= r['page'] <= 293 for r in table)
    assert all((r['left_m'] is None or r['obstacles'] == 'yes' and 0 <= r['left_m'] <= 1) and r['obstacles'] in ('yes', 'none', '') for r in table)
    assert all(set(re.split('[-;:]', r['state'])) <= words | {'north', 'south', 'east', 'west'} for r in table)
    figures = {}
    for r in table:
        if r['left_m'] is not None: figures[r['item']] = min(r['left_m'], figures.get(r['item'], 9))
    assert (len(figures), sum(v == 0 for v in figures.values()), sum(v < .9 for v in figures.values())) == FIGURES
    by = {(r['street'], f"{r['from']} – {r['to']}"): [x for x in table if x['item'] == r['item']] for r in table}; found = set()
    for p in ROWS:
        for d in ('left', 'right'):
            keys = [f'visit_{k}_{d}' for k in ('part', 'part_page', 'obstacles', 'state', 'trees', 'poles', 'counted')]; part, page, said, state, trees, poles, counted = (p[k] for k in keys); left = p[f'visit_at_obstacles_{d}_m']
            if part is None: assert left is None and not any(p[k] is not None for k in keys); continue
            rows = by[p['street_name'], part]; found.add((p['street_name'], part)); assert p['road_class'] not in ('pedestrian', 'steps') and p['visit_date']
            assert (page, trees, poles) == (rows[0]['page'], rows[0]['trees'], rows[0]['poles']) and counted == ('both' if len(rows) > 1 or rows[0]['side'] == 'both' else 'side')
            row = next(r for r in rows if r['side'] == 'both' or r['side'] in p[f'{d}_side_is'] or len(rows) == 1)
            if said == 'none_here': row = {**row, 'left_m': None, 'obstacles': said}
            assert left == row['left_m'] and set(state.split('-')) <= words
            assert said == {'none': 'none', 'none_here': 'none_here', '': None}.get(row['obstacles'], 'unmeasured' if left is None else 'part' if row['side'] == 'both' else 'side')
    assert found == set(by)

def left_at(street, *sides): return {(p[f'visit_obstacles_{d}'], p[f'visit_at_obstacles_{d}_m'], p[f'visit_state_{d}'], p[f'visit_part_page_{d}']) for p in ROWS if p['street_name'] == street for d in ('left', 'right') if p[f'visit_part_{d}'] and any(s in p[f'{d}_side_is'] for s in sides)}

def test_what_obstacles_leave_stands_on_the_side_that_the_plan_names():
    """Read again from the plan by hand."""
    assert left_at('Κόδρου', 'north') == {('side', .5, 'good', 253)} and left_at('Κόδρου', 'south') == {('side', 0, 'fair', 253)}      # a divided road
    assert ('side', .5, 'fair', 256) in left_at('Κωστή Παλαμά', 'west') and ('side', .25, 'fair', 256) in left_at('Κωστή Παλαμά', 'east')
    assert ('none', None, 'excellent', 260) in left_at('Ανδρέα Παπανδρέου', 'west') and ('side', .7, 'good', 260) in left_at('Ανδρέα Παπανδρέου', 'east')
    assert ('part', .5, 'excellent', 262) in left_at('Ανδρέα Παπανδρέου', 'west') and ('part', .5, 'good', 262) in left_at('Ανδρέα Παπανδρέου', 'east')
    assert ('none', None, 'good', 246) in left_at('Εθνικής Αντιστάσεως', 'west') and ('side', 0, 'fair', 244) in left_at('Εθνικής Αντιστάσεως', 'east')

def test_a_block_that_the_plan_calls_free_does_not_have_the_figure_of_its_part():
    """The text gives a figure for a whole part and excepts one block of it. On a divided road that is both carriageways."""
    free = {}
    for p in ROWS:
        for d in ('left', 'right'):
            if p[f'visit_obstacles_{d}'] == 'none_here': free.setdefault(p['street_name'], []).append(p[f'{d}_side_is']); assert p[f'visit_at_obstacles_{d}_m'] is None and p[f'visit_part_{d}']
    assert set(free) == {'Παπανικολή', "Βασιλέως Γεωργίου Β'", 'Πλούτωνος'} and all('south' in s for s in free['Παπανικολή']) and all(any(w in s for s in free[n]) for n in ("Βασιλέως Γεωργίου Β'", 'Πλούτωνος') for w in ('north', 'south'))
    with pytest.raises(SystemExit): plan_visits.obstacles([], {}, free=[{'item': 1, 'street': 'Πλούτωνος', 'from': 'Μετεώρων', 'to': 'Νίκης'}])

KOSTI = lambda p: p['street_name'] == 'Κωστή Παλαμά' and p['visit_part_left'] == 'Μιαούλη – Σαλαμίνας'

@pytest.mark.parametrize('locale, left, head, paving, both', [
    ('en-GB', ('0.50 m', '0.25 m'), 'Too narrow for a wheelchair at the narrowest point of both sides', 'fair', 'On both sides of the part together: trees: 11, power or phone poles: 5.'),
    ('el-GR', ('0,50 μ.', '0,25 μ.'), 'Πολύ στενό για αμαξίδιο στο στενότερο σημείο και των δύο πλευρών', 'μέτρια', 'Και στις δύο πλευρές του τμήματος μαζί: δέντρα: 11, στύλοι ρεύματος ή τηλεφώνου: 5.')])
def test_a_card_says_what_obstacles_leave_by_side(visit, locale, left, head, paving, both):
    page = ready(visit(town='chalandri', locale=locale), False); stretch(page, 'chalandri', KOSTI)
    text = page.inner_text('#visits'); assert page.inner_text('#fits').startswith(head) and all(w in text for w in left) and text.count('Μιαούλη – Σαλαμίνας') == 1
    assert text.count(paving) >= 2 and both in text and '256' in text and '{' not in text and 'undefined' not in text and not page.problems

@pytest.mark.parametrize('test, says', [
    (lambda p: p['visit_obstacles_left'] == 'part' and p['visit_at_obstacles_left_m'] == 0 and p['street_name'] == 'Σολωμού', ['nothing left, the plan does not say on which side', 'fair to poor']),
    (lambda p: p['street_name'] == 'Ανδρέα Παπανδρέου' and p['visit_obstacles_left'] == p['visit_obstacles_right'] == 'none', ['none, by the plan', 'excellent']),
    (lambda p: p['visit_obstacles_left'] == 'none_here' and p['street_name'] == 'Πλούτωνος', ['none on this block, by the plan']),
    (lambda p: p['visit_obstacles_left'] == 'unmeasured' and p['street_name'] == 'Κωστή Παλαμά', ['yes, the plan gives no clear width']),
    (lambda p: p['visit_part_left'] and p['visit_part_right'] and p['visit_part_left'] != p['visit_part_right'] and p['street_name'] == 'Εθνικής Αντιστάσεως', ['On this side of the whole part'])])
def test_a_card_keeps_to_the_words_of_the_plan(visit, test, says):
    page = ready(visit(town='chalandri', locale='en-GB'), False); stretch(page, 'chalandri', test); text = page.inner_text('#visits')
    assert all(s in text for s in says) and ('the narrowest obstacle can be outside' in text) == ('none' not in says[0]) and '{' not in text and 'undefined' not in text and not page.problems

@pytest.mark.parametrize('street, worst', [('Κωστή Παλαμά', '- Μιαούλη – Σαλαμίνας, south-east side: sidewalk 1.7 m wide, 0.25 m left (PDF page 256)'), ('Εθνικής Αντιστάσεως', '- Τζαβέλλα – Ηρώων Πολυτεχνείου, south-east side: sidewalk 7 m wide, nothing left (PDF page 244)'),
    ('Σολωμού', "- Κωνσταντίνου Παλαιολόγου – Βασιλέως Γεωργίου Β', side not stated: sidewalk 1.5–2 m wide, nothing left (PDF page 265)")])
def test_the_letter_counts_each_part_once_and_asks_to_free_the_worst(visit, street, worst):
    parts = {}
    for r in plan_visits.obstacle_rows(ROOT / 'data/visits/chalandri-obstacles.csv'):
        if r['street'] == street: x = parts.setdefault(r['item'], [[], r['trees'] or 0, r['poles'] or 0, []]); x[0] += [r['left_m']] if r['left_m'] is not None else []; x[3] += [w.split(':')[-1].split('-')[-1] for w in r['state'].split(';')]      # the worst word of each side
    left = [min(x[0]) for x in parts.values() if x[0]]; word = [max(x[3], key=['excellent', 'good', 'fair', 'poor'].index) for x in parts.values()]
    page = ready(visit(town='chalandri', locale='en-GB'), False); stretch(page, 'chalandri', lambda p: p['street_name'] == street and p['visit_part_left'])
    if not page.evaluate("document.getElementById('street-act').open"): page.click('#street-act > summary')
    page.click('#feature-street-ask-town > summary'); page.wait_for_selector('#ask-body'); text = page.locator('#ask-english').text_content(); assert '{' not in text and 'undefined' not in text and not page.problems
    says = lambda s: (s in text) or pytest.fail(f'{s!r} is not in: {text}')
    says(latin(worst)); says('First, please free the points'); says(f'{sum(x[1] for x in parts.values())} trees and {sum(x[2] for x in parts.values())} power or phone poles')
    assert text.count('SAP_Xalandriou_P1.pdf') == 1 and len(page.input_value('#ask-body').split()) <= 430
    if len(left) > 1:
        says(f'For {len(left)} parts'); says(f'less than the 0.9 m that a wheelchair needs: {sum(0 < w < .9 for w in left)}'); says(f'fair on {word.count("fair")}'); says(f'({len(parts)})')
        assert ('nothing left at some point: ' in text) == (0 in left)

@pytest.mark.parametrize('lang, locale, need', [('en', 'en-GB', '0.9'), ('el', 'el-GR', '0,9')])
def test_the_report_says_on_how_many_visited_parts_too_little_is_left(visit, lang, locale, need):
    page = visit(town='chalandri', locale=locale); assert len(report(page)) <= 4; text = json.loads((ROOT / 'site/text/council.json').read_text(encoding='utf8')); flat = lambda s: ' '.join(s.split())
    v = {**dict(zip(('all', 'none', 'n'), map(str, FIGURES))), 'w': need}; want = ''.join(re.sub(r'\{(\w+)\}', lambda m: v[m[1]], text[k][lang]) for k in ('council.parts', 'council.parts_basis'))
    assert flat(page.locator('#paper li.parts-left').text_content()) == flat(want)
    assert '2023' in page.locator('#paper-question').text_content() and not page.problems

def test_a_part_of_a_street_is_found_by_its_cross_streets_and_a_bend_does_not_turn_its_side():
    """A street that runs east, bends north and has a gap, with one piece drawn the other way round."""
    street = {0: LineString([(0, 0), (50, 0)]), 1: LineString([(100, 10), (50, 0)]), 2: LineString([(110, 12), (150, 60)]), 3: LineString([(150, 60), (200, 60)])}
    streets = {'S': street, 'A': {4: LineString([(0, -40), (0, 40)])}, 'B': {5: LineString([(150, 60), (150, 120)])}, 'C': {6: LineString([(50, 0), (50, 80)])}, 'far': {7: LineString([(0, 500), (9, 500)])}}
    row = lambda a, b, side, w: {'street': 'S', 'from': a, 'to': b, 'side': side, 'narrowest_m': w, 'widest_m': w, 'page': 9}
    assert plan_visits.widths([row('A', 'B', 'north', 2.0)], streets) == {(0, 'left'): (2, 2, 9), (1, 'right'): (2, 2, 9), (2, 'left'): (2, 2, 9)}
    assert plan_visits.widths([row('B', 'A', 'south', 2.0)], streets) == {(0, 'right'): (2, 2, 9), (1, 'left'): (2, 2, 9), (2, 'right'): (2, 2, 9)}
    both = plan_visits.widths([row('A', 'B', 'both', 2.0), row('A', 'C', 'south', 1.0)], streets)
    assert len(both) == 6 and both[0, 'right'] == (1, 1, 9) and both[0, 'left'] == (2, 2, 9)
    for wrong in (row('A', 'far', 'both', 1.0), row('A', 'nowhere', 'both', 1.0), row('A', 'C', 'east', 1.0)):
        with pytest.raises(SystemExit): plan_visits.widths([wrong], streets)

def test_both_sidewalks_of_a_divided_road_have_the_width_of_the_visit():
    """The way between two cross streets runs on one carriageway. The plan gives the same width on both sides of the traffic."""
    road = {0: LineString([(0, 0), (90, 0)]), 1: LineString([(90, 9), (0, 9)]), 2: LineString([(90, 0), (180, 0)]), 3: LineString([(20, 60), (80, 60)])}
    streets = {'S': road, 'A': {4: LineString([(0, -40), (0, -1)])}, 'B': {5: LineString([(90, -40), (90, -1)])}}
    row = lambda side: {'street': 'S', 'from': 'A', 'to': 'B', 'side': side, 'narrowest_m': 1.5, 'widest_m': 2.0, 'page': 9}
    assert set(plan_visits.widths([row('both')], streets)) == {(0, 'left'), (0, 'right'), (1, 'left'), (1, 'right')}      # neither the next block nor a street 60 m away
    assert set(plan_visits.widths([row('north')], streets)) == {(0, 'left'), (1, 'right')}
    south, north = visited("Βασιλέως Γεωργίου Β'", 'south'), visited("Βασιλέως Γεωργίου Β'", 'north')
    assert {(1.75, 1.75, 266), (1.5, 2, 266), (4, 4, 267)} == south and {(1.75, 1.75, 266), (1.5, 2, 266), (8, 10, 267)} == north
    for street, page in (('Κόδρου', 253), ('Αγίας Παρασκευής', 275)): assert visited(street, 'south') == visited(street, 'north') and {w[2] for w in visited(street)} == {page}

def classes(street, *sides):
    m = Counter()
    for p in ROWS:
        for k, lies in zip(CLASS, ('left_side_is', 'right_side_is')):
            if p['street_name'] == street and p[k] and (not sides or p[lies] in sides): m[p[k]] += p['length_m']
    return m

def test_known_streets_have_their_class():
    """Read by eye from the picture, on streets that no visit describes."""
    main = lambda *a: classes(*a).most_common(1)[0][0]
    known = {'Ολύμπου': '>2.5', 'Πεντέλης': '>2.5', 'Τσιτούρη': '1.5-2.0', 'Λευκών Ορέων': '1.5-2.0', 'Αρκαδίας': '1.5-2.0', 'Γαρυττού': 'none', 'Αγίας Βαρβάρας': '2.0-2.5'}
    assert {street: main(street) for street in known} == known

def test_the_class_beside_a_visited_part_agrees_with_the_visit():
    """The picture and the plan's text are two sources. Where one street has both, on parts next to each other, they say the same of most of it."""
    fits = Counter()
    for street in {p['street_name'] for p in ROWS if any(p[page] for *_, page in VISIT)}:
        seen = {w for w in visited(street)}; low, high = min(w[0] for w in seen), max(w[1] for w in seen)
        for c, m in classes(street).items(): fits[c != 'none' and float(re.findall(r'[\d.]+', c)[0]) <= high and low <= float(re.findall(r'[\d.]+', c)[-1]) + 97 * (c[0] == '>')] += m
    assert fits[True] > 5000 and fits[True] > .8 * sum(fits.values()), fits

def test_only_streets_with_the_same_class_on_both_sides_are_told():
    """The picture shows which classes a street has, but not which side has which. One side stands alone only beside an outline, or where the other is the middle of a divided road."""
    assert build_chalandri.alike(('none', 'none')) and not any(map(build_chalandri.alike, ((None, None), ('none', None), ('>2.5', '1.5-2.0'))))
    assert not bad(lambda p: not (p[CLASS[0]] and p[CLASS[1]]) or p[CLASS[0]] == p[CLASS[1]])
    alone = [p for p in ROWS if bool(p[CLASS[0]]) != bool(p[CLASS[1]])]
    assert all(any(p[k] for k in USUAL) or any(p[page] for *_, page in VISIT) for p in alone if 'none' not in (p[CLASS[0]], p[CLASS[1]]))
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
        for metres, read, (visit_from, _, page_no) in zip(USUAL, CLASS, VISIT):
            if p[page_no]: m[p[visit_from] < 1.5] += p['length_m']
            elif p[metres] or p[read]: m[p[metres] < 1.5 if p[metres] else p[read] in ('none', '<1.0', '1.0-1.5')] += p['length_m']
    assert page.inner_text('#ttl').startswith(f'In Chalandri, {round(100 * m[True] / sum(m.values()))}%') and colours(page) > 4
    assert '53 city blocks of Kato Chalandri' in page.inner_text('#lead') and {'walk', 'fix'} <= views(page)
    for hidden in ('#about-crete', '#about-athens', '#parts'): assert page.locator(hidden).is_hidden()
    keys = page.inner_text('#keys')
    assert '1.5–2.0 m' in keys and 'No sidewalk' in keys and not page.problems

def test_a_card_of_the_plan_names_the_plan(visit):
    page = opened(visit); find(page, 'Ολύμπου')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Ολύμπου')")
    card = details(page)
    assert 'Real widths, recorded by 2018' in card and 'over 2.5 m' in card and 'undated' not in card and 'undefined' not in card and '{' not in card
    assert page.locator('#card a[href$="SAP_Xalandriou_P1.pdf"]').count()

def test_a_card_names_the_visits(visit):
    page = opened(visit); find(page, 'Κωστή Παλαμά')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Κωστή Παλαμά')")
    card = details(page)
    assert 'visits in December 2023 and January 2024' in card and 'PDF page' in card and 'undefined' not in card and '{' not in card
    assert page.locator('#card a[href$="SAP_Xalandriou_P1.pdf"]').count()

def test_the_credit_names_the_visits_beside_the_map():
    """The council question, /homes, /duel and the open dataset give the sources in the words of the credit."""
    index = json.loads((ROOT / '_site/data/v1/index.json').read_text(encoding='utf8'))['towns']['chalandri']['credit']; question = json.loads((ROOT / '_site/chalandri-question.json').read_text(encoding='utf8'))
    for l, words in (('en', ('2018', 'visits of December 2023 and January 2024')), ('el', ('2018', 'αυτοψίες του ίδιου σχεδίου τον Δεκέμβριο του 2023'))):
        for text in (index[l], '\n'.join(question[l])): assert all(w in text for w in words), l

def test_a_card_shows_the_usual_and_the_widest_width_and_no_date(visit):
    page = opened(visit); find(page, 'Μπιζανίου')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Μπιζανίου')")
    card = details(page)
    assert 'measured by this site on the municipality’s undated map' in card and 'at the widest point' in card and 'not measured' in card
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
