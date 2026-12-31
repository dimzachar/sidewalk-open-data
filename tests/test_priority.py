""""Fix first" in the towns with a file of their own: worked out again here, from the data, and compared with the page."""
from conftest import choose, details, street_of
import json, re, shutil
from collections import defaultdict
from pathlib import Path
import pytest
import build_health, near_ramps, town_files
from pyproj import Transformer
from shapely import STRtree, transform
from shapely.geometry import LineString, Point, Polygon
from test_map import colours, ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
WALKED = [n for n, t in TOWNS.items() if 'file' in t and 'walk' in t['views']]
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
metres = lambda g: transform(g, to_m, interleaved=False)
REBUILT = town_files.rebuilt(ROOT / 'data')      # after the recording, so what they need today is unknown
WEIGHT = {'school': 2, 'health': 2, 'bus_stop': 1}
MAIN = ('trunk', 'primary', 'secondary', 'tertiary')

def level(p, side):
    """The fewest points this side can deserve, or None when it is unknown."""
    c = p.get(f'survey_sidewalk_{side}_class_m')
    if c: return {'none': 3, '<0.8': 2, '≤0.8': 2, '<1.0': 2, '<1.5': 1, '0.8-1.5': 1, '0.85-1.5': 1, '1.0-1.5': 1}.get(c, 0)      # the other classes reach 1.5 m or may reach it
    w = next((p[k] for k in (f'outline_sidewalk_{side}_width_m', f'visit_sidewalk_{side}_min_m', f'basemap_sidewalk_{side}_m', f'survey_sidewalk_{side}_min_m') if p.get(k) is not None), None)
    if w is None: return None
    if w == 0 and not p.get(f'survey_sidewalk_{side}_max_m'): return 3
    return 2 if w < 1 else 1 if w < 1.5 else 0

def need(p):
    if p.get('road_class') in ('pedestrian', 'steps') or p.get('survey_pedestrian_street') or p.get('survey_steps'): return 'na'
    if p['id'] in REBUILT: return None
    known = [n for n in (level(p, 'left'), level(p, 'right')) if n is not None]
    return 0 if 0 in known else min(known) if len(known) == 2 else None

def ranking(town, district=None, near_m=150):
    places = build_health.without_practices(load(f'places/{town}.json')['places']); names = load(f'{town}-names.json') if 'names' in TOWNS[town] else {}
    shapes = [metres(Polygon(o['outline']) if 'outline' in o else Point(o['xy'])) for o in places]; tree = STRtree(shapes)
    streets = defaultdict(list)
    for f in town_files.inside(ROOT / 'data', load(f'{town}.geojson')['features']):
        p = f['properties']; n = need(p)
        if district and p['district'] != district or n in ('na', None): continue
        near = {places[i]['kind'] for i in tree.query(metres(LineString(f['geometry']['coordinates'])), 'dwithin', near_m)}
        streets[p.get('street_name') or names.get(p['id'])].append((p['length_m'], n and n + sum(WEIGHT[k] for k in near) + (p.get('road_class') in MAIN)))
    streets.pop(None, None)
    return {s: sum(l * n for l, n in v) / sum(l for l, _ in v) for s, v in streets.items() if sum(l for l, _ in v) >= 100}

def opened(page, town):
    choose(page, town); page.wait_for_function("t => location.hash.startsWith('#' + t)", arg=town); ready(page)
    page.click('#m-fix'); page.wait_for_selector('#rank .rk'); return page

@pytest.mark.parametrize('town, district', [('athens', '1'), ('lamia', None), ('thessaloniki', None), ('chania', None), ('piraeus', None), ('rafina', None), ('lykovrysi-pefki', None), ('dafni-ymittos', None), ('florina', None), ('serres', None), ('elefsina', None)])
def test_the_list_is_what_the_data_gives(visit, town, district):
    page = opened(ready(visit()), town); (least, want, most) = (ranking(town, district, m) for m in (149.8, 150, 150.2))
    if page.locator('#more').count(): page.click('#more')
    rows = page.locator('#rank .rk'); shown = [(street_of(r), float(r.locator('> span').last.inner_text())) for r in rows.all()]
    assert len(shown) == min(60, len(want))
    assert not [(n, s, want[n]) for n, s in shown if not least[n] - .051 <= s <= most[n] + .051]           # one decimal, and the page measures on a plane, so a place at 150 m may fall on either side
    lows, highs = (sorted(x.values(), reverse=True) for x in (least, most))
    assert all(a - .051 <= s <= b + .051 for a, (_, s), b in zip(lows, shown, highs)) and colours(page) > 3
    page.click('#fix-how > summary'); note = page.inner_text('#fix-notes')
    assert 'OpenStreetMap' in note and 'not an official method' in note and 'does not mean the street meets the 1.50 m rule' in note and '{' not in note + page.inner_text('#fix')
    assert ('OpenStreetMap is thin here' in note) == (town == 'rafina')
    main = town not in ('athens', 'lamia')
    assert page.locator('#r-main').is_visible() == main and ('main roads' in note) == (not main)
    assert not page.problems

def test_the_places_are_fetched_only_with_the_view_and_leave_with_the_town(visit):
    page = ready(visit()); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    choose(page, 'lamia'); page.wait_for_function("location.hash === '#lamia'"); ready(page)
    assert 'lamia-places.json' not in asked
    page.click('#m-fix'); page.wait_for_selector('#rank .rk'); assert asked.count('lamia-places.json') == 1
    choose(page, 'chania'); page.wait_for_function("location.hash === '#chania'"); ready(page)       # the view stays, with the new town's own list
    assert 'chania-places.json' in asked and 'main road' in page.inner_text('#rank')
    choose(page, 'agios-nikolaos'); page.wait_for_function("location.hash === '#agios-nikolaos'"); ready(page)
    page.click('#fix-how > summary'); assert '1.0–1.5 m 1' in page.inner_text('#fix-notes') and 'Better side under 1.0 m' in page.inner_text('#keys') and page.locator('#r-main').is_visible()
    assert not page.problems

def test_a_reason_can_be_switched_off_and_a_street_opened(visit):
    page = opened(ready(visit()), 'lamia'); before = page.inner_text('#rank')
    page.click('#r-school'); assert page.inner_text('#rank') != before and 'school' not in page.inner_text('#rank').lower()
    page.click('#r-school'); assert page.inner_text('#rank') == before
    name = street_of(page.locator('#rank .rk').first); page.locator('#rank .rk').first.click()
    assert page.inner_text('#card h3') == name and 'This stretch scores' in details(page) and not page.problems

def test_a_town_with_only_planned_widths_says_why_it_has_no_list(visit):
    page = ready(visit()); assert page.locator('#no-fix').is_hidden()
    choose(page, 'patras'); page.wait_for_function("location.hash === '#patras'"); ready(page)
    assert 'Only planned widths' in page.inner_text('#no-fix') and page.locator('#m-fix').is_hidden() and not page.problems

def test_every_town_with_sidewalk_widths_has_the_view_even_before_its_places_are_fetched(tmp_path):
    assert all('fix' in t['views'] for n, t in TOWNS.items() if 'walk' in t['views']) and not [n for n, t in TOWNS.items() if 'walk' not in t['views'] and 'fix' in t['views']]
    shutil.copytree(ROOT / 'data/towns', tmp_path / 'towns'); t = town_files.towns(tmp_path)['lamia']
    assert 'fix' in t['views'] and 'places' not in t

def test_the_practice_of_one_doctor_and_what_is_no_school_are_left_out_and_nothing_else():
    left = set()
    for n in WALKED:
        if 'places' not in TOWNS[n]: continue
        data, page = load(f'places/{n}.json'), json.loads((ROOT / f"_site/{TOWNS[n]['places']}.json").read_text(encoding='utf8'))
        gone = [o for o in data['places'] if o not in page['places']]; left |= {o['osm'] for o in gone}
        assert page['read_on'] == data['read_on'] and len(page['places']) + len(gone) == len(data['places'])
    others = {o['osm'] for f in (ROOT / 'data/places').glob('*.json') if f.stem not in WALKED for o in load(f'places/{f.name}')['places']}      # for the search alone, see test_places.py
    assert left == (set(build_health.PRACTICES) | set(near_ramps.NO_SCHOOLS)) - others

def test_the_view_works_without_places(visit):
    page = ready(visit()); about = json.loads((ROOT / '_site/about-lamia.json').read_text(encoding='utf8')); del about['towns']['lamia']['places']
    page.route('**/about-lamia.json', lambda r: r.fulfill(json=about)); opened(page, 'lamia')
    page.click('#fix-how > summary'); assert 'have not been looked up' in page.inner_text('#fix-notes') and page.locator('#r-school').is_hidden() and 'near' not in page.inner_text('#rank').lower()
    assert not page.problems

@pytest.mark.parametrize('town', [n for n in WALKED if 'places' in TOWNS[n]])
def test_every_place_can_be_followed_to_openstreetmap(town):
    d = load(f'places/{town}.json'); (s, w), (n, e) = TOWNS[town]['bounds']
    assert re.fullmatch(r'\d{4}-\d\d-\d\d', d['read_on']) and len({o['osm'] for o in d['places']}) == len(d['places']) > 0
    for o in d['places']:
        assert o['kind'] in WEIGHT and re.fullmatch(r'(node|way|relation)/\d+', o['osm']) and w - .02 < o['xy'][0] < e + .02 and s - .02 < o['xy'][1] < n + .02, o
