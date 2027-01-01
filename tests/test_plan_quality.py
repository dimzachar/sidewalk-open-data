"""How the plans of seven towns rate the condition of each sidewalk: on the card of a street, in the letter to the municipality, and in the question for the council and the report of the town (scripts/read_quality.py)."""
import csv, json, re, sys
from collections import Counter
from pathlib import Path
import again
import pytest
import town_files
from conftest import unfold
from test_ask_town import BOX
from test_figures import amount
from test_map import english, ready
from test_report import flat, report

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import read_quality as read
from in_the_way import to_m
from shapely import unary_union
from shapely.geometry import LineString

TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
TOWNS = town_files.towns(ROOT / 'data')
REBUILT = town_files.rebuilt(ROOT / 'data')
DATA = {town: again.read(ROOT / f'data/{town}.geojson')['features'] for town in read.MAPS}
SIDES = ('left', 'right')
FINE = {'both_good', 'both_high', 'both_excellent', 'high', 'paving_good'}      # no reason to write
WORST = {'both_not_good', 'both_very_low', 'very_low', 'paving_poor', 'poor_quality'}
IN_THE_WAY = {'both_not_good', 'both_very_low', 'both_low'}      # obstacles are part of what these plans rate
said = lambda p, d: p[f'survey_sidewalk_{d}_quality']
width = lambda p, d: p[f'survey_sidewalk_{d}_class_m']
wide = lambda p, d: width(p, d) in ('1.0-1.5', '≥1.5', '1.5-2.1', '1.6-2.0', '>2.0', '>2.1')      # 0.9 m or more
walked = lambda p: p['street_name'] and p['road_class'] not in ('pedestrian', 'steps')

# --- the data

@pytest.mark.parametrize('town', DATA)
def test_only_a_sidewalk_with_a_width_has_a_word_and_only_the_plan_s_own(town):
    rows = [f['properties'] for f in DATA[town]]
    assert {said(p, d) for p in rows for d in SIDES} - {None} == set(read.WORDS[town])
    for p in rows:
        for d in SIDES: assert said(p, d) is None or width(p, d) not in (None, 'none'), p['id']
    with open(ROOT / f'data/{town}.csv', encoding='utf-8-sig', newline='') as f: assert [[r[f'survey_sidewalk_{d}_quality'] or None for d in SIDES] for r in csv.DictReader(f)] == [[said(p, d) for d in SIDES] for p in rows]

def test_the_length_of_each_word_is_the_one_in_the_notes():
    want = {'acharnes': {'both_good': 11.4, 'both_not_good': 18.5}, 'elefsina': {'both_good': 25.6, 'both_not_good': 34.7}, 'chalkida': {'both_good': 31.3, 'both_not_good': 16.4},
            'agioi-anargyroi-kamatero': {'both_very_low': 1.1, 'both_low': 3.2, 'both_medium': 1.5, 'both_high': 1.4, 'both_excellent': .1},
            'elliniko-argyroupoli': {'paving_good': 3.7, 'paving_fair': 13.4, 'paving_poor': 13.6}, 'chaidari': {'very_low': .5, 'low': 1.9, 'medium': 3.6, 'high': 1.2},
            'pyli': {'poor_quality': 6.4, 'medium': 12.3, 'high': .9}}
    for town, lengths in want.items():
        km = Counter()
        for f in DATA[town]:
            for d in SIDES: km[said(f['properties'], d)] += f['properties']['length_m'] / 1000
        del km[None]; assert {k: round(v, 1) for k, v in km.items()} == lengths, town

def test_what_the_map_shows_is_left_out_where_it_can_t_be_told():
    line = LineString([(0, 0), (50, 0)]); row = {'length_m': 50.0, 'survey_sidewalk_left_class_m': '≥1.5', 'survey_sidewalk_right_class_m': None}
    keep = lambda got, name='1-0', **more: tuple(read.words('elefsina', name, {**row, **more}, {'1-0': (line, got), '31955526-0': (line, got)}).values()); both = {1: 'both_good', -1: 'both_not_good'}
    assert keep(both) == ('both_good', None) and keep(both, survey_sidewalk_left_class_m='none') == (None, None)      # no width, or no sidewalk
    assert keep({1: 'none', -1: None}) == (None, None) and keep(both, length_m=80.0) == (None, None) and keep(both, '2-0') == (None, None)
    assert keep(both, '31955526-0', survey_sidewalk_right_class_m='≥1.5') == ('both_good', None)      # taken out by eye

@pytest.mark.parametrize('town', DATA)
def test_it_stays_out_of_the_lists(town):
    """No list or letter about a school has it. The open dataset has it only for the towns that were cleared for it, and says why it lacks the others (test_open_marks.py)."""
    own = json.loads((ROOT / f'data/towns/{town}.json').read_text(encoding='utf8'))['open_data']['town']; assert ('condition' in own.get('marks', {})) != ('condition' in own.get('marks_left_out', {}))
    said = [t for k, v in TEXT.items() if k.startswith('state.quality_') and k.split('_', 1)[1] in read.WORDS[town] and k != 'state.quality_both_good' for t in v.values()]
    for f in (ROOT / '_site').glob(f'{town}-*.json'):
        if f.name == f'{town}-question.json': continue
        body = f.read_text(encoding='utf8'); assert '_quality' not in body and not [t for t in said if t in body], f.name

def test_nothing_says_that_a_way_is_free_and_each_town_says_what_its_plan_rates():
    for town in DATA:
        for lang, slabs, unknown in (('en', 'obstacles', 'does not'), ('el', 'εμπόδια', 'δεν')):
            text = TEXT[f'read.{town}_quality'][lang]; assert slabs in text and unknown in text.lower() and not re.search(r'clear passage|ελεύθερη ζώνη|1[.,]5', text)
            assert (slabs in TEXT[f'ask-town.state_quality.{town}'][lang]) == read.WORDS[town][0].startswith('both')      # the letter speaks of obstacles only where the plan rates them

GOOD_OR_POOR = {'both_good': 'καλή', 'both_not_good': 'κακή'}
LEGEND = {'acharnes': GOOD_OR_POOR, 'elefsina': GOOD_OR_POOR, 'chalkida': GOOD_OR_POOR, 'elliniko-argyroupoli': {'paving_good': 'καλή', 'paving_fair': 'μέτρια', 'paving_poor': 'κακή'},
          'chaidari': {'very_low': 'πολύ χαμηλή', 'low': 'χαμηλή', 'medium': 'μέτρια', 'high': 'καλή'}, 'pyli': {'poor_quality': 'κακή', 'medium': 'μέτρια', 'high': 'καλή'},
          'agioi-anargyroi-kamatero': {'both_very_low': 'πολύ χαμηλή', 'both_low': 'χαμηλή', 'both_medium': 'μέτρια', 'both_high': 'καλή', 'both_excellent': 'εξαιρετική'}}

@pytest.mark.parametrize('town', LEGEND)
def test_the_page_uses_the_words_of_the_plan_s_own_legend(town):
    assert set(LEGEND[town]) == set(read.WORDS[town])
    for word, legend in LEGEND[town].items(): assert re.search(rf'(^|δάπεδο σε ){legend} (κατάσταση|ποιότητα)', TEXT[f'state.quality_{word}']['el']), word

# --- the page

def stretch(page, town, wanted):
    """Open the first stretch for which wanted(its row) holds, by its link."""
    f = next(f for f in DATA[town] if walked(f['properties']) and wanted(f['properties'])); p = f['properties']; (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#{town}/{p['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=p['street_name']); unfold(page); return p

@pytest.mark.parametrize('town, locale', [(t, ('el-GR', 'en-GB')[i % 2]) for i, t in enumerate(DATA)])
def test_the_card_says_it_beside_each_width(visit, town, locale):
    page = visit(390, 844, town=town, locale=locale); ready(page, False); lang = locale[:2]; low = IN_THE_WAY if read.WORDS[town][0].startswith('both') else WORST | {'paving_fair', 'low'}
    p = stretch(page, town, lambda p: p['id'] not in REBUILT and any(wide(p, d) for d in SIDES) and all(said(p, d) in low for d in SIDES if wide(p, d)))
    for d in SIDES:
        if not said(p, d): continue
        assert page.locator(f'#card dl:has(.sd[data-side={d}]) dt:has(.sd[data-side={d}]) + dd').first.inner_text().endswith(', ' + TEXT[f'state.quality_{said(p, d)}'][lang])
    assert page.inner_html('#fits').startswith(TEXT['fit.wide' if low is IN_THE_WAY else 'fit.fits'][lang]) and TOWNS[town]['state'] == 'quality' and not page.problems
    source = json.loads((ROOT / f'data/towns/{town}.json').read_text(encoding='utf8'))['sources'][town]; assert source['title' if lang == 'en' else 'title_el'] in page.inner_text('#card')
    if lang == 'el': assert not english(page) - {'PDF'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390

@pytest.mark.parametrize('town', DATA)
def test_the_letter_adds_up_the_metres_of_the_street_and_names_the_worst_parts(visit, town):
    page = visit(town=town, locale='en-GB'); ready(page, False)
    low = lambda p: any(said(p, d) in WORST for d in SIDES); rows = [f['properties'] for f in DATA[town] if walked(f['properties'])]
    at = lambda n: [LineString([to_m(*c) for c in f['geometry']['coordinates']]).buffer(140) for f in DATA[town] if f['properties']['street_name'] == n]
    one = {n for n in {p['street_name'] for p in rows if low(p)} if unary_union(at(n)).geom_type == 'Polygon'}      # pieces over 300 m apart are two streets for the letter
    name = Counter(p['street_name'] for p in rows if p['street_name'] in one and low(p)).most_common(1)[0][0]
    stretch(page, town, lambda p: p['street_name'] == name and low(p)); page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); text = page.input_value('#ask-body')
    assert not re.search(r'undefined|NaN|null|state[._]|[{}<>]|\n\n\n', text); metres = Counter()
    for f in DATA[town]:
        p = f['properties']
        if p['street_name'] == name and walked(p):
            for d in SIDES: metres[said(p, d)] += p['length_m']
    for k in read.WORDS[town]:
        line = re.search(rf"^- {re.escape(TEXT[f'state.quality_{k}']['el'])}: ([\d.]+) μ\.$", text, re.M)
        assert bool(line) == (k not in FINE and metres[k] > 0) and (not line or abs(amount(line[1]) - metres[k]) <= 1), (k, metres)
    assert TEXT[f'ask-town.state_quality.{town}']['el'] in text and TEXT[f'ask-town.state_quality.{town}']['en'] in page.locator('#ask-english').text_content()
    head = TEXT['ask-town.state_worst_rated']['el']
    if head in text:
        tail = [r for r in text.split(head)[1].split('\n\n')[0].split('\n') if r.startswith('- ')]; assert len(tail) == 3
        assert any(TEXT[f'state.quality_{k}']['el'] in tail[0] for k in WORST & set(read.WORDS[town]))
    assert not page.problems

# --- the question for the council and the report of the town

LOWS = {'both_low', 'both_very_low', 'low', 'very_low'}

def told(town, lang):
    """The sentence of both, with its kilometres counted here from the rows."""
    sides = [(f['properties']['length_m'], said(f['properties'], d)) for f in DATA[town] for d in SIDES if said(f['properties'], d)]
    km = {'all': f'{sum(m for m, _ in sides) / 1000:.1f}', 'bad': f'{sum(m for m, w in sides if w in WORST | {"both_low", "low"}) / 1000:.1f}'}
    assert (km['bad'], km['all']) == {'acharnes': ('18.5', '29.9'), 'elefsina': ('34.7', '60.3'), 'chalkida': ('16.4', '47.6'), 'agioi-anargyroi-kamatero': ('4.2', '7.2'), 'elliniko-argyroupoli': ('13.6', '30.7'), 'chaidari': ('2.3', '7.1'), 'pyli': ('6.4', '19.6')}[town]
    return re.sub(r'\{(\w+)\}', lambda m: km[m[1]].replace('.', ',') if lang == 'el' else km[m[1]], TEXT[f'obstacles.{town}'][lang])

@pytest.mark.parametrize('town', DATA)
def test_the_question_for_the_council_says_how_much_is_in_the_lowest_steps_and_asks_to_put_it_right(town):
    for lang, parts in json.loads((ROOT / f'_site/{town}-question.json').read_text(encoding='utf8')).items():
        known, ask, sources = parts[1], parts[-3], parts[-2]; assert known.split('\n').count(told(town, lang)) == 1
        own = f'question.text.mend.{town}'; assert own in TEXT or not LOWS & set(read.WORDS[town]); mend = TEXT[own if own in TEXT else 'question.text.mend'][lang]; assert ('low' in mend or 'χαμηλή' in mend) == bool(LOWS & set(read.WORDS[town]))      # a plan with one class that it calls poor has no low steps to speak of
        assert ask.count(mend) == 1 and TEXT['question.text.clear'][lang] not in ask and sources.split('\n').count(TEXT[f'question.text.clear_source.{town}'][lang]) == 1
        for m in read.MAPS[town]: assert str(m['page']) in TEXT[f'question.text.clear_source.{town}'][lang] and str(m['page']) in TEXT[f'obstacles.basis.{town}'][lang]

@pytest.mark.parametrize('town, locale', [(t, ('el-GR', 'en-GB')[i % 2]) for i, t in enumerate(DATA)])
def test_the_report_of_the_town_says_the_same(visit, town, locale):
    page = visit(town=town, locale=locale); lang = locale[:2]; assert len(report(page)) <= 4
    assert flat(page.locator('#paper li.mapped').text_content()) == flat(told(town, lang) + TEXT[f'obstacles.basis.{town}'][lang]) and flat(told(town, lang)) in flat(page.locator('#paper-question').text_content()) and not page.problems

def test_a_street_that_is_the_same_from_end_to_end_is_said_to_be_so_once(visit):
    """Omirou in Acharnes is rated not good on both sides of every block, so naming three of them says nothing more. Sokratous has a side in good condition, so its letter names the parts."""
    of = lambda n: [p for f in DATA['acharnes'] if (p := f['properties'])['street_name'] == n]
    assert {said(p, d) for p in of('Ομήρου') for d in SIDES} == {'both_not_good'} and len(of('Ομήρου')) > 1 and all(walked(p) for p in of('Ομήρου')); assert len({said(p, d) for p in of('Σωκράτους') for d in SIDES}) > 1
    page = visit(town='acharnes', locale='en-GB'); ready(page, False)
    for name, same in (('Ομήρου', True), ('Σωκράτους', False)):
        stretch(page, 'acharnes', lambda p: p['street_name'] == name and any(said(p, d) in WORST for d in SIDES)); page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body')
        for l, text in (('el', page.input_value('#ask-body')), ('en', page.locator('#ask-english').text_content())):
            n = text.count(TEXT['state.quality_both_not_good'][l]); assert (TEXT['ask-town.state_same'][l] in text) == same and (n == 1 if same else n > 1), (name, l, n)
    assert not page.problems
