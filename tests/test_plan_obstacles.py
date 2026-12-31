"""What a second map in the plans of Rafina, Kos and Florina says of obstacles on each sidewalk: on the card of a street, and in the letter to the municipality (scripts/read_obstacles.py)."""
import csv, json, re, sys
from collections import Counter
from pathlib import Path
import pytest
import town_files
from conftest import unfold
from test_ask_town import BOX
from test_figures import amount
from test_map import english, ready
from test_report import flat, report

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import read_obstacles as read
from shapely.geometry import LineString

TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
TOWNS = town_files.towns(ROOT / 'data')
load = lambda town: json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']
DATA = {town: load(town) for town in read.WORDS}
SIDES = ('left', 'right')
BAD = {'rafina': ('many', 'some'), 'kos': ('under_1.5',), 'florina': ('up_to_4', 'over_7')}
said = lambda p, d: p[f'survey_sidewalk_{d}_obstacles']
width = lambda p, d: p[f'survey_sidewalk_{d}_class_m']
walked = lambda p: p['street_name'] and p['road_class'] not in ('pedestrian', 'steps')

# --- the data

@pytest.mark.parametrize('town', DATA)
def test_only_a_sidewalk_with_a_width_has_a_word_and_only_the_plan_s_own(town):
    rows = [f['properties'] for f in DATA[town]]
    assert {said(p, d) for p in rows for d in SIDES} - {None} == set(read.WORDS[town])
    for p in rows:
        for d in SIDES: assert said(p, d) is None or width(p, d) not in (None, 'none'), p['id']
    with open(ROOT / f'data/{town}.csv', encoding='utf-8-sig', newline='') as f: assert [[r[f'survey_sidewalk_{d}_obstacles'] or None for d in SIDES] for r in csv.DictReader(f)] == [[said(p, d) for d in SIDES] for p in rows]

@pytest.mark.parametrize('town, street, words', [
    ('florina', 'Βασιλέως Γεωργίου', {'over_7'}),              # the plan's text names this street and the next for their many obstacles, page 52
    ('florina', 'Καπετάν Βαγγέλη', {'over_7'}),
    ('florina', 'Νικολάου Χάσου', {'up_to_4'}),                # and this one for goods of shops
    ('kos', 'Αρτεμισίας', {'under_1.5'})])
def test_streets_read_from_the_map_by_eye(town, street, words):
    found = {said(f['properties'], d) for f in DATA[town] if f['properties']['street_name'] == street for d in SIDES} - {None}
    assert found == words, found

def test_the_length_of_each_word_is_the_one_in_the_notes():
    for town, want in {'rafina': {'many': 4.4, 'some': 9.5, 'few': 11.9}, 'kos': {'under_1.5': 3.4}, 'florina': {'0': 5.6, 'up_to_4': 6.2, 'over_7': 1.7}}.items():
        km = Counter()
        for f in DATA[town]:
            for d in SIDES: km[said(f['properties'], d)] += f['properties']['length_m'] / 1000
        del km[None]; assert {k: round(v, 1) for k, v in km.items()} == want

def test_what_the_map_shows_is_left_out_where_it_can_t_be_told():
    line = LineString([(0, 0), (50, 0)]); row = {'length_m': 50.0, 'survey_sidewalk_left_class_m': '≥1.5', 'survey_sidewalk_right_class_m': None}
    keep = lambda town, got, name='1-0', **more: tuple(read.words(town, name, {**row, **more}, {'1-0': (line, got), '84679728-18': (line, got)}).values())
    assert keep('kos', {1: 'under_1.5', -1: 'under_1.5'}) == ('under_1.5', None)                                     # no width, no word
    assert keep('kos', {1: 'under_1.5', -1: None}, survey_sidewalk_left_class_m='none') == (None, None)
    assert keep('kos', {1: 'free', -1: None}) == (None, None)                                                        # "1.5 m or more clear" is never repeated
    assert keep('kos', {1: 'under_1.5', -1: None}, length_m=80.0) == (None, None)                                    # another stretch today under the same number
    assert keep('kos', {1: 'under_1.5', -1: None}, '2-0') == (None, None) and keep('rafina', {1: 'some', -1: None}, '84679728-18') == (None, None)

def test_the_open_dataset_has_it_or_says_why_not():
    for town in DATA: own = json.loads((ROOT / f'data/towns/{town}.json').read_text(encoding='utf8'))['open_data']['town']; assert ('in_the_way' in own.get('marks', {})) != ('in_the_way' in own.get('marks_left_out', {})), town

def test_nothing_says_that_a_way_is_free():
    texts = [v for k, t in TEXT.items() if k.startswith('state.obstacles_') or k in {f'read.{t}_obstacles' for t in DATA} or k.endswith('state_obstacles') for v in t.values()]
    assert len(texts) == 24 and not [t for t in texts if re.search(r'1\.5 m or more|1,5 μ\. και πάνω|clear passage|ελεύθερη ζώνη', t)]

def test_a_count_of_zero_is_told_as_the_number_that_the_plan_gives():
    """In Greek "no obstacles were counted" also means that nobody counted them."""
    for lang in ('en', 'el'):
        assert TEXT['state.obstacles_0'][lang].startswith('0 ') and TEXT['state.obstacles_0'][lang][2:] == TEXT['state.obstacles_over_7'][lang].split(' 7 ')[1]
        assert not re.search(r'δεν μετρήθηκαν|not? obstacles counted', TEXT['read.florina_obstacles'][lang], re.I)

# --- the page

def stretch(page, town, wanted, once=False):
    """Open the first stretch for which wanted(its row) holds, by its link. once: its street is that stretch alone."""
    many = Counter(f['properties']['street_name'] for f in DATA[town])
    f = next(f for f in DATA[town] if walked(f['properties']) and wanted(f['properties']) and not (once and many[f['properties']['street_name']] > 1)); p = f['properties']; (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#{town}/{p['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=p['street_name']); unfold(page); return p

def letter(page):
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); text = page.input_value('#ask-body')
    assert not re.search(r'undefined|NaN|null|state\.|[{}<>]|\n\n\n', text); return text

@pytest.mark.parametrize('town, lang, locale', [('rafina', 'en', 'en-GB'), ('kos', 'el', 'el-GR'), ('florina', 'el', 'el-GR')])
def test_the_card_says_it_beside_each_width_and_not_that_a_wheelchair_fits(visit, town, lang, locale):
    page = visit(390, 844, town=town, locale=locale); ready(page, False); wide = lambda p, d: width(p, d) and width(p, d)[0] in '≥>12'
    p = stretch(page, town, lambda p: all(said(p, d) in BAD[town] and wide(p, d) for d in SIDES))
    for d in SIDES: assert page.locator(f'#card dl:has(.sd[data-side={d}]) dt:has(.sd[data-side={d}]) + dd').first.inner_text().endswith(', ' + TEXT[f'state.obstacles_{said(p, d)}'][lang])
    assert page.inner_html('#fits').startswith(TEXT['fit.wide'][lang]) and TOWNS[town]['state'] == 'obstacles' and not page.problems
    source = json.loads((ROOT / f'data/towns/{town}.json').read_text(encoding='utf8'))['sources'][town]; assert source['title' if lang == 'en' else 'title_el'] in page.inner_text('#card')
    if lang == 'el': assert not english(page) - {'PDF'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390

@pytest.mark.parametrize('town', DATA)
def test_the_letter_adds_up_the_metres_of_the_street(visit, town):
    page = visit(town=town, locale='en-GB'); ready(page, False)
    names = Counter(f['properties']['street_name'] for f in DATA[town] if walked(f['properties']) and any(said(f['properties'], d) in BAD[town] for d in SIDES))
    name = names.most_common(1)[0][0]; stretch(page, town, lambda p: p['street_name'] == name and any(said(p, d) in BAD[town] for d in SIDES)); text = letter(page); T = lambda k: TEXT[k]['el']
    metres = Counter()
    for f in DATA[town]:
        p = f['properties']
        if p['street_name'] == name and walked(p):
            for d in SIDES: metres[said(p, d)] += p['length_m']
    for k in BAD[town]:
        line = re.search(rf"^- {re.escape(T(f'state.obstacles_{k}'))}: ([\d.]+) μ\.$", text, re.M); assert bool(line) == bool(metres[k]) and (not line or abs(amount(line[1]) - metres[k]) <= 1), (k, metres)
    assert T('ask-town.state_obstacles') in text and TEXT['ask-town.state_obstacles']['en'] in page.locator('#ask-english').text_content()
    tail = [r for r in text.split(T('ask-town.state_worst_obstacles'))[1].split('\n\n')[0].split('\n') if r.startswith('- ')]; assert len(tail) == 3 and all(re.match(r'- .+ \([\d.]+ μ\.\): .+', r) for r in tail) and not page.problems

@pytest.mark.parametrize('town', DATA)
def test_a_street_with_wide_sidewalks_gets_a_letter_for_its_obstacles(visit, town):
    page = visit(town=town); ready(page, False); wide = lambda p, d: width(p, d) and width(p, d)[0] in '≥>2' or width(p, d) in ('1.6-2.0', '1.5-2.1')
    names = {f['properties']['street_name'] for f in DATA[town]} - {f['properties']['street_name'] for f in DATA[town] if not all(wide(f['properties'], d) for d in SIDES)}
    stretch(page, town, lambda p: p['street_name'] in names and any(said(p, d) in BAD[town] for d in SIDES)); text = letter(page)
    assert TEXT['ask-town.trouble']['el'] in text and TEXT['ask-town.ask_state']['el'] in text and TOWNS[town] and TEXT['ask-town.state_obstacles']['el'] in text and not page.problems

def test_the_tool_for_wheelchairs_says_what_is_in_the_way(visit):
    page = visit(town='kos', locale='en-GB'); ready(page); page.click('#m-who-fits'); page.wait_for_selector('[data-found=hindered]')
    assert TEXT['who-fits.marked']['en'] in page.locator('#walk, body').first.text_content() and not page.problems

# --- the question for the council and the report of the town

def told(town, lang):
    """The sentence of both, with its kilometres counted here from the rows: those of Kos against the sidewalks of 1.5 m or more, because its map is used only for where too little is left."""
    sides = [(f['properties']['length_m'], said(f['properties'], d)) for f in DATA[town] for d in SIDES if (width(f['properties'], d) == '≥1.5' if town == 'kos' else said(f['properties'], d))]
    km = {k: f'{sum(m for m, w in sides if fits(w)) / 1000:.1f}' for k, fits in {'all': lambda w: True, 'bad': lambda w: w in BAD[town], 'worst': lambda w: w in ('many', 'over_7')}.items()}
    assert (km['bad'], km['all'], km['worst']) == {'rafina': ('13.9', '25.8', '4.4'), 'kos': ('2.7', '7.1', '0.0'), 'florina': ('7.9', '13.6', '1.7')}[town]
    return re.sub(r'\{(\w+)\}', lambda m: km[m[1]].replace('.', ',') if lang == 'el' else km[m[1]], TEXT[f'obstacles.{town}'][lang])

@pytest.mark.parametrize('town', DATA)
def test_the_question_for_the_council_says_on_how_much_the_plan_finds_obstacles_and_asks_to_clear_them(town):
    for lang, parts in json.loads((ROOT / f'_site/{town}-question.json').read_text(encoding='utf8')).items():
        known, ask, sources = parts[1], parts[-3], parts[-2]; assert known.split('\n').count(told(town, lang)) == 1
        assert ask.count(TEXT['question.text.clear'][lang]) == 1 and sources.split('\n').count(TEXT[f'question.text.clear_source.{town}'][lang]) == 1 and str({'rafina': 10, 'kos': 33, 'florina': 52}[town]) in TEXT[f'question.text.clear_source.{town}'][lang]

def test_a_town_without_such_a_map_is_not_asked_about_it():
    clear = TEXT['question.text.clear']
    for f in (ROOT / '_site').glob('*-question.json'):
        if (town := f.name.removesuffix('-question.json')) in TOWNS and town not in DATA: assert not any(clear[lang] in '\n'.join(parts) for lang, parts in json.loads(f.read_text(encoding='utf8')).items()), town

@pytest.mark.parametrize('town, lang, locale', [('rafina', 'el', 'el-GR'), ('kos', 'en', 'en-GB'), ('florina', 'el', 'el-GR')])
def test_the_report_of_the_town_says_the_same(visit, town, lang, locale):
    page = visit(town=town, locale=locale); assert len(report(page)) <= 4
    assert flat(page.locator('#paper li.mapped').text_content()) == flat(told(town, lang) + TEXT[f'obstacles.basis.{town}'][lang]) and flat(told(town, lang)) in flat(page.locator('#paper-question').text_content()) and not page.problems
