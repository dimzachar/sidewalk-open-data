"""The sidewalk figures around a neighbourhood that was looked up: each worked out again from the dataset, with the area that is counted."""
import json, re
from pathlib import Path
import pytest
from pyproj import Transformer
from shapely import transform
from shapely.geometry import LineString, Point
import build_neighbourhoods
from conftest import choose
from test_brief import TOWNS, streets, widest
from test_map import english, ready
from test_neighbourhoods import AREAS

ROOT = Path(__file__).parent.parent
FOLD = '#feature-area-around-here'
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
flat = lambda g: transform(g, to_m, interleaved=False)
area = lambda name, town: next(a for a in AREAS if (a['name'], a['town']) == (name, town))
address = lambda a: f"{a['town']}{'-' + a['part'] if a['part'] else ''}/area/{a['at'][0]},{a['at'][1]}"

def around(a, limit):
    """Kilometres of street, each side by half: all, read, narrow or missing, and missing, within the circle. All districts of the town are looked at."""
    lines = {f['properties']['id']: f['geometry']['coordinates'] for f in json.loads((ROOT / f"data/{TOWNS[a['town']]['file']}.geojson").read_text(encoding='utf8'))['features']}
    ring = flat(Point(a['at'][1], a['at'][0])).buffer(400, 64); out = [0, 0, 0, 0]
    for p in streets(a['town']):
        line = flat(LineString(lines[p['id']])); part = p['length_m'] * line.intersection(ring).length / line.length / 2000 if line.length else 0
        for side in ('left', 'right') if part else ():
            w = widest(a['town'], p, side); out[0] += part
            if w is None: continue
            out[1] += part; out[2] += part * (w[0] < limit or w == (limit, False)); out[3] += part * (w == (0, True))
    return out

def fold(page):
    page.locator('.at-place').wait_for()
    for e in ('#g-town', FOLD):
        if page.locator(e).get_attribute('open') is None: page.locator(f'{e} > summary').click()
    page.locator(f'{FOLD} p.s').first.wait_for(); return page.inner_text(FOLD)

@pytest.mark.parametrize('name, town, limit', [('Παγκράτι', 'athens', 1.0), ('Κυψέλη', 'athens', 1.0), ('Ομόνοια', 'athens', 1.0), ('Λαδάδικα', 'thessaloniki', 1.5)])
def test_the_figures_are_those_of_the_streets_in_the_circle(visit, name, town, limit):
    a = area(name, town); every, read, bad, none = around(a, limit); page = ready(visit(town=address(a)), False); text = fold(page)
    shown = [float(v) for v in re.search(r'Known: ([\d.]+) of ([\d.]+) km', text).groups()]
    assert abs(shown[0] - read) <= 0.11 and abs(shown[1] - every) <= 0.11
    assert abs(int(re.search(r'Of the sidewalks here, (?:under )?(\d+)% are (?:usually )?under ' + str(limit), text)[1]) - 100 * bad / read) <= 1
    if town == 'athens': assert abs(int(re.search(r'no sidewalk at all: (?:under )?(\d+)%', text)[1]) - 100 * none / read) <= 1
    else: assert 'or missing' not in text and 'does not mark where a sidewalk is missing' in text
    assert 'within 400 m' in text and 'not official borders' in text and 'not clear passage' in text and not page.problems

def test_the_districts_that_the_circle_reaches_are_counted_too():
    a = area('Παγκράτι', 'athens'); row = next(r for r in json.loads((ROOT / '_site/neighbourhoods.json').read_text(encoding='utf8'))['named'] if r[0] == 'Παγκράτι')
    ring = flat(Point(a['at'][1], a['at'][0])).buffer(build_neighbourhoods.AROUND)
    near = {f['properties']['district'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features'] if flat(LineString(f['geometry']['coordinates'])).intersects(ring)}
    assert set(row[6]) == near and len(near) > 1
    assert f'RADIUS = {build_neighbourhoods.AROUND}' in (ROOT / 'site/features/around-here.js').read_text(encoding='utf8')

def test_no_share_where_too_little_is_read(visit):
    a = area('Άνω Πόλη', 'thessaloniki'); every, read, *_ = around(a, 1.5); assert read < every / 2
    text = fold(ready(visit(town=address(a)), False)); assert 'Too little is measured' in text and '%' not in text and 'Known: ' in text

def test_it_is_there_only_for_a_neighbourhood_and_off_the_first_screen(visit):
    page = ready(visit(town='athens-2'), False); assert page.locator(FOLD).evaluate('e => e.hidden')
    a = area('Παγκράτι', 'athens'); page = ready(visit(390, 844, locale='el-GR', town=address(a)), False); page.locator('.at-place').wait_for()
    assert page.locator(FOLD).is_hidden() and not page.locator(FOLD).evaluate('e => e.hidden')      # waits in a closed group
    before = page.locator('path.leaflet-interactive').count(); text = fold(page)
    assert not english(page) and 'Παγκράτι' in text and page.evaluate('document.documentElement.scrollWidth') <= 390 and before == page.locator('path.leaflet-interactive').count()
    page.click('#lang'); page.wait_for_function(f"document.querySelector('{FOLD}').innerText.includes('Sidewalks around Pangrati')")
    choose(page, 'lamia'); page.wait_for_function("document.getElementById('town').dataset.town == 'lamia'"); assert page.locator(FOLD).evaluate('e => e.hidden'); page.locator('.at-place').wait_for(state='detached')
    planned = next(a for a in AREAS if a['town'] == 'heraklion'); page = ready(visit(town=address(planned)), False); page.locator('.at-place').wait_for()
    assert page.locator(FOLD).evaluate('e => e.hidden') and not page.problems      # its sidewalks today are unknown

def test_a_source_that_never_says_missing_is_not_quoted_as_saying_so(visit):
    a = next(a for a in AREAS if a['town'] == 'kos' and around(a, 1.5)[1] >= 1); text = fold(ready(visit(town=address(a)), False))
    assert 'under 1.5 m wide.' in text and 'or missing' not in text and 'no sidewalk at all' not in text and 'does not mark where a sidewalk is missing' in text
