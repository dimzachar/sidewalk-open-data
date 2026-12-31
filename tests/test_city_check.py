"""The city's own check of Athens' sidewalks, from the draft of its plan: the rows of its table, each on the side of the street that it names, and always called a draft."""
from collections import Counter
import csv, json, math, re
from pathlib import Path
import pytest
import read_athens_check
from conftest import unfold
from figures import figure
from test_ask_town import WORDS, opened as letter
from test_map import ready
from test_report import flat as plain, report

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
with open(ROOT / 'data/checks/athens.csv', encoding='utf8', newline='') as f: TABLE = {int(r['row']): r for r in csv.DictReader(f)}
CHECK, T = load('data/checks/athens.json'), load('site/text/city-check.json')
SIDES = {s['row']: s for s in CHECK['sides']}
STREETS = [f for f in load('data/athens.geojson')['features'] if f['properties']['city_check_left'] or f['properties']['city_check_right']]
AT = {'town': '#feature-town-city-check', 'street': '#feature-street-city-check'}
comma = lambda s: re.sub(r'(?<=\d)\.(?=\d)', ',', s)      # the page writes the city's decimals as Greek does
flat = lambda c: (c[0] * 87800, c[1] * 110990)

# --- the source

def test_the_table_is_whole():
    """Counted in the text of the PDF: 1,145 rows on pages 376 to 549."""
    assert len(TABLE) == 1145 and {int(r['page']) for r in TABLE.values()} <= set(range(376, 550)) and list(TABLE) == list(range(1, 1146))
    first = TABLE[1]; assert (first['street'], first['side'], first['walk'], first['free'], first['floor']) == ('Πλ. Βάθης', 'Ανατολική', '>2.05', '>1.50', 'Καλή')      # read by eye on page 376
    assert (TABLE[4]['street'], TABLE[4]['part'], TABLE[4]['free'], TABLE[4]['note']) == ('Μαιζώνος', 'Μάγερ - Σωνιέρου', 'Όχι', 'Σκαλοπάτια επί της όδευσης')

def test_the_short_words_are_those_of_the_table():
    """Read again in another way: every wording of the table, by hand."""
    free = {'Ναι': 'over', 'ΝΑΙ': 'over', '>1.50': 'over', '>1.50μ': 'over', 'Όχι': 'under', '<1.50': 'under', '<1.51': 'under', '-': None}
    floor = {'Ακ': 'poor', 'Μέ': 'fair', 'Κα': 'good', '-': None, '': None}
    for n, s in SIDES.items():
        r = TABLE[n]; assert s['free'] == free.get(r['free'], 'part') and (s['floor'] == floor[r['floor'][:2]] or s['floor'] == 'part' and 'στο υπόλοιπο' in r['floor'] or s['floor'] == 'gate' and r['floor'] == 'Ακατάλληλη στην Πύλη του Αδιρανού'), n
        assert s['note'] == r['note'] and s['part'] == r['part'] and [s[k] for k in ('ramps_ok', 'ramps_bad', 'crossings_ok', 'crossings_bad')] == [int(r[k]) if r[k] else None for k in ('ramps_ok', 'ramps_bad', 'crossings_ok', 'crossings_bad')], n
        begins = {'<1.50': '<', '1.50-2.05': '1', '>2.05': '>', 'none': 'Α', 'street': 'ΠΛ', 'part': '<>1Κκ', None: '-'}; assert r['walk'][:1] in begins[s['walk']], (n, r['walk'])
    assert Counter(s['free'] for s in SIDES.values()) == {'over': 621, 'under': 440, 'part': 10, None: 6}

def test_every_row_lies_on_the_side_that_the_table_names():
    """Worked out again from the points alone: the lines of a row lie on that side of the stretch that has it, as the compass says."""
    towards, seen, wrong = {'Β': (0, 1), 'Ν': (0, -1), 'Α': (1, 0), 'Δ': (-1, 0)}, 0, []
    for f in STREETS:
        p, q = f['properties'], [flat(c) for c in f['geometry']['coordinates']]; mid = [sum(v) / 2 for v in zip(q[0], q[-1])]; dx, dy = q[-1][0] - q[0][0], q[-1][1] - q[0][1]; long = math.hypot(dx, dy) or 1
        for d, out in (('left', (-dy / long, dx / long)), ('right', (dy / long, -dx / long))):
            for n in map(int, filter(None, (p[f'city_check_{d}'] or '').split(';'))):
                side = towards.get(TABLE[n]['side'][:1]); near = min(math.dist(mid, flat(c)) - math.dist(flat(l[0]), flat(l[-1])) for l in SIDES[n]['lines'] for c in l); assert near < 150 + long, (p['id'], n)
                if side: seen += 1; wrong += [(p['id'], n)] * (out[0] * side[0] + out[1] * side[1] < 0)
    assert seen > 1300 and len(wrong) < .02 * seen, wrong      # a bent stretch can look elsewhere from end to end

def test_where_the_two_sides_differ_the_survey_agrees():
    rank, wide, same, other = {'none': 0, '<1.0': 1, '1.0-2.0': 2, '>2.0': 3}, {'none': 0, '<1.50': 1, '1.50-2.05': 2, '>2.05': 3}, 0, 0
    for f in STREETS:
        p = f['properties']; a, b = p['city_check_left'], p['city_check_right']
        if not a or not b or ';' in a + b: continue
        a, b, l, r = SIDES[int(a)]['walk'], SIDES[int(b)]['walk'], p['survey_sidewalk_left_class_m'], p['survey_sidewalk_right_class_m']
        if a in wide and b in wide and l and r and a != b and l != r: agrees = (wide[a] > wide[b]) == (rank[l] > rank[r]); same += agrees; other += not agrees
    assert (same, other) == (46, 7)

def test_it_feeds_no_width_and_is_in_no_file_of_the_open_dataset():
    assert not [k for k in STREETS[0]['properties'] if k.startswith('city_check') and k.endswith('_m')]
    for f in (ROOT / '_site/data/v1').rglob('*athens*'):
        if f.suffix in ('.csv', '.json', '.geojson'): assert 'city_check' not in f.read_text(encoding='utf8'), f

def test_every_text_is_asked_for_and_there():
    code = (ROOT / 'site/features/city-check.js').read_text(encoding='utf8'); word = lambda k: {s[k] for s in SIDES.values()} - {None}
    want = {'title', 'street', 'differs', 'again', *re.findall(r"T\(['`]city-check\.([a-z]+)['`]", code), *re.findall(r"line\('([a-z]+)'", code), *(f'key.{k}' for k in ('under', 'part', 'over', 'unsaid')), *(f'{k}.{v}' for k in ('free', 'walk', 'floor', 'guide') for v in word(k)), *(f'high.{v}' for v in word('high') - {'yes'}), *(f'names.{n}' for s in SIDES.values() for n in s['names'])}
    assert {k.removeprefix('city-check.') for k in T} == want

# --- the page

def test_the_map_has_the_lines_and_the_numbers(visit):
    for lang, locale, words in (('en', 'en-GB', ('draft of May 2026', '1145', '1077', 'does not prove')), ('el', 'el-GR', ('προσχέδιο του Μαΐου 2026', '1.145', '1.077', 'δεν αποδεικνύει'))):
        page = visit(town='athens', locale=locale); ready(page); page.click(f"{AT['town']} > summary"); page.wait_for_selector(f"{AT['town']} [data-free=under]")
        text = page.locator(AT['town']).text_content(); assert all(w in text for w in words) and not page.problems
        assert [int(page.locator(f"{AT['town']} [data-free={k}] b").last.text_content()) for k in ('under', 'part', 'over', 'unsaid')] == [440, 10, 621, 6]
        assert page.evaluate("getComputedStyle(document.querySelector('.leaflet-roads-pane')).filter") != 'none' and page.locator('.leaflet-city-check-pane canvas').count() == 1

def card(visit, p, locale='en-GB'):
    q = next(f['geometry']['coordinates'] for f in load('data/athens.geojson')['features'] if f['properties']['id'] == p['id']); legs = [math.dist(flat(a), flat(b)) for a, b in zip(q, q[1:])]; rest = sum(legs) / 2
    for a, b, m in zip(q, q[1:], legs):
        if rest <= m: break
        rest -= m
    x, y = (a[i] + (b[i] - a[i]) * rest / m for i in (0, 1)); page = visit(town=f"athens-{p['district']}/{p['id']}/{y:.5f},{x:.5f}", locale=locale); page.wait_for_selector('#card h3'); return ready(page)

def named(part, lang): return part if lang == 'el' else ''      # in Latin letters on the English page: test_the_part_is_in_latin_letters
def opened(visit, p, locale):
    page = card(visit, p, locale); unfold(page); page.click(f"{AT['street']} > summary"); page.wait_for_selector(f"{AT['street']} dl"); return page
def rows(p, d): return [int(n) for n in (p[f'city_check_{d}'] or '').split(';') if n]
def pick(test, long=20): return next(f['properties'] for f in STREETS if f['properties']['length_m'] > long and test(f['properties']))

def street(test): return next((f['properties'], *(SIDES[int(f['properties'][f'city_check_{d}'])] for d in ('left', 'right'))) for f in STREETS if all((f['properties'][f'city_check_{d}'] or ';').isdigit() for d in ('left', 'right')) and test(*(SIDES[int(f['properties'][f'city_check_{d}'])] for d in ('left', 'right'))))

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_has_the_answers_of_each_side(visit, lang, locale):
    p, left, right = street(lambda a, b: a['free'] == 'under' and b['free'] == 'over' and a['note'] and a['names'] and a['ramps_bad'] and a['floor'] == 'poor')
    page = card(visit, p, locale); unfold(page); page.click(f"{AT['street']} > summary"); page.wait_for_selector(f"{AT['street']} dl")
    text = page.locator(AT['street']).text_content(); say = lambda k: re.sub('<.*?>', '', T[f'city-check.{k}'][lang])
    for w in (say('draft'), say('free.under'), say('free.over'), say('floor.poor'), named(left['part'], lang), comma(left['note']), named(right['part'], lang), say('bad').replace('{n}', str(left['ramps_bad']))): assert w in text, w
    assert (T['city-check.names'][lang] in text) == (lang == 'en'); assert page.locator(f"{AT['street']} dl").count() == 2 and not page.problems

# the survey's class and the city's, where no width fits both
APART = {('none', '<1.50'), ('none', '1.50-2.05'), ('none', '>2.05'), ('<1.0', '1.50-2.05'), ('<1.0', '>2.05'), ('<1.0', 'none'), ('1.0-2.0', '>2.05'), ('1.0-2.0', 'none'), ('>2.0', '<1.50'), ('>2.0', 'none')}
def differs(p): return [d for d in ('left', 'right') if any((p[f'survey_sidewalk_{d}_class_m'], SIDES[n]['walk']) in APART for n in rows(p, d))]

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_a_side_with_two_widths_says_that_the_sources_differ(visit, lang, locale):
    assert 100 < sum(len(differs(f['properties'])) for f in STREETS) < 200
    for want in (1, 0):
        p = pick(lambda p: len(differs(p)) == want and all(len(rows(p, d)) == 1 and SIDES[rows(p, d)[0]]['walk'] in ('<1.50', '1.50-2.05', '>2.05') and p[f'survey_sidewalk_{d}_class_m'] for d in ('left', 'right')))
        said = opened(visit, p, locale).locator(f"{AT['street']} [data-says=differs]"); assert said.count() == want
        if want: assert said.text_content() == re.sub('<.*?>', '', T['city-check.differs'][lang]) and '2022' in said.text_content() and '2026' in said.text_content()

def test_a_part_that_the_table_has_twice_is_shown_once_or_told(visit):
    for row, many in ((299, 2), (284, 1)):      # Liosion with two answers, Antoniadou with the same row again
        p = pick(lambda p: row in rows(p, 'left') + rows(p, 'right'), 5); d = 'left' if row in rows(p, 'left') else 'right'; assert len(rows(p, d)) == 2
        page = opened(visit, p, 'en-GB'); other = len(rows(p, 'right' if d == 'left' else 'left'))
        assert page.locator(f"{AT['street']} dl").count() == many + other and page.locator(f"{AT['street']} [data-says=again]").count() == many - 1 and not page.problems

def test_the_part_is_in_latin_letters(visit):
    page = opened(visit, pick(lambda p: 'έως' in ''.join(SIDES[n]['part'] for n in rows(p, 'left'))), 'en-GB')
    for text in page.locator(f"{AT['street']} dl").evaluate_all("all => all.map(e => e.previousElementSibling.textContent)"): assert text.startswith('Part: ') and not re.search('[Α-ωά-ώ]', text) and ' – ' in text

def test_a_street_that_was_not_checked_says_nothing_of_it(visit):
    other = next(f['properties'] for f in load('data/athens.geojson')['features'] if f['properties']['street_name'] and not f['properties']['city_check_left'] and not f['properties']['city_check_right'])
    page = card(visit, other); assert page.locator(AT['street']).get_attribute('hidden') is not None

def test_a_comment_that_is_served_differs_from_the_table_only_in_the_comma():
    served = {s['row']: s.get('note') or '' for s in json.loads((SITE / 'athens-check.json').read_text(encoding='utf8'))['sides']}
    assert served.keys() == SIDES.keys() and served == {n: comma(TABLE[n]['note']) for n in served} and sum(x != TABLE[n]['note'] for n, x in served.items()) > 20

# --- the council question, the proposals of the districts, the report and the letters

COUNT = json.loads((ROOT / 'data/towns/athens.json').read_text(encoding='utf8'))['map']['city_check']
def test_the_figures_of_the_city_and_its_districts_are_those_of_the_rows():
    assert COUNT == read_athens_check.counted(CHECK, load('data/athens.geojson')['features']) and COUNT['all'] == [len(SIDES), sum(s['free'] == 'under' for s in SIDES.values())]
    assert [sum(v[i] for k, v in COUNT.items() if k != 'all') for i in (0, 1)] == COUNT['all'] and set(COUNT) == {'all', *'1234567'}

@pytest.mark.parametrize('part', COUNT)
def test_the_question_and_each_proposal_quote_the_draft_with_its_source(part):
    for lang, parts in json.loads((SITE / ('athens-question.json' if part == 'all' else f'athens-{part}-question.json')).read_text(encoding='utf8')).items():
        said = [x for x in parts[1].split('\n') if '2026' in x]; assert len(said) == 1 and {'en': 'draft', 'el': 'προσχέδιο'}[lang] in said[0]
        assert f"{COUNT[part][1]} {'of' if lang == 'en' else 'από'} {figure(COUNT[part][0], lang)} " in said[0] and parts[-2].count(CHECK['plan']['page']) == 1 and CHECK['plan']['pages'] in parts[-2]

def test_the_texts_say_that_parts_of_the_table_repeat():
    n = sum(v > 1 for v in Counter((s['street'], s['part'], s['side']) for s in SIDES.values()).values()); assert n == 15
    for key, texts in (('question.text.city_check_source', load('site/text/question.json')), ('council.check_basis', load('site/text/council.json'))): assert all(f' {n} ' in v for v in texts[key].values())

def test_the_main_figure_the_question_and_the_proposals_name_the_draft_and_say_that_the_city_chose_the_routes():
    council, question = load('site/text/council.json'), load('site/text/question.json')
    for lang, draft, chose in (('en', 'draft', 'chose'), ('el', 'προσχέδιο', 'επέλεξε')):
        assert draft in council['council.check'][lang] and chose in council['council.check_basis'][lang]
        for key in ('question.text.city_check', 'question.text.part.city_check'): assert draft in question[key][lang] and chose in question[key][lang]

def test_no_other_town_quotes_it():
    assert [f.name for f in SITE.glob('*-question.json') if CHECK['plan']['page'] in f.read_text(encoding='utf8') and not f.name.startswith('athens-')] == []


@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
@pytest.mark.parametrize('town, button, part', [('athens-1', '#sum-all', 'all'), ('athens-5', '#sum-print', '5')])
def test_the_report_has_the_figure_and_calls_it_a_draft(visit, town, button, part, locale):
    lang = locale[:2]; page = ready(visit(town=town, locale=locale)); sheets = report(page, button); said = page.locator('#paper li.check'); all_, n = COUNT[part]; texts = load('site/text/council.json')
    want = texts['council.check'][lang].replace('{n}', str(n)).replace('{all}', figure(all_, lang)); assert said.count() == 1 and plain(want) in plain(said.text_content()) and plain(texts['council.check_basis'][lang]) in plain(said.text_content()) and len(sheets) <= 4 and not page.problems

FINDING = json.loads((ROOT / 'data/towns/athens.json').read_text(encoding='utf8'))['finding']
def on_street(part, name):
    """The rows beside a street of a district: what its letter counts."""
    return {int(n) for f in STREETS if (p := f['properties'])['street_name'] == name and str(p['district']) == part and not p.get('next_town') for d in ('left', 'right') for n in (p[f'city_check_{d}'] or '').split(';') if n}

LETTER = {k: v for k, v in load('site/text/ask-town.json').items() if k.startswith('ask-town.check')}
def quoted(rows, lang):
    said = lambda k, **v: re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), LETTER[k][lang]); free, floor = (sum(SIDES[r][k] == v for r in rows) for k, v in (('free', 'under'), ('floor', 'poor')))
    return said('ask-town.check', all=len(rows), found=said('ask-town.check_and').join([*([said('ask-town.check_free', n=free)] if free else []), *([said('ask-town.check_floor', n=floor)] if floor else [])])) if free or floor else None

def test_no_letter_takes_what_the_map_places_for_all_that_the_draft_has():
    """The table has 63 sides of Αλεξάνδρας and the letter about it in the 7th district said that the draft has 23: the others lie in the 1st, or have no clear place."""
    assert (sum(r['street'] == 'Αλεξάνδρας Λεωφ.' for r in TABLE.values()), len(on_street('7', 'Αλεξάνδρας'))) == (63, 23)
    assert 'mapped here' in LETTER['ask-town.check']['en'] and 'ο χάρτης τοποθετεί εδώ' in LETTER['ask-town.check']['el']

@pytest.mark.parametrize('part, name', [('3', 'Αλόπης'), ('3', 'Πειραιώς'), ('1', 'Ιπποκράτους'), ('2', 'Βουλιαγμένης'), ('7', 'Αλεξάνδρας')])
def test_the_letter_about_a_checked_street_quotes_its_own_check(visit, part, name):
    # Ιπποκράτους and Βουλιαγμένης have so much else to say that their letters once left the city's own finding out
    page = ready(visit(town=f'athens-{part}'), False); letter(page, name); rows = on_street(part, name)
    for lang, text in (('el', page.input_value('#ask-body')), ('en', page.locator('#ask-english').text_content())):
        assert text.count(quoted(rows, lang)) == 1 and text.count(CHECK['plan']['page']) == 1 and len(text.split()) <= WORDS and FINDING[lang] not in text and '{own}' not in text
    assert not page.problems
