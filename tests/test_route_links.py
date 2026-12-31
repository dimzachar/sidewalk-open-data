"""Walking routes in a town whose source covers only some streets: other streets of OpenStreetMap lead from one measured street to the next, and count as unknown."""
import re
from pathlib import Path
import again
import pytest
from shapely.geometry import LineString, Point
import build_walk, town_files
from conftest import choose, with_routes
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
LINKED = [n for n, t in TOWNS.items() if 'links' in t and 'routes' in t['tools']]
rows = lambda name: again.read(ROOT / f'data/{name}.geojson')['features']
line = lambda f: LineString([build_walk.to_metres(*c) for c in f['geometry']['coordinates']])

def test_there_are_such_towns(): assert {'lamia', 'orestiada', 'serres'} <= set(LINKED)

@pytest.mark.parametrize('name', LINKED)
def test_a_link_has_a_source_and_says_nothing_about_widths(name):
    assert 'routes' in TOWNS[name]['tools']; L, S = rows(f'links/{name}'), {f['properties']['id']: f for f in rows(name)}
    assert len({f['properties']['id'] for f in L}) == len(L)
    for f in L:
        p = f['properties']; assert p['settlement'] == name and p['source'] == 'osm' and not [k for k in p if re.search('width|sidewalk|need|class', k)]
        if p['kind'] == 'gap': assert p['id'].startswith('gap/') and line(f).length <= 38; continue      # 30 m to a junction, which may be led up to 8 m to a line
        assert p['kind'] in ('street', 'pedestrian') and re.fullmatch(r'way/\d+-\d+', p['id']) and re.fullmatch(r'\d{4}-\d\d-\d\d', p['date'])
        for i, k in p['joins'] or []: assert line(S[i]).distance(Point(build_walk.to_metres(*f['geometry']['coordinates'][k]))) < .3
    assert not {f['properties']['id'] for f in L} & set(S)

@pytest.mark.parametrize('name', LINKED)
def test_most_routes_between_measured_streets_are_mostly_known(visit, name):
    """The reason to have routes in such a town. Where this fails, the town should say why it has none, under "lacks"."""
    page = with_routes(ready(visit())); ends = [c for f in rows(name) for c in (f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1])]
    trips = [(a, b) for i in range(300) if (a := ends[i * 7919 % len(ends)]) != (b := ends[(i * 104729 + 31) % len(ends)]) and Point(build_walk.to_metres(*a)).distance(Point(build_walk.to_metres(*b))) > 300]
    known = {f['properties']['id'] for f in rows(name) if any(re.match('survey_sidewalk_', k) and v not in (None, '') for k, v in f['properties'].items()) or f['properties'].get('survey_pedestrian_street')}
    shares = page.evaluate("""async ([town, links, trips, known]) => {const get = async f => Data.unpack(await (await fetch(f + '.json')).json()), is = new Set(known);
        const net = Walk.network([...await get(town), ...(await get(links)).map(p => Object.assign(p, {link: true}))], {kinds: p => Array(2).fill(p.link ? Walk.kindOf(p) : is.has(p.id) ? 'some' : 'unknown')});
        return trips.map(([a, b]) => {const r = Walk.find(net, Walk.snap(net, a), Walk.snap(net, b), {sidewalk: true}); return r && (r.by.unknown || 0) / r.m})}""", [TOWNS[name]['file'], TOWNS[name]['links'], trips, sorted(known)])
    found = [s for s in shares if s is not None]
    assert len(trips) > 100 and len(found) > .9 * len(trips) and sum(s > .5 for s in found) < .5 * len(found)

def test_a_route_says_how_much_is_unknown_and_where_its_streets_come_from(visit):
    page = ready(visit(locale='el-GR')); names = sorted({f['properties']['street_name'] for f in rows('serres')}); mostly = 0
    choose(page, 'serres'); page.wait_for_function("document.getElementById('town').dataset.town === 'serres'"); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    page.click('#wk-method > summary'); assert page.inner_text('#wk-links') == TEXT['route.method_links']['el']
    assert set(page.evaluate("[...document.querySelectorAll('#wk-names option')].map(o => o.value)")) <= set(names)      # a street that only links is no place to start
    page.fill('#wk-from', names[0]); page.press('#wk-from', 'Enter')
    for name in names[1:8]:
        page.fill('#wk-to', name); page.press('#wk-to', 'Enter'); page.locator('#wk-out').wait_for(); note = page.inner_text('#wk-note'); share = re.search(r'Για το (\d+)% της διαδρομής', note)
        assert (TEXT['route.mostly_unknown']['el'] in note) == bool(share and int(share[1]) >= 50) or share[1] == '50'
        mostly += bool(share)
        for a in page.locator('#wk-list a').all(): assert re.fullmatch(r'https://www.openstreetmap.org/way/\d+', a.get_attribute('href'))
    assert mostly and page.locator('#wk-list a').count() and not page.problems

def test_a_route_starts_only_on_a_measured_street(visit):
    page = with_routes(ready(visit())); S = [line(f) for f in rows('serres')]
    far = next(c for f in rows('links/serres') for c in f['geometry']['coordinates'] if min(s.distance(Point(build_walk.to_metres(*c))) for s in S) > 200)
    page.goto('about:blank'); page.goto(f'{page.site}serres?route={far[1]},{far[0]},{far[1]},{far[0]}&with=unknown')
    page.wait_for_function('t => document.getElementById("wk-msg")?.textContent === t', arg=TEXT['route.too_far_measured']['en'])
