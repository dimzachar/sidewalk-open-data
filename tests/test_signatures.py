"""The sheet to sign with neighbours: one A4 page about a street, with the figures of the letter, that asks for no more than a name and a signature."""
import json, re
from pathlib import Path
import pymupdf
import pytest
import town_files
from address import SITE as ADDRESS
from test_ask_town import BOX, opened
from test_map import ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
el = lambda key: TEXT[key]['el']

def printed(page):
    """The sheet of the open letter: what #paper holds, and the PDF."""
    page.evaluate('() => { window.printed = false; window.print = () => { window.printed = true; }; }')
    if page.locator('#sign-print').is_hidden(): page.click('#ask-sign summary')
    page.click('#sign-print'); page.wait_for_function('window.printed')
    return page.locator('#paper .sheet'), pymupdf.open(stream=page.pdf(prefer_css_page_size=True), filetype='pdf')

@pytest.mark.parametrize('town, street, locale', [('agios-nikolaos', 'Νικολάου Πλαστήρα', 'en-GB'), ('athens-1', 'Σόλωνος', 'el-GR'), ('rafina', 'Ναρκίσσου', 'el-GR')])
def test_the_sheet_has_the_figures_of_the_letter_on_one_page(visit, town, street, locale):
    page = ready(visit(town=town, locale=locale)); letter = opened(page, street); asked = []; page.on('request', lambda r: asked.append(r)); sheet, pdf = printed(page); said = sheet.text_content()
    assert len(pdf) == 1 and [round(v / 72 * 25.4) for v in pdf[0].rect[2:]] == [210, 297]
    figures = re.findall(r'^- ((?:χωρίς πεζοδρόμιο|πεζοδρόμιο με πλάτος έως 1,5 μ\.|άγνωστο πλάτος): [\d.]+ μ\.)$', letter, re.M); assert figures and all(f[0].upper() + f[1:] in said for f in figures)
    assert street in said and re.search(r'^Πηγή για τα πλάτη: .+$', letter, re.M)[0] in said and el('signatures.answer') in said
    rows = sheet.locator('tbody tr'); assert rows.count() >= 10 and sheet.locator('th').all_inner_texts() == ['', el('signatures.name'), el('signatures.signature')] and not ''.join(sheet.locator('tbody td:not(:first-child)').all_text_contents())
    assert sheet.locator('svg').get_attribute('data-link').startswith(ADDRESS + '/') and '&here&lang=el' in sheet.locator('svg').get_attribute('data-link')
    assert all(r.method == 'GET' for r in asked) and not re.search(r'undefined|NaN|null|[{}]', said) and not page.problems

def test_a_street_without_known_sidewalks_gets_lines_to_write_on_and_no_figures(visit):
    page = ready(visit(town='heraklion', locale='el-GR')); opened(page, 'Λεωφόρος Κνωσού'); sheet, pdf = printed(page); said = sheet.text_content()
    assert len(pdf) == 1 and sheet.locator('.line').count() == 2 and el('signatures.trouble') in said and el('signatures.widths') not in said and not re.search(r'\d μ\.', said) and not page.problems

LONG = """async ([street, from]) => {
  const { print } = await import('./signatures.js'), p = { settlement: 'athens', street_name: street, xy: [[23.73, 37.98], [23.731, 37.98]], length_m: 50 }; window.printed = false;
  await print({ get: async f => (await fetch(f)).json(), esc: s => s, words: k => TEXT[k].el, p }, { street, town: 'Αθήνα, δημοτική κοινότητα 7η: Αμπελόκηποι, Γκύζη, Πολύγωνο', point: '37.98000, 23.73000', facts: { missing: 1, thin: 1, totals: ['α', 'β', 'γ'], from } }); }"""

def test_a_long_name_and_long_sources_take_rows_and_not_a_second_page(visit):
    page = ready(visit(locale='el-GR')); opened(page, 'Νικολάου Πλαστήρα'); full = printed(page)[0].locator('tbody tr').count()
    longest = max((f['properties'].get('street_name') or '' for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']), key=len)
    page.evaluate(LONG, [longest, ['Πηγή για τα πλάτη: ' + 'μεγάλος τίτλος μιας μελέτης ' * 6 + 'https://example.org/' + 'a' * 150] * 3]); pdf = pymupdf.open(stream=page.pdf(prefer_css_page_size=True), filetype='pdf')
    assert len(pdf) == 1 and 8 <= page.locator('#paper tbody tr').count() < full and not page.problems

def test_the_page_is_itself_again_afterwards_and_a_failure_can_be_tried_again(visit):
    page = ready(visit(360, 780)); opened(page, 'Νικολάου Πλαστήρα'); title = page.title(); stop = lambda r: r.abort(); assert page.locator('#sign-print').is_hidden()
    page.route('**/later-signatures.json', stop); page.click('#ask-sign summary'); page.click('#sign-print'); page.wait_for_function("t => document.getElementById('sign-msg').textContent === t", arg=TEXT['ask-town.sign_failed']['en'])
    page.unroute('**/later-signatures.json', stop); page.problems.clear(); printed(page); assert page.title() == 'Υπογραφές Νικολάου Πλαστήρα' and page.inner_text('#sign-msg') == ''
    page.click('#ttl'); assert page.title() == title and page.locator('#paper').is_hidden() and not page.evaluate("document.documentElement.classList.contains('paper')")
    assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
