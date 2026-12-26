"""Walking routes in the towns whose sidewalks are known today: crossings and ramps, sides of a street, and what is said about gaps."""
import heapq, json, math
from collections import defaultdict
from pathlib import Path
import pytest
import build_walk, town_files
from conftest import choose
from test_map import english, ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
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
    page = ready(visit())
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
    # where every way over is bad, the route still tells of it
    assert small(ramps={'west': ['none', None], 'east': ['none', None]}, sidewalk=True, avoidRamps=True, **way)['over'] == {'none': 1}

def test_a_side_without_a_sidewalk_is_not_mixed_up_with_the_other_side(small):
    way = {'from': [0, -90], 'to': [-90, 0]}
    assert small(ramps={}, sidewalk=True, kinds={'south': ['none', 'w']}, **way)['by'].get('none') is None
    r = small(ramps={}, sidewalk=True, kinds={'south': ['w', 'none'], 'west': ['none', 'w']}, **way)
    assert r['by'].get('none') is None and r['crossed']                                    # a crossing is worth it
    assert small(ramps={}, kinds={'south': ['steps', 'steps'], 'round': ['steps', 'steps']}, noSteps=True, **way)['by'] == pytest.approx({'w': 90})      # it starts at the nearest street without steps

def test_what_a_town_does_not_know_stays_unknown(visit):
    page = ready(visit())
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

def test_only_towns_with_known_sidewalks_and_joined_streets_have_routes():
    for name, t in TOWNS.items():
        if 'routes' in t['tools']: assert 'walk' in t['views'], f'{name} has only planned widths'
    assert {'athens', 'chania'} <= set(WITH) and not {'lamia', 'piraeus'} & set(WITH)
    for name in WITH:
        F = rows(TOWNS[name]['file']); assert len(together(F)) > .7 * len(F), f'the streets of {name} do not join, so a route would fail'

def test_the_file_for_athens_says_what_the_dataset_says(visit):
    page = ready(visit())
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
    page = ready(visit()); go = lambda **o: page.evaluate(ATHENS, [[*t, o] for t in trips])
    short, more, ramps, flat = go(), go(sidewalk=True), go(sidewalk=True, avoidRamps=True), go(sidewalk=True, noSteps=True)
    found = [i for i, r in enumerate(short) if r]; assert len(found) > 30
    for i in range(len(trips)):
        want = shortest(*trips[i]); assert (short[i] is None) == (want is None)
        if want: assert short[i]['m'] == pytest.approx(want, rel=.001, abs=2)
    bad = lambda R: sum(R[i]['over'].get(k, 0) for i in found for k in ('none', 'one_end')); bare = lambda R: sum(R[i]['by'].get(k, 0) for i in found for k in ('none', 'steps', 'unknown'))
    assert bad(ramps) < .6 * bad(more) and bare(more) < bare(short)
    assert all(more[i]['m'] >= short[i]['m'] - .01 for i in found) and not any('steps' in r['by'] for r in flat if r)

def ask(page, a, b):
    page.click('#walk summary')
    for box, name in (('#wk-from', a), ('#wk-to', b)): page.fill(box, name); page.press(box, 'Enter')
    page.locator('#wk-out').wait_for()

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
    street = page.locator('#wk-list button').first; name = street.locator('b').inner_text(); street.click()      # a street in a part that is not open
    page.wait_for_function('name => document.querySelector("#card h3").textContent === name', arg=name)
    assert page.locator('#wk-out').is_visible() and not page.problems

def test_chania_says_that_steps_are_not_marked(visit):
    page = ready(visit()); choose(page, 'chania'); page.wait_for_function("document.querySelector('#ttl').textContent.includes('Chania')")
    ask(page, 'Μπότσαρη Μάρκου', 'Μαργουνίου')
    assert 'does not mark steps' in page.inner_text('#wk-note') and page.locator('#wk-steps').is_hidden()
    assert page.inner_text('#wk-ramps') == 'Avoid ramps rated not adequate' and not page.problems

@pytest.mark.parametrize('name', WITH)
def test_every_town_with_routes_finds_one(visit, name):
    page = ready(visit()); choose(page, name); page.wait_for_function("n => document.querySelector(`#a-${n}`).getAttribute('aria-selected') === 'true' || location.hash.startsWith('#' + n)", arg=name)
    streets = defaultdict(float)
    for f in together(rows(TOWNS[name]['file'])): streets[f['properties']['street_name'] or ''] += f['properties']['length_m']
    a, b = sorted((n for n in streets if n), key=lambda n: -streets[n])[:2]
    ask(page, a, b)
    text = page.inner_text('#walk')
    assert page.locator('#wk-tab tr').count() > 2 and 'does not say that a route is safe' in text and '{' not in text
    assert page.locator('#wk-dashed').is_hidden() and page.locator('#wk-ramps').is_visible() == ('access' in TOWNS[name]) and not page.problems

def test_a_town_whose_streets_do_not_load_says_so(visit):
    page = ready(visit(block='athens-walk.json')); choose(page, 'athens'); page.wait_for_function("location.hash.startsWith('#athens')")
    page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-msg').textContent.includes('not')")
    assert page.locator('#wk-out').is_hidden()
