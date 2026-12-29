"""Athens is loaded one district at a time, by the district that the survey gives each record. What lies on a border must not be lost with that.
The letter about such a street is tested in test_ramps_in_letters.py."""
import json
from collections import Counter, defaultdict
from pathlib import Path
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
