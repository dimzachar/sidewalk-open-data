"""The map without a mouse, without sight and with an enlarged page. The measure is WCAG 2.2 AA. The tables of streets are in test_streets.py.
A checker finds only a part of what can go wrong, and none of this replaces somebody who uses a screen reader."""
import pytest
from conftest import choose, find
from test_map import colours, ready, TEXT
from test_streets import AXE

RULES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']
FOCUS = "() => { const e = document.activeElement; return e.id || e.tagName }"
# whether the middle of what has the focus can be seen, or lies under the map
SEEN = """() => { const e = document.activeElement, r = e.getClientRects()[0], top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return !!top && (e.contains(top) || top.contains(e)) || (e.id || e.innerText) + ' at ' + Math.round(r.y) }"""
focus = lambda page: page.evaluate(FOCUS)

def check(page, leave_out=()):
    """leave_out: places whose colours are too faint and wait for a decision, because a change shows,
    and the marks on the map of Greece, which may lie close together because the search box lists every town."""
    page.evaluate(AXE.read_text(encoding='utf8'))
    found = page.evaluate("([rules, out]) => axe.run({exclude: out}, {runOnly: rules})", [RULES, [[o] for o in leave_out]])
    assert [(v['id'], v['nodes'][0]['html'][:200]) for v in found['violations']] == [] and len(found['passes']) > 10

@pytest.mark.parametrize('locale, scheme', [('el-GR', 'light'), ('en-GB', 'dark')])
@pytest.mark.parametrize('town', ['', 'athens-1', 'agios-nikolaos'])
def test_the_checker_finds_nothing_on_the_map_page(visit, town, locale, scheme):
    page = visit(390, 844, locale=locale, town=town); page.emulate_media(color_scheme=scheme); ready(page)
    if town:
        page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
        page.evaluate("document.querySelector('#feature-town-who-fits').open = true"); page.locator('[data-who]').first.wait_for()
        find(page, 'Ακαδημίας' if town == 'athens-1' else '28ης Οκτωβρίου')
    check(page, ['#card .t', '#keys'] if town else ['.spot']); assert not page.problems

@pytest.mark.parametrize('locale, scheme', [('el-GR', 'light'), ('en-GB', 'dark')])
@pytest.mark.parametrize('path', ['compare', 'stops', 'schools', 'health', 'terms', 'privacy', 'coverage', 'space', 'data', 'news', 'athens-districts'])
def test_the_checker_finds_nothing_on_the_other_pages(visit, path, locale, scheme):
    page = visit(390, 844, locale=locale); page.emulate_media(color_scheme=scheme); page.goto(page.site + path); page.wait_for_load_state('networkidle')
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)"); check(page)

def test_a_town_and_a_street_open_with_the_keyboard_alone(visit):
    page = visit(town='', locale='en-GB'); page.locator('.spot').first.wait_for()
    page.keyboard.press('Tab'); assert focus(page) == 'skip' and page.locator('#skip').bounding_box()['y'] >= 0
    page.keyboard.press('Enter'); assert focus(page) == 'town' and '#' not in page.url      # past the map of Greece
    page.keyboard.type('Rethymno'); page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.id === 'ttl'")
    page.focus('#town'); page.keyboard.type('Τσιμισκή'); page.locator('#town-list li[data-street]').first.wait_for()
    assert page.locator('#town-list li [lang=el]').first.inner_text().endswith('Τσιμισκή')
    page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.matches('#card h3')")
    assert page.get_attribute('#card h3', 'lang') == 'el'      # an English voice would skip the Greek letters
    page.keyboard.press('Tab'); assert focus(page) == 'street-close'
    page.focus('#town'); page.keyboard.type('Εξάρχεια'); page.locator('#town-list li[data-area]').first.wait_for()      # a neighbourhood
    page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.id === 'ttl'"); assert not page.problems

def test_a_town_chosen_on_the_map_of_greece_gets_the_focus(visit):
    page = visit(town=''); page.locator('.spot[data-town]').first.focus(); page.keyboard.press('Enter')
    page.wait_for_function("document.activeElement.id === 'ttl'"); assert not page.problems

def test_a_visitor_who_goes_on_typing_keeps_the_search_box(visit):
    page = ready(visit()); held = []; page.route('**/lamia.json', held.append); choose(page, 'lamia')
    page.focus('#town'); page.keyboard.press('Control+a'); page.keyboard.type('Ath'); held[0].continue_(); page.wait_for_function("document.getElementById('town').dataset.town === 'lamia'")
    assert focus(page) == 'town' and page.input_value('#town') == 'Ath' and not page.problems

def test_enter_on_the_map_opens_the_street_in_the_middle(visit):
    page = ready(visit(town='athens-1'), False); page.focus('#skip'); page.keyboard.press('Tab'); assert focus(page) == 'map' and page.locator('#map-help').is_visible()
    for _ in range(12):
        page.keyboard.press('Enter')
        if page.locator('#card h3').count(): break
        assert page.inner_text('#msg') == TEXT['keyboard.none']['en']
        page.keyboard.press('ArrowRight'); page.wait_for_timeout(350)
    assert page.evaluate("document.activeElement.matches('#card h3')") and page.inner_text('#msg') == '' and page.locator('#map-help').is_hidden() and not page.problems

@pytest.mark.parametrize('size', [(390, 800), (640, 400)])      # a phone, and a computer with the page at 200%
def test_the_map_never_covers_what_has_the_focus(visit, size):
    page = ready(visit(*size, town='athens-1'), False); page.click('#g-town > summary'); page.click('#g-pages > summary')
    last = page.locator('#g-pages a').last; last.focus()
    while focus(page) != 'town':
        page.keyboard.press('Shift+Tab'); assert page.evaluate(SEEN) is True

def test_the_wheelchair_tool_and_a_route_work_with_the_keyboard_alone(visit):
    page = ready(visit(390, 844), False)
    for fold in ('#g-town', '#feature-town-who-fits'): page.focus(f'{fold} > summary'); page.keyboard.press('Enter')
    page.locator('[data-who=passing]').wait_for(); page.focus('[data-who=passing]'); page.keyboard.press('Enter')
    assert page.evaluate("document.activeElement.dataset.who") == 'passing' and page.get_attribute('[data-who=passing]', 'aria-pressed') == 'true'
    page.focus('#walk > summary'); page.keyboard.press('Enter'); page.wait_for_function("document.querySelector('#wk-names option')")
    # a message is read out only when its place was there, empty, before it
    assert page.evaluate("['wk-sum', 'wk-msg', 'msg', 'town-none', 'near-msg'].filter(i => { const e = document.getElementById(i); return e.getAttribute('role') !== 'status' || getComputedStyle(e).display === 'none' || e.closest('[hidden]') })") == []
    page.focus('#map'); page.keyboard.press('Enter'); assert page.input_value('#wk-from')      # the middle of the map is the start
    page.focus('#wk-to'); page.keyboard.type('28ης Οκτωβρίου'); page.keyboard.press('Enter'); page.wait_for_function("document.getElementById('wk-sum').textContent")
    assert page.locator('#wk-tab').is_visible() and not page.problems
    page.click('#wk-clear'); assert page.text_content('#wk-sum') == ''

def test_high_contrast_keeps_the_colours_of_the_map(visit):
    page = ready(visit(town='athens-1'), False); colour = "getComputedStyle(document.querySelector('#k-w1 i')).borderTopColor"
    before = page.evaluate(colour); page.emulate_media(forced_colors='active'); assert page.evaluate(colour) == before
    page.click('#m-road'); page.click('#m-walk'); page.wait_for_timeout(300); assert colours(page) > 4 and not page.problems

def test_a_list_shown_in_full_keeps_the_focus(visit):
    page = ready(visit(), False); page.click('#m-fix'); page.focus('#more'); page.keyboard.press('Enter')
    assert focus(page) == 'more' and page.locator('#rank .rk').count() > 12
    fold = page.locator('#find-ends'); fold.locator('summary').click(); more = fold.locator('.more'); more.wait_for(); more.focus(); page.keyboard.press('Enter')
    assert page.evaluate("document.activeElement.matches('#find-ends .more')") and not page.problems
