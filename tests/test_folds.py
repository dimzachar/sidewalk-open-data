"""How the fold-outs keep the visitor's place on a phone: what is opened is in view, and nothing stays on the map without its explanation (site/folds.js)."""
from conftest import find
import pytest
from test_map import ready

MAP = 0.42 * 844      # the map stays on top of the screen, and the panel scrolls below it
top = lambda page, e: page.evaluate('e => document.querySelector(e).getBoundingClientRect().top', e)
def under_the_map(page, e): page.wait_for_function('([e, y]) => Math.abs(document.querySelector(e).getBoundingClientRect().top - y) < 20', arg=[e, MAP + 12])
def fold(page, e): page.locator(f'{e} > summary').click()

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_what_is_opened_moves_up_under_the_map(visit, locale):
    page = ready(visit(390, 844, locale=locale, town='athens-1'), False)
    fold(page, '#walk'); page.locator('#wk-from').wait_for(); under_the_map(page, '#walk'); assert top(page, '#wk-to') < 844
    fold(page, '#g-town'); page.wait_for_function("innerHeight + scrollY >= document.documentElement.scrollHeight - 1")      # so little follows that the page ends first
    assert MAP <= top(page, '#g-town') and page.locator('#sum').bounding_box()['y'] < 800
    fold(page, '#feature-town-who-fits'); page.locator('[data-who=together]').wait_for(); under_the_map(page, '#feature-town-who-fits')
    assert top(page, '[data-found=narrow]') < 844 and not page.problems      # the choices and what the colours mean

def test_on_a_computer_the_page_stays_where_it_is(visit):
    page = ready(visit(town='athens-1'), False); before = page.evaluate("document.querySelector('aside').scrollTop")
    fold(page, '#g-problems'); page.wait_for_timeout(300); assert page.evaluate("document.querySelector('aside').scrollTop") == before and not page.problems

def test_a_tool_takes_its_colours_along_when_its_group_or_another_list_closes_it(visit):
    page = ready(visit(390, 844, town='athens-1'), False); grey = "document.querySelector('#keys').style.opacity !== ''"; plain = f'!({grey})'
    fold(page, '#g-town'); fold(page, '#feature-town-who-fits'); page.wait_for_function(grey)
    fold(page, '#g-town'); page.wait_for_function(plain)
    fold(page, '#g-town'); fold(page, '#feature-town-who-fits'); page.wait_for_function(grey)
    fold(page, '#g-problems'); fold(page, '#feature-problem-short-gaps'); page.wait_for_function(plain)
    assert page.locator('#g-town .find[open]').count() == 0 and page.locator('#feature-problem-short-gaps[open]').count() == 1 and not page.problems

def test_closing_a_street_leads_back_to_its_row_in_the_list(visit):
    page = ready(visit(390, 844, town='athens-1'), False); fold(page, '#g-problems'); fold(page, '#feature-problem-short-gaps')
    row = page.locator('#feature-problem-short-gaps .rk').nth(1); row.click(); page.locator('#card h3').wait_for(); page.click('#street-close')
    assert row.evaluate('e => e === document.activeElement') and MAP < row.bounding_box()['y'] < 844
    find(page, 'Ακαδημίας'); page.click('#street-close'); assert page.evaluate('document.activeElement.id') == 'ttl' and not page.problems      # this one was not opened from the list

def test_the_answer_of_a_route_comes_into_view(visit):
    page = ready(visit(390, 844, town='athens-1'), False); fold(page, '#walk'); page.wait_for_function("document.querySelector('#wk-names option')")
    for k, street in (('from', 'Ακαδημίας'), ('to', 'Σκουφά')): page.fill(f'#wk-{k}', street); page.press(f'#wk-{k}', 'Enter')
    page.locator('#wk-sum').wait_for(); box = page.locator('#wk-sum').bounding_box()
    assert MAP < box['y'] and box['y'] + box['height'] <= 845 and page.locator('#walk .rest[open]').count() == 0 and not page.problems

def test_a_school_is_offered_once(visit):
    page = ready(visit(390, 844, town='athens-1'), False); fold(page, '#walk'); page.wait_for_function("document.querySelector('#wk-names option')")
    page.fill('#wk-from', 'Ακαδημίας'); page.press('#wk-from', 'Enter'); page.wait_for_function("document.querySelector('#wk-near').options.length > 5")
    schools = page.locator('#wk-near option').all_text_contents()[1:]; assert len(schools) == len(set(schools)) == 12
