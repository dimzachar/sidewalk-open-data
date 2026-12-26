"""The page /data folds each town and the list of sources. Nothing may be missing from it, on the screen or on paper."""
import html, json, re
from pathlib import Path
import pytest

SITE = Path(__file__).parent.parent / '_site'
INDEX = json.loads((SITE / 'data/v1/index.json').read_text(encoding='utf8'))
flat = lambda s: re.sub(r'\s+', ' ', s).strip()

@pytest.fixture(params=['en-GB', 'el-GR'])
def page(request, visit):
    page = visit(390, 844, locale=request.param); page.goto(page.site + 'data.html'); page.lang = request.param[:2]
    return page

def test_the_download_comes_first_and_a_town_is_found_by_its_name(page):
    folds = page.locator('main:visible details'); names = [flat(x) for x in page.locator('main:visible summary').all_inner_texts()]
    assert page.locator('main:visible a[download]').first.bounding_box()['y'] < 844
    assert set(names[:-1]) == {t['name'][page.lang] for t in INDEX['towns'].values()} and len(names) == len(INDEX['towns']) + 1
    assert names[:-1] == page.evaluate('([names, lang]) => names.toSorted(new Intl.Collator(lang).compare)', [names[:-1], page.lang])
    assert page.locator('main:visible details[open]').count() == 0 and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.evaluate('document.documentElement.scrollHeight') < 844 * 20
    folds.first.locator('summary').click()
    assert folds.first.locator('p').first.is_visible() and not folds.nth(1).locator('p').first.is_visible()

@pytest.mark.parametrize('script', [True, False], ids=['script', 'css'])
def test_every_term_and_credit_is_on_paper(page, script):
    page.emulate_media(media='print')
    if script: page.evaluate("dispatchEvent(new Event('beforeprint'))")
    assert page.locator('main:visible details[open]').count() == (len(INDEX['towns']) + 1 if script else 0)
    shown = flat(page.locator('main:visible').inner_text())
    for t in INDEX['towns'].values():
        for k in ('coverage', 'terms', 'credit'): assert flat(t[k][page.lang]) in shown, (t['name']['en'], k)
    for s in INDEX['sources'].values(): assert flat(s['method'][page.lang]) in shown, s['title']
    assert page.evaluate("[...document.querySelectorAll('main:not([hidden]) details')].every(d => d.lastElementChild.getBoundingClientRect().height > 0)")
    if script: page.evaluate("dispatchEvent(new Event('afterprint'))"); assert page.locator('main:visible details[open]').count() == 0
