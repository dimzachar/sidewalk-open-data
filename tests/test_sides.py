"""The two sidewalks of a street are told apart by a 1 and a 2: on the map, on the card and in the report form (site/sides.js)."""
from conftest import choose, find, tap
from test_map import ready
from test_find import TEXT
import pytest

MARKS = '#map .side b'
on = lambda page: page.locator('#card').get_attribute('data-side')
part = lambda page: page.evaluate("document.querySelector('.rep form').part.value")

def still(page):
    """The numbers are there and the map has stopped moving."""
    page.locator(MARKS).nth(1).wait_for()
    page.wait_for_function("() => {const at = JSON.stringify([...document.querySelectorAll('#map .side')].map(e => e.getBoundingClientRect())), was = self.wasAt; self.wasAt = at; return at === was}", polling=250)

def beside(page, side, far=9):
    """A place on the map so many pixels from the middle of the open street, towards the number of this side."""
    still(page); a, b = (page.locator(f'#map .side:has([data-side={s}])').bounding_box() for s in ('left', 'right'))
    a, b = ((r['x'] + r['width'] / 2, r['y'] + r['height'] / 2) for r in (a, b)); to = a if side == 'left' else b
    mid = [(p + q) / 2 for p, q in zip(a, b)]; long = sum((t - m) ** 2 for t, m in zip(to, mid)) ** .5
    return [m + (t - m) / long * far for t, m in zip(to, mid)]

def test_the_numbers_lie_on_the_side_that_the_card_names(visit):
    page = ready(visit()); assert not page.locator(MARKS).count()
    way = {'north': (0, -1), 'east': (1, 0), 'south': (0, 1), 'west': (-1, 0)}
    for name in ('Πλαστήρα', 'Κούνδουρου', 'Παπανδρέου'):
        find(page, name); still(page); assert page.locator(MARKS).count() == 2
        names = {TEXT[f'walk.{d}']['en']: d for d in ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')}
        for side in ('left', 'right'):
            said = names[page.locator(f'#card .sd[data-side={side}]').first.inner_text()].split('-')
            (x, y), (mx, my) = beside(page, side, 10), beside(page, side, 0)
            assert sum((x - mx) * way[d][0] + (y - my) * way[d][1] for d in said) > 6, (name, side, said)
    page.click('#street-close'); page.wait_for_function("!document.querySelector('#map .side')"); assert not page.problems

@pytest.mark.parametrize('size', [(390, 844), (1280, 800)])
def test_a_side_is_chosen_on_the_map_and_reported(visit, site, size):
    page = ready(visit(*size)); find(page, 'Πλαστήρα'); page.click('.rep summary')
    still(page); assert part(page) == ''
    page.fill('#rn', f'Side {size[0]}'); page.click('.rep form button')
    assert page.inner_text('.rep form [role=status]') == TEXT['sides.choose']['en']
    page.locator('#map .side').nth(1).click(); assert (part(page), on(page)) == ('right', 'right')
    page.mouse.click(*beside(page, 'left')); assert (part(page), on(page), page.input_value('#rn')) == ('left', 'left', f'Side {size[0]}')
    page.check('.rep [value=road]'); assert on(page) == '' and not page.locator(MARKS + '.on').count()
    page.check('.rep [value=right]'); assert page.locator(MARKS + '.on').get_attribute('data-side') == 'right'
    page.click('.rep form button'); page.get_by_text('The report is saved').wait_for()
    assert site.sql('reports', f"SELECT part FROM reports WHERE note = 'Side {size[0]}'")[0]['part'] == 'right' and not page.problems

def test_the_side_that_was_pressed_is_chosen_when_the_form_opens(visit):
    page = ready(visit()); find(page, 'Πλαστήρα'); still(page)
    page.mouse.click(*beside(page, 'right')); assert on(page) == 'right'
    page.click('.rep summary'); still(page); assert part(page) == 'right'
    page.click('#lang'); assert part(page) == 'right' and page.locator(MARKS + '.on').count() == 1        # the choice outlives a change of language
    find(page, 'Κούνδουρου'); assert on(page) == '' and not page.problems

def test_a_town_with_planned_widths_only_shows_the_numbers_with_the_form(visit):
    page = ready(visit()); choose(page, 'heraklion'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Heraklion')"); ready(page)
    tap(page); assert not page.locator(MARKS).count()
    page.click('.rep summary'); page.locator(MARKS).nth(1).wait_for(); page.locator('#map .side').first.click(); assert part(page) == 'left' and not page.problems
