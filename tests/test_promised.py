""""Promised, not built": what the plans of Lamia and Rafina promise, what is known about it since, and nothing that no source says."""
import json, re
from collections import defaultdict
from pathlib import Path
import pytest
from conftest import choose, find
from test_map import english, ready

ROOT = Path(__file__).parent.parent
AT = '#feature-problem-promised'
load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
PLAN = load('data/promised/lamia.json')
SAID = PLAN['later']['streets']
WIDTHS = defaultdict(list)
for s in PLAN['sections']: WIDTHS[s[2]].append(s[6])
of = lambda kind: {n for n in WIDTHS if SAID.get(n, {}).get('is') == kind}

# --- the data

def test_the_plan_is_read_whole_and_every_street_is_on_the_map():
    assert len(PLAN['sections']) == 123 and len(WIDTHS) == 37 and sum(n.startswith('Πλατεία') for n in WIDTHS) == 2
    assert set(WIDTHS) <= set(load('data/lamia-names.json').values())
    first, last = PLAN['plan']['pages']
    assert all(first <= page <= last and 1 <= route <= 7 and m in (1.5, 2.05, 2.5, 3) for page, route, *_, m in PLAN['sections'])
    assert len({tuple(s[:6]) for s in PLAN['sections']}) == 123

@pytest.mark.parametrize('section', [      # read by eye on the pages of the plan
    [21, 1, 'Αλύτρωτων Πατρίδων', 'Βόρεια', 'Μ. Τσιάτση', 'Κων/νου Λευκαδίτη', 2.05], [60, 5, 'Πλατεία Πάρκου', 'Έναντι πλατείας', 'Καποδιστρίου', 'Σατωβριάνδου', 1.5],
    [61, 5, 'Χατζοπούλου', 'Νότια', 'Δροσοπούλου', 'Σατωβριάνδου', 1.5]])
def test_known_rows_of_the_plan(section): assert section in PLAN['sections']

def test_a_street_without_works_in_the_plan_is_not_promised():
    assert 'Ρήγα Φεραίου' not in WIDTHS      # page 60 has it with ramps and paving only

def test_not_built_rests_on_a_source_from_after_the_deadline():
    due = PLAN['approved']['year'] + PLAN['plan']['years']
    assert int(PLAN['later']['published'][:4]) > due and all(PLAN[k]['url'].startswith('https://') for k in ('plan', 'approved', 'later'))
    assert set(SAID) <= set(WIDTHS) and of('narrow') == {'Καραϊσκάκη', 'Υψηλάντου'} and of('nearly') == {'Κύπρου', 'Λεωνίδου'}
    assert all(max(SAID[n]['cm']) < 100 * min(WIDTHS[n]) for n in of('narrow'))      # narrower than the least that the plan gives it

def test_the_page_gets_the_same_streets():
    streets = load('_site/lamia-promised.json')['streets']
    assert {s['name']: s['m'] for s in streets} == {n: [min(m), max(m)] for n, m in WIDTHS.items()} and sum(s['sections'] for s in streets) == 123

@pytest.mark.parametrize('lang, when', [('el', '2/11/2026'), ('en', '2 November 2026')])
def test_the_question_for_the_council_says_no_more_than_the_sources(lang, when):
    parts = load('_site/lamia-question.json')[lang]; text = '\n\n'.join(parts); assert not re.search(r'\{\w+\}|None|\.\.|€|\beuro|ευρώ', text)
    assert re.search(r'35 \S+ (and|και) 2 ', text) and all(n in text for n in SAID) and all(PLAN[k]['url'] in parts[-2] for k in ('plan', 'approved', 'later'))
    assert_the_deadline_has_its_condition(text, lang, when); assert {'en': 'has prepared a study', 'el': 'έχει ετοιμάσει μελέτη'}[lang] in text      # what the municipality has done is said too
    own = load('_site/findings.json')['lamia'][lang]; assert parts[1].split('\n')[0] == own; parts[1] = parts[1].removeprefix(own)      # what the plan itself finds is quoted with its page (test_findings.py)
    assert '1.5 m' not in parts[1] and 'openstreetmap' not in text.lower() and '40%' not in text      # nothing from the widths of the map

def assert_the_deadline_has_its_condition(text, lang, when):
    """The approval is known from an article only: its date stands before the year, and "if so" before the end of the time."""
    order = [when, '2023', {'en': 'If so', 'el': 'Αν ισχύει αυτό'}[lang], '2025', {'en': 'the decision itself', 'el': 'η ίδια η απόφαση|την ίδια την απόφαση'}[lang]]; at = text.index(when)
    for w in order: found = re.compile(w, re.I).search(text, at); assert found, w; at = found.end()

# --- the page

def opened(page):
    ready(page); page.wait_for_function(f"document.querySelector('{AT} .n').textContent"); page.click(f'{AT} > summary'); page.locator(f'{AT} .rk').first.wait_for(); return page.locator(AT)

def test_the_list_has_the_proven_streets_and_keeps_the_rest_apart(visit):
    page = visit(town='lamia'); box = opened(page); names = lambda rows: {r.get_attribute('data-n') for r in rows.all()}
    assert page.inner_text(f'{AT} > summary .n') == '2 streets' and names(box.locator('> div > .rk')) == of('narrow')
    assert all('50–70 cm' in r for r in box.locator('> div > .rk').all_inner_texts()) and 'end of 2025' in box.inner_text()
    others = box.locator('details').first; others.locator('summary').click(); rows = others.locator('.rk'); assert names(rows) == set(WIDTHS) - of('narrow')
    for r in rows.all(): assert ('90% done' if r.get_attribute('data-n') in of('nearly') else 'not checked') in r.inner_text()
    marked = page.locator('.leaflet-promised-pane path').count(); assert marked == sum(n in of('narrow') for n in load('data/lamia-names.json').values())
    box.locator('details').nth(1).locator('summary').click(); links = {a.get_attribute('href') for a in box.locator('a').all()}
    assert links == {PLAN[k]['url'] for k in ('plan', 'approved', 'later')} and not page.problems

@pytest.mark.parametrize('locale, words', [('en-GB', 'approved in 2023. If so, the 2 years ended by the end of 2025 at the latest'), ('el-GR', 'εγκρίθηκε το 2023. Αν ισχύει αυτό, τα 2 έτη έληξαν το αργότερο στο τέλος του 2025')])
def test_the_list_too_gives_the_deadline_with_its_condition(visit, locale, words):
    page = visit(town='lamia', locale=locale); text = opened(page).inner_text(); assert words in text and not page.problems

def test_a_row_opens_its_street(visit):
    page = visit(town='lamia'); box = opened(page); box.locator('.rk').first.click(); page.locator('#card h3').wait_for()
    assert 'Καραϊσκάκη' in page.inner_text('#card h3') and not page.problems

@pytest.mark.parametrize('width', [320, 1280])
def test_it_is_all_greek_and_fits(visit, width):
    page = visit(width, 780, locale='el-GR', town='lamia'); box = opened(page)
    for d in box.locator('details').all(): d.locator('summary').click()
    page.add_style_tag(content='body{font-family:monospace!important}')
    text = box.inner_text(); assert '50–70 εκ.' in text and re.search(r'1,5–2,5 μ\.', text) and '15 Νοεμβρίου 2026' in text and 'έχει ετοιμάσει μελέτη' in text and not english(page) - {'PDF'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

def test_other_towns_have_no_such_list(visit):
    page = ready(visit()); assert page.locator(AT).is_hidden()
    choose(page, 'chania'); page.wait_for_function("document.getElementById('town').dataset.town === 'chania'"); ready(page); assert page.locator(AT).is_hidden() and not page.problems

@pytest.mark.parametrize('street', sorted(of('narrow')))
def test_the_letter_about_a_proven_street_names_the_promise(visit, street):
    page = ready(visit(town='lamia')); find(page, street); page.click('#feature-street-ask-town > summary'); area = page.locator('#ask-body'); area.wait_for(); text = area.input_value()
    pages = sorted({s[0] for s in PLAN['sections'] if s[2] == street}); assert f'σελίδες {pages[0]}–{pages[-1]}' in text and f'{len(WIDTHS[street])} τμήματα' in text and '50 έως 70 εκ.' in text and 'έχει ετοιμάσει μελέτη' in text
    assert all(PLAN[k]['url'] in text for k in ('plan', 'approved', 'later')); assert_the_deadline_has_its_condition(text, 'el', '2/11/2026')
    page.click('#feature-street-ask-town #ask-translated summary'); assert_the_deadline_has_its_condition(page.inner_text('#ask-english'), 'en', '2 November 2026'); assert not page.problems

def test_the_letter_about_another_street_does_not(visit):
    page = ready(visit(town='lamia')); find(page, 'Θερμοπυλών'); page.click('#feature-street-ask-town > summary'); page.locator('#ask-body').wait_for()
    assert 'tvstar' not in page.input_value('#ask-body') and 'Θερμοπυλών' in page.input_value('#ask-body') and not page.problems

# --- Rafina: a plan of new sidewalks, one of them still a study after the time was up

RAFINA = load('data/promised/rafina.json')
FLEMING = 'Αλέξανδρου Φλέμινγκ'
LINES = [f for f in load('data/rafina.geojson')['features']]

def test_the_table_of_rafina_is_whole_and_on_the_map():
    rows = RAFINA['sections']; assert len(rows) == 19 and len({s[2] for s in rows}) == 13 and {s[6] for s in rows} == {1.5} and len({tuple(s) for s in rows}) == 19
    assert {s[0] for s in rows} == set(range(40, 46)) and {s[2] for s in rows} <= {f['properties']['street_name'] for f in LINES}
    assert [42, None, FLEMING, None, 'Δημοκρατίας', 'Ευβοϊκού', 1.5] in rows      # read by eye on the page of the plan
    for name, ways in RAFINA['ways'].items(): assert set(ways) <= {f['properties']['osm_way'] for f in LINES if f['properties']['street_name'] == name}, name

def test_what_is_known_of_rafina_is_from_after_the_two_years():
    said = RAFINA['later']['streets']; assert {n: s['is'] for n, s in said.items()} == {FLEMING: 'study', 'Ναπολέωντος Σουκατζίδη': 'built'}
    year, rest = RAFINA['approved']['published'].split('-', 1); assert RAFINA['later']['published'] > f"{int(year) + RAFINA['plan']['years']}-{rest}"
    assert all(u.startswith('https://rafina-pikermi.gr/') for u in (RAFINA['plan']['url'], RAFINA['approved']['url'], RAFINA['later']['url'], RAFINA['later']['study'], said['Ναπολέωντος Σουκατζίδη']['url']))

def test_the_marked_stretch_of_fleming_ends_at_the_two_streets_of_the_plan():
    on = [f for f in LINES if f['properties']['osm_way'] in RAFINA['ways'][FLEMING]]; ends = [c for f in on for c in (f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1])]
    assert 600 < sum(f['properties']['length_m'] for f in on) < 630
    single = [c for c in ends if ends.count(c) == 1]; assert len(single) == 2      # one line without a gap
    for street in ('Δημοκρατίας', 'Ευβοϊκού'):
        assert any(abs(c[0] - x[0]) * 87700 + abs(c[1] - x[1]) * 111000 < 30 for c in single for f in LINES if f['properties']['street_name'] == street for x in f['geometry']['coordinates']), street

@pytest.mark.parametrize('width, locale, says', [(320, 'el-GR', ('ακόμη μελέτη', 'Αν είχε εγκριθεί ως τότε', 'Μαρτίου του 2025', '22 Απριλίου 2026', 'έγινε πεζοδρόμιο')), (1280, 'en-GB', ('still a study', 'If it was approved by then', 'March 2025', '22 April 2026', 'a sidewalk built'))])
def test_the_list_of_rafina(visit, width, locale, says):
    page = visit(width, 780, town='rafina', locale=locale); box = opened(page)
    for d in box.locator('details').all(): d.locator('summary').click()
    text = box.inner_text(); assert all(w in text for w in says), text
    assert [r.get_attribute('data-n') for r in box.locator('> div > .rk').all()] == [FLEMING] and box.locator('details').first.locator('.rk').count() == 12
    assert page.locator('.leaflet-promised-pane path').count() == sum(f['properties']['osm_way'] in RAFINA['ways'][FLEMING] for f in LINES)
    links = {a.get_attribute('href') for a in box.locator('a').all()}; assert links == {RAFINA['plan']['url'], RAFINA['approved']['url'], RAFINA['later']['url'], RAFINA['later']['study'], RAFINA['later']['streets']['Ναπολέωντος Σουκατζίδη']['url']}
    assert 'Lamia' not in text and 'Λαμί' not in text and 'αντιδήμαρχο' not in text and 'deputy mayor' not in text and (locale == 'en-GB' or not english(page) - {'PDF', 'CC', 'BY', 'VMC'})
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

def test_the_row_of_fleming_opens_the_stretch_of_the_plan(visit):
    page = visit(town='rafina'); box = opened(page); box.locator('.rk').first.click(); page.locator('#card h3').wait_for(); assert 'Φλέμινγκ' in page.inner_text('#card h3')
    ready(page); page.click('#feature-street-ask-town > summary'); area = page.locator('#ask-body'); area.wait_for()      # the letter has the link to the open stretch
    assert int(re.search(r'street=raf-(\d+)-', area.input_value())[1]) in RAFINA['ways'][FLEMING] and not page.problems

def test_the_letter_about_fleming_names_the_promise(visit):
    page = ready(visit(town='rafina')); find(page, 'Φλέμινγκ'); page.click('#feature-street-ask-town > summary'); area = page.locator('#ask-body'); area.wait_for(); text = area.input_value()
    assert all(w in text for w in ('σελίδα 42', 'Στη σελίδα 229', 'Αν είχε εγκριθεί ως τότε', 'Μαρτίου του 2025', '22/4/2026', 'μελέτη περιβαλλοντικών επιπτώσεων', 'από τη Δημοκρατίας έως την Ευβοϊκού')) and not re.search(r'\{\w+\}|undefined', text)
    assert all(RAFINA[k]['url'] in text for k in ('plan', 'approved', 'later')) and 'tvstar' not in text and not page.problems
