"""The two sidewalks of a street are told apart by a 1 and a 2: on the map, on the card and in the report form (site/sides.js)."""
from conftest import choose, find, tap
from test_map import ready
from test_find import TEXT
import pytest

MARKS = '#map .side b'
on = lambda page: page.locator('#card').get_attribute('data-side')
part = lambda page: page.evaluate("document.querySelector('.rep form').part.value")

def still(page):
    """The numbers are there and the map has stopped moving. A zoom starts only with the next frame, which can be late on a busy machine: so the map has to stay
    as it is for some frames, and not for some time. What was asked for before this gets its frame first. The numbers get their last place when Leaflet ends the zoom."""
    page.locator(MARKS).nth(1).wait_for()
    page.evaluate("""() => new Promise(done => { let was, same = 0; const look = () => {
        const at = JSON.stringify([...document.querySelectorAll('#map .side')].map(e => e.getBoundingClientRect()));
        same = at === was && !document.querySelector('#map .leaflet-zoom-anim') ? same + 1 : 0; was = at; same < 4 ? requestAnimationFrame(look) : done() }; requestAnimationFrame(look) })""")

def beside(page, side, far=9):
    """A place on the map so many pixels from the middle of the open street, towards the number of this side."""
    still(page); a, b = (page.locator(f'#map .side:has([data-side={s}])').bounding_box() for s in ('left', 'right'))
    a, b = ((r['x'] + r['width'] / 2, r['y'] + r['height'] / 2) for r in (a, b)); to = a if side == 'left' else b
    mid = [(p + q) / 2 for p, q in zip(a, b)]; long = sum((t - m) ** 2 for t, m in zip(to, mid)) ** .5
    return [m + (t - m) / long * far for t, m in zip(to, mid)]

def press_street(page, side):
    """Press the coloured line of a sidewalk of the open street, a little along it, where no number lies over it. The street has to be straight."""
    (mx, my), (x, y) = beside(page, side, 0), beside(page, side, 1); dx, dy = x - mx, y - my
    box = page.locator(f'#map .side:has([data-side={side}])').bounding_box()
    line = ((box['x'] + box['width'] / 2 - mx) ** 2 + (box['y'] + box['height'] / 2 - my) ** 2) ** .5 - 23       # a number stands 23 pixels beyond its line, see place() in sides.js
    for along in (24, -24, 30, -30, 36, -36):
        at = [mx + dx * line - dy * along, my + dy * line + dx * along]
        if page.evaluate("([x, y]) => {const e = document.elementFromPoint(x, y); return !!e?.closest('#map') && !e.closest('.side, .leaflet-control')}", at): break
    else: raise AssertionError('a number lies over the whole street')
    name = page.inner_text('#card h3'); page.mouse.click(*at); assert page.inner_text('#card h3') == name, 'another street was pressed'

@pytest.mark.parametrize('size, closer', [((390, 844), 1), ((390, 844), 3), ((1280, 800), 1), ((1280, 800), 3)])
def test_the_sidewalk_itself_is_pressed(visit, size, closer):
    page = ready(visit(*size)); find(page, 'Κούνδουρου'); page.click('.rep summary'); still(page); page.fill('#rn', 'kept')
    for _ in range(closer):
        if not page.locator('.leaflet-control-zoom-in.leaflet-disabled').count(): page.click('.leaflet-control-zoom-in'); still(page)
    for side in ('left', 'right', 'left'):
        press_street(page, side); assert (part(page), on(page), page.input_value('#rn')) == (side, side, 'kept')
        page.locator('.leaflet-tooltip').wait_for(state='detached', timeout=3000)      # the name of the street fades, or it would lie over the number
    page.click('.rep summary'); press_street(page, 'right'); page.wait_for_function("document.getElementById('card').dataset.side === 'right'")      # with the form closed the card is written again
    page.click('.rep summary'); assert part(page) == 'right' and not page.problems

def test_the_form_brings_the_street_into_view_while_the_map_still_moves(visit):
    page = ready(visit(390, 844)); find(page, 'Πλαστήρα'); page.click('.rep summary'); still(page)
    box = page.locator('#map').bounding_box(); x, y = beside(page, 'left', 0)
    assert abs(x - box['x'] - box['width'] / 2) < 3 and abs(y - box['y'] - box['height'] / 2) < 3

def test_the_form_brings_the_street_into_view_when_the_script_comes_after_it(visit):
    page = visit(390, 844); held = []; page.route('**/sides.js', held.append); ready(page); find(page, 'Κούνδουρου'); page.click('.rep summary'); page.wait_for_function("document.querySelector('.rep').open")
    page.wait_for_timeout(300); assert len(held) == 1 and not page.locator(MARKS).count(); held[0].continue_(); still(page)
    box = page.locator('#map').bounding_box(); x, y = beside(page, 'left', 0)
    assert abs(x - box['x'] - box['width'] / 2) < 3 and abs(y - box['y'] - box['height'] / 2) < 3 and not page.problems

def test_a_street_that_is_pressed_open_knows_its_side(visit):
    page = ready(visit()); find(page, 'Κούνδουρου'); page.click('.rep summary'); still(page)
    at = beside(page, 'right', 7); page.click('#street-close'); page.wait_for_function("!document.querySelector('#map .side')")
    page.mouse.click(*at); page.wait_for_function("document.getElementById('card').dataset.side === 'right'"); assert not page.problems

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
    page.click('.rep summary'); page.locator(MARKS).nth(1).wait_for(); still(page); page.locator('#map .side').first.click(); assert part(page) == 'left' and not page.problems
