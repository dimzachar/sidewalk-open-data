"""Athens: what the survey says and nothing more, and a page that loads one district at a time."""
from conftest import choose, find, views, details, tap
import csv, json, re
import town_files
from collections import Counter
from pathlib import Path
import pytest
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('athens.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWNS = town_files.towns(ROOT / 'data')
ACCESS = load('athens-access.geojson')['features']
CROSSINGS, RAMPS = ([f['properties'] for f in ACCESS if f['properties']['kind'] == k] for k in ('crossing', 'ramp'))
STATES = ('survey_sidewalk_left_condition', 'survey_sidewalk_right_condition')
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
judged = lambda p: not p['survey_pedestrian_street'] and not p['survey_steps']
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def share(rows):
    """Percentage of the street sides read where the sidewalk is missing or under 1 m."""
    sides = [(p['length_m'], p[k]) for p in rows if judged(p) for k in WALKS if p[k]]
    return round(100 * sum(m for m, c in sides if c in ('none', '<1.0')) / sum(m for m, _ in sides))

# --- the data

def test_a_sidewalk_stands_on_the_side_of_its_block():
    """The survey draws some streets a few metres inside a block, so its edge lies on the other side of their line. Compared with the survey's lines by eye."""
    rows = {p['id']: p for p in ROWS}; side = lambda i: {rows[i][f'{k}_side_is']: rows[i][f'survey_sidewalk_{k}_class_m'] for k in ('left', 'right')}
    assert side('ath-8155.1') == {'north': None, 'south': '>2.0'} and side('ath-8155.2') == {'north': None, 'south': '1.0-2.0'}, 'Evelpidon: the block is south of its southern carriageway'
    # Lagoumitzi: the edge of the ramp's opening belongs to the streets beside it, not to the lanes in it
    assert side('ath-11591.1') == {'north-east': 'none', 'south-west': '1.0-2.0'} and side('ath-11586.1') == {'north-east': '<1.0', 'south-west': 'none'}
    assert not any((*side('ath-11589.1').values(), *side('ath-11596.1').values()))

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/athens.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_stretches_are_inside_athens_and_their_ids_are_unique_everywhere():
    ids = [p['id'] for p in ROWS] + [f['properties']['id'] for f in load('segments.geojson')['features']]
    assert len(set(ids)) == len(ids) and max(map(len, ids)) <= 20       # the Worker cuts an id at 20 characters
    assert len(ROWS) > 13000 and {p['district'] for p in ROWS} == set(TOWNS['athens']['parts']) and {p['settlement'] for p in ROWS} == {'athens'}
    (south, west), (north, east) = TOWNS['athens']['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

def test_every_width_comes_from_the_survey_in_its_own_classes():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'survey_road_width_m', *WALKS, 'clear_passage_m'}
    assert not bad(lambda p: all(p[k] in (None, 'none', '<1.0', '1.0-2.0', '>2.0') for k in WALKS))
    assert not bad(lambda p: p['survey_road_width_m'] is None or 0 < p['survey_road_width_m'] <= 36)      # the largest the survey gives
    assert not bad(lambda p: p['clear_passage_m'] is None)
    source = town_files.published(ROOT / 'data')['sources'][TOWNS['athens']['source']]
    assert source['url'] == 'https://walkable.cityofathens.gr/'

def test_unknown_stays_unknown():
    said = lambda p: any(p[k] for k in ('survey_road_width_m', *WALKS, *STATES, 'survey_pedestrian_street', 'survey_steps'))
    assert not bad(lambda p: (p['best_evidence'], p['confidence'], p['survey_date']) == (('survey', 'medium', '2022') if said(p) else ('unknown', None, None)))
    assert not bad(lambda p: judged(p) or not any(p[k] for k in WALKS))
    assert not bad(lambda p: not any(v in ('', 0, '?', 'unknown') for k, v in p.items() if k != 'best_evidence'))

def test_the_shares_are_close_to_those_the_project_published():
    """Walkable Athens strategy, table 1: 706, 619 and 476 km of sidewalk under 1 m, 1 to 2 m and over 2 m. The streets here leave out pedestrian streets."""
    km = Counter()
    for p in ROWS:
        for k in WALKS: km[p[k]] += p['length_m']
    total = sum(km[c] for c in ('<1.0', '1.0-2.0', '>2.0'))
    for c, published in (('<1.0', 706), ('1.0-2.0', 619), ('>2.0', 476)):
        assert abs(km[c] / total - published / (706 + 619 + 476)) < .08, c

def test_condition_is_the_surveys_and_never_given_without_a_sidewalk():
    assert not bad(lambda p: all(p[k] in (None, 'poor', 'fair', 'good', 'works') for k in STATES))
    assert not bad(lambda p: all(p[s] is None or judged(p) and p[w] != 'none' for s, w in zip(STATES, WALKS)))
    # strategy, 6.2 and table of indicators: 57% of the sidewalks are in poor condition and 13% in good; 4% of the sides have none
    km = Counter()
    for p in ROWS:
        for s, w in zip(STATES, WALKS): km['none' if p[w] == 'none' else p[s]] += p['length_m']
    total = sum(v for k, v in km.items() if k)
    for k, published in (('poor', .57), ('good', .13), ('none', .04)): assert abs(km[k] / total - published) < .08, k

def test_crossings_and_ramps_say_only_what_the_survey_says():
    ids = [p['id'] for p in CROSSINGS + RAMPS]
    assert len(set(ids)) == len(ids) and not set(ids) & {p['id'] for p in ROWS}
    everywhere = {'id', 'kind', 'settlement', 'district', 'source', 'date', 'stretches'}
    allowed = {'crossing': {'place': {'junction', 'pedestrian_street', 'footbridge', 'mid_block'}, 'markings': {None, 'none', 'clear', 'worn'}, 'ramps': {None, 'none', 'one_end', 'both_ends'}},
               'ramp': {'condition': {'poor', 'works', 'good'}, 'turning_space': {None, 'yes', 'no'}}}
    real = {p['id'] for p in ROWS}
    for p in CROSSINGS + RAMPS:
        assert set(p) == everywhere | set(allowed[p['kind']]) and all(p[k] in v for k, v in allowed[p['kind']].items()), p
        assert (p['settlement'], p['source'], p['date']) == ('athens', TOWNS['athens']['source'], '2022') and set(p['stretches']) <= real, p

def test_a_blank_in_the_survey_is_not_a_missing_ramp_or_zebra():
    """The counts of the survey's own files. A 0 there means nothing was recorded, and 1 means there is none."""
    assert Counter(p['ramps'] for p in CROSSINGS) == {'none': 9927, 'both_ends': 2750, 'one_end': 2158, None: 2079}
    assert Counter(p['markings'] for p in CROSSINGS) == {'none': 13562, 'worn': 797, 'clear': 655, None: 1900}
    assert Counter(p['condition'] for p in RAMPS) == {'good': 3693, 'poor': 2535, 'works': 17}
    assert Counter(p['turning_space'] for p in RAMPS) == {'yes': 5091, 'no': 1140, None: 14}

# --- the page

def test_a_visitor_opens_athens_and_changes_district(visit):
    page = ready(visit())
    asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    choose(page, 'athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Athens')")
    ready(page)
    assert 'athens-1.json' in asked and not [u for u in asked if re.match(r'athens-[2-7]|athens\.', u)]
    first = [p for p in ROWS if p['district'] == '1']
    assert f'{share(first)}%' in page.inner_text('#ttl') and colours(page) > 4
    assert {'walk', 'cond', 'fix', 'road', 'steps'} <= views(page) and page.inner_text('#m-steps') == 'Crossings, ramps'
    assert page.locator('#walk').is_visible() and page.locator('#about-crete').is_hidden()
    card = details(page, 'kerb to kerb')
    assert 'Real widths, recorded from street images of 2022' in card and 'They may have changed since.' in card and 'kerb to kerb' in card and 'April 2020' not in card and 'not measured' in card
    page.click('#m-road')
    assert page.locator('#keys .k').count() == 5 and colours(page) > 2
    page.select_option('#part', '6'); page.wait_for_function("document.getElementById('ttl').textContent.includes('district 6')")
    assert f"{share([p for p in ROWS if p['district'] == '6'])}%" in page.inner_text('#ttl') and page.url.endswith('#athens-6')
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('1.5 m')")
    assert {'walk', 'fix', 'road', 'plan', 'src', 'steps'} <= views(page) and page.locator('#sum').is_visible() and page.locator('#parts').is_hidden()
    assert not page.problems

def test_condition_and_crossings_show_2022_and_leave_gaps_unknown(visit):
    page = ready(visit())
    asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    choose(page, 'athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Athens')")
    page.click('#m-cond'); ready(page)
    assert page.locator('#keys .k').count() == 7 and colours(page) > 4 and 'images of 2022' in page.inner_text('#cond')
    assert 'poor condition' in tap(page, ' condition') or 'fair condition' in details(page) or 'good condition' in details(page) or 'under works' in details(page)
    assert not [u for u in asked if 'access' in u]          # crossings are fetched only by a visitor who asks for them
    def shows(part):
        page.wait_for_function(f"document.getElementById('few').textContent.includes('district {part}')"); ready(page)
        q = [p for p in CROSSINGS if p['district'] == part]; n = Counter(p['ramps'] for p in q); known = len(q) - n[None]
        note = page.inner_text('#steps')
        assert f'drew {len(q)} places' in note and f"{round(100 * n['none'] / known)}% have none at either end" in note
        assert 'blank is unknown' in note and 'images of 2022' in note and 'OpenStreetMap' not in note and 'does not show which streets a wheelchair can use' in note
        assert page.locator('#k-w0 b').last.inner_text() == str(n['none']) and page.locator('#k-unknown b').last.inner_text() == ''
        assert page.locator('#k-ped b').last.inner_text() == str(sum(p['district'] == part and p['condition'] == 'good' for p in RAMPS))
        assert colours(page) > 4
    page.click('#m-steps'); shows('1')
    page.select_option('#part', '3'); shows('3')
    assert asked.count('athens-1-access.json') == 1 and asked.count('athens-3-access.json') == 1
    with page.expect_download() as d: page.click('#steps-save')
    assert Path(d.value.path()).read_bytes() == (ROOT / 'data/athens-access.geojson').read_bytes()
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('few').textContent.includes('Agios Nikolaos')")
    assert 'OpenStreetMap' in page.inner_text('#steps') and page.inner_text('#m-steps') == 'Steps, crossings' and page.locator('#m-cond').is_hidden()
    assert not page.problems

def test_crossings_that_do_not_load_leave_the_view_as_it_was(visit):
    page = ready(visit(block='-access.json'))
    choose(page, 'athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Athens')")
    page.click('#m-steps'); page.wait_for_function("document.getElementById('msg').textContent.includes('did not load')")
    assert page.get_attribute('#m-walk', 'aria-pressed') == 'true' and page.locator('#steps').is_hidden()

def test_a_level_crossing_is_not_called_a_gap(visit):
    page = ready(visit())
    def card(place):
        """What the card says in the view of the crossings about a street whose only crossing is of this kind and has no ramp record."""
        only = Counter(i for p in CROSSINGS for i in p['stretches'])
        o = next(p for p in CROSSINGS if p['place'] == place and not p['ramps'] and any(only[i] == 1 for i in p['stretches']))
        i = next(i for i in o['stretches'] if only[i] == 1); xy = next(f for f in FEATURES if f['properties']['id'] == i)['geometry']['coordinates'][0]
        page.goto('about:blank'); page.goto(f"{page.site}#athens-{o['district']}/{i}/{xy[1]:.5f},{xy[0]:.5f}"); ready(page); page.locator('#card h3').wait_for()
        page.click('#m-steps'); page.wait_for_function("document.querySelector('#card').textContent.includes('zebra')")
        return page.inner_text('#card')
    level, other = card('pedestrian_street'), card('mid_block')
    assert 'none needed where it is level' in level and 'ramps not recorded' not in level
    assert 'ramps not recorded' in other and 'none needed' not in other and not page.problems

def test_a_street_is_found_in_any_district_and_town(visit):
    page = ready(visit())
    find(page, 'Φωκίωνος Νέγρη'); page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Φωκίωνος Νέγρη')")
    assert page.input_value('#part') == '6'
    find(page, 'Κυδαθηναίων'); page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Κυδαθηναίων')")
    find(page, 'Πλαστήρα'); page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Πλαστήρα')")
    find(page, 'Εργατικής Εστίας'); page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Εργατικής Εστίας')")
    assert page.get_attribute('#town', 'data-town') == 'agios-nikolaos' and not page.problems

def test_a_link_opens_a_district_and_the_downloads_are_the_athens_data(visit):
    page = ready(visit())
    page.goto('about:blank'); page.goto(page.site + '#athens-4')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('district 4')")
    page.click('#g-town > summary'); page.click('#g-sources > summary')
    for button, name in (('#csv', 'athens.csv'), ('#geo', 'athens.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (ROOT / 'data' / name).read_bytes()

def test_a_district_that_does_not_load_leaves_the_map_as_it_was(visit):
    page = ready(visit(block='athens-1.json'))
    title = page.inner_text('#ttl'); choose(page, 'athens')
    page.wait_for_function("document.getElementById('msg').textContent.includes('did not load')")
    assert page.inner_text('#ttl') == title and page.get_attribute('#town', 'data-town') == 'agios-nikolaos'

def test_a_visitor_can_report_a_width_in_athens(visit, site):
    page = ready(visit(390, 844))
    choose(page, 'athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Athens')")
    tap(page); page.click('.rep summary'); page.fill('#rn', 'Athens test'); page.check('.rep [value=left]'); page.click('.rep form button')
    page.get_by_text('The report is saved').wait_for()
    assert site.sql('reports', "SELECT segment_id FROM reports WHERE note = 'Athens test'")[0]['segment_id'].startswith('ath-')

@pytest.mark.parametrize('width', [360, 1280])
def test_athens_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR'))
    choose(page, 'athens'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Αθήνας')")
    for mode in ('road', 'cond', 'steps', 'walk'):
        page.click(f'#m-{mode}'); page.wait_for_function(f"document.getElementById('m-{mode}').getAttribute('aria-pressed') == 'true'"); ready(page)
        assert not english(page) - {'Walkable', 'Athens'}
        assert page.evaluate('document.documentElement.scrollWidth') <= width
    assert not page.problems
