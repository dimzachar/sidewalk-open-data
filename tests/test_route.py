"""Walking routes: checked against a separate shortest-path search over the dataset, and used in the browser."""
from conftest import choose, with_routes, tap
import heapq, json, math, re
from collections import defaultdict
from pathlib import Path
import pytest
from test_map import english, ready

ROOT = Path(__file__).parent.parent
FOOTPATHS = json.loads((ROOT / 'data/footpaths.geojson').read_text(encoding='utf8'))['features']
SEGMENTS = json.loads((ROOT / 'data/segments.geojson').read_text(encoding='utf8'))['features']
TRIPS = """async trips => {const d = Data.unpack(await (await fetch('segments.json')).json()), nets = {};
  for (const f of (await (await fetch('footpaths.geojson')).json()).features) d.push({...f.properties, footpath: true, xy: f.geometry.coordinates});
  return trips.map(([town, a, b, o]) => {const n = nets[town] ||= Walk.network(d.filter(p => p.settlement === town));
    const [A, B] = [a, b].map(c => Walk.snap(n, c, o.noSteps)), r = A && B && Walk.find(n, A, B, o);
    return r && {m: r.m, by: r.by, legs: r.legs.map(l => ({id: l.p.id, kind: l.kind, xy: l.xy}))}})}"""

def metres(a, b): return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(35.22)), (a[1] - b[1]) * 110950)

def shortest(town, a, b):
    """Dijkstra from drawn point to drawn point, with points under 1 m apart at stretch ends treated as one."""
    links, ends = defaultdict(list), set()
    for f in SEGMENTS + FOOTPATHS:
        if f['properties']['settlement'] != town: continue
        xy = [tuple(c) for c in f['geometry']['coordinates']]; ends |= {xy[0], xy[-1]}
        for p, q in zip(xy, xy[1:]): links[p].append((q, metres(p, q))); links[q].append((p, metres(p, q)))
    ends = sorted(ends)
    for i, p in enumerate(ends):
        for q in ends[i + 1:]:
            if q[0] - p[0] > .00002: break
            if metres(p, q) < 1: links[p].append((q, 0)); links[q].append((p, 0))
    seen, heap = set(), [(0, a)]
    while heap:
        d, p = heapq.heappop(heap)
        if p == b: return d
        if p in seen: continue
        seen.add(p)
        for q, m in links[p]: heapq.heappush(heap, (d + m, q))

def pairs(town, n=25):
    xy = [tuple(f['geometry']['coordinates'][0]) for f in SEGMENTS if f['properties']['settlement'] == town]
    return [(town, xy[i * 37 % len(xy)], xy[(i * 101 + 50) % len(xy)]) for i in range(n)]

@pytest.fixture
def routes(visit):
    page = with_routes(ready(visit()))
    return lambda trips, **o: page.evaluate(TRIPS, [[*t, o] for t in trips])

@pytest.mark.parametrize('town', ['agios-nikolaos', 'elounda'])
def test_the_shortest_route_is_the_shortest(routes, town):
    trips = pairs(town); found = 0
    for t, r in zip(trips, routes(trips)):
        want = shortest(*t)
        assert (r is None) == (want is None), t
        if r: found += 1; assert r['m'] == pytest.approx(want, abs=1.5), t
    assert found > 10

def test_a_street_drawn_with_two_small_gaps_in_a_row_is_whole(routes):
    """Ερυθρού Σταυρού beside the hospital of Agios Nikolaos: its two pieces end 1.7 m apart, and a third street ends between them, under 1 m from both."""
    a, b = (next(f['geometry']['coordinates'][-1 if n else 0] for f in SEGMENTS if f['properties'].get('id') == i) for n, i in enumerate(('6f56450e-0000', '12d5e666-0155')))
    trip = ('agios-nikolaos', a, b); [r] = routes([trip]); assert r['m'] == pytest.approx(shortest('agios-nikolaos', *map(tuple, trip[1:])), abs=1.5) and r['m'] < 100

def test_the_other_route_has_less_without_sidewalk_and_is_never_shorter(routes):
    trips = pairs('agios-nikolaos') + pairs('elounda'); better = 0
    without = lambda r: sum(r['by'].get(k, 0) for k in ('none', 'steps', 'unknown'))
    for s, m in zip(routes(trips), routes(trips, sidewalk=True)):
        if not s: continue
        assert m['m'] >= s['m'] - .01 and without(m) <= without(s) + .01
        better += without(m) < without(s) - 10
    assert better > 10

def test_routes_are_unbroken_and_stay_in_one_town(routes):
    town = {f['properties']['id']: f['properties']['settlement'] for f in SEGMENTS + FOOTPATHS}
    trips = pairs('agios-nikolaos')
    for r in filter(None, routes(trips, sidewalk=True)):
        assert all(metres(a['xy'][-1], b['xy'][0]) < 2 for a, b in zip(r['legs'], r['legs'][1:]))
        assert {town[l['id']] for l in r['legs']} == {'agios-nikolaos'}

def test_leaving_out_steps_leaves_them_out(routes):
    trips = pairs('agios-nikolaos')
    assert any('steps' in r['by'] for r in routes(trips) if r)
    assert not any('steps' in r['by'] for r in routes(trips, noSteps=True) if r)

def test_what_is_not_known_stays_unknown(visit):
    page = with_routes(ready(visit()))
    kinds = page.evaluate("async () => Data.unpack(await (await fetch('segments.json')).json()).map(p => [p.id, Walk.kindOf(p)])")
    props = {f['properties']['id']: f['properties'] for f in SEGMENTS}
    for i, kind in kinds:
        p = props[i]; side = [p[f'survey_sidewalk_{s}_class_m'] for s in ('left', 'right')]
        if p['need_state'] == 'unknown': assert kind == ('part' if any(v not in (None, 'none') for v in side) else 'unknown'), i
        else: assert kind not in ('part', 'unknown'), i
        assert (kind == 'none') == (p['need_level'] == 3), i

def test_a_visitor_compares_two_routes(visit):
    page = ready(visit(390, 844))
    page.click('#walk summary')
    for box, name in (('#wk-from', 'Εργατικής Εστίας'), ('#wk-to', 'Πλαστήρα')): page.fill(box, name); page.press(box, 'Enter')
    out = page.locator('#wk-out'); out.wait_for(); page.click('#wk-streets > summary')
    text = page.inner_text('#wk-sum') + out.inner_text()
    assert 'does not say that a route is safe' in text and 'Unknown' in text and 'longer than the shortest' in text
    assert 'Crossings recorded in OpenStreetMap' in text
    assert page.locator('.wk-line').count() > 4 and page.locator('.wk-mark').count() == 2
    more = page.inner_text('#wk-list'); page.click('#wk-short'); assert page.inner_text('#wk-list') != more
    page.locator('#wk-list button').first.click(); assert page.locator('#card h3').inner_text()
    assert page.evaluate('document.documentElement.scrollWidth') <= 390
    choose(page, 'elounda')
    assert out.is_hidden() and page.input_value('#wk-from') == ''
    left = sum(f['properties']['settlement'] == 'elounda' for f in FOOTPATHS)     # only the town's own footpaths stay drawn
    page.wait_for_function("document.querySelectorAll('.wk-osm').length")      # they are fetched after the town is there
    assert page.locator('.wk-line').count() == page.locator('.wk-osm').count() == left
    assert not page.problems

def test_a_route_can_be_picked_on_the_map(visit):
    page = ready(visit())
    tap(page); page.click('#walk summary')
    card = page.inner_text('#card h3')
    page.get_by_text('Press the map where the walk starts.').wait_for(); page.mouse.click(300, 200)
    page.get_by_text('Press the map where the walk ends.').wait_for(); page.mouse.click(420, 560)
    page.locator('#wk-out').wait_for()
    assert page.input_value('#wk-from').startswith('Near ') and page.input_value('#wk-to').startswith('Near ')
    assert page.inner_text('#card h3') == card and not page.problems
    page.click('#walk summary'); page.wait_for_function("!document.querySelector('.wk-line, .wk-mark, .wk-pick')")

def test_routes_are_in_greek_too_and_survive_a_change_of_language(visit):
    page = ready(visit(360, 780, locale='el-GR'))
    page.click('#walk summary')
    for box, name in (('#wk-from', 'Εργατικής Εστίας'), ('#wk-to', 'Πλαστήρα')): page.fill(box, name); page.press(box, 'Enter')
    page.locator('#wk-out').wait_for()
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= 360
    assert '..' not in page.inner_text('#wk-sum')
    fits = "(() => {const t = document.getElementById('wk-tab'); return t.scrollWidth <= t.parentElement.clientWidth && document.querySelector('aside').scrollWidth <= innerWidth})()"
    assert page.evaluate(fits)
    page.add_style_tag(content='body{font-family:monospace!important}')     # also in a wider font than the page's own
    assert page.evaluate(fits)
    rows = page.locator('#wk-tab tr').count()
    page.click('#lang')
    assert 'longer than the shortest' in page.inner_text('#wk-sum') and page.locator('#wk-tab tr').count() == rows
    assert not page.problems

def test_only_crossings_on_the_route_are_counted(visit):
    page = with_routes(ready(visit()))
    count = page.evaluate("""() => {const legs = [{xy: [[25.71, 35.19], [25.712, 35.19]]}, {xy: [[25.712, 35.19], [25.712, 35.192]]}];
        return Walk.passed({legs}, [[25.711, 35.19], [25.712, 35.19], [25.711, 35.1901], [25.72, 35.19]])}""")
    assert count == 2

def test_every_footpath_joins_the_streets_and_has_a_source():
    streets = {f['properties']['osm_way'] for f in SEGMENTS}
    reached = {tuple(c) for f in SEGMENTS for c in f['geometry']['coordinates']}
    left = list(FOOTPATHS)
    assert len(left) > 50 and len({f['properties']['id'] for f in left}) == len(left)
    for f in left:
        p = f['properties']
        assert re.fullmatch(r'way/\d+', p['id']) and p['source'] == 'osm' and re.fullmatch(r'\d{4}-\d\d-\d\d', p['date']), p
        assert p['kind'] in ('path', 'steps', 'pedestrian') and p['id'][4:] not in streets, p
        assert not [k for k in p if re.search('width|sidewalk|need|wheelchair', k)]
    while more := [f for f in left if reached & {tuple(c) for c in f['geometry']['coordinates']}]:
        left = [f for f in left if f not in more]; reached |= {tuple(c) for f in more for c in f['geometry']['coordinates']}
    assert not left

def test_routes_use_footpaths_and_call_them_footpaths(routes):
    ids = {f['properties']['id'] for f in FOOTPATHS}; kinds = set()
    trips = [('agios-nikolaos', f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]) for f in FOOTPATHS if f['properties']['settlement'] == 'agios-nikolaos']
    for r in filter(None, routes(trips)): kinds |= {l['kind'] for l in r['legs'] if l['id'] in ids}
    assert kinds == {'path', 'steps'}

def test_a_footpath_on_a_route_links_to_its_source(visit):
    page = ready(visit(360, 780, locale='el-GR'))
    page.click('#walk summary'); page.wait_for_selector('.wk-osm', state='attached')
    for box, name in (('#wk-from', 'Αγίων Πάντων'), ('#wk-to', 'Γεώργιου Σεφέρη')): page.fill(box, name); page.press(box, 'Enter')
    page.locator('#wk-out').wait_for(); assert page.locator('#wk-which').is_hidden()      # both routes are the same here
    path = page.locator('#wk-list div.go').first
    assert 'Πεζοδιαδρομή, άγνωστο πλάτος' in page.inner_text('#wk-tab')
    assert path.locator('a').get_attribute('href').startswith('https://www.openstreetmap.org/way/') and not english(page)
    page.click('#walk summary'); page.wait_for_function("!document.querySelector('.wk-line')")
    assert not page.problems

ENDS = """() => {
  const c = (x, y) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950], street = (id, ...xy) => ({id, xy: xy.map(p => c(...p))});
  // two squares below a long street, each joined to it by steps only, and a street of its own far away
  const net = Walk.network([street('long-1', [0, 0], [100, 0]), street('long-2', [100, 0], [700, 0]), street('long-3', [700, 0], [900, 0]), street('steps1', [100, 0], [100, 40]), street('square1', [100, 40], [150, 40]), street('steps2', [700, 0], [700, 60]), street('square2', [700, 60], [750, 60]),
    street('far', [300, 500], [400, 500])], {kinds: p => Array(2).fill(p.id.startsWith('steps') ? 'steps' : 'wide')});
  const trip = (a, b, noSteps, school) => { const r = Walk.ends(net, c(...a), c(...b), {noSteps}, school); return r && [...[r.A, r.B].map(s => s.e.p.id.split('-')[0]), r.from, r.to]; };
  return {over: trip([130, 40], [300, 0], false), from: trip([130, 40], [300, 0], true), to: trip([300, 0], [130, 40], true), both: trip([130, 40], [730, 60], true), school: trip([130, 40], [730, 60], true, true),
    near: trip([130, 40], [140, 40], true), none: trip([130, 40], [350, 500], true)};
}"""
def test_an_end_that_only_steps_lead_to_moves_to_the_nearest_street_that_works(visit):
    got = with_routes(ready(visit())).evaluate(ENDS)
    assert got['over'] == ['square1', 'long', False, False], 'with steps nothing moves'
    assert got['from'] == ['long', 'long', True, False] and got['to'] == ['long', 'long', False, True] and got['both'] == ['long', 'long', True, True]
    assert got['near'] == ['square1', 'square1', False, False] and got['none'] is None, 'a street that nothing leads to is not joined by a jump'

def test_a_place_on_steps_is_no_silent_start(visit):
    """Nobody at the top of steps may think that the route without steps begins there."""
    got = with_routes(ready(visit())).evaluate("""() => {
      const c = (x, y) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950], street = (id, ...xy) => ({id, xy: xy.map(p => c(...p))});
      const net = Walk.network([street('long', [0, 0], [100, 0]), street('long2', [100, 0], [500, 0]), street('steps', [100, 0], [100, 60])], {kinds: p => Array(2).fill(p.id === 'steps' ? 'steps' : 'wide')});
      const trip = (a, b, noSteps) => { const r = Walk.ends(net, c(...a), c(...b), {noSteps}); return [r.from, r.to, Math.round(r.A.d), Math.round(r.B.d)]; };
      return [trip([100, 50], [300, 0], true), trip([300, 0], [100, 50], true), trip([100, 50], [300, 0], false), trip([100, 5], [300, 0], true), trip([300, 40], [400, 0], true)];
    }""")
    assert got == [[True, False, 50, 0], [False, True, 0, 50], [False, False, 0, 0], [False, False, 5, 0], [False, False, 40, 0]]

def test_a_wheelchair_gets_a_route_from_syntagma_square_and_is_told_where_it_starts(visit):
    page = ready(visit(town='athens')); page.click('#walk > summary'); page.click('#wk-opts > summary'); page.click('#wk-steps')
    for box, name in (('#wk-from', 'Syntagma Square'), ('#wk-to', 'Omonia')): page.fill(box, name); page.press(box, 'Enter')      # Omonia: as it sounds, the map has Ομόνοια
    page.locator('#wk-out').wait_for(); told = page.inner_text('#wk-msg')
    assert 'without steps' in told and 'starts on the nearest street' in told and 'ends on' not in told and 'steps' not in page.inner_text('#wk-tab')
    page.click('#wk-steps'); assert page.inner_text('#wk-msg') == '' and not page.problems
