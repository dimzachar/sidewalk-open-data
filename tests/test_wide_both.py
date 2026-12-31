""""Wide sidewalk on both sides": worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import json, re
from pathlib import Path
import pytest
import town_files
from conftest import street_of
from test_map import ready

ROOT = Path(__file__).parent.parent
rows = lambda town: [{**f['properties'], 'ends': [tuple(round(v, 5) for v in f['geometry']['coordinates'][i]) for i in (0, -1)]} for f in json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']]
km = lambda some: f"{sum(p['length_m'] for p in some) / 1000:.1f}"

def side(p, d):
    """The least width that the source is sure of on this side, or None when it is unknown."""
    c = p.get(f'survey_sidewalk_{d}_class_m')
    if c: return float(re.sub('[>≥]', '', c).split('-')[0]) if c[0] in '>≥0123456789' else 0
    return next((p[k] for k in (f'outline_sidewalk_{d}_width_m', f'visit_sidewalk_{d}_min_m', f'basemap_sidewalk_{d}_m', f'survey_sidewalk_{d}_min_m') if p.get(k) is not None), None)

REBUILT = town_files.rebuilt(ROOT / 'data')      # their widths are from before the works

def least(p):
    if p['id'] in REBUILT: return None
    if p.get('survey_sidewalk_narrower_m') is not None: return p['survey_sidewalk_narrower_m']
    both = [side(p, d) for d in ('left', 'right')]; return None if None in both else min(both)

def wide(town):
    """(streets with both sides known, those of them with 1.5 m or more on each)"""
    read = [p for p in rows(town) if p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps') and least(p) is not None]
    return read, [p for p in read if least(p) >= 1.5]

def longest(on):
    """The length of the longest piece whose stretches touch."""
    group = {e: e for p in on for e in p['ends']}
    def top(e):
        while group[e] != e: e = group[e]
        return e
    for p in on: group[top(p['ends'][0])] = top(p['ends'][1])
    sums = defaultdict(float)
    for p in on: sums[top(p['ends'][0])] += p['length_m']
    return max(sums.values())

def opened(page, town):
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page)
    page.click('#feature-town-wide-both summary'); page.wait_for_selector('#feature-town-wide-both .s'); return page.locator('#feature-town-wide-both')

# classes that split at the limit, one that does not, metres for each side, outlines, and metres without a side
@pytest.mark.parametrize('town', ['ilioupoli', 'rethymno', 'dafni-ymittos', 'chalandri', 'larissa'])
def test_the_list_is_what_the_data_gives(visit, town):
    page = visit(); box = opened(page, town); read, found = wide(town); streets = defaultdict(list)
    for p in found: streets[p['street_name']].append(p)
    streets.pop(None, None); want = {name: longest(on) for name, on in streets.items()}; want = {name: m for name, m in want.items() if m >= 50}
    assert f'{km(found)} km, of {km(read)} km' in box.inner_text() and want
    if len(want) > 12: box.locator('.more').click()
    listed = box.locator('.rk').all(); assert len(listed) == min(60, len(want)); lengths = []
    for r in listed:
        name = street_of(r); lengths.append(int(r.locator('> span').last.inner_text().split()[0])); assert abs(lengths[-1] - want[name]) <= .51
        rest = sum(p['length_m'] for p in streets[name]) - want[name]; assert ('Another' in r.inner_text()) == (rest >= 1)
    assert lengths == sorted(lengths, reverse=True) and abs(lengths[0] - max(want.values())) <= .51
    assert page.locator('path.find-band').count() == len(found) and not page.problems

def test_a_class_that_starts_below_the_limit_is_not_wide(visit):
    """Athens has 1.0-2.0 m: such a side may be narrower than 1.5 m."""
    page = visit(); box = opened(page, 'athens-1')
    found = [p for p in rows('athens') if p['district'] == '1' and not p['survey_pedestrian_street'] and not p['survey_steps'] and p['road_class'] not in ('pedestrian', 'steps') and {p['survey_sidewalk_left_class_m'], p['survey_sidewalk_right_class_m']} == {'>2.0'}]
    assert f'{km(found)} km, of' in box.inner_text() and page.locator('path.find-band').count() == len(found) and not page.problems

def test_it_works_on_a_phone_in_greek_where_there_is_none_and_not_with_planned_widths(visit):
    page = visit(width=390, height=800, locale='el-GR'); box = opened(page, 'rafina'); row = box.locator('.rk').first; name = row.locator('b').inner_text()
    assert 'Το στενότερο εκεί' in row.inner_text() and 'όχι η ελεύθερη ζώνη όδευσης' in box.inner_text(); row.click()
    assert page.inner_text('#card h3') == name and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    box = opened(page, 'elounda'); assert box.locator('.rk').count() == 0 and 'δεν δείχνει τέτοιον δρόμο' in box.inner_text()
    page.goto('about:blank'); page.goto(f'{page.site}#heraklion'); ready(page); assert box.is_hidden() and not page.problems
