"""The pages beside the map open short: the answer first, and the notes, sources and terms one press away. On paper everything is open."""
import json
from pathlib import Path
import pytest
import town_files

ROOT = Path(__file__).parent.parent
PAGES = ['stops', 'schools', 'health', 'homes', 'duel', 'compare', 'space', 'coverage', 'athens-districts', 'data', 'news', 'terms', 'privacy']
CHOICES = "[...document.querySelectorAll('main:not([hidden]) :is(a, button, input, summary)')].filter(e => e.checkVisibility()).length"

@pytest.mark.parametrize('name', PAGES)
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_page_opens_short_and_every_fold_opens_and_fits(visit, name, locale):
    page = visit(390, 844, locale=locale); page.goto(page.site + name); main = page.locator('main:visible')
    assert len(main.inner_text().split()) <= 420 and page.evaluate(CHOICES) <= 32 and page.evaluate('document.documentElement.scrollHeight') <= 844 * 3.5
    for fold in main.locator('.fold > summary').all(): fold.click()
    assert main.locator('.fold:not([open])').count() == 0
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems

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
