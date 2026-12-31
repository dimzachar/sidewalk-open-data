"""The map without a mouse, without sight and with an enlarged page. The measure is WCAG 2.2 AA. The tables of streets are in test_streets.py.
A checker finds only a part of what can go wrong, and none of this replaces somebody who uses a screen reader."""
import re
from itertools import combinations
from pathlib import Path
import pytest
from conftest import choose, find
from test_page_folds import one
from test_map import colours, ready, TEXT
from test_streets import AXE

# how the colours of a screen look with red-green (two kinds) and blue-yellow colour blindness, after Machado and others, 2009
SIGHT = {'usual': ((1, 0, 0), (0, 1, 0), (0, 0, 1)), 'no red': ((.152286, 1.052583, -.204868), (.114503, .786281, .099216), (-.003882, -.048116, 1.051998)),
         'no green': ((.367322, .860646, -.227968), (.280085, .672501, .047413), (-.01182, .04294, .968881)), 'no blue': ((1.255528, -.076749, -.178779), (-.078411, .930809, .147602), (.004733, .691367, .3039))}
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
        page.click('#m-who-fits'); page.locator('[data-who]').first.wait_for()
        find(page, 'Ακαδημίας' if town == 'athens-1' else '28ης Οκτωβρίου')
    check(page, ['#keys'] if town else ['.spot']); assert not page.problems

@pytest.mark.parametrize('locale, scheme', [('el-GR', 'light'), ('en-GB', 'dark')])
@pytest.mark.parametrize('path', ['compare', 'stops', 'schools', 'school', 'health', 'hospital', 'stop', 'homes', 'duel', 'terms', 'privacy', 'coverage', 'space', 'data', 'news', 'athens-districts', 'worst/chania', 'embed?town=chania&list=worst', 'embed?town=chania'])
def test_the_checker_finds_nothing_on_the_other_pages(visit, path, locale, scheme):
    page = visit(390, 844, locale=locale); page.emulate_media(color_scheme=scheme); page.goto(page.site + (one(path) if path in ('school', 'hospital', 'stop') else path)); page.wait_for_load_state('networkidle')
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
    page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.matches('#feature-area-around-here > summary')")      # its figures, which stand above the headline of the town
    assert page.evaluate(SEEN) and not page.problems
    page.focus('#town'); page.keyboard.press('Control+a'); page.keyboard.type('Αιτωλικό'); page.locator('#town-list li[data-area]').first.wait_for()      # a town with planned widths has no figures there
    page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.id === 'ttl'"); assert not page.problems

def test_a_place_that_was_looked_up_is_read_out_with_the_street_beside_it(visit):
    page = visit(town='athens-2', locale='en-GB'); told = """() => { const e = document.activeElement; return e.matches('#card h3') && (e.getAttribute('aria-describedby') || '').split(' ').map(i => document.getElementById(i)?.textContent || '').join(' ').trim() }"""
    page.focus('#town'); page.keyboard.type('3ο Δημοτικό Σχολείο Αθηνών'); page.locator('#town-list li[data-place]').first.wait_for(); page.keyboard.press('Enter'); page.locator('#near-note').wait_for()
    said = page.evaluate(told); assert said.startswith('3o Dimotiko Scholeio Athinon. Below is only the nearest street') and TEXT['spot.letter']['en'] in said
    # the street beside the school has this name too, so its card is no sign that the search is done
    find(page, 'Σπύρου Λούη'); page.locator('#near-note').wait_for(state='detached'); page.wait_for_function("document.activeElement.matches('#card h3')"); assert '3o Dimotiko' not in page.evaluate(told) and not page.problems      # a street by its own name: what is said of the whole of it, or nothing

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

def test_the_map_does_not_cover_the_text_of_a_letter_that_gets_the_focus(visit):
    page = ready(visit(390, 800, town='athens-1/ath-130.7/37.97867,23.73669')); page.click('#feature-street-ask-town > summary'); page.click('#ask-again > summary')
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw Error('no'); }; }")
    for name in ('ask', 'again'):
        for button in (True, False):      # a browser that refuses to copy, and Shift+Tab from the button below
            page.evaluate("n => { document.activeElement.blur(); scrollBy(0, document.getElementById(`${n}-copy`).getBoundingClientRect().top - document.getElementById('maps').getBoundingClientRect().bottom - 20); }", name)
            assert page.evaluate("n => document.getElementById(`${n}-body`).getBoundingClientRect().top < document.getElementById('maps').getBoundingClientRect().bottom", name)
            page.locator(f'#{name}-copy').focus(); page.keyboard.press('Enter' if button else 'Shift+Tab'); page.wait_for_function("n => document.activeElement.id === `${n}-body`", arg=name)
            assert page.evaluate("document.activeElement.getBoundingClientRect().top >= document.getElementById('maps').getBoundingClientRect().bottom"), (name, button)      # wholly behind the map before
    assert not page.problems

def test_the_wheelchair_tool_and_a_route_work_with_the_keyboard_alone(visit):
    page = ready(visit(390, 844), False)
    page.focus('#m-who-fits'); page.keyboard.press('Enter')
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

@pytest.mark.parametrize('scheme', [0, 1], ids=['light', 'dark'])
def test_colour_blind_visitors_can_tell_the_colours_of_the_map_apart(scheme):
    style = (Path(__file__).parent.parent / 'site/index.html').read_text(encoding='utf8')
    colours = {n: c[scheme] for n, *c in re.findall(r'--(\w+):light-dark\((#\w{6}),(#\w{6})\)', style)}
    times = lambda rows, v: [sum(a * b for a, b in zip(r, v)) for r in rows]
    def light(name):
        c = [int(colours[name][i:i + 2], 16) / 255 for i in (1, 3, 5)]; return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
    def lab(v):
        xyz = times(((.4124, .3576, .1805), (.2126, .7152, .0722), (.0193, .1192, .9505)), [min(1, max(0, x)) for x in v])
        x, y, z = [t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116 for t in (xyz[0] / .9505, xyz[1], xyz[2] / 1.089)]; return 116 * y - 16, 500 * (x - y), 200 * (y - z)
    bright = lambda name: times(((.2126, .7152, .0722),), light(name))[0] + .05
    shown = ('w0', 'w1', 'w2', 'w3', 'w4', 'ped')
    for n in shown: assert max(bright(n), bright('land')) / min(bright(n), bright('land')) >= 3, n
    for sight, rows in SIGHT.items():      # under about 10 two thin lines look the same. The older colours had pairs at 3 and 9
        for a, b in combinations((*shown, 'unknown'), 2):
            far = sum((x - y) ** 2 for x, y in zip(lab(times(rows, light(a))), lab(times(rows, light(b))))) ** .5
            assert far >= (16 if sight == 'no blue' else 23), (sight, a, b, far)

# Greek letters that an English page does not call Greek: an English voice skips them or spells them out
UNMARKED = "at => [...document.querySelectorAll(at)].flatMap(e => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), found = []; while (w.nextNode()) if (/[Ͱ-Ͽ]{2}/.test(w.currentNode.data) && !w.currentNode.parentElement.closest('[lang=el]')) found.push(w.currentNode.data); return found; })"

@pytest.mark.parametrize('path', ['schools', 'stops', 'health'])
def test_the_names_in_the_lists_of_places_are_in_latin_letters_with_the_greek_one_as_title(visit, path):
    page = visit(town='', locale='en-GB'); page.goto(page.site + path); names = 'main[lang=en] .rows'
    assert len([t for t in page.locator(f'{names} span[title]').evaluate_all('all => all.map(e => e.title)') if re.search('[Α-Ωα-ω]', t)]) >= 10 and page.evaluate(UNMARKED, names) == [] and not page.problems
    assert page.locator('main[lang=el] .rows span[title]').count() == 0

def test_so_are_those_in_the_lists_of_a_town_and_on_a_card(visit):
    page = ready(visit(town='chania', locale='en-GB')); page.click('#near-school > summary'); page.locator('#near-school .go').first.wait_for()
    assert page.locator('#near-school .go [lang=el]').count() and page.evaluate(UNMARKED, '#near-school .go') == []
    page.click('#fix > summary'); page.locator('#fix .go').first.click(); page.locator('#card dd [lang=el]').first.wait_for(); assert page.evaluate(UNMARKED, '#card dd') == [] and not page.problems
    page = ready(visit(town='piraeus/pir-72/37.95177,23.64657', locale='en-GB')); page.locator('#card .s [lang=el]').first.wait_for(); assert page.evaluate(UNMARKED, '#card p > .s') == [] and not page.problems
