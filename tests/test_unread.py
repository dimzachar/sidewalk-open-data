""""Not measured yet": worked out again here, from the data, and compared with the page."""
import re
import pytest
from conftest import choose, street_of
from test_ends import divided, next_door, streets, load, side, TOWNS
from test_map import ready

def unread(town, district=None):
    """Metres with exactly one side unknown, by street, where they are 300 or more. The middle of a divided road is not a side, also where the other carriageway is in the next district."""
    lines = {str(f['geometry']['coordinates']): f['properties'] for f in load(TOWNS[town].get('file', 'segments') + '.geojson')['features']}; out = {}; away = next_door(town, district)
    for name, street in streets(town, district).items():
        m = 0
        for sides, length, line in street:
            if len(sides) != 2 or None not in sides: continue
            blank = next(s for s in ('left', 'right') if side(lines[str(line)], s) is None)
            if not divided(line, blank, [x[2] for x in street if x[2] is not line] + away[name]): m += length
        if m >= 300: out[name] = m
    return out

def opened(page, town):
    choose(page, town); page.wait_for_function("t => document.getElementById('town').dataset.town === t", arg=town); ready(page)
    page.click('#find-unread summary'); page.wait_for_selector('#find-unread p'); return page

@pytest.mark.parametrize('town, district', [('athens', '1'), ('thessaloniki', None), ('rafina', None), ('chalandri', None)])
def test_the_list_is_what_the_data_gives(visit, town, district):
    want = unread(town, district); assert want
    page = opened(ready(visit()), town); box = page.locator('#find-unread')
    assert re.search(r'300 m or more: (\d+), ([\d.]+) km', box.inner_text()).groups() == (str(len(want)), f'{sum(want.values()) / 1000:.1f}')
    if len(want) > 12: box.locator('.more').click()
    shown = [(street_of(r), int(r.locator('> span').last.inner_text().split()[0])) for r in box.locator('.rk').all()]
    assert len(shown) == min(60, len(want)) and all(abs(m - want[n]) <= .51 for n, m in shown) and [m for _, m in shown] == sorted((m for _, m in shown), reverse=True)
    assert page.locator('path.find-band').count() > 0 and not page.problems

@pytest.mark.parametrize('town', ['agios-nikolaos', 'chaidari'])
def test_a_town_without_such_a_street_shows_no_list(visit, town):
    """Karamanli in Agios Nikolaos was here only while the sidewalk of one carriageway was drawn in the middle of the road, and Chaidari's streets while a single line was given to one side."""
    assert unread(town) == {}; page = ready(visit(town=town)); assert page.locator('#find-ends').is_visible()
    page.locator('#find-unread').wait_for(state='hidden'); assert page.locator('#find-unread .n').text_content() == '' and not page.problems

@pytest.mark.parametrize('town, says', [('thessaloniki', 'never says that a sidewalk is missing'), ('athens', 'does not mean that there is no sidewalk')])
def test_unknown_is_not_called_missing(visit, town, says):
    assert says in opened(ready(visit()), town).inner_text('#find-unread')

def test_the_middle_of_a_divided_road_is_not_unread():
    """Iera Odos is drawn as two lines for almost all its length, and each has its sidewalk on the outside."""
    whole = sum(l for sides, l, _ in streets('athens', '3').get('Ιερά Οδός', []) if None in sides and len(sides) == 2); assert whole > 1000
    assert unread('athens', '3').get('Ιερά Οδός', 0) < whole / 2

def test_it_fits_on_a_phone_in_greek(visit):
    page = opened(ready(visit(width=390, height=800, locale='el-GR')), 'rafina'); row = page.locator('#find-unread .rk').first; name = row.locator('b').inner_text()
    assert re.search(r'Άγνωστο: \S+ πλευρά \d+\sμ\.', row.inner_text()); row.click()
    assert page.inner_text('#card h3') == name and page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems
