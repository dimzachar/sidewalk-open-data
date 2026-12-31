""""Wide road, thin sidewalk": worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import json, re
from pathlib import Path
import pytest
import town_files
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

def opened(page, town):
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page)
    page.click('#feature-problem-wide-road summary'); page.wait_for_selector('#feature-problem-wide-road .rk')
    page.wait_for_function("document.querySelector('#feature-problem-wide-road summary .n')?.textContent.trim()")      # the number beside the title is worked out by itself
    return page.locator('#feature-problem-wide-road')

def test_the_figures_for_the_whole_town_are_those_of_the_data():
    read, thin = wide()
    assert re.findall(r'[\d.]+\d', TEXT['wide-road.town']['en']) == [km(thin), km(read)]

@pytest.mark.parametrize('district', ['1', '7'])
def test_the_list_is_what_the_data_gives(visit, district):
    page = visit(); box = opened(page, f'athens-{district}'); read, thin = wide(district); want = defaultdict(list)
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

def test_it_works_on_a_phone_in_greek_and_not_where_no_road_is_measured(visit):
    page = visit(width=390, height=800, locale='el-GR'); box = opened(page, 'athens-6'); row = box.locator('.rk').first; name = row.locator('b').inner_text()
    assert 'Οδόστρωμα' in row.inner_text(); row.click()
    assert page.inner_text('#card h3') == name and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    box.locator('summary').click(); page.wait_for_function("!document.querySelector('path.find-band')")
    page.goto('about:blank'); page.goto(f'{page.site}#lamia'); ready(page); assert box.is_hidden() and not page.problems

def width(p, side):
    """The narrowest point of a sidewalk, or a figure inside its class. None when it is unknown."""
    c = p.get(f'survey_sidewalk_{side}_class_m')
    if c: return {'none': 0, '<0.8': .79, '0.8-1.5': 1.49}.get(c, 9)
    return p.get(f'survey_sidewalk_{side}_min_m')

def widths(p): return [p['survey_sidewalk_narrower_m'], p['survey_sidewalk_wider_m']] if p.get('survey_sidewalk_wider_m') is not None else [width(p, 'left'), width(p, 'right')]

@pytest.mark.parametrize('town', ['chania', 'lykovrysi-pefki', 'larissa', 'dafni-ymittos', 'irakleio'])
def test_other_towns_are_judged_at_a_metre_and_a_half(visit, town):
    rows = [f['properties'] for f in town_files.inside(ROOT / 'data', json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']) if f['properties']['id'] not in town_files.rebuilt(ROOT / 'data')]      # those in the next municipality and those rebuilt after the recording are in no list of problems
    read = [p for p in rows if p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and (p['survey_road_width_m'] or 0) >= 8 and None not in widths(p)]
    thin = [p for p in read if max(widths(p)) < 1.5]; want = defaultdict(float)
    for p in thin: want[p['street_name']] += p['length_m']
    want.pop(None, None); assert len(want) >= 5
    page = visit(); box = opened(page, town); said = box.inner_text(); assert f'{km(thin)} km, of {km(read)} km' in said and 'under 1.5 m or missing' in said
    assert 'Athens' not in said and ('narrowest point' in said) == (town == 'chania') and box.locator('summary .n').inner_text().split()[0] == str(len(want))
    if box.locator('.more').count(): box.locator('.more').click()
    rows = box.locator('.rk').all(); assert {street_of(r) for r in rows} == set(want) and len(rows) == len(want)
    for r in rows: assert abs(int(r.locator('> span').last.inner_text().split()[0]) - want[street_of(r)]) <= .51
    assert page.locator('path.find-band').count() == len(thin) and not page.problems
