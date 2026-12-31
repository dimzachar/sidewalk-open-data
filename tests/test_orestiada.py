"""Orestiada: width classes of the accessibility plan's site survey, one line per sidewalk, joined to the side of the street it lies on."""
import csv, json, re, sys
from collections import Counter
from pathlib import Path
import again
import pytest
from shapely.geometry import LineString
from shapely.strtree import STRtree
from conftest import choose, details, unfold
from test_ask_town import BOX
from test_map import colours, english, ready
from test_report import flat, report

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_orestiada as build
import town_files
from test_figures import amount

load = lambda n: again.read(ROOT / n)
FEATURES = load('data/orestiada.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = load('data/towns/orestiada.json')
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
BESIDE = ('condition', 'ramps', 'guide_path', 'obstacles')
SIDES = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')

def metres():
    m = Counter()
    for p in ROWS:
        for k in SIDES: m[p[k]] += p['length_m']
    del m[None]
    return m

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/orestiada.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_only_the_classes_of_the_survey_and_no_other_width():
    assert len({p['id'] for p in ROWS}) == len(ROWS)
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *SIDES, 'clear_passage_m'}
    assert set(metres()) == set(build.CLASSES.values()) and all(p['clear_passage_m'] is None for p in ROWS)
    assert TOWN['sources'][TOWN['map']['source']]['url'] == build.MAP and TOWN['pages']['Orestiada accessibility plan'] == build.PLAN

def test_no_more_sidewalk_than_was_surveyed_and_no_date_that_is_not_stated():
    assert 10500 < sum(metres().values()) < 13000                  # the survey has 11.4 km between the junctions
    assert all(any(p[k] for k in SIDES) and p['best_evidence'] == 'survey' for p in ROWS)
    assert {p['survey_date'] for p in ROWS} == {None} and TOWN['map']['surveyed'] == 'undated'

def test_the_streets_are_in_the_town():
    (south, west), (north, east) = TOWN['map']['bounds']
    assert all(west < x < east and south < y < north for f in FEATURES for x, y in f['geometry']['coordinates'])

def test_what_the_survey_says_beside_the_widths_keeps_to_its_words():
    words = {'condition': {'good', 'fair', 'poor'}, 'ramps': {'none', 'not_to_standard', 'present', 'to_standard'}, 'guide_path': {'present', 'none'}, 'obstacles': {'furniture'}}
    for k in BESIDE: assert {p[f'survey_sidewalk_{d}_{k}'] for p in ROWS for d in ('left', 'right')} == words[k] | {None}
    assert {f'state.ramps_{w}' for w in words['ramps']} | {f'state.path_{w}' for w in words['guide_path']} == {k for k in TEXT if k.startswith(('state.ramps_', 'state.path_'))}
    for p in ROWS:      # nothing is said of a sidewalk that is missing or has no width
        for d in ('left', 'right'):
            if p[f'survey_sidewalk_{d}_class_m'] in (None, 'none'): assert not any(p[f'survey_sidewalk_{d}_{k}'] for k in BESIDE), p['id']

def test_a_word_of_the_map_is_read_as_it_stands():
    read = lambda paving, ramps, path: tuple(build.noted({'Δάπεδ': paving, 'Ράμπε': ramps, 'Όδευσ': path, 'Αστικ': ''}).values())[:3]
    assert read('Κακή', 'Με αποκλίσεις', 'ΝΑΙ') == ('poor', 'not_to_standard', 'present') and read('Μέτρια', 'NAI', 'OXI') == ('fair', 'present', 'none')      # the second has Latin letters
    assert read('', 'ΟΧΙ', 'ΟΧι') == (None, 'none', 'none')                    # an empty field is unknown
    assert read('Εμποδίζει', 'Δε χρειάζεται', '') == (None, None, None)        # a word of another field, and a sidewalk that needs no ramp
    with pytest.raises(KeyError): read('Άριστη', 'ΟΧΙ', 'ΟΧΙ')

def test_only_furniture_that_gets_in_the_way_has_a_word():
    """A sidewalk where it does not, or that has none, was not found free: the map asks about street furniture only."""
    read = lambda said: build.noted({'Δάπεδ': '', 'Ράμπε': '', 'Όδευσ': '', 'Αστικ': said})['obstacles']
    assert [read(x) for x in ('Εμποδίζει', 'Εμπιδίζει', 'Δεν εμποδίζει', 'ΟΧΙ', 'OXI', '')] == ['furniture', 'furniture', None, None, None, None]
    with pytest.raises(KeyError): read('Εν μέρει')

# --- the reading

def read(streets, walks, me=0):
    met = build.beside(streets[me], me, streets, STRtree(streets), walks, STRtree(walks))
    return {s: {i for i in v if i is not None} for s, v in met.items()}

STREET = LineString([(0, 0), (100, 0)])

def test_a_line_counts_for_the_side_it_lies_on():
    assert read([STREET], [LineString([(5, 5), (95, 5)])]) == {1: {0}, -1: set()}
    assert read([STREET], [LineString([(95, -5), (5, -5)])]) == {1: set(), -1: {0}}

def test_a_line_on_the_middle_across_or_far_away_says_nothing():
    for walk in ([(5, .5), (95, .5)], [(50, 2), (50, 12)], [(5, 20), (95, 20)]): assert read([STREET], [LineString(walk)]) == {1: set(), -1: set()}

def test_a_line_between_two_streets_belongs_to_the_nearer_one():
    streets, walk = [STREET, LineString([(0, 12), (100, 12)])], [LineString([(5, 4), (95, 4)])]
    assert read(streets, walk)[1] == {0} and read(streets, walk, 1) == {1: set(), -1: set()}

def test_a_side_needs_enough_places_that_agree():
    assert build.settle(['>2.05'] * 6 + [None] * 4) == '>2.05'
    assert build.settle(['>2.05'] * 4 + [None] * 6) is None and build.settle(['>2.05'] * 5 + ['none'] * 5) is None and build.settle(['none'] * 3) is None

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = ready(visit()); choose(page, 'orestiada'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Orestiada')"); ready(page)
    m = metres(); share = round(100 * (m['none'] + m['<1.0'] + m['1.0-1.65']) / sum(m.values()))
    assert f'{share}%' in page.inner_text('#ttl') and colours(page) > 2
    assert '1.0–1.65 m' in page.inner_text('#keys') and 'not clear passage' in page.inner_text('#about-orestiada')
    assert 'undated' not in details(page) and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_the_page_is_all_greek_and_fits(visit, width):
    page = ready(visit(width, 780, locale='el-GR')); choose(page, 'orestiada'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Ορεστιάδας')"); ready(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems and not english(page) - {'Lever'}, english(page)

def opened(page, wanted):
    """Open the first named stretch for which wanted(its row, a side) holds, by its link."""
    f, d = next((f, d) for f in FEATURES for d in ('left', 'right') if f['properties']['street_name'] and f['properties']['road_class'] not in ('pedestrian', 'steps') and wanted(f['properties'], d)); p = f['properties']; (a, b), (x, y) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#orestiada/{p['id']}/{(b + y) / 2:.5f},{(a + x) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=p['street_name']); unfold(page); return p, d

of = lambda p, d, k: p[f'survey_sidewalk_{d}_{k}']
walked = lambda name: [p for p in ROWS if p['street_name'] == name and p['road_class'] not in ('pedestrian', 'steps')]

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_says_the_paving_the_ramps_and_the_guide_path(visit, lang, locale):
    page = visit(360, 780, town='orestiada', locale=locale); ready(page, False); T = lambda k: TEXT[k][lang]
    p, d = opened(page, lambda p, d: of(p, d, 'condition') == 'poor' and of(p, d, 'ramps') == 'none' and of(p, d, 'guide_path') == 'none' and of(p, d, 'class_m') == '>2.05')
    said = page.locator(f'#card dl:has(.sd[data-side={d}]) dt:has(.sd[data-side={d}]) + dd').first.inner_text()
    for k in ('condition.poor', 'state.ramps_none', 'state.path_none'): assert T(k) in said, said
    assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
    p, d = opened(page, lambda p, d: of(p, d, 'guide_path') == 'none' and of(p, d, 'class_m') in ('<1.0', '1.0-1.65'))      # too narrow for one
    assert T('state.path_none') not in page.inner_text('#card') and not page.problems

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_a_wide_sidewalk_with_furniture_in_the_way_is_not_called_fit_for_a_wheelchair(visit, lang, locale):
    page = visit(360, 780, town='orestiada', locale=locale); ready(page, False)
    p, d = opened(page, lambda p, d: of(p, d, 'obstacles') and of(p, d, 'class_m') == '>2.05' and of(p, {'left': 'right', 'right': 'left'}[d], 'class_m') is None)
    said = page.locator(f'#card dl:has(.sd[data-side={d}]) dt:has(.sd[data-side={d}]) + dd').first.inner_text()
    assert TEXT['state.obstacles_furniture'][lang] in said and re.sub('<.*?>', '', TEXT['fit.wide'][lang]) in page.inner_text('#fits') and not page.problems
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); assert f"- {TEXT['state.obstacles_furniture']['el']}: " in page.input_value('#ask-body')      # the letter itself is in Greek
    assert page.evaluate("p => Fit.judge(p, .9)", p) == 'hindered'

def letter(page):
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); text = page.input_value('#ask-body')
    assert not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', text); return text, page.locator('#ask-english').text_content()

def test_the_letter_counts_what_is_missing_and_asks_for_it(visit):
    page = visit(town='orestiada'); ready(page, False); p, d = opened(page, lambda p, d: of(p, d, 'condition') == 'poor' and of(p, d, 'ramps') == 'none' and of(p, d, 'class_m') == '>2.05')
    both = letter(page); metres = Counter()
    for q in walked(p['street_name']):
        for s in ('left', 'right'):
            metres[f"condition.{of(q, s, 'condition')}"] += q['length_m']; metres[f"state.ramps_{of(q, s, 'ramps')}"] += q['length_m']; metres[f"state.obstacles_{of(q, s, 'obstacles')}"] += q['length_m']
            if of(q, s, 'class_m') == '>2.05': metres[f"state.path_{of(q, s, 'guide_path')}"] += q['length_m']
    for text, lang, unit in zip(both, ('el', 'en'), ('μ.', 'm')):
        assert TEXT['ask-town.state_surveyed'][lang] in text and TEXT['ask-town.ask_both'][lang] in text
        for k in ('condition.poor', 'condition.fair', 'state.ramps_none', 'state.ramps_not_to_standard', 'state.path_none', 'state.obstacles_furniture'):
            got = re.search(rf'^- {re.escape(TEXT[k][lang])}: ([\d.]+) {re.escape(unit)}$', text, re.M)
            assert abs(amount(got[1]) - metres[k]) <= 1 if metres[k] else not got, (k, metres[k])
    assert not page.problems

def test_a_street_in_good_order_that_only_lacks_proper_ramps_is_not_called_worn(visit):
    fine = lambda p, d: all(of(q, s, 'condition') in ('good', None) and of(q, s, 'class_m') in ('>2.05', None) for q in walked(p['street_name']) for s in ('left', 'right')) and of(p, d, 'ramps') == 'not_to_standard'
    page = visit(town='orestiada'); ready(page, False); opened(page, fine); text, _ = letter(page)
    assert TEXT['state.ramps_not_to_standard']['el'] in text and TEXT['ask-town.ask_state']['el'] not in text and not page.problems
    assert TEXT['ask-town.ask_ramps']['el'] in text or TEXT['ask-town.ask_both']['el'] in text

# --- the report and the question for the council

def test_the_counts_are_of_sidewalks_that_are_there_and_agree_with_the_map():
    said = lambda paving, ramps, path, way=None: {'condition': paving, 'ramps': ramps, 'guide_path': path, 'obstacles': way}
    lines = [('none', None, said('poor', 'none', 'none', 'furniture')), ('>2.05', None, said('poor', 'not_to_standard', 'none', 'furniture')), ('<1.0', None, said('good', 'none', 'none'))]
    assert build.tally(lines) == {'sidewalks': 2, 'poor': 1, 'no_ramps': 1, 'ramps_off': 1, 'wide': 1, 'no_path': 1, 'furniture': 1}
    n = TOWN['map']['found']; km = lambda wanted: sum(p['length_m'] for p in ROWS for d in ('left', 'right') if p[f'survey_sidewalk_{d}_class_m'] not in (None, 'none') and wanted(p, d)); every = km(lambda p, d: True)
    for k, column, word in (('poor', 'condition', 'poor'), ('no_ramps', 'ramps', 'none'), ('ramps_off', 'ramps', 'not_to_standard'), ('furniture', 'obstacles', 'furniture')): assert abs(n[k] / n['sidewalks'] - km(lambda p, d: of(p, d, column) == word) / every) < .06, k      # sidewalks here, metres there
    wide = lambda p, d: of(p, d, 'class_m') == '>2.05'; assert abs(n['no_path'] / n['wide'] - km(lambda p, d: wide(p, d) and of(p, d, 'guide_path') == 'none') / km(wide)) < .06

def filled(key, lang): return re.sub(r'\{(\w+)\}', lambda m: str(TOWN['map']['found'][m[1]]), TEXT[key][lang])

def test_the_question_gives_the_counts_and_asks_for_repairs():
    asked = json.loads((ROOT / '_site/orestiada-question.json').read_text(encoding='utf8'))
    for lang in ('el', 'en'):
        subject, says, ask, sources, sign = asked[lang]; assert says.split('\n')[1] == filled('question.text.survey', lang) and '2023' in says and '160' in says
        assert [x[3:] for x in ask.split('\n')[1:]] == [TEXT['question.text.survey_since'][lang], ' '.join(TEXT[f'question.text.{k}'][lang] for k in ('survey_plan', 'budget')), f"{TOWN['access_plan'][lang]} {TEXT['question.text.measure.approved'][lang]}"] and build.MAP in sources and not re.search(r'[{}]|None|\.\.', '\n'.join(asked[lang]))

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_report_has_the_counts_and_fits_on_four_pages(visit, lang, locale):
    page = visit(town='orestiada', locale=locale); assert len(report(page)) <= 4
    said = page.locator('#paper li.survey').text_content(); assert flat(said) == flat(filled('council.survey', lang) + filled('council.survey_basis', lang))
    assert filled('question.text.survey', lang)[:60] in flat(page.locator('#paper-question').text_content()) and not page.problems

# --- figures that seemed to contradict each other

def test_the_letter_gives_the_year_of_its_source_and_says_once_that_no_part_has_both_widths(visit):
    """The letter about Zarifi had "2.142 of the 2.142 m", and no year at all."""
    page = visit(town='orestiada'); ready(page, False); opened(page, lambda p, d: p['street_name'] == 'Ζαρίφη')
    for text, lang in zip(letter(page), ('el', 'en')):
        assert text.count(f"({TEXT['survey.undated.to_165'][lang]}), https://www.google.com/maps/") == 1 and TEXT['ask-town.blank_side'][lang] in text
        assert not re.search(r'([\d.]+) (?:από τα|of the) \1 ', text)
    assert not page.problems

def test_no_text_gives_another_length_than_the_report():
    """The report said 12.1 km read, and "about 11 km" as what the source covers."""
    read = sum(p['length_m'] for p in ROWS for d in ('left', 'right') if p[f'survey_sidewalk_{d}_class_m']) / 1000; assert 12 < read < 12.5
    news = json.loads((ROOT / 'data/news/2026-12-26-orestiada.json').read_text(encoding='utf8'))
    for lang, km in (('en', 'km'), ('el', 'χλμ')): assert f'{read:.0f} {km}' in news[lang] and not re.search(rf'\d+ {km}', json.dumps(TOWN, ensure_ascii=False))
