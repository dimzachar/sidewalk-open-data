"""What a visitor sees first in a town: the headline, the colours and few choices. Everything else is one press away, in groups."""
from conftest import choose, find, press, tap
import pytest
from test_map import english, ready

GROUPS = ['g-problems', 'walk', 'g-town', 'g-sources', 'g-pages']     # the last two are in the one before them
OPEN = "[...document.querySelectorAll('.group[open]')].map(e => e.id)"
CHOICES = "[...document.querySelectorAll('aside :is(button, input, select, summary, a)')].filter(e => e.checkVisibility()).length"

@pytest.mark.parametrize('town', ['athens-1', 'agios-nikolaos', 'heraklion', 'chania'])
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_town_opens_with_its_colours_on_the_first_screen_and_little_to_read(visit, town, locale):
    page = ready(visit(390, 844, locale=locale, town=town), False)
    assert page.evaluate(OPEN) == [] and page.locator('#card').is_hidden() and page.locator('#hint').is_visible()
    last = page.locator('#keys .k').last.bounding_box(); assert last['y'] + last['height'] <= 844, 'the colours do not fit on the first screen'
    assert len(page.inner_text('aside').split()) <= 170 and page.evaluate(CHOICES) <= 26
    assert not page.problems

@pytest.mark.parametrize('size', [(320, 640), (390, 844), (1280, 800)])
def test_every_group_opens_and_fits(visit, size):
    page = ready(visit(*size, locale='el-GR', town='athens-1'), False)
    for g in GROUPS:
        fold = page.locator(f'#{g}'); fold.locator('> summary').click(); page.wait_for_function('g => document.getElementById(g).open', arg=g)
        fold.locator('> :not(summary):visible').first.wait_for()       # the routes are fetched first
    page.wait_for_function("document.querySelector('#wk-names option')"); page.add_style_tag(content='body{font-family:monospace!important}')
    assert page.evaluate('document.documentElement.scrollWidth') <= size[0] and not page.problems

def test_a_pressed_street_comes_first_and_can_be_closed(visit):
    page = ready(visit(390, 844), False); press(page)
    card, title = page.locator('#card').bounding_box(), page.locator('#ttl').bounding_box(); assert card['y'] < title['y'] and 354 <= card['y'] < 400
    assert page.locator('#card > .group').count() == 2 and page.locator('#card .group[open]').count() == 0 and page.locator('#card :is(a, button, summary, input):visible').count() <= 5
    page.click('#street-more > summary'); page.click('#lang'); assert page.locator('#street-more[open]').count() == 1 == page.locator('#card > .group[open]').count()       # still open in the other language
    page.click('#street-close'); assert page.locator('#card').is_hidden() and not page.locator('#features-street details').first.is_visible()
    assert page.evaluate('document.activeElement.id') == 'ttl' and page.locator('#keys').is_visible() and not page.problems
    page.click('#lang'); page.click('#m-road'); assert page.locator('#card').is_hidden() and not page.problems       # and it stays closed

def test_closing_a_street_also_takes_it_out_of_the_address(visit):
    page = ready(visit(town='athens-3'), False); find(page, 'Πατησίων'); assert '/' in page.url.split('#')[1]
    page.click('#street-close'); assert page.url.endswith('#athens-1') or page.url.endswith('#athens-' + page.input_value('#part'))

def test_another_town_closes_the_street(visit):
    page = ready(visit(), False); tap(page); choose(page, 'lamia'); page.wait_for_function("location.hash === '#lamia'"); ready(page, False)
    assert page.locator('#card').is_hidden() and page.locator('#keys').is_visible() and not page.problems

def test_a_town_has_three_groups_and_the_start_page_only_the_other_pages(visit):
    shown = "[...document.querySelectorAll('.group')].filter(e => e.firstElementChild.checkVisibility()).map(e => e.id)"
    assert ready(visit(390, 844, town='athens-1'), False).evaluate(shown) == GROUPS[:3]
    page = ready(visit(390, 844, town='')); assert page.evaluate(shown) == ['g-pages']
    page.click('#g-pages > summary'); assert page.locator('#g-pages a').first.is_visible(); choose(page, 'lamia'); page.wait_for_function("location.hash === '#lamia'")
    assert page.evaluate(shown) == GROUPS[:3] and page.evaluate("document.getElementById('g-town').open") is False and not page.problems

def test_fix_first_opens_its_list_with_one_press(visit):
    page = ready(visit(390, 844), False); page.click('#m-fix'); page.locator('#rank .rk').first.wait_for()
    assert page.evaluate(OPEN) == ['g-problems'] and not page.problems

def test_the_promise_about_the_location_shows_when_it_is_asked_for(visit):
    page = ready(visit(locale='el-GR'), False); assert page.locator('#near-private').is_hidden() and page.get_attribute('#near-go', 'aria-describedby') == 'near-private'
    page.click('#near-go'); page.locator('#near-private').wait_for(); assert not english(page) and not page.problems
