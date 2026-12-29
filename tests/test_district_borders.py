"""Athens is loaded one district at a time, by the district that the survey gives each record. What lies on a border must not be lost with that.
The letter about such a street is tested in test_ramps_in_letters.py."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from conftest import details, street_of
from find_work import divided
from test_map import ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / f'data/{n}.geojson').read_text(encoding='utf8'))['features']
STREETS, RECORDS = load('athens'), load('athens-access')

def test_the_card_and_the_map_show_the_crossings_and_ramps_that_the_next_district_counts(visit):
    """A street whose crossings and ramps all belong to another district: 1,036 stretches said that none was recorded."""
    on = defaultdict(list)
    for x in RECORDS:
        for i in x['properties']['stretches']: on[i].append(x)
    away = lambda s: {x['properties']['kind'] for x in on[s['id']]} == {'crossing', 'ramp'} and all(x['properties']['district'] != s['district'] for x in on[s['id']])
    s = next(x['properties'] for x in STREETS if x['properties']['street_name'] and away(x['properties'])); a, b = next(x['geometry']['coordinates'] for x in on[s['id']] if x['properties']['kind'] == 'crossing')
    page = visit(town=f"athens-{s['district']}/{s['id']}/{(a[1] + b[1]) / 2:.6f},{(a[0] + b[0]) / 2:.6f}"); ready(page); page.locator('#card h3').wait_for(); page.click('#m-steps')
    told = page.locator('#card p.t:text-is("Crossings and ramps here") + ul li'); told.first.wait_for()
    assert told.count() == len(on[s['id']])
    # the totals stay those of the open district
    crossings = [p for x in RECORDS if (p := x['properties'])['kind'] == 'crossing' and p['district'] == s['district']]
    assert f'drew {len(crossings)} places' in page.inner_text('#few') and page.locator('#k-w0 b').last.inner_text() == str(Counter(p['ramps'] for p in crossings)['none'])
    # the crossing in the middle of the map is drawn there, and says what it is. The street under it says its name a few pixels away
    box, tips = page.locator('#map').bounding_box(), set(); x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2; tip = page.locator('.leaflet-tooltip')
    for d in range(-24, 25, 4):
        for at in ((x + d, y), (x, y + d)): page.mouse.move(*at); page.wait_for_timeout(30); tips.update(tip.all_inner_texts())
    assert tips & set(told.all_inner_texts()) and not page.problems

def test_the_middle_of_a_road_between_two_districts_is_no_unread_sidewalk(visit):
    """Each carriageway of such an avenue is in another district: 190 stretches called the middle of the road a sidewalk that was not measured."""
    foot = lambda p: p['survey_pedestrian_street'] or p['survey_steps'] or p['road_class'] in ('pedestrian', 'steps'); by = defaultdict(list)
    for x in STREETS:
        if x['properties']['street_name'] and not foot(x['properties']): by[x['properties']['street_name']].append(x)
    line = lambda x: x['geometry']['coordinates']
    def between(x, side):
        p = x['properties']; here, away = ([line(y) for y in by[p['street_name']] if y is not x and (y['properties']['district'] == p['district']) == same] for same in (True, False))
        return not p[f'survey_sidewalk_{side}_class_m'] and divided(line(x), side, away) and not divided(line(x), side, here)
    x, side = next((x, s) for on in by.values() for x in on for s in ('left', 'right') if between(x, s) and x['properties']['length_m'] > 60); p = x['properties']; (a, b), (c, d) = line(x)[0], line(x)[-1]
    page = visit(town=f"athens-{p['district']}/{p['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}"); ready(page); page.locator('#card h3').wait_for(); details(page); page.click('#feature-street-whole-street > summary')
    row = page.locator('#feature-street-whole-street .rk[aria-current=true]'); row.wait_for(); assert 'middle of the divided road' in row.inner_text() and not page.problems

def test_a_wider_sidewalk_in_the_next_district_is_named_and_opens_there(visit):
    """For 336 stretches the next district has a better answer than the open one."""
    from test_wider_nearby import BOX, expected
    homes = defaultdict(set)
    for x in STREETS: homes[x['properties']['street_name']].add(x['properties']['district'])
    i, name = next((i, n) for i, w in expected('athens', '3').items() if isinstance(w, dict) and len(w) == 1 for n in w if '3' not in homes[n] and len(homes[n]) == 1)
    lon, lat = next(x['geometry']['coordinates'][0] for x in STREETS if x['properties']['id'] == i)
    page = visit(town=f'athens-3/{i}/{lat},{lon}'); ready(page); page.click(f'{BOX} summary'); row = page.locator(f'{BOX} .rk').first; row.wait_for()
    assert street_of(row) == name and 'Only streets in the district' not in page.inner_text(BOX) and page.locator('path.find-band').count(); row.click()
    page.wait_for_function("n => { const h = document.querySelector('#card h3'); return (h.querySelector('[title]')?.title || h.textContent) === n; }", arg=name)
    assert page.input_value('#part') == next(iter(homes[name])) and not page.problems
    # without the file it says what it looked at
    page = visit(town=f'athens-3/{i}/{lat},{lon}', block='-wide.json'); ready(page); page.click(f'{BOX} summary'); page.locator(BOX, has_text='Only streets in the district').wait_for()
