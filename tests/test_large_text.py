"""The pages with the text at twice its size on a small phone, as many people with weak sight read them: no word is cut into single letters and nothing lies on something else."""
import pytest
from test_map import ready

BIG = """() => { const all = [...document.querySelectorAll('body, body *')].filter(e => !e.closest('svg')).map(e => [e, getComputedStyle(e)]).map(([e, s]) => [e, parseFloat(s.fontSize), s.lineHeight]);
  for (const [e, size, line] of all) { e.style.fontSize = 2 * size + 'px'; if (line.endsWith('px')) e.style.lineHeight = 2 * parseFloat(line) + 'px'; } }"""
# the longest word of an element needs no more room than it has
WHOLE = """q => [...document.querySelectorAll(q)].filter(e => e.checkVisibility()).filter(e => { const room = e.getBoundingClientRect().width, c = document.createElement('span'); c.style.cssText = 'position:absolute;white-space:nowrap';
  e.append(c); const broken = [...e.firstChild.textContent.split(/[\\s-]+/)].some(w => { c.textContent = w; return c.getBoundingClientRect().width > room + 1; }); c.remove(); return broken; }).map(e => e.textContent)"""
APART = """([a, b]) => [...document.querySelectorAll(a)].filter(e => { const words = document.createRange(); words.selectNodeContents(e); return words.getBoundingClientRect().right > e.parentElement.querySelector(b).getBoundingClientRect().left; }).map(e => e.textContent)"""
GAME = 'duel#a=athens,n,38.00279,23.74142&b=athens,n,37.96895,23.74643'

def opened(visit, path, width, wait, **more):
    """A page zoomed to twice its size on a phone 360 wide has room for 180, and where only the text grows it keeps 360."""
    page = visit(width, 740, town='', **more); page.goto(page.site + path); page.locator(wait).first.wait_for()
    if width == 360: page.evaluate(BIG)
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems; return page

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
@pytest.mark.parametrize('path', ['worst/chania', 'compare'])
def test_the_names_in_the_lists_stay_whole(visit, path, locale):
    page = opened(visit, path, 180, 'main:not([hidden]) ol :is(h2, h3)', locale=locale)
    names = page.locator('main:not([hidden]) ol summary > :is(h2, h3)'); assert names.count() >= 10
    assert min(names.evaluate_all('v => v.filter(e => e.checkVisibility()).map(e => e.getBoundingClientRect().width)')) >= 50      # one letter under the other before

@pytest.mark.parametrize('width', [180, 360])
def test_two_neighbourhoods_stand_under_each_other(visit, width):
    page = opened(visit, GAME, width, '.ring.two .card', locale='el-GR'); a, b = [page.locator('.ring.two .card').nth(n).bounding_box() for n in (0, 1)]
    assert b['y'] >= a['y'] + a['height'] and page.evaluate(WHOLE, '.card :is(h2, .figure)') == []

def test_and_beside_each_other_with_the_usual_text(visit):
    page = visit(320, 740, town='', locale='el-GR'); page.goto(page.site + GAME); page.locator('.ring.two .card').first.wait_for(); a, b = [page.locator('.ring.two .card').nth(n).bounding_box() for n in (0, 1)]
    assert a['y'] == b['y'] and abs(a['width'] - b['width']) < 1 and not page.problems

@pytest.mark.parametrize('width', [180, 360])
def test_the_places_in_an_article_do_not_lie_on_the_names(visit, width):
    page = opened(visit, 'embed?town=chania&list=worst&lang=el', width, '#list a', locale='el-GR'); assert page.locator('#list .place').count() == 10 and page.evaluate(APART, ['.place', '.name']) == []

# the words of neither part of a row lie on those of the other, and nothing leaves the page, which cuts it off
ROWS = """at => [...document.querySelectorAll(`${at} > summary, ${at} .rk`)].filter(e => e.checkVisibility()).filter(e => { const words = [...e.children].map(c => { const r = document.createRange(); r.selectNodeContents(c); return r.getBoundingClientRect(); });
  return words.some(a => a.right > innerWidth + 1) || words.some((a, i) => words.slice(i + 1).some(b => a.width && b.width && a.right > b.left + 1 && b.right > a.left + 1 && a.bottom > b.top + 6 && b.bottom > a.top + 6)); }).map(e => e.innerText)"""

@pytest.mark.parametrize('width', [180, 360])
@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_streets_of_a_list_on_the_map_page_stay_apart_from_their_figures(visit, width, locale):
    at = '#feature-problem-promised'; page = visit(width, 740, town='lamia', locale=locale); ready(page); page.click(f'{at} > summary'); page.locator(f'{at} .rk').first.wait_for(); page.click(f'{at} details >> nth=0')
    if width == 360: page.evaluate(BIG)
    assert page.locator(f'{at} .rk:visible').count() > 30 and page.evaluate(ROWS, at) == [] and not page.problems

@pytest.mark.parametrize('width', [180, 320, 360])
@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_choice_of_a_district_stays_on_the_page(visit, width, locale):
    page = ready(visit(width, 740, town='athens-1', locale=locale), False); page.locator('#part').wait_for()
    if width == 360: page.evaluate(BIG)
    label, choice = page.locator('#parts label').bounding_box(), page.locator('#part').bounding_box()
    assert choice['width'] >= 80 and choice['x'] + choice['width'] <= width - 8 and not page.problems
    if width == 320: assert choice['x'] >= label['x'] + label['width'] and choice['y'] < label['y'] + label['height']      # beside its name with the usual text

@pytest.mark.parametrize('width', [180, 360])
@pytest.mark.parametrize('path', ['el/schools', 'el/homes', 'schools', 'compare'])
def test_the_tabs_do_not_lie_on_each_other(visit, path, width):
    page = opened(visit, path, width, '.tabs a:visible', locale='el-GR' if path.startswith('el/') else 'en-GB'); assert page.evaluate(WHOLE, '.tabs a') == []
    boxes = [a.bounding_box() for a in page.locator('.tabs a:visible').all()]; assert all(b['y'] >= a['y'] + a['height'] - 1 or b['x'] >= a['x'] + a['width'] - 1 for a, b in zip(boxes, boxes[1:]))

def test_and_stand_beside_each_other_with_the_usual_text(visit):
    page = visit(320, 740, town='', locale='el-GR')
    for path in ('el/schools', 'el/homes', 'el/compare'): page.goto(page.site + path); assert len({a.bounding_box()['y'] for a in page.locator('.tabs a:visible').all()}) == 1, path

# each width beside its sidewalk on a street's card: the text that needs more room than its place has, or leaves the page
REBUILT = 'chalandri/chal-32474197-0/38.01834,23.79626'
CARD = """() => [...document.querySelectorAll('#card :is(h3, dt, dd)')].filter(e => { const words = document.createRange(); words.selectNodeContents(e); const w = words.getBoundingClientRect(), b = e.getBoundingClientRect(); return w.width && (w.right > b.right + 1 || w.right > innerWidth); }).map(e => e.innerText)"""

@pytest.mark.parametrize('width', [180, 360])
@pytest.mark.parametrize('town', ['orestiada/ore-977344202-31/41.51127,26.53280', 'athens-1/ath-130.7/37.97867,23.73669', 'larissa/lar-4311/39.63874,22.41560', 'piraeus/pir-72/37.95177,23.64657'])
def test_the_widths_on_the_card_of_a_street_can_be_read(visit, town, width):
    page = ready(visit(width, 740, town=town, locale='el-GR')); page.locator('#card dd').first.wait_for()
    if width == 360: page.evaluate(BIG)
    assert page.evaluate(CARD) == [] and page.locator('#card dl').count() and not page.problems
    assert min(page.locator('#card dd').evaluate_all('v => v.map(e => e.getBoundingClientRect().width)')) >= 100      # nothing at all was left for them before

@pytest.mark.parametrize('width', [180, 360])
def test_the_note_on_a_rebuilt_street_stays_in_its_box(visit, width):
    page = ready(visit(width, 740, town=REBUILT, locale='el-GR')); page.locator('#rebuilt').wait_for()
    if width == 360: page.evaluate(BIG)
    assert page.evaluate("""() => { const e = document.getElementById('rebuilt'), words = document.createRange(), s = getComputedStyle(e); words.selectNodeContents(e);
      return Math.max(...[...words.getClientRects()].map(r => r.right)) - (e.getBoundingClientRect().right - parseFloat(s.paddingRight)); }""") <= 1 and not page.problems      # the long first word was cut at the edge of the card before

def test_and_stand_beside_their_sidewalks_with_the_usual_text(visit):
    page = ready(visit(320, 740, town='athens-1/ath-130.7/37.97867,23.73669', locale='el-GR')); page.locator('#card dd').first.wait_for()
    assert page.locator('#card dt').first.bounding_box()['y'] == page.locator('#card dd').first.bounding_box()['y'] and not page.problems

@pytest.mark.parametrize('width', [180, 360])
def test_the_words_of_the_colour_keys_stay_whole(visit, width):
    for tool in (False, True):
        page = ready(visit(width, 740, town='rafina', locale='el-GR'), False); at = '.keys' if tool else '#keys'
        if tool: page.click('#m-who-fits')
        page.locator(f'{at} .k').first.wait_for()
        if width == 360: page.evaluate(BIG)
        assert page.evaluate(WHOLE, f'{at} .k > b') == [] and not page.problems      # one letter under the other before

def test_and_stand_in_two_columns_with_the_usual_text(visit):
    page = ready(visit(320, 740, town='rafina', locale='el-GR'), False); a, b = [page.locator('#keys .k').nth(n).bounding_box() for n in (0, 1)]; assert a['y'] == b['y'] and a['x'] < b['x']
    page.click('#m-who-fits'); page.locator('.keys .k').first.wait_for(); a, b = [page.locator('.keys .k').nth(n).bounding_box() for n in (0, 1)]; assert a['y'] == b['y'] and a['x'] < b['x'] and not page.problems
