"""Following a route on a phone. The walks are simulated, with positions that drift as a phone's do. They show what the page does with such positions, not how good a real phone is on a real street."""
import re
from pathlib import Path
import pytest
import town_files
from conftest import with_routes
from test_access import check
from test_map import english, ready
from test_offline import host, keep, phone      # noqa: F401, fixtures
from walker import NEXT, PHONE, beside, steps, walk
from figures import put

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
says = lambda key, lang='en', **v: put(TEXT[f'follow.{key}'][lang], lang, v).replace('..', '.')
starts = lambda key, lang='en': TEXT[f'follow.{key}'][lang].split('{')[0]
PLAN = """([legs, crossed, o]) => { const c = ([x, y]) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950], scale = Walk.network([{ id: 1, xy: [c([0, 0]), c([1, 0])] }]).scale; let n = 0;
  const route = { crossed, legs: legs.map(l => ({ side: 0, back: false, kind: 'x', ...l, xy: l.xy.map(c), m: l.xy.slice(1).reduce((s, b, i) => s + Math.hypot(b[0] - l.xy[i][0], b[1] - l.xy[i][1]), 0), p: { id: n++, street_name: l.name, ...l.p } })) };
  const sides = p => legs[p.id].sides || [null, null], way = Follow.plan(route, scale, { sides, middle: (p, i) => legs[p.id].middle === i, ...o });
  const track = o.track && Follow.tracker(way, !!o.loop), k = c([0, 0]);
  return { events: way.events.map(e => ({ s: Math.round(e.s), turn: e.turn, street: e.street && e.section.name, walk: e.walk, ramp: e.ramp || null, steps: !!e.steps, then: e.then || null, on: e.section.kind, sides: [e.section.left, e.section.right] })), m: way.m,
    states: o.track?.map(([x, y, wrong = 8]) => { const p = c([x, y]), g = track([p[0] * scale[0], p[1] * scale[1]], wrong); return [g.state, Math.round(g.s)]; }) }; }"""

def enter(page, address, start, end=None, round_walk=False):
    """The page on a phone that walks, with a route that is ready to be followed."""
    page.add_init_script(PHONE); page.goto('about:blank'); page.goto(address); ready(page, False)
    page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    if round_walk: page.click('#wk-round')
    for i, v in (('#wk-from', start), ('#wk-to', end)):
        if v: page.fill(i, v); page.press(i, 'Enter')
    page.locator('#wk-go').wait_for()
    page.wait_for_function("performance.getEntriesByType('resource').some(e => e.name.endsWith('/landmarks.json'))"); return page      # the names for the fields may come after the route, and belong to typing it

def stand(points): return points + points[-1:] * 3      # who arrives stands there for a few seconds

def go(page):
    page.click('#wk-go'); page.locator('#follow').wait_for(); return page.evaluate('Follow.shown()')

@pytest.fixture
def plan(visit):
    page = with_routes(ready(visit(), False)); page.add_script_tag(url=page.site + 'follow.js')
    return lambda legs, crossed=(), **o: page.evaluate(PLAN, [legs, list(crossed), o])

# ---- what the route says

WIDE, THIN = '1.5-2.1', '<1.0'
def test_turns_and_changes_come_from_the_direction_of_the_walk(plan):
    got = plan([{'name': 'A', 'xy': [[0, 0], [100, 0]], 'sides': [WIDE, WIDE]}, {'name': 'A', 'xy': [[100, 0], [200, 0]], 'sides': [WIDE, 'none']},
                {'name': 'B', 'xy': [[200, 0], [200, 100]], 'sides': [THIN, WIDE]}, {'name': 'C', 'xy': [[200, 100], [300, 100]], 'sides': [THIN, WIDE], 'back': True}])['events']
    assert [(e['s'], e['turn'], e['street'] or None) for e in got] == [(100, None, None), (200, 'left', 'B'), (300, 'right', 'C')]
    assert got[0]['walk'] == ['ends_right'] and got[1]['sides'] == [THIN, WIDE]
    assert got[2]['sides'] == [WIDE, THIN]      # drawn the other way, so its left is the walker's right

def test_unknown_is_never_called_missing_narrower_or_wider(plan):
    street = lambda *sides: plan([{'name': 'A', 'xy': [[i * 100, 0], [i * 100 + 100, 0]], 'sides': s} for i, s in enumerate(sides)])['events']
    assert [e['walk'] for e in street([WIDE, WIDE], [None, None], [WIDE, WIDE])] == [['unknown'], ['sides']]
    assert [e['walk'] for e in street([None, WIDE], ['none', WIDE], ['none', 'none'])] == [['bare_left'], ['none']]      # what was unknown does not end
    assert [e['walk'] for e in street([None, None], [THIN, THIN])] == [['sides']]
    assert [e['walk'] for e in street([WIDE, WIDE], [WIDE, THIN], [WIDE, '>2.0'])] == [['narrow_right'], ['wide_right']]
    assert street(['1.5-2.1', WIDE], ['2.1-3.0', '>3.0']) == []      # both are at least 1.5 m: no word needed

def test_the_widths_from_before_the_works_are_not_read_out(plan):
    legs = [{'name': 'A', 'xy': [[i * 100, 0], [i * 100 + 100, 0]], 'sides': s} for i, s in enumerate([[WIDE, WIDE], ['none', THIN], ['none', 'none']])]
    legs[1] |= {'kind': 'rebuilt', 'p': {'rebuilt': 1}}; got = plan(legs)['events']
    assert [(e['walk'], e['on'], e['sides']) for e in got] == [(['rebuilt'], 'rebuilt', [None, None]), (['none'], None, ['none', 'none'])]
    legs[1]['kind'] = 'unknown'; assert plan(legs)['events'][0]['walk'] == ['unknown']      # nobody says on which part they were

def test_the_middle_of_a_divided_road_is_no_unknown_sidewalk(plan):
    legs = [{'name': 'A', 'xy': [[0, 0], [100, 0]], 'sides': [WIDE, WIDE]}, {'name': 'A', 'xy': [[100, 0], [200, 0]], 'sides': [None, WIDE], 'middle': 0}]
    assert plan(legs)['events'] == []
    del legs[1]['middle']; assert plan(legs)['events'][0]['sides'] == [None, WIDE] and plan(legs)['events'][0]['walk'] == ['sides']

def test_widths_without_a_side_are_not_given_one(plan):
    both = {'survey_sidewalk_narrower_m': .8, 'survey_sidewalk_wider_m': 2}
    got = plan([{'name': 'A', 'xy': [[0, 0], [100, 0]], 'sides': [WIDE, WIDE]}, {'name': 'A', 'xy': [[100, 0], [200, 0]], 'sides': [THIN, WIDE], 'p': both, 'back': True}])['events']
    assert got[0]['walk'] == ['pair'] and got[0]['sides'] == [THIN, WIDE]

def test_junctions_close_together_are_one_turn_and_crossings_without_ramps_are_named_when_they_matter(plan):
    legs = [{'name': 'A', 'xy': [[0, 0], [100, 0]]}, {'name': None, 'xy': [[100, 0], [106, 4]]}, {'name': 'B', 'xy': [[106, 4], [106, 100]]}, {'name': 'B', 'xy': [[106, 100], [106, 200]]}]
    crossed = [{'state': 'none', 'leg': 3}, {'state': 'both_ends', 'leg': 1}, {'state': 'unknown', 'leg': 2}]
    assert [(e['turn'], e['street'], e['ramp']) for e in plan(legs, crossed)['events']] == [('left', 'B', None)]
    assert [(e['turn'], e['ramp']) for e in plan(legs, crossed, crossings=True)['events']] == [('left', None), (None, 'none')]

def test_a_street_that_goes_on_further_along_is_two_turns_and_not_straight_on(plan):
    turns = lambda *more: [(e['s'], e['turn'], e['then']) for e in plan([{'name': 'A', 'xy': [[0, 0], [100, 0]]}, *more])['events']]
    assert turns({'name': 'C', 'xy': [[100, 0], [100, 9]]}, {'name': 'A', 'xy': [[100, 9], [200, 9]]}) == [(100, 'left', 'right')]
    assert turns({'name': 'C', 'xy': [[100, 0], [100, -9]]}, {'name': 'B', 'xy': [[100, -9], [0, -9]]}) == [(100, 'right', 'right')]
    # further apart they are two places, also with a third junction between them that would tie them together
    assert turns({'name': 'C', 'xy': [[100, 0], [100, 10]]}, {'name': 'C', 'xy': [[100, 10], [100, 20]]}, {'name': 'A', 'xy': [[100, 20], [200, 20]]}) == [(100, 'left', None), (120, 'right', None)]
    assert turns({'name': 'C', 'xy': [[100, 0], [100, 2]]}, {'name': 'A', 'xy': [[100, 2], [200, 2]]}) == []      # a line that is drawn 2 m beside itself

def test_steps_between_two_junctions_are_an_event_however_short(plan):
    on = lambda *more: [(e['s'], e['steps'], e['on'] or None) for e in plan([{'name': 'A', 'xy': [[0, 0], [100, 0]]}, *more])['events']]
    stairs = {'name': None, 'kind': 'steps', 'xy': [[100, 0], [104, 0]]}
    assert on(stairs, {'name': 'A', 'xy': [[104, 0], [200, 0]]}) == [(100, True, None)]
    assert on(stairs, {'name': 'B', 'xy': [[104, 0], [104, 100]]}) == [(100, True, None)]
    assert on({**stairs, 'xy': [[100, 0], [150, 0]]}, {'name': 'A', 'xy': [[150, 0], [200, 0]]}) == [(100, True, 'steps'), (150, False, None)]
    walks = [e['walk'] for e in plan([{'name': 'A', 'xy': [[0, 0], [100, 0]]}, {**stairs, 'xy': [[100, 0], [120, 0]]}, {'name': 'A', 'xy': [[120, 0], [125, 0]]}, {**stairs, 'xy': [[125, 0], [128, 0]]}, {'name': 'A', 'xy': [[128, 0], [200, 0]]}])['events']]
    assert walks == [['steps'], None]      # after a landing come more steps, so they do not "end" there

@pytest.fixture
def guided(visit):
    """A page whose guide was started once. given is what the routes hand to it."""
    page = enter(visit(390, 844), visit().site + '#agios-nikolaos', 'Εργατικής Εστίας', 'Πλαστήρα'); go(page); page.click('#fo-stop')
    page.evaluate('() => { const was = Follow.start; Follow.start = o => { self.given ||= o; return was(o); }; }'); go(page); page.click('#fo-stop'); return page

def test_every_flight_of_steps_on_real_routes_is_an_event(guided):
    got = guided.evaluate("""() => { const { net, sides, middle } = given, E = net.edges.filter(e => !e.p.link), missed = []; let stairs = 0;
        for (let i = 0; i < 300; i++) {
          const [a, b] = [E[i * 37 % E.length], E[i * 101 % E.length]], route = a !== b && a.group === b.group && Walk.find(net, { e: a, t: a.m / 2 }, { e: b, t: b.m / 2 });
          if (!route) continue;
          const way = Follow.plan(route, net.scale, { sides, middle }), flights = way.sections.filter(x => x.kind === 'steps');
          for (const [k, x] of flights.entries()) {
            if (!x.from || (k && x.from - flights[k - 1].to < 12)) continue; // where the walk begins, or a landing between two flights
            stairs++;
            if (!way.events.some(e => e.steps && e.s <= x.from + 0.1 && x.from - e.s < 40)) missed.push([a.p.id, b.p.id, x.from]);
          }
        }
        return { stairs, missed }; }""")
    assert got['stairs'] > 100 and got['missed'] == [] and not guided.problems

def test_every_turn_of_real_routes_is_said_and_to_the_right_side(guided):
    got = guided.evaluate("""() => { const { net, sides, middle } = given, E = net.edges.filter(e => !e.p.link), wrong = []; let turns = 0;
        const at = (w, s) => { const i = Math.max(1, w.at.findIndex(v => v >= s)), t = Math.max(0, Math.min(1, (s - w.at[i - 1]) / (w.at[i] - w.at[i - 1]))); return [0, 1].map(k => w.line[i - 1][k] + t * (w.line[i][k] - w.line[i - 1][k])); };
        const bend = (w, s, m) => { const [a, b, c] = [at(w, s - m), at(w, s), at(w, s + m)], u = [b[0] - a[0], b[1] - a[1]], v = [c[0] - b[0], c[1] - b[1]]; return Math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]) * 180 / Math.PI; };
        for (let i = 0; i < 300; i++) {
          const [a, b] = [E[i * 37 % E.length], E[i * 101 % E.length]], route = a !== b && a.group === b.group && Walk.find(net, { e: a, t: a.m / 2 }, { e: b, t: b.m / 2 });
          if (!route) continue;
          const way = Follow.plan(route, net.scale, { sides, middle }); let s = 0;
          for (const l of route.legs.slice(0, -1)) {
            s += l.m; if (s < 30 || s > way.m - 30) continue;
            const near = bend(way, s, 8), far = bend(way, s, 25); if (Math.abs(near) < 70 || Math.abs(far) < 70 || near * far < 0) continue; // a turn however one looks at it
            turns++; const side = near > 0 ? 'left' : 'right';
            if (!way.events.some(e => e.s <= s + 0.5 && e.to >= s - 0.5 && [e.turn, e.then].some(t => t === side || t === 'back'))) wrong.push([a.p.id, b.p.id, Math.round(s), Math.round(near)]);
          }
        }
        return { turns, wrong }; }""")
    assert got['turns'] > 500 and got['wrong'] == [] and not guided.problems

def test_steps_are_said_in_words(guided):
    def said(*legs):
        guided.evaluate("""legs => { const k = given.net.scale, c = ([x, y]) => [25.71 + x / k[0], 35.19 + y / k[1]];
            const route = { crossed: [], legs: legs.map(([name, kind, a, b]) => ({ p: { street_name: name }, kind, side: 0, back: false, m: Math.hypot(b[0] - a[0], b[1] - a[1]), xy: [c(a), c(b)] })) };
            self.at = (x, y) => { const [lon, lat] = c([x, y]); phone.at(lat, lon, 8); }; self.guide = Follow.start({ ...given, route, loop: false, sides: () => [null, null], middle: () => false, done() {} }); }""", legs)
        guided.evaluate('at(50, 0)'); near = guided.evaluate(NEXT); guided.evaluate('([x, y]) => { at(80, 0); at(100, 0); [1, 2, 3].forEach(() => at(x, y)); }', legs[-1][3]); end = guided.evaluate(NEXT); guided.evaluate('guide.stop()')
        return near['what'], end['there']
    near, end = said(['A', 'x', [0, 0], [100, 0]], [None, 'steps', [100, 0], [104, 0]], ['B', 'x', [104, 0], [104, 100]]); assert 'turn left, B' in near and says('steps') in near and end == says('end_note')
    near, end = said([None, 'path', [0, 0], [100, 0]], [None, 'steps', [100, 0], [100, 40]])      # from a footpath onto steps, neither with a name
    assert f"turn left, {says('walk.steps')}" in near and says('steps') not in near and end == f"{says('end_steps')} {says('end_note')}"
    near, _ = said(['A', 'x', [0, 0], [100, 0]], [None, 'x', [100, 0], [100, 9]], ['B', 'x', [100, 9], [200, 9]]); assert f"{says('twice.left_right')}, B" in near and not guided.problems

# ---- where the walker is

LINE = [{'name': 'A', 'xy': [[0, 0], [300, 0]]}, {'name': 'B', 'xy': [[300, 0], [300, 200]]}]
def track(plan, points, legs=LINE, **o): return plan(legs, track=points, **o)['states']

def test_one_wrong_position_is_no_wrong_turn_and_three_are(plan):
    states = track(plan, [[0, 0], [20, 5], [40, 80], [60, -5], [80, 50], [90, 60], [100, 70], [110, 70], [120, 5]])
    assert [s for s, _ in states] == ['on', 'on', 'on', 'on', 'on', 'on', 'off', 'off', 'on'] and states[2][1] == 20 and states[-1][1] == 120

def test_a_vague_position_moves_nobody(plan):
    assert track(plan, [[0, 0], [50, 0], [250, 0, 120], [60, 0]]) == [['on', 0], ['on', 50], ['vague', 50], ['on', 60]]

def test_going_back_is_noticed_and_turning_round_again_too(plan):
    states = [s for s, _ in track(plan, [[x, 0] for x in (0, 60, 120, 110, 95, 80, 60, 40, 50, 60, 80)])]
    assert states[:7] == ['on'] * 7 and states[7:9] == ['back'] * 2 and states[-1] == 'on'      # after three positions, as for somebody off the route

def test_the_walk_ends_at_the_end_and_a_round_walk_not_at_its_start(plan):
    arrives = [[0, 0], [300, 0], [300, 120], [301, 180], [300, 190], [300, 195]]
    assert track(plan, arrives)[-1] == ['end', 500] and track(plan, arrives[:4])[-1][0] == track(plan, arrives[:5])[-1][0] == 'on'      # one position never ends it, because nothing brings the guide back
    square = [{'name': n, 'xy': xy} for n, xy in (('A', [[0, 0], [200, 0]]), ('B', [[200, 0], [200, 200]]), ('C', [[200, 200], [0, 200]]), ('D', [[0, 200], [0, 0]]))]
    states = track(plan, [[3, 2], [100, 0], [200, 100], [100, 200], [0, 100], [2, 15], [1, 8], [0, 3]], square, loop=True)
    assert [s for s, _ in states] == ['on'] * 7 + ['end'] and [s for _, s in states][1:5] == [100, 300, 500, 700]

def test_a_place_near_the_end_that_the_route_passes_first_does_not_end_it(plan):
    hook = [{'name': 'A', 'xy': [[0, 0], [200, 0]]}, {'name': 'B', 'xy': [[200, 0], [200, 100]]}, {'name': 'C', 'xy': [[200, 100], [100, 100]]}, {'name': 'D', 'xy': [[100, 100], [100, 15]]}]
    assert {s for s, _ in track(plan, [[x, 0] for x in range(0, 200, 5)], hook)} == {'on'}

def test_a_phone_that_is_more_wrong_than_it_says_turns_nobody_round(plan):
    import random
    street = [{'name': 'A', 'xy': [[0, 0], [1500, 0]]}]; seen = []
    for seed in range(12):
        r = random.Random(seed); e = n = 0; points = []
        for x in range(0, 1400, 4): e, n = (.89 * v + r.gauss(0, 24 * .46) for v in (e, n)); points.append([x + e, n, 8])      # about 24 m wrong, and it says 8
        seen += [s for s, _ in track(plan, points, street)]
    assert seen.count('back') < .03 * len(seen) and 'end' not in seen and seen.count('vague') > .2 * len(seen)      # it says that it does not know instead
    calm = [[x, 6 if x % 8 else -4, 8] for x in range(0, 1400, 4)]; assert {s for s, _ in track(plan, calm, street)} == {'on'}

# ---- the page

@pytest.mark.parametrize('town, start, end, locale', [('athens-1', 'Ακαδημίας', 'Ερμού', 'en-GB'), ('agios-nikolaos', 'Εργατικής Εστίας', 'Πλαστήρα', 'el-GR'), ('larissa', 'Farsalon', 'Filadelfeias', 'en-GB')])
def test_a_walk_is_guided_from_start_to_end(visit, town, start, end, locale):
    page = visit(390, 844, locale=locale); lang = locale[:2]
    enter(page, f'{page.site}#{town}', start, end); asked = []; page.on('request', lambda r: asked.append(r.url + (r.post_data or '')))
    assert page.evaluate('phone.asked') == 0      # not before the press
    way = go(page); assert page.evaluate('[phone.asked, phone.on.size]') == [1, 1] and page.inner_text('#fo-what') == says('looking', lang) and page.locator('#card, #wk-sum').first.is_hidden()
    before, address = page.evaluate('JSON.stringify(localStorage)'), page.url; said = walk(page, stand(steps(way['line'], 8)), 9, noise=6)
    seen = [s['what'] for s in said]; assert seen[-1] == says('end', lang) and page.evaluate('phone.on.size') == 0      # it ends by itself, and asks for no position any more
    assert not any(TEXT['follow.off'][lang].split('}')[1] in s or s == says('back', lang) or 'undefined' in s for s in seen)
    turns = [e for e in way['events'] if e['turn'] in ('left', 'right')]; heard = ' | '.join(s['say'] for s in said)
    for t in {e['turn'] for e in turns}: assert says(f'turn.{t}', lang) in heard
    assert not [u for u in asked if not re.search(r'/(follow|finds)\.js$', u)], asked      # nothing is sent, and nothing fetched that depends on the way
    assert page.evaluate('JSON.stringify(localStorage)') == before and page.url == address and page.evaluate('[...told]') == [] and not page.problems
    assert lang == 'en' or not english(page)
    page.click('#fo-stop'); assert page.locator('#follow').count() == 0 and page.locator('#wk-go').is_visible() and page.evaluate('document.activeElement.id') == 'wk-go'

def test_each_change_is_said_ahead_and_at_the_place(visit):
    page = enter(visit(390, 844), visit().site + '#athens-1', 'Ακαδημίας', 'Ερμού'); way = go(page); points = steps(way['line'], 5); said = walk(page, points)
    for e in way['events']:
        if not e['turn'] or e['s'] < 80: continue
        near = [s['what'] for i, s in enumerate(said) if e['s'] - 18 < i * 5 < e['s'] and s['what'].startswith('About here')]
        assert any(f"turn {e['turn']}" in w for w in near), (e['s'], near)
    first = next(e for e in way['events'] if e['turn'] and e['s'] > 80); at = int((first['s'] - 50) // 5)
    assert f"turn {first['turn']}" in said[at]['say'] and re.match(r'In about [4-6]0\sm: ', said[at]['what'])

def test_a_wrong_turn_a_new_route_and_a_lost_position(visit):
    page = enter(visit(390, 844), visit().site + '#athens-1', 'Ακαδημίας', 'Ερμού'); page.clock.install(); way = go(page); points = steps(way['line'], 8)
    walk(page, points[:42]); assert page.locator('#fo-again').is_hidden()
    lost = walk(page, [beside(points[42], n * 8, -n * 2) for n in range(1, 12)]); assert 'away from the route' in lost[-1]['what'] and 'away from the route' in lost[-1]['say'] and page.locator('.fo-to').count() == 1
    address, start = page.url, page.input_value('#wk-from') ; page.click('#fo-again'); new = page.evaluate('Follow.shown()')
    assert new['line'][-1] == pytest.approx(way['line'][-1], abs=2e-5) and new['m'] != way['m'] and not page.locator('.fo-to').count() and page.locator('#fo-again').is_hidden()
    assert page.url == address and page.input_value('#wk-from') == start      # the place where somebody stood gets into no address and no link
    v = walk(page, [points[0]], wrong=300)[0]; assert '300' in v['what'] and v['there'].startswith(starts('next')) and not v['left']
    walk(page, steps(new['line'], 8)[:5]); page.clock.run_for(25_000); now = page.evaluate(NEXT); assert now['what'] == now['say'].split('. ')[0] + '.' == says('lost')
    assert walk(page, steps(new['line'], 8)[5:6])[0]['what'] != says('lost')
    page.clock.set_system_time(page.evaluate('Date.now()') + 60_000); page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    assert page.inner_text('#fo-what') == says('lost') and walk(page, steps(new['line'], 8)[6:7])[0]['what'] != says('lost')      # out of a pocket after a minute, before the next position
    page.evaluate('phone.fail(2)'); assert page.evaluate('phone.on.size') == 1      # no position for a moment is no reason to stop
    page.click('#fo-stop'); assert page.evaluate('phone.on.size') == 0 and not page.problems

def test_a_refused_position_is_said_and_ends_the_guide(visit):
    page = enter(visit(390, 844), visit().site + '#agios-nikolaos', 'Εργατικής Εστίας', 'Πλαστήρα'); go(page); page.evaluate('phone.fail(1)')
    assert page.inner_text('#fo-what') == says('refused') and page.evaluate('phone.on.size') == 0 and page.inner_text('#fo-stop') == says('close')
    page.click('#fo-stop'); assert page.locator('#wk-sum').is_visible() and not page.problems

def test_a_round_walk_is_followed_back_to_its_start(visit):
    page = enter(visit(390, 844, locale='el-GR'), visit().site + '#athens-6', 'Πατησίων', round_walk=True); way = go(page); said = walk(page, steps(way['line'], 10), 12, noise=8)
    assert len(way['events']) > 10 and said[-1]['what'] == says('end_round', 'el') and not any(s['what'] in (says('back', 'el'), says('end_round', 'el')) for s in said[:-4]) and not page.problems

def test_the_signals_are_off_until_they_are_pressed_and_only_a_voice_of_the_phone_reads(visit):
    page = enter(visit(390, 844), visit().site + '#athens-1', 'Ακαδημίας', 'Ερμού')
    page.evaluate("""() => { self.voices = [{ localService: false, lang: 'en-GB' }]; const own = { getVoices: () => voices, speak: u => phone.spoken.push(u.text), cancel() {} };
        Object.defineProperty(self, 'speechSynthesis', { value: own, configurable: true }); self.SpeechSynthesisUtterance = function (text) { this.text = text; }; }""")
    way = go(page); points = steps(way['line'], 8); assert [page.get_attribute(b, 'aria-pressed') for b in ('#fo-sound', '#fo-buzz')] == ['false', 'false']
    walk(page, points[:20]); assert page.evaluate('[phone.spoken.length, phone.buzzed]') == [0, 0]
    page.click('#fo-sound'); walk(page, points[20:32]); assert page.evaluate('phone.spoken') == []      # a voice that a company's server makes would learn the street: a tone instead
    page.evaluate("voices.push({ localService: true, lang: 'en-US' })"); page.click('#fo-buzz'); page.evaluate('phone.buzzed = 0'); walk(page, points[32:70])
    heard = page.evaluate('phone.spoken'); assert heard and page.evaluate('phone.buzzed') == len(heard) and any('turn' in h for h in heard) and not page.problems

def test_a_moved_map_stays_until_the_visitor_wants_it_back_and_streets_do_not_open(visit):
    page = enter(visit(390, 844), visit().site + '#athens-1', 'Ακαδημίας', 'Ερμού'); way = go(page); points = steps(way['line'], 8); walk(page, points[:3]); page.wait_for_timeout(600)      # the map was still flying to the whole route
    assert page.inner_text('.leaflet-control-scale') in ('30 m', '20 m')
    where = lambda: page.locator('.fo-me').bounding_box(); box = page.locator('#map').bounding_box(); middle = box['x'] + box['width'] / 2; assert abs(where()['x'] + 14 - middle) < 6 and page.locator('#fo-me').is_hidden()
    page.mouse.click(120, 200); page.mouse.move(200, 250); page.mouse.down(); page.mouse.move(90, 250, steps=5); page.mouse.up(); page.wait_for_timeout(400)
    walk(page, points[3:5]); assert abs(where()['x'] + 14 - middle) > 40; page.click('#fo-me'); assert abs(where()['x'] + 14 - middle) < 6 and page.locator('#fo-me').is_hidden()
    assert not page.locator('#card h3').count() and not page.problems

@pytest.mark.parametrize('locale, scheme', [('el-GR', 'light'), ('en-GB', 'dark')])
def test_it_fits_a_small_phone_and_the_checker_finds_nothing(visit, locale, scheme):
    page = visit(320, 640, locale=locale); page.emulate_media(color_scheme=scheme); enter(page, page.site + '#athens-1', 'Ακαδημίας', 'Ερμού'); way = go(page); points = steps(way['line'], 8)
    page.add_style_tag(content='body{font-family:monospace!important}')
    for c in points[:60:12]: walk(page, [c]); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and page.locator('#fo-what').bounding_box()['y'] < 420
    check(page); assert not page.problems

def test_a_computer_is_not_offered_what_one_carries(visit):
    page = ready(visit(), False); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    for i, v in (('#wk-from', 'Εργατικής Εστίας'), ('#wk-to', 'Πλαστήρα')): page.fill(i, v); page.press(i, 'Enter')
    page.locator('#wk-out').wait_for(); assert page.locator('#wk-go').is_hidden() and page.locator('#wk-go-note').is_hidden()

def test_it_works_in_a_kept_town_without_a_connection(host, phone):
    page = phone('agios-nikolaos'); keep(page); host.down = True; enter(page, host.url + '#agios-nikolaos', 'Εργατικής Εστίας', 'Πλαστήρα')
    way = go(page); said = walk(page, stand(steps(way['line'], 10))); assert said[-1]['what'] == says('end') and not page.problems

def test_no_text_calls_anything_safe_or_says_where_somebody_stands():
    for k, v in TEXT.items():
        if not k.startswith('follow.'): continue
        assert k == 'follow.care' or not re.search(r'\bsafe|ασφαλ', v['en'] + v['el']), k
        assert not re.search(r'you are on the (left|right)|cross (here|now)', v['en'], re.I), k
    assert 'not whether a street or a crossing is safe' in TEXT['follow.care']['en'] and 'does not know which sidewalk you are on' in TEXT['follow.care']['en']
