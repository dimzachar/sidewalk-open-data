"""The pages beside the map open short: the answer first, and the notes, sources and terms one press away. On paper everything is open."""
import json
from pathlib import Path
import pytest
import town_files

ROOT = Path(__file__).parent.parent
PAGES = ['stops', 'schools', 'health', 'homes', 'duel', 'compare', 'space', 'coverage', 'athens-districts', 'data', 'news', 'terms', 'privacy', 'worst/rafina', 'streets/en/athens']
CHOICES = "[...document.querySelectorAll('main:not([hidden]) :is(a, button, input, summary)')].filter(e => e.checkVisibility()).length"

@pytest.mark.parametrize('name', PAGES)
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_page_opens_short_and_every_fold_opens_and_fits(visit, name, locale):
    page = visit(390, 844, locale=locale); page.goto(page.site + name); main = page.locator('main:visible')
    assert len(main.inner_text().split()) <= 280 and page.evaluate(CHOICES) <= 32 and page.evaluate('document.documentElement.scrollHeight') <= 844 * 3.5
    for fold in main.locator('.fold > summary').all(): fold.click()
    assert main.locator('.fold:not([open])').count() == 0
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_list_of_towns_opens_with_those_that_have_widths_of_today(visit, lang):
    page = visit(390, 844, locale={'en': 'en-GB', 'el': 'el-GR'}[lang]); page.goto(page.site + 'streets'); main = page.locator('main:visible'); fold = main.locator('.fold')
    assert main.locator('ul a:visible').count() and len(main.inner_text().split()) <= 400 and not fold.locator('a').first.is_visible()
    fold.locator('> summary').click(); assert fold.locator('a:visible').count() == int(fold.locator('summary b').inner_text()) and not page.problems

def test_the_guide_of_the_tables_opens_from_a_table(visit):
    page = visit(390, 844); page.goto(page.site + 'streets/en/athens/1-1'); page.locator('main > p > a[href$="#how"]').click(); page.wait_for_url('**/streets/en/athens#how')
    page.wait_for_selector('#how[open]'); assert page.locator('details[open]').count() == 1

def one(name):
    """The address of one school, hospital or stop, whose page also has folds."""
    places = json.loads((ROOT / f'_site/{name}/chania.json').read_text(encoding='utf8'))['places']; at = next(x['at'] for x in places if x['streets']); return f'{name}#chania/{at[0]},{at[1]}'

@pytest.mark.parametrize('name', [*PAGES, 'school', 'hospital', 'stop'])
@pytest.mark.parametrize('script', [True, False], ids=['script', 'css'])
def test_everything_is_on_paper(visit, name, script):
    page = visit(); page.goto(page.site + (name if name in PAGES else one(name)))
    if name not in PAGES: page.locator('.pic img').wait_for()
    page.emulate_media(media='print')
    if script: page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert page.evaluate("[...document.querySelectorAll('main:not([hidden]) details')].every(d => d.lastElementChild.getBoundingClientRect().height > 0)")
    if script: page.evaluate("dispatchEvent(new Event('afterprint'))"); assert page.locator('details[open]').count() == 0

@pytest.mark.parametrize('name', ['school', 'hospital', 'stop'])
def test_the_letters_are_whole_on_paper_as_the_visitor_left_them(visit, name):
    page = visit(390, 844); page.goto(page.site + one(name)); page.locator('.pic img').wait_for(); page.locator('#body').evaluate("e => { e.value += '\\nΜαρία & <b>Νίκος</b>'; }"); fields = page.locator('main:not([hidden]) textarea'); want = fields.evaluate_all('v => v.map(e => e.value)')
    page.emulate_media(media='print'); page.evaluate("dispatchEvent(new Event('beforeprint'))"); written = page.locator('main:not([hidden]) .written:visible')
    assert written.evaluate_all('v => v.map(e => e.textContent)') == want and len(want) == 2 and fields.first.is_hidden() and written.first.get_attribute('lang') == 'el'      # only the lines in the window of the field before
    page.emulate_media(media='screen'); page.evaluate("dispatchEvent(new Event('afterprint'))"); assert page.locator('.written').count() == 0 and page.locator('#body').is_visible() and not page.problems

@pytest.mark.parametrize('name, place', [('stops', 'stops-chania-en'), ('schools', 'schools-athens-en'), ('space', 'larissa'), ('space', 'larissa-en')])
def test_a_link_to_a_place_in_a_fold_opens_it(visit, name, place):
    page = visit(390, 844); page.goto(f'{page.site}{name}#{place}')
    fold = page.locator(f'#{place.removesuffix("-en")}-en'); fold = fold if fold.evaluate('e => e.tagName') == 'DETAILS' else fold.locator('details')
    assert fold.get_attribute('open') is not None and abs(fold.bounding_box()['y']) < 60 and page.locator('details[open]').count() == 1

def test_the_town_search_opens_the_folds_it_finds(visit):
    page = visit(390, 844); page.goto(page.site + 'coverage'); main = page.locator('main:visible'); box = main.locator('input')
    box.fill('Lamia'); assert main.locator('[data-find]:visible').count() == 1
    box.fill(''); assert main.locator('details[open]').count() == 0

def test_every_text_of_the_folds_is_used():
    scripts = ''.join(f.read_text(encoding='utf8') for f in (ROOT / 'scripts').glob('build_*.py'))
    for k in town_files.texts(ROOT / 'data', ROOT / 'site'):
        if k.startswith('fold.'): assert f'"{k}"' in scripts or f"'{k}'" in scripts, k
