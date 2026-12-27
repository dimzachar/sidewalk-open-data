"""A link to a walking route: it opens the same two routes with the same choices, and the routes are fetched only when they are asked for."""
import re, time
import pytest
import town_files
from pathlib import Path
from conftest import choose
from test_map import ready
from test_walk import ask

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
shown = lambda page: [page.text_content(i) for i in ('#wk-sum', '#wk-note', '#wk-tab', '#wk-list')] + [page.input_value(i) for i in ('#wk-from', '#wk-to')] + [
    page.get_attribute(f'#wk-{k}', 'aria-pressed') for k in ('unknown', 'steps', 'ramps', 'more', 'short')]

def link(page):
    if page.locator('#wk-way').is_hidden(): page.click('#wk-share')
    return page.input_value('#wk-link')

def follow(page, address):
    page.goto('about:blank'); page.goto(address); page.wait_for_url(re.compile('/#'))
    page.wait_for_function("document.getElementById('msg') && !document.getElementById('msg').dataset.t?.startsWith('loading')")

def test_the_link_opens_the_same_routes_with_the_same_choices(visit):
    page = ready(visit()); choose(page, 'athens'); page.wait_for_function("document.querySelector('#part').value === '1'")
    page.select_option('#part', '2'); ready(page); page.wait_for_function("location.hash === '#athens-2'")
    ask(page, 'Αχαρνών', 'Αναγνωστοπούλου')
    plain = link(page); assert re.fullmatch(re.escape(page.site) + r'athens\?route=(-?[\d.]+,){3}-?[\d.]+&with=unknown&part=2', plain)
    for k in ('unknown', 'steps', 'ramps', 'short'): page.click(f'#wk-{k}')
    sent = link(page); assert sent == plain.replace('with=unknown', 'with=steps-ramps-short')       # the open link follows the choices
    want = shown(page); assert want[4:6] == ['Acharnon', 'Anagnostopoulou'] and '#' not in page.url or '/route/' not in page.url
    for address, choices in ((sent, want), (plain, None)):
        follow(page, address); page.locator('#wk-out').wait_for()
        assert link(page) == address and page.input_value('#part') == '2'
        if choices: assert shown(page) == choices
        inside = page.url; assert '#athens-2/route/' in inside
        page.goto('about:blank'); page.goto(inside); page.locator('#wk-out').wait_for(); assert page.url == inside       # so a reload keeps the route
    assert page.locator('#wk-steps').is_hidden(); page.click('#wk-opts > summary'); page.click('#wk-steps'); assert page.url.endswith('/unknown-steps')                                # the address follows the choices as well
    page.click('#wk-clear'); assert page.url.endswith('#athens-2') and page.locator('#wk-out').is_hidden() and page.locator('#wk-way').is_hidden()
    assert not page.problems

@pytest.mark.parametrize('town, a, b', [('agios-nikolaos', 'Ακτή Ιωσήφ Κουνδούρου', 'Λατούς'), ('thessaloniki', 'Εγνατία', 'Τσιμισκή')])
def test_a_link_to_points_picked_on_the_map(visit, town, a, b):
    page = ready(visit()); choose(page, town); page.wait_for_function('t => document.getElementById("town").dataset.town === t', arg=town); ready(page)
    page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    box = page.locator('#map').bounding_box()
    for x, y in ((.45, .45), (.6, .6)): page.mouse.click(box['x'] + box['width'] * x, box['y'] + box['height'] * y)
    page.locator('#wk-out').wait_for(); sent, want = link(page), shown(page)
    follow(page, sent); page.locator('#wk-out').wait_for(); assert shown(page) == want and link(page) == sent and not page.problems

def test_a_link_that_leads_nowhere_says_so_and_harms_nothing(visit):
    page = ready(visit())
    page.route('**/later-walk.json', lambda r: (time.sleep(1), r.continue_()))             # the panel comes a moment after the town
    follow(page, page.site + 'athens?route=10,10,10.001,10&with=unknown&part=1')
    page.wait_for_function('t => document.getElementById("wk-msg")?.textContent === t', arg=TEXT['route.too_far']['en'])
    for bad in ('athens?route=37.9,23.7&with=unknown', 'athens?route=<b>,1,2,3&with=x', 'piraeus?route=37.94,23.64,37.95,23.65&with=unknown'):
        follow(page, page.site + bad); ready(page)
        assert page.locator('#wk-out').is_hidden() and page.input_value('#town') in ('Athens', 'Piraeus')
    assert page.locator('#walk').is_hidden() and not page.problems                       # Piraeus has no routes

def test_the_routes_are_fetched_only_when_they_are_opened_and_again_after_a_failure(visit):
    page = visit(); asked = []; page.on('request', lambda r: asked.append(r.url.rsplit('/', 1)[-1])); page.reload(); ready(page)
    assert not {'route.js', 'later-walk.json'} & set(asked)
    page.route('**/route.js', lambda r: r.abort()); page.click('#walk summary')
    page.wait_for_function('t => document.getElementById("wk-load").textContent === t', arg=TEXT['not_loaded']['en'])
    page.unroute('**/route.js'); page.click('#walk summary'); page.wait_for_timeout(200); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    page.click('#wk-method > summary'); assert page.inner_text('#wk-how') == TEXT['route.method_paths']['en']

def test_the_link_is_in_greek_too(visit):
    page = ready(visit(360, 780, locale='el-GR')); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    ask_names = page.evaluate("[...document.querySelectorAll('#wk-names option')].slice(0, 2).map(o => o.value)")
    for box, name in zip(('#wk-from', '#wk-to'), ask_names): page.fill(box, name); page.press(box, 'Enter')
    page.locator('#wk-out').wait_for(); link(page)
    assert page.inner_text('#wk-share') == TEXT['route.link']['el'] and TEXT['route.link_field']['el'] in page.inner_text('#wk-way')
    assert page.evaluate('document.documentElement.scrollWidth') == 360 and page.evaluate('[...told]') == []
    page.click('#lang'); assert TEXT['route.link_field']['en'] in page.inner_text('#wk-way') and not page.problems

def test_two_figures_that_are_the_same_are_said_once(visit):
    """"0 m instead of 0 m" was said about 34 of 60 routes tried in the centre of Athens."""
    page = ready(visit(town='athens-1/route/37.962875,23.718167,37.960911,23.720380/unknown')); page.locator('#wk-out').wait_for()
    said = page.inner_text('#wk-sum'); assert 'No sidewalk or steps: 0 m on both routes.' in said and re.search(r'Unknown: \d+ m instead of \d+ m\.', said), said
    page.click('#lang'); said = page.inner_text('#wk-sum'); assert '0 μ. και στις δύο διαδρομές' in said and 'αντί για' in said and '..' not in said and not page.problems
