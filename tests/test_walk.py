"""Walking routes in the towns whose sidewalks are known today: crossings and ramps, sides of a street, and what is said about gaps."""
import heapq, json, math, re
from collections import defaultdict
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point
import build_walk, town_files
from conftest import choose, painted, with_routes, street_of
from test_map import english, ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
WITH = [n for n, t in TOWNS.items() if 'routes' in t['tools'] and 'file' in t]
rows = lambda name: json.loads((ROOT / f'data/{name}.geojson').read_text(encoding='utf8'))['features']
walk = lambda name: json.loads((ROOT / f'_site/{name}-walk.json').read_text(encoding='utf8'))
# a small town in metres: four streets that meet, and a longer way round to the east. Streets are drawn away from the middle.
SMALL = """({ramps, kinds, from, to, ...o}) => {
  const at = (x, y) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950];
  const s = {west: [[0, 0], [-100, 0]], east: [[0, 0], [100, 0]], south: [[0, 0], [0, -100]], north: [[0, 0], [0, 100]], round: [[0, -100], [130, -100], [130, 100], [0, 100]]};
  const net = Walk.network(Object.entries(s).map(([id, xy]) => ({id, xy: xy.map(c => at(...c))})), {ramps, kinds: p => (kinds || {})[p.id] || ['w', 'w']});
  const r = Walk.find(net, Walk.snap(net, at(...from), o.noSteps), Walk.snap(net, at(...to), o.noSteps), o);
  return r && {m: Math.round(r.m), over: r.over, by: r.by, legs: r.legs.map(l => [l.p.id, l.side]), crossed: r.crossed.map(c => c.p.id)}}"""
ATHENS = """async trips => {const w = await (await fetch('athens-walk.json')).json(), rows = Walk.unpack(w.streets, 'athens');
  const net = Walk.network(rows, {ramps: w.crossings, kinds: Walk.kindsOf([['w1', 'some', ['<1.0', '1.0-2.0', '>2.0']]], p => [p.survey_sidewalk_left_class_m, p.survey_sidewalk_right_class_m], true)});
  return trips.map(([a, b, o]) => {const [A, B] = [a, b].map(c => Walk.snap(net, c, o.noSteps)), r = A && B && Walk.find(net, A, B, o); return r && {m: r.m, by: r.by, over: r.over}})}"""

@pytest.fixture
def small(visit):
    page = with_routes(ready(visit()))
    return lambda **o: page.evaluate(SMALL, o)

def test_a_walker_goes_round_corners_and_crosses_only_at_junctions(small):
    turn = small(ramps={}, **{'from': [0, -90], 'to': [-90, 0]})
    assert turn['m'] == 180 and turn['crossed'] == []                                     # round the corner on the same side
    assert turn['legs'] == [['south', 1], ['west', 0]]                                    # the west side of south, then the south side of west
    ahead = small(ramps={}, **{'from': [0, -90], 'to': [0, 90]})
    assert ahead['m'] == 180 and len(ahead['crossed']) == 1 and ahead['crossed'][0] in ('west', 'east')

def test_a_crossing_without_ramps_is_avoided_when_another_is_known_to_be_better(small):
    way = {'from': [0, -90], 'to': [0, 90]}
    ramps = {'west': ['none', None], 'east': ['both_ends', None]}
    assert small(ramps=ramps, sidewalk=True, avoidRamps=True, **way)['crossed'] == ['east']
    assert small(ramps={**ramps, 'east': [None, None]}, sidewalk=True, avoidRamps=True, **way)['over'] == {'unknown': 1}      # unknown before known to be missing
    assert small(ramps={'west': ['not_adequate', None], 'east': ['adequate', None]}, sidewalk=True, avoidRamps=True, **way)['crossed'] == ['east']
    assert small(ramps={'west': ['one_end', None], 'east': ['level', None]}, sidewalk=True, avoidRamps=True, **way)['over'] == {'level': 1}      # level with the street: no detour
    # where every way over is bad, the route still tells of it
    assert small(ramps={'west': ['none', None], 'east': ['none', None]}, sidewalk=True, avoidRamps=True, **way)['over'] == {'none': 1}

def test_a_side_without_a_sidewalk_is_not_mixed_up_with_the_other_side(small):
    way = {'from': [0, -90], 'to': [-90, 0]}
    assert small(ramps={}, sidewalk=True, kinds={'south': ['none', 'w']}, **way)['by'].get('none') is None
    r = small(ramps={}, sidewalk=True, kinds={'south': ['w', 'none'], 'west': ['none', 'w']}, **way)
    assert r['by'].get('none') is None and r['crossed']                                    # a crossing is worth it
    assert small(ramps={}, kinds={'south': ['steps', 'steps'], 'round': ['steps', 'steps']}, noSteps=True, **way)['by'] == pytest.approx({'w': 90})      # it starts at the nearest street without steps

def test_what_a_town_does_not_know_stays_unknown(visit):
    page = with_routes(ready(visit()))
    kinds = lambda sided: page.evaluate("""sided => {const of = Walk.kindsOf([['w0', 'none', ['none']], ['w1', 'a', ['<1.0']], ['w2', 'b', ['1.0-2.0']], ['unknown', 'unknown', ['?']]], p => p.v, sided);
        return [[null, null], ['none', null], ['none', 'none'], ['<1.0', '1.0-2.0'], ['<1.0', null], ['something new', null]].map(v => of({v}))}""", sided)
    assert kinds(False) == [[k, k] for k in ('unknown', 'unknown', 'none', 'b', 'a', 'unknown')]
    assert kinds(True) == [['unknown', 'unknown'], ['none', 'unknown'], ['none', 'none'], ['a', 'b'], ['a', 'unknown'], ['unknown', 'unknown']]

def street(i, *xy): return {'properties': {'id': i}, 'geometry': {'type': 'LineString', 'coordinates': [[23.7 + x / 87720, 38 + y / 110950] for x, y in xy]}}

def test_crossings_go_to_the_right_end_and_the_worse_record_counts():
    S = [street('a', (0, 0), (100, 0))]
    def cross(x, ramps, place='junction'): return {'properties': dict(kind='crossing', ramps=ramps, place=place, stretches=['a']), 'geometry': street('', (x, -5), (x, 5))['geometry']}
    def ramp(x, y, rating): return {'properties': dict(kind='ramp', rating=rating, stretches=['a']), 'geometry': street('', (x - 1, y), (x, y), (x + 1, y))['geometry']}
    assert build_walk.crossings(S, [cross(5, 'both_ends'), cross(95, 'none')]) == {'a': ['both_ends', 'none']}
    assert build_walk.crossings(S, [cross(5, 'both_ends'), cross(8, 'one_end')]) == {'a': ['one_end', None]}
    assert build_walk.crossings(S, [cross(50, 'both_ends'), cross(5, None), cross(5, 'both_ends', 'footbridge')]) == {}      # too far along, not recorded, another way over
    assert build_walk.crossings(S, [cross(5, None, 'pedestrian_street'), cross(95, 'none', 'pedestrian_street')]) == {'a': ['level', 'none']}      # level: the survey asks for no ramp
    assert build_walk.crossings(S, [cross(5, None, 'pedestrian_street'), cross(8, 'one_end')]) == {'a': ['one_end', None]}
    assert build_walk.crossings(S, [ramp(5, 4, 'adequate')]) == {}                                                       # nothing is known about the other side
    assert build_walk.crossings(S, [ramp(5, 4, 'adequate'), ramp(5, -4, 'adequate')]) == {'a': ['adequate', None]}
    assert build_walk.crossings(S, [ramp(95, 4, 'adequate'), ramp(95, -4, 'not_adequate')]) == {'a': [None, 'not_adequate']}

def together(F):
    """The largest group of stretches that join each other."""
    parent, groups = {}, defaultdict(list)
    def top(p):
        while parent.setdefault(p, p) != p: p = parent[p]
        return p
    for f in F:
        xy = [tuple(c) for c in f['geometry']['coordinates']]
        for a, b in zip(xy, xy[1:]): parent[top(a)] = top(b)
    for f in F: groups[top(tuple(f['geometry']['coordinates'][0]))].append(f)
    return max(groups.values(), key=len)

# the share of a town's measured length in the largest group that joins, as the page joins them. Footpaths do not count, and streets that link the measured ones only join them
JOINED = """async ([url, town, links]) => {const rows = town === 'athens' ? Walk.unpack((await (await fetch('athens-walk.json')).json()).streets, town) : Data.unpack(await (await fetch(url)).json());
  if (links) rows.push(...Data.unpack(await (await fetch(links)).json()).map(p => Object.assign(p, {link: true})));
  const net = Walk.network(rows, {}), up = {}, sum = {}, top = n => {while ((up[n] ??= n) !== n) n = up[n]; return n}; let all = 0;
  for (const e of net.edges) up[top(e.a)] = top(e.b);
  for (const e of net.edges) if (!e.p.link) {const m = e.at.at(-1); all += m; sum[top(e.a)] = (sum[top(e.a)] || 0) + m}
  return Math.max(...Object.values(sum)) / all}"""

def test_only_towns_with_known_sidewalks_and_joined_streets_have_routes(visit):
    page = with_routes(ready(visit())); files = town_files.files(ROOT / 'data'); joined = lambda name: page.evaluate(JOINED, [TOWNS[name]['file'] + '.json', name, TOWNS[name].get('links') and TOWNS[name]['links'] + '.json'])
    for name, t in TOWNS.items():
        if 'routes' in t['tools']: assert 'walk' in t['views'], f'{name} has only planned widths'
    assert {'athens', 'chania', 'larissa'} <= set(WITH)
    for name in WITH: assert joined(name) > .7, f'the streets of {name} do not join, so a route would fail'
    lacks = [n for n, t in files.items() if 'routes' in t.get('lacks', {})]; assert 'piraeus' in lacks and not set(lacks) & set(WITH)
    for name in lacks: assert joined(name) <= .7, f'the streets of {name} join now, so it can have routes'

def test_a_town_that_does_not_name_the_sides_still_tells_what_is_known(visit):
    page = ready(visit()); choose(page, 'larissa'); page.wait_for_function("document.querySelector('#ttl').textContent.includes('Larissa')")
    p = max((f['properties'] for f in together(rows('larissa')) if f['properties'].get('survey_sidewalk_narrower_m') and f['properties']['street_name']), key=lambda p: p['length_m'])
    xy = next(f['geometry']['coordinates'] for f in rows('larissa') if f['properties']['id'] == p['id'])
    page.goto('about:blank'); page.goto(f"{page.site}larissa?route={xy[0][1]},{xy[0][0]},{xy[-1][1]},{xy[-1][0]}&with=unknown"); page.wait_for_url('**/#larissa*'); page.locator('#wk-out').wait_for()
    assert 'Sidewalk, ' in page.inner_text('#wk-tab') and not page.problems

def test_the_file_for_athens_says_what_the_dataset_says(visit):
    page = with_routes(ready(visit()))
    got = {p['id']: p for p in page.evaluate("async () => Walk.unpack((await (await fetch('athens-walk.json')).json()).streets, 'athens')")}
    F = rows('athens'); assert len(got) == len(F)
    for f in F:
        p, g = f['properties'], got[f['properties']['id']]
        for k in ('district', 'street_name', 'survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m', 'left_side_is', 'right_side_is'): assert g.get(k) == p[k], (p['id'], k)
        assert (g['survey_pedestrian_street'], g['survey_steps']) == (bool(p['survey_pedestrian_street']), bool(p['survey_steps']))
        line = [[round(v, 6) for v in c] for c in g['xy']]
        assert line[0] == f['geometry']['coordinates'][0] and line[-1] == f['geometry']['coordinates'][-1] and all(c in line for c in f['geometry']['coordinates'])
    assert (ROOT / '_site/athens-walk.json').stat().st_size < 1_600_000      # a phone loads it once, packed to about a quarter

def test_routes_in_athens_are_the_shortest_and_the_choices_do_what_they_say(visit):
    F = rows('athens'); lines = build_walk.joined(F); links, ends = defaultdict(list), set()
    metres = lambda a, b: math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(38)), (a[1] - b[1]) * 110950)
    for xy in lines:
        ends |= {xy[0], xy[-1]}
        for p, q in zip(xy, xy[1:]): links[p].append((q, metres(p, q))); links[q].append((p, metres(p, q)))
    ends = sorted(ends)
    for i, p in enumerate(ends):
        for q in ends[i + 1:]:
            if q[0] - p[0] > .00002: break
            if metres(p, q) < 1: links[p].append((q, 0)); links[q].append((p, 0))
    def shortest(a, b):
        seen, heap = set(), [(0, a)]
        while heap:
            d, p = heapq.heappop(heap)
            if p == b: return d
            if p in seen: continue
            seen.add(p)
            for q, m in links[p]: heapq.heappush(heap, (d + m, q))
    trips = [(lines[i * 397 % len(lines)][0], lines[(i * 397 + 211) % len(lines)][0]) for i in range(40)]
    page = with_routes(ready(visit())); go = lambda **o: page.evaluate(ATHENS, [[*t, o] for t in trips])
    short, more, ramps, flat = go(), go(sidewalk=True), go(sidewalk=True, avoidRamps=True), go(sidewalk=True, noSteps=True)
    found = [i for i, r in enumerate(short) if r]; assert len(found) > 30
    for i in range(len(trips)):
        want = shortest(*trips[i]); assert (short[i] is None) == (want is None)
        if want: assert short[i]['m'] == pytest.approx(want, rel=.001, abs=2)
    bad = lambda R: sum(R[i]['over'].get(k, 0) for i in found for k in ('none', 'one_end')); bare = lambda R: sum(R[i]['by'].get(k, 0) for i in found for k in ('none', 'steps', 'unknown'))
    assert bad(ramps) < .6 * bad(more) and bare(more) < bare(short)
    assert sum(R[i]['over'].get('level', 0) for R in (short, more, ramps) for i in found) > 0
    assert all(more[i]['m'] >= short[i]['m'] - .01 for i in found) and not any('steps' in r['by'] for r in flat if r)

def take(page, box, name):
    """Types the name of a street. Where a station has the same name, as in Chalandri, the page asks which one is meant."""
    page.fill(box, name); page.press(box, 'Enter'); n = box.replace('#wk-', '')
    page.wait_for_function("n => document.querySelector(`#wk-ask-${n} button`) || (n === 'from' ? !document.getElementById('wk-clear').hidden : !document.getElementById('wk-out').hidden)", arg=n)
    if page.locator(f'#wk-ask-{n} button').count(): page.locator(f'#wk-ask-{n} button', has_text=TEXT['route.street']['en']).first.click()

def ask(page, a, b):
    page.click('#walk summary')
    for box, name in (('#wk-from', a), ('#wk-to', b)): take(page, box, name)
    page.locator('#wk-out').wait_for(); page.evaluate("document.querySelectorAll('#wk-opts, #wk-method, #wk-streets').forEach(e => e.open = true)")      # the choices, and how the routes are chosen

def test_every_level_crossing_of_athens_near_a_junction_is_known_to_the_routes():
    """The survey's legend asks for no ramp at a crossing level with the street or at a pedestrian street, so a missing record there is no gap."""
    access = rows('athens-access'); blank = [f for f in access if f['properties']['kind'] == 'crossing' and not f['properties']['ramps']]
    level = [f for f in blank if f['properties']['place'] == 'pedestrian_street']; assert len(level) > .9 * len(blank)
    states = lambda A: [v for x in build_walk.crossings(rows('athens'), A).values() for v in x]
    now, without = states(access), states([f for f in access if f not in level])
    assert now.count('level') > 1000 and 'level' not in without
    assert all(now.count(k) == without.count(k) for k in ('none', 'one_end', 'both_ends'))      # no crossing with a record changes

def test_a_visitor_avoids_crossings_without_ramps_across_athens(visit):
    page = ready(visit(360, 780, locale='el-GR')); choose(page, 'athens')
    page.wait_for_function("document.querySelector('#part').value === '1'")
    ask(page, 'Αχαρνών', 'Αναγνωστοπούλου')                                                # from one municipal district to another
    before = page.inner_text('#wk-tab'); page.click('#wk-ramps'); page.click('#wk-steps')
    assert page.inner_text('#wk-tab') != before and 'Με τις επιλογές σας' in page.inner_text('#wk-tab')
    note = page.inner_text('#wk-note'); out = page.inner_text('#wk-out')
    assert 'Μπορεί να λείπουν άλλα' in note and 'Χωρίς στοιχεία για ράμπες' in note and 'δεν σημαίνει ότι μια διαδρομή είναι ασφαλής' in out and 'πλευρά' in page.inner_text('#wk-list')
    assert english(page) <= {'Walkable', 'Athens'} and page.evaluate('document.documentElement.scrollWidth') <= 360 and '..' not in out
    page.click('#lang'); assert 'Missing a ramp at one or both ends' in page.inner_text('#wk-note')
    street = page.locator('#wk-list button').first; name = street_of(street); street.click()      # a street in a part that is not open
    page.wait_for_function('name => document.querySelector("#card h3")?.textContent === name', arg=name)
    assert page.locator('#wk-out').is_visible() and not page.problems

def test_steps_can_be_left_out_only_where_the_data_marks_them(visit):
    page = ready(visit()); choose(page, 'chania'); page.wait_for_function("document.querySelector('#ttl').textContent.includes('Chania')")
    ask(page, 'Μπότσαρη Μάρκου', 'Μαργουνίου')
    assert page.locator('#wk-steps').is_visible() and 'does not mark steps' not in page.inner_text('#wk-note')          # OpenStreetMap has some there
    assert page.inner_text('#wk-ramps') == 'Avoid ramps rated not adequate'
    choose(page, 'elefsina'); page.wait_for_function("document.querySelector('#ttl').textContent.includes('Elefsina')"); page.wait_for_function("document.querySelector('#wk-names option')")
    assert not any('steps' in (f['properties'].get('road_class'), f['properties'].get('kind')) for f in rows('elefsina') + rows('footpaths/elefsina'))
    page.fill('#wk-from', 'Ελευθερίου Βενιζέλου'); page.press('#wk-from', 'Enter'); page.fill('#wk-to', 'Ηρώων Πολυτεχνείου'); page.press('#wk-to', 'Enter'); page.locator('#wk-out').wait_for()
    assert 'does not mark steps' in page.inner_text('#wk-note') and page.locator('#wk-steps').is_hidden() and not page.problems

@pytest.mark.parametrize('name', WITH)
def test_every_town_with_routes_finds_one(visit, name):
    page = ready(visit()); choose(page, name); page.wait_for_function("n => document.querySelector(`#a-${n}`).getAttribute('aria-selected') === 'true' || location.hash.startsWith('#' + n)", arg=name)
    streets = defaultdict(float)
    F, names = rows(TOWNS[name]['file']), json.loads((ROOT / f"data/{TOWNS[name]['names']}.json").read_text(encoding='utf8')) if 'names' in TOWNS[name] else {}
    for f in F if 'links' in TOWNS[name] else together(F): streets[f['properties'].get('street_name') or names.get(f['properties']['id']) or ''] += f['properties']['length_m']
    a, b = sorted((n for n in streets if n), key=lambda n: -streets[n])[:2]
    ask(page, a, b)
    text = page.inner_text('#walk')
    assert page.locator('#wk-tab tr').count() > 2 and 'does not say that a route is safe' in text and '{' not in text
    assert page.locator('#wk-dashed').is_visible() and 'come from OpenStreetMap' in text and page.locator('#wk-ramps').is_visible() == ('access' in TOWNS[name]) and not page.problems

def test_a_town_whose_streets_do_not_load_says_so(visit):
    page = ready(visit(block='athens-walk.json')); choose(page, 'athens'); page.wait_for_function("location.hash.startsWith('#athens')")
    page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-msg')?.textContent.includes('not')")
    assert page.locator('#wk-out').is_hidden()

PATHS = {name: rows(f'footpaths/{name}') for name in WITH}

@pytest.mark.parametrize('name', WITH)
def test_footpaths_join_the_streets_have_a_source_and_say_nothing_about_widths(name):
    F = PATHS[name]; assert F and len({f['properties']['id'] for f in F}) == len(F)
    S = {f['properties']['id']: [tuple(c) for c in f['geometry']['coordinates']] for f in rows(TOWNS[name]['file'])}; ways = {str(f['properties'].get('osm_way')) for f in rows(TOWNS[name]['file'])}
    reached = {c for xy in S.values() for c in xy}; to_m = build_walk.to_metres
    for f in F:
        p, xy = f['properties'], f['geometry']['coordinates']
        assert re.fullmatch(r'way/\d+', p['id']) and p['id'][4:] not in ways and p['source'] == 'osm' and re.fullmatch(r'\d{4}-\d\d-\d\d', p['date']) and p['settlement'] == name
        assert p['kind'] in ('path', 'steps', 'pedestrian') and not [k for k in p if re.search('width|sidewalk|need|wheelchair', k)]
        for i, k in p['joins'] or []:                                                       # it meets that very stretch
            assert LineString([to_m(*c) for c in S[i]]).distance(Point(to_m(*xy[k]))) < .3; reached.add(tuple(xy[k]))
    left = list(F)
    while more := [f for f in left if reached & {tuple(c) for c in f['geometry']['coordinates']}]:
        left = [f for f in left if f not in more]; reached |= {tuple(c) for f in more for c in f['geometry']['coordinates']}
    assert not left

def test_a_footpath_that_meets_the_middle_of_a_street_is_joined_there(visit):
    page = with_routes(ready(visit()))
    r = page.evaluate("""() => {const at = (x, y) => [23.7 + x / 87720, 38 + y / 110950], street = {id: 's', xy: [at(0, 0), at(100, 0)]};
        const path = {id: 'p', footpath: true, kind: 'path', joins: [['s', 0], ['s', 2]], xy: [at(60, 0), at(60, 50), at(20, 0)]};
        return [null, {}].map(ramps => {const net = Walk.network([street, path], {ramps}), r = Walk.find(net, Walk.snap(net, at(0, 0)), Walk.snap(net, at(60, 50)), {});
            return [Math.round(r.m), r.legs.map(l => l.kind), street.xy.length]})}""")
    assert r == [[84, ['unknown', 'path'], 2]] * 2       # 20 m of street, then the diagonal of 40 and 50 m; the street itself is not changed

def test_footpaths_make_no_route_in_athens_longer(visit):
    page = with_routes(ready(visit())); F = rows('athens'); at = [f['geometry']['coordinates'][0] for f in F]
    trips = [(at[i * 397 % len(at)], at[(i * 397 + 211) % len(at)]) for i in range(40)]
    got = page.evaluate("""async trips => {const get = async f => (await fetch(f)).json(), w = await get('athens-walk.json'), streets = Walk.unpack(w.streets, 'athens');
        const paths = Data.unpack(await get('athens-paths.json')).map(p => Object.assign(p, {footpath: true}));
        const nets = [streets, [...streets, ...paths]].map(s => Walk.network(s, {ramps: w.crossings, kinds: Walk.kindsOf([], () => [null, null], true)}));
        return trips.map(([a, b]) => nets.map(n => {const r = Walk.find(n, ...[a, b].map(c => Walk.snap(n, c)), {}); return r && [r.m, r.by.path || 0]}))}""", trips)
    both = [(a, b) for a, b in got if a]
    assert len(both) > 30 and all(b and b[0] <= a[0] + .1 for a, b in both) and any(b[1] > 50 for _, b in both)

def test_many_footpaths_are_drawn_only_from_near_by(visit):
    page = ready(visit()); drawn = page.locator('.wk-osm')
    def zoom(way, n):
        for _ in range(8):
            if drawn.count() == n: return
            page.click(f'.leaflet-control-zoom-{way}'); page.wait_for_timeout(400)
        assert drawn.count() == n
    choose(page, 'thessaloniki'); page.wait_for_function("document.querySelector('#ttl').textContent.includes('Thessaloniki')"); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    assert len(PATHS['thessaloniki']) > 300 and 'zoom in' in page.text_content('#wk-dashed')
    zoom('in', 1); zoom('out', 0); zoom('in', 1)                                             # one line for all of them
    choose(page, 'elefsina'); page.wait_for_function("document.querySelector('#ttl').textContent.includes('Elefsina')"); page.wait_for_function('n => document.querySelectorAll(".wk-osm").length === n', arg=len(PATHS['elefsina']))
    assert 'zoom in' not in page.inner_text('#wk-dashed') and not page.problems

def test_a_name_counts_when_enter_brings_no_change(visit):
    """The engine of iPhones keeps Enter for itself while it offers names from the list, so no change is reported. The name still counts, once, and leaving the field later moves nothing."""
    page = ready(visit(390, 844), False); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    page.evaluate("document.addEventListener('change', e => e.isTrusted && e.stopPropagation(), true)")
    for box, name in (('#wk-from', 'Ergatikis Estias'), ('#wk-to', 'Plastira')): page.click(box); page.keyboard.type(name); page.press(box, 'Enter'); page.wait_for_function("b => document.querySelector(b).value.includes(' ')", arg=box)
    page.locator('#wk-tab tr').first.wait_for(); before = page.inner_text('#wk-tab'); assert page.locator('.wk-mark').count() == 2
    page.evaluate("document.querySelector('#wk-to').dispatchEvent(new Event('change'))"); painted(page); assert page.inner_text('#wk-tab') == before and not page.problems
