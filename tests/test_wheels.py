"""'Wheelchair, pram' beside the views also makes the walking routes leave out steps, and the visitor can bring them back."""
import pytest
from conftest import choose
from test_map import english, ready
from test_route_link import follow, link
from test_walk import ask

HINT = '#wk-wheels'

def chosen(page, who='wheelchair'):
    page.click('#m-who-fits'); page.click(f'#feature-map-who-fits [data-who={who}]')

def routes(page):
    page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")

steps = lambda page: page.get_attribute('#wk-steps', 'aria-pressed') == 'true'

def test_steps_are_left_out_and_one_press_brings_them_back(visit):
    page = ready(visit(town='agios-nikolaos')); chosen(page); routes(page)
    assert steps(page) and page.inner_text('#wk-steps') in page.inner_text(HINT) and page.inner_text('#m-who-fits') in page.inner_text(HINT)
    page.click('#wk-steps'); assert not steps(page) and page.locator(HINT).is_hidden()
    page.click('#walk > summary'); routes(page); assert not steps(page), 'what the visitor switched off stays off'
    assert not page.problems

def test_the_route_itself_has_no_steps(visit):
    page = ready(visit(town='agios-nikolaos')); chosen(page); ask(page, 'Ακτή Ιωσήφ Κουνδούρου', 'Λατούς')
    assert 'Left out: the steps' in page.inner_text('#wk-note') and page.locator('#wk-tab .st-key').count() == 0 and 'steps' in link(page).split('with=')[1]
    page.click('#wk-steps'); assert 'Left out: the steps' not in page.inner_text('#wk-note') and not page.problems

def test_without_that_choice_nothing_changes(visit):
    page = ready(visit(town='agios-nikolaos')); routes(page); assert not steps(page) and page.locator(HINT).is_hidden()
    page.click('#wk-opts > summary'); page.click('#wk-steps'); assert steps(page) and page.locator(HINT).is_hidden()      # chosen by hand, so there is nothing to explain
    chosen(page); page.click('#m-walk'); assert steps(page) and not page.problems       # and leaving the view does not undo it

@pytest.mark.parametrize('leave', ['#m-walk', '#feature-map-who-fits [data-who=together]'])
def test_it_follows_the_choice_while_the_routes_are_open(visit, leave):
    page = ready(visit(town='agios-nikolaos')); routes(page); chosen(page); assert steps(page) and page.locator(HINT).is_visible()
    page.click(leave); assert not steps(page) and page.locator(HINT).is_hidden() and not page.problems

def test_a_town_whose_data_marks_no_steps_says_so_at_once(visit):
    page = ready(visit(town='elefsina')); chosen(page); routes(page)
    assert 'does not mark steps' in page.inner_text(HINT) and page.locator('#wk-steps').is_hidden()
    page.fill('#wk-from', 'Ελευθερίου Βενιζέλου'); page.press('#wk-from', 'Enter'); page.fill('#wk-to', 'Ηρώων Πολυτεχνείου'); page.press('#wk-to', 'Enter'); page.locator('#wk-out').wait_for()
    assert page.inner_text('#walk').count('does not mark steps') == 1
    choose(page, 'chania'); page.locator('#wk-steps').wait_for(); assert steps(page) and 'you chose' in page.inner_text(HINT) and not page.problems      # the choice goes along to the next town

def test_a_link_to_a_route_keeps_its_own_choices(visit):
    page = ready(visit(town='agios-nikolaos')); ask(page, 'Ακτή Ιωσήφ Κουνδούρου', 'Λατούς'); sent = link(page); assert 'steps' not in sent
    follow(page, sent); page.locator('#wk-out').wait_for(); assert not steps(page) and page.locator(HINT).is_hidden() and link(page) == sent and not page.problems

def test_it_reads_well_in_greek_on_a_phone(visit):
    page = ready(visit(width=390, height=844, locale='el-GR', town='agios-nikolaos')); chosen(page); routes(page)
    assert all(page.inner_text(b) in page.inner_text(HINT) for b in ('#wk-steps', '#m-who-fits')) and not english(page) - {'Walkable', 'Athens', 'OpenStreetMap'}
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems
