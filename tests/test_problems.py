""""Problems on this map": one heading for every list of what is wrong in the open town, with the view and the count of each."""
from conftest import choose
import re
from pathlib import Path
import pytest
import town_files
from test_map import english, ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
OPEN = "[...document.querySelectorAll('#problems .find[open]')].map(e => e.id)"

def opened(page, town):
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page); page.locator('#problems').scroll_into_view_if_needed(); return page

def counted(page, *lists):
    """Wait until these lists have their number, or are left out because there is nothing in them."""
    page.wait_for_function("ids => ids.every(i => { const e = document.getElementById(i); return e.querySelector('.n').textContent || e.classList.contains('none') })", arg=list(lists))
    return {i: page.locator(f'#{i} .n').text_content() for i in lists}

def test_the_lists_of_athens_are_there_in_every_view_and_open_theirs(visit):
    page = opened(visit(), 'athens-1'); views = {'fix': 'fix', 'find-ends': 'walk', 'find-oneside': 'walk', 'find-unread': 'walk', 'broken-narrow': 'cond', 'broken-wide': 'cond', 'near-school': 'steps', 'near-bus_stop': 'steps', 'feature-problem-wide-road': 'walk'}
    for i, view in views.items():
        other = 'road' if view == 'walk' else 'walk'; page.click(f'#m-{other}')
        assert page.locator(f'#{i} summary').is_visible(), i
        page.click(f'#{i} summary'); page.wait_for_function("v => document.getElementById('m-' + v).ariaPressed === 'true'", arg=view)
        page.wait_for_selector(f'#{i} .go'); assert page.evaluate(OPEN) == [i]
        page.click(f'#m-{other}'); page.wait_for_function(f'{OPEN}.length === 0')       # a list leaves with its view
    assert not page.problems

def test_the_number_beside_a_list_is_how_many_it_has(visit):
    page = opened(visit(), 'athens-7'); lists = ['find-ends', 'find-oneside', 'find-unread', 'broken-narrow', 'broken-wide', 'feature-problem-wide-road', 'near-school', 'near-bus_stop']; said = counted(page, *lists); there = 0
    for i in lists:
        if not said[i]: assert page.locator(f'#{i}').is_hidden(); continue
        there += 1; page.click(f'#{i} summary'); page.locator(f'#{i} .go').first.wait_for(); n = int(said[i].split()[0]); more = page.locator(f'#{i} .more')
        if more.count(): assert re.search(r'\d+', more.inner_text().replace('60 ', '') if n > 60 else more.inner_text())[0] == str(n), i; continue
        assert page.locator(f'#{i} .go').count() == n, i
    assert there > 4 and not page.problems

def test_a_list_with_nothing_in_it_is_left_out(visit):
    page = opened(visit(), 'florina'); counted(page, 'find-unread')
    assert page.locator('#find-unread').is_hidden() and page.locator('#broken-narrow').is_hidden() and page.locator('#near-school').is_hidden() and page.locator('#fix').is_visible()
    choose(page, 'athens'); page.wait_for_function("document.getElementById('town').dataset.town === 'athens'"); ready(page)
    counted(page, 'find-unread', 'broken-narrow'); assert page.locator('#broken-narrow').is_visible()
    page.click('#find-unread summary'); page.wait_for_selector('#find-unread .rk'); choose(page, 'florina'); page.wait_for_function("document.getElementById('find-unread').innerText.includes('No street here has 300 m')")       # an open one says so
    choose(page, 'heraklion'); page.wait_for_function("document.getElementById('town').dataset.town === 'heraklion'"); ready(page)
    assert page.locator('#problems').is_hidden() and not page.problems       # planned widths only: no heading without a list

def test_leaving_a_town_while_its_lists_are_counted_mixes_nothing_up(visit):
    page = visit(); held = []; page.route('**/near-ramps.js', held.append); opened(page, 'athens-1')
    while not held: page.wait_for_timeout(50)       # the count of Athens has come to the schools
    choose(page, 'rafina'); page.wait_for_function("document.getElementById('town').dataset.town === 'rafina'"); ready(page); want = counted(page, 'find-ends')
    held[0].continue_(); page.wait_for_timeout(500)
    assert want['find-ends'] == '148 streets' == page.locator('#find-ends .n').text_content() and page.locator('#near-school').is_hidden() and not page.problems

def test_a_view_that_is_a_list_opens_it_and_what_is_no_problem_stays_apart(visit):
    page = ready(visit())
    for view in ('fix', 'plan'): page.click(f'#m-{view}'); page.wait_for_function(f"v => {OPEN}.join() === v", arg=view); assert page.locator(f'#{view} .rk').first.is_visible()
    page.click('#m-walk'); page.wait_for_function(f'{OPEN}.length === 0')
    assert page.locator('#problems :is(#walk, #sum, #send, #feature-town-districts)').count() == 0

def test_a_view_that_does_not_load_is_said_beside_the_lists(visit):
    page = opened(visit(block='athens-3-access.json'), 'athens-3'); page.click('#near-bus_stop summary')
    page.wait_for_function("document.getElementById('problems-msg').textContent.includes('did not load')")
    assert page.evaluate(OPEN) == [] and page.get_attribute('#m-walk', 'aria-pressed') == 'true'

@pytest.mark.parametrize('width', [320, 390, 1280])
def test_it_is_greek_and_fits_and_the_opened_list_is_in_sight(visit, width):
    page = opened(visit(width, 780, locale='el-GR'), 'athens-1'); counted(page, 'find-ends', 'broken-narrow', 'near-bus_stop')
    assert 'Προβλήματα σε αυτόν τον χάρτη' in page.inner_text('#problems') and re.search(r'\d+ δρόμοι', page.inner_text('#broken-narrow')) and not english(page) - {'Walkable', 'Athens'}
    page.add_style_tag(content='body{font-family:monospace!important}')     # also in a wider font than the page's own
    assert page.evaluate("[...document.querySelectorAll('#problems summary')].filter(e => e.scrollWidth > e.clientWidth).map(e => e.textContent)") == []
    page.click('#broken-wide summary'); page.wait_for_selector('#broken-wide .rk'); page.wait_for_timeout(200)
    top = page.locator('#broken-wide summary').bounding_box()['y']; assert (780 * .42 if width < 680 else 0) <= top < 400
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
