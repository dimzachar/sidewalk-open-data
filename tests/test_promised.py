""""Promised, not built": what the plan of Lamia promises, what is known about it since, and nothing that no source says."""
import json, re
from collections import defaultdict
from pathlib import Path
import pytest
from conftest import choose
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

def test_a_row_opens_its_street(visit):
    page = visit(town='lamia'); box = opened(page); box.locator('.rk').first.click(); page.locator('#card h3').wait_for()
    assert 'Καραϊσκάκη' in page.inner_text('#card h3') and not page.problems

@pytest.mark.parametrize('width', [320, 1280])
def test_it_is_all_greek_and_fits(visit, width):
    page = visit(width, 780, locale='el-GR', town='lamia'); box = opened(page)
    for d in box.locator('details').all(): d.locator('summary').click()
    page.add_style_tag(content='body{font-family:monospace!important}')
    text = box.inner_text(); assert '50–70 εκ.' in text and re.search(r'1,5–2,5 μ\.', text) and '15 Νοεμβρίου 2026' in text and not english(page) - {'PDF'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

def test_other_towns_have_no_such_list(visit):
    page = ready(visit()); assert page.locator(AT).is_hidden()
    choose(page, 'chania'); page.wait_for_function("document.getElementById('town').dataset.town === 'chania'"); ready(page); assert page.locator(AT).is_hidden() and not page.problems
