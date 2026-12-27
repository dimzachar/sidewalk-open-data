"""Narrowest planned streets: worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import json, re
from pathlib import Path
import pytest
from conftest import street_of
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = json.loads(re.match(r'// (.*)', (ROOT / 'site/features/narrow-plan.js').read_text(encoding='utf8'))[1])['towns']
TEXT = json.loads((ROOT / 'site/text/narrow-plan.json').read_text(encoding='utf8'))
WIDTH = 'city_plan_street_width_m'
rows = lambda town: [f['properties'] for f in json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']]
km = lambda some: f"{sum(p['length_m'] for p in some) / 1000:.1f}"

def planned(town):
    """(streets with a planned width, those of them under 6 m)"""
    read = [p for p in rows(town) if p[WIDTH] and p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street')]
    return read, [p for p in read if p[WIDTH] < 6]

def opened(page, town):
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page)
    page.click('#feature-town-narrow-plan summary'); page.wait_for_selector('#feature-town-narrow-plan .rk'); return page.locator('#feature-town-narrow-plan')

@pytest.mark.parametrize('town', TOWNS)
def test_every_town_has_planned_widths_and_none_of_today(town):
    filled = {key for p in rows(town) for key, value in p.items() if key.endswith(('_width_m', '_class_m', '_left_m', '_right_m')) and value not in (None, '')}
    assert WIDTH in filled and not [key for key in filled if key.startswith('survey')] and planned(town)[1]

def test_every_text_with_a_width_says_that_it_is_planned():
    for key in ('title', 'planned', 'intro', 'count', 'on_foot', 'row', 'list', 'unknown'):
        said = TEXT[f'narrow-plan.{key}']
        assert 'plan' in said['en'].lower() and re.search('σχέδιο|προβλεπ|προβλέπ', said['el'].lower()), key

@pytest.mark.parametrize('town', ['patras', 'syros-ermoupoli'])
def test_the_list_is_what_the_data_gives(visit, town):
    page = visit(); box = opened(page, town); read, narrow = planned(town); want = defaultdict(list)
    for p in narrow: want[p['street_name']].append(p)
    want.pop(None, None); want = {name: on for name, on in want.items() if sum(p['length_m'] for p in on) >= 50}
    assert f'{km(narrow)} km planned under 6 m, of {km(read)} km' in box.inner_text() and 'not today’s' in box.locator('.un').inner_text()
    if len(want) > 12: box.locator('.more').click()
    listed = box.locator('.rk').all(); assert len(listed) == min(60, len(want))
    widths = []
    for r in listed:
        on = want[street_of(r)]; least, most = (f'{f(p[WIDTH] for p in on):.1f}' for f in (min, max))
        assert f"Planned {least if least == most else f'{least}–{most}'} m, along" in r.inner_text()
        widths.append(float(r.locator('> span').last.inner_text().split()[0])); long = sum(p['length_m'] for p in on)
        assert abs(widths[-1] - sum(p[WIDTH] * p['length_m'] for p in on) / long) <= .051
    assert widths == sorted(widths) and max(widths) <= 6
    assert page.locator('path.find-band').count() == len(narrow) and not page.problems

def test_it_works_on_a_phone_in_greek_and_not_where_widths_are_of_today_or_between_properties(visit):
    page = visit(width=390, height=800, locale='el-GR'); box = opened(page, 'heraklion'); row = box.locator('.rk').first; name = row.locator('b').inner_text()
    assert 'Προβλέπονται' in row.inner_text(); row.click()
    assert page.inner_text('#card h3') == name and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    box.locator('summary').click(); page.wait_for_function("!document.querySelector('path.find-band')")
    for town in ('corfu', 'chania'):
        page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page); assert box.is_hidden()
    assert not page.problems
