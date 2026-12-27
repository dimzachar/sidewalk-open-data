""""Wide road, thin sidewalk" in Athens: worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import json, re
from pathlib import Path
import pytest
from conftest import street_of
from test_map import ready

ROOT = Path(__file__).parent.parent
ROWS = [f['properties'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']]
TEXT = json.loads((ROOT / 'site/text/wide-road.json').read_text(encoding='utf8'))
sides = lambda p: {p['survey_sidewalk_left_class_m'], p['survey_sidewalk_right_class_m']}
km = lambda rows: f"{sum(p['length_m'] for p in rows) / 1000:.1f}"

def wide(district=None):
    """(wide streets with both sides read, those of them with thin sidewalks)"""
    read = [p for p in ROWS if district in (None, p['district']) and not p['survey_pedestrian_street'] and not p['survey_steps'] and (p['survey_road_width_m'] or 0) >= 8 and None not in sides(p)]
    return read, [p for p in read if sides(p) <= {'none', '<1.0'}]

def opened(page, district):
    page.goto('about:blank'); page.goto(f'{page.site}#athens-{district}'); ready(page)
    page.click('#feature-problem-wide-road summary'); page.wait_for_selector('#feature-problem-wide-road .rk'); return page.locator('#feature-problem-wide-road')

def test_the_figures_for_the_whole_town_are_those_of_the_data():
    read, thin = wide()
    assert re.findall(r'[\d.]+\d', TEXT['wide-road.town']['en']) == [km(thin), km(read)]

@pytest.mark.parametrize('district', ['1', '7'])
def test_the_list_is_what_the_data_gives(visit, district):
    page = visit(); box = opened(page, district); read, thin = wide(district); want = defaultdict(list)
    for p in thin: want[p['street_name']].append(p)
    want.pop(None, None)
    said = box.locator('p').nth(1).inner_text(); assert f'{km(thin)} km, of {km(read)} km' in said
    box.locator('.more').click(); rows = box.locator('.rk').all(); assert len(rows) == min(60, len(want))
    lengths = []
    for r in rows:
        name, text = street_of(r), r.inner_text(); on = want[name]; w = [p['survey_road_width_m'] for p in on]; bare = sum(p['length_m'] for p in on if sides(p) == {'none'})
        lengths.append(int(r.locator('> span').last.inner_text().split()[0])); assert abs(lengths[-1] - sum(p['length_m'] for p in on)) <= .51
        assert f'Road {min(w):g}' + (f'–{max(w):g}' if min(w) != max(w) else '') + ' m' in text and ('no sidewalk on either side' in text) == (bare > 0)
    assert lengths == sorted(lengths, reverse=True) and lengths[0] == round(max(sum(p['length_m'] for p in v) for v in want.values()))
    assert page.locator('path.find-band').count() == len(thin) and not page.problems

def test_it_works_on_a_phone_in_greek_and_only_in_athens(visit):
    page = visit(width=390, height=800, locale='el-GR'); box = opened(page, '6'); row = box.locator('.rk').first; name = row.locator('b').inner_text()
    assert 'Οδόστρωμα' in row.inner_text(); row.click()
    assert page.inner_text('#card h3') == name and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    box.locator('summary').click(); page.wait_for_function("!document.querySelector('path.find-band')")
    page.goto('about:blank'); page.goto(f'{page.site}#lamia'); ready(page); assert box.is_hidden() and not page.problems
