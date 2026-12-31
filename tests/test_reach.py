""""How far in 10 minutes?" in the tool "Wheelchair, pram": worked out again here from the data, and what the page says about it."""
import again, heapq, math, re
from collections import defaultdict
from pathlib import Path
import pytest
import town_files
from conftest import choose, with_routes
from test_map import english, ready
from test_who_fits import NEEDS, judge

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
WITH = [n for n, t in TOWNS.items() if 'routes' in t['tools']]
BOX, FAR = '#feature-map-who-fits', 1.2 * 60 * 10
load = lambda name: again.read(ROOT / f'data/{name}.geojson')['features']
near = lambda page: page.evaluate("async () => (await import('./features/who-fits.js')).default.near")

def opened(page, who=None):
    # the page keeps its map to itself, so the test takes hold of it when the tool asks it something
    ready(page, False); page.evaluate("() => { const f = L.Map.prototype.getZoom; L.Map.prototype.getZoom = function () { window.held = this; return f.call(this); }; }"); page.click('#m-who-fits'); page.locator(f'{BOX} .un').first.wait_for()
    if who: page.click(f'{BOX} [data-who={who}]')
    page.click(f'{BOX} [data-reach=ask]'); page.locator('.wk-pick').wait_for(state='attached')

def start(page, lon, lat):
    """Presses this place on the map."""
    # near the edge of a town the map does not put it in the middle
    x, y = page.evaluate('c => { held.setView([c[1], c[0]], 17, {animate: false}); const p = held.latLngToContainerPoint([c[1], c[0]]); return [p.x, p.y]; }', [lon, lat])
    b = page.locator('#map').bounding_box(); page.mouse.click(b['x'] + x, b['y'] + y); page.locator(f'{BOX} .k[data-reach=sure]').wait_for()

km = lambda page, k: float(re.search(r'[\d.]+', page.locator(f'{BOX} .k[data-reach={k}] b').last.inner_text())[0])
says = lambda page: page.inner_text(f'{BOX} [data-reach=says]')

# ---- the same again, from the data files

def network(town):
    """{node: [(node, metres, stretch)]}. Streets and footpaths meet at shared points, and where they end less than 1 m apart."""
    rows = [(f['properties'], [tuple(c) for c in f['geometry']['coordinates']]) for f in load(town) + [{**f, 'properties': {**f['properties'], 'footpath': True}} for f in load(f'footpaths/{town}')]]
    X = 111320 * math.cos(math.radians(round(rows[0][1][0][1] * 10) / 10)); flat = lambda c: (c[0] * X, c[1] * 110950); dist = lambda a, b: math.dist(flat(a), flat(b))
    lines = {p['id']: list(xy) for p, xy in rows}
    for p, xy in rows:
        for i, k in p.get('joins') or []:      # a footpath that meets a street between two of its points
            l = lines.get(i)
            if l and xy[k] not in l: l.insert(min(range(1, len(l)), key=lambda j: dist(l[j - 1], xy[k]) + dist(xy[k], l[j]) - dist(l[j - 1], l[j])), xy[k])
    cells, nodes = defaultdict(list), {}
    def node(c):
        if c not in nodes:
            x, y = (math.floor(v) for v in flat(c))
            nodes[c] = next((o for i in (-1, 0, 1) for j in (-1, 0, 1) for o in cells[x + i, y + j] if dist(o, c) < 1), c)
            if nodes[c] == c: cells[x, y].append(c)
        return nodes[c]
    count = defaultdict(int)
    for l in lines.values():
        for i, c in enumerate(l): count[c] += 1 if 0 < i < len(l) - 1 else 2
    links = []
    for p, _ in rows:
        l = lines[p['id']]; cut = [0] + [i for i in range(1, len(l) - 1) if count[l[i]] > 1] + [len(l) - 1]
        for a, b in zip(cut, cut[1:]): links.append((p, node(l[a]), node(l[b]), sum(dist(l[i - 1], l[i]) for i in range(a + 1, b + 1))))
    return links

def kind(p, need):
    if p.get('footpath'): return {'steps': 'steps', 'pedestrian': 'ped'}.get(p['kind'], 'unknown')
    if p.get('survey_steps') or p['road_class'] == 'steps': return 'steps'
    return 'ped' if p.get('survey_pedestrian_street') or p['road_class'] == 'pedestrian' else judge(p, need)

def metres(links, at, kinds, need):
    """How many metres one reaches from a junction by stretches of these kinds."""
    may = [l for l in links if kinds is None or kind(l[0], need) in kinds]; to = defaultdict(list)
    for _, a, b, m in may: to[a].append((b, m)); to[b].append((a, m))
    best, heap = {at: 0}, [(0, at)]
    while heap:
        d, n = heapq.heappop(heap)
        if d > best[n]: continue
        for o, m in to[n]:
            if d + m <= FAR and d + m < best.get(o, math.inf): best[o] = d + m; heapq.heappush(heap, (d + m, o))
    left = lambda n: max(0, FAR - best.get(n, math.inf))
    return sum(min(m, left(a) + left(b)) for _, a, b, m in may)

@pytest.mark.parametrize('town, who', [('dafni-ymittos', 'wheelchair'), ('rafina', 'passing'), ('chalkida', 'together'), ('florina', 'passing')])
def test_the_page_reaches_what_the_data_gives(visit, town, who):
    links, need, extra = network(town), NEEDS[who], {'steps'} if who == 'together' else set()
    # a junction where every street is wide enough, so that it does not matter which of them the press lands on
    ends = defaultdict(list)
    for l in links: ends[l[1]].append(kind(l[0], need)); ends[l[2]].append(kind(l[0], need))
    good = [n for n, k in ends.items() if len(k) > 2 and set(k) <= {'fits', 'ped'}]; at = max(good, key=lambda n: metres(links, n, {'fits', 'ped'} | extra, need))
    foot, maybe, past, sure = (metres(links, at, k and k | extra, need) for k in (None, {'fits', 'ped', 'hindered', 'unknown'}, {'fits', 'ped', 'hindered'}, {'fits', 'ped'})); assert 0 < sure < foot
    page = visit(town=town); opened(page, who); start(page, *at)
    # a press lands within a metre or so of the junction, which moves the edge of each reach a little
    for k, m in (('sure', sure), ('maybe', maybe - past), ('foot', foot - maybe), *([('past', past - sure)] if past - sure > 50 else [])): assert abs(km(page, k) - m / 1000) <= .05 + foot / 1000 * .01, (k, m)
    if maybe - past <= foot / 2: assert abs(int(re.search(r'(\d+)%', says(page))[1]) - 100 * sure / foot) <= 1.5
    assert not page.problems

# ---- a small town in metres: a street to the east with a narrow piece in it, a way round it that nobody measured, and steps to the north
SMALL = """async ({from, steps}) => {
  const R = await import('./reach.js'), at = (x, y) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950];
  const s = {wide: [[0, 0], [100, 0]], narrow: [[100, 0], [200, 0]], far: [[200, 0], [1200, 0]], unknown: [[100, 0], [100, 100], [200, 100], [200, 0]], steps: [[0, 0], [0, 50]]};
  const net = Walk.network(Object.entries(s).map(([id, xy]) => ({id, xy: xy.map(c => at(...c)), survey_steps: id === 'steps'})));
  const r = R.from(net, at(...from), p => ({wide: 'fits', far: 'fits'}[p.id] || p.id), steps); return r && {start: r.start, ...Object.fromEntries(Object.entries(r.m).map(([k, v]) => [k, Math.round(v)]))}}"""

def test_only_what_is_known_to_be_wide_enough_counts(visit):
    page = with_routes(ready(visit())); small = lambda x, y, steps=False: page.evaluate(SMALL, {'from': [x, y], 'steps': steps})
    # on foot 720 m to the east, with the way round and the steps. With what is unknown the way round takes 200 m more
    assert small(0, 0) in ({'start': 'fits', 'sure': 100, 'past': 100, 'maybe': 100 + 300 + 320, 'foot': 720 + 300 + 50}, {'start': 'steps', 'sure': 0, 'past': 0, 'maybe': 0, 'foot': 720 + 300 + 50})
    assert small(50, 1) == {'start': 'fits', 'sure': 100, 'past': 100, 'maybe': 100 + 300 + 370, 'foot': 770 + 300 + 50}
    assert small(50, 1, True) == {'start': 'fits', 'sure': 150, 'past': 150, 'maybe': 150 + 300 + 370, 'foot': 770 + 300 + 50}
    assert small(150, 1) == {'start': 'narrow', 'sure': 0, 'past': 0, 'maybe': 0, 'foot': 150 + 50 + 300 + 50 + 670} and small(100, 50) == {'start': 'unknown', 'sure': 0, 'past': 0, 'maybe': 100 + 300 + 470, 'foot': 100 + 50 + 100 + 300 + 570}
    assert small(1150, 0)['sure'] == 50 + 720 and small(0, 5000) is None and not page.problems

def test_something_in_the_way_has_a_reach_of_its_own(visit):
    page = with_routes(ready(visit()))
    got = page.evaluate("""async () => { const R = await import('./reach.js'), at = (x, y) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950];
        const s = {fits: [[0, 0], [100, 0]], hindered: [[100, 0], [200, 0]], unknown: [[200, 0], [300, 0]], narrow: [[300, 0], [400, 0]]}, net = Walk.network(Object.entries(s).map(([id, xy]) => ({id, xy: xy.map(c => at(...c))})));
        return [50, 150].map(x => { const r = R.from(net, at(x, 1), p => p.id, false); return [r.start, ...['sure', 'past', 'maybe', 'foot'].map(k => Math.round(r.m[k]))]; }); }""")
    assert got == [['fits', 100, 200, 300, 400], ['hindered', 0, 200, 300, 400]] and not page.problems

# ---- which towns offer it
UNSURE = """async town => {
  const {default: W} = await import('./features/who-fits.js'), R = await import('./reach.js'), {stretches, footpaths = [], between = []} = await window.probe(town);
  const net = Walk.network([...stretches, ...footpaths, ...between]), on = net.edges.filter(e => !e.p.footpath && !e.p.link && !e.p.survey_steps && e.p.road_class !== 'steps'), all = on.reduce((s, e) => s + e.m, 0);
  let seed = 7; const chance = () => (seed = (seed * 16807) % 2147483647) / 2147483647, points = [];
  for (let i = 0; i < 400; i++) { let x = chance() * all; const e = on.find(e => (x -= e.m) <= 0) || on[0]; points.push(Walk.slice({e, from: 0, to: Math.max(.5, e.m * chance())}).at(-1)); }
  return Object.fromEntries(Object.entries({wheelchair: .9, passing: 1.5, together: 2}).map(([who, need]) => { const r = points.map(c => R.from(net, c, p => W.judge(p, need), who === 'together')); return [who, r.filter(r => r.m.maybe - r.m.past > r.m.foot / 2).length / r.length]; }));
}"""
PROBE = """n => { window.probe = async town => {
  const get = async f => Data.unpack(await (await fetch(f)).json()), t = n[town], as = (l, k) => l.map(p => Object.assign(p, {[k]: true}));
  if (!t.file) return {stretches: (await get('segments.json')).filter(p => p.settlement === town), footpaths: as((await get('footpaths.geojson')).features.map(f => ({...f.properties, xy: f.geometry.coordinates})).filter(p => p.settlement === town), 'footpath')};
  const w = t.parts ? await get(t.file + '-walk.json') : null;
  return {stretches: w ? Walk.unpack(w.streets, town) : await get(t.file + '.json'), footpaths: as(await get(t.file + '-paths.json'), 'footpath'), between: t.links ? as(await get(t.links + '.json'), 'link') : []}; }; }"""

def test_it_is_offered_where_the_widths_can_answer_it(visit):
    """A choice belongs in NEAR of who-fits.js when most of what is near is unknown from fewer than half of the starting points. Close to half, either will do."""
    page = with_routes(ready(visit())); page.evaluate(PROBE, TOWNS); lists = near(page)
    for town in WITH:
        for who, share in page.evaluate(UNSURE, town).items(): assert share < .5 if town in lists[who] else share > .45, f'{town}, {who}: unknown from {share:.0%} of the starting points'
    assert set(sum(lists.values(), [])) <= set(WITH) and not page.problems

def test_a_town_that_cannot_answer_does_not_offer_it(visit):
    page = ready(visit(town='thessaloniki'), False); page.click('#m-who-fits'); page.locator(f'{BOX} .un').first.wait_for(); assert page.locator(f'{BOX} [data-reach]').count() == 0 and not page.problems

# ---- on the page

def test_athens_goes_to_the_choice_that_its_classes_can_answer_and_across_districts(visit):
    page = visit(town='athens-1'); opened(page); assert page.get_attribute(f'{BOX} [data-who=together]', 'aria-pressed') == 'true'; start(page, 23.7277, 37.9755); assert km(page, 'foot') > 5
    page.click(f'{BOX} [data-who=wheelchair]'); page.locator(f'{BOX} [data-found=fits]').wait_for(); assert page.locator('.wk-mark').count() == 0 and not page.problems

def test_the_point_stays_with_another_choice_and_goes_with_the_tool(visit):
    page = visit(town='dafni-ymittos'); asked = []; page.on('request', lambda r: asked.append((r.url, r.post_data))); opened(page); start(page, 23.7355, 37.9500); roads = "document.querySelector('.leaflet-roads-pane').style.filter"
    first = km(page, 'sure'); assert first > 0 and page.locator('.wk-mark').count() == 1 and page.locator('.wk-pick').count() == 0 and page.evaluate(roads)
    page.click(f'{BOX} [data-who=passing]'); page.wait_for_function(f"was => {{ const e = document.querySelector('{BOX} .k[data-reach=sure] b:last-child'); return e && parseFloat(e.textContent) < was }}", arg=first); assert page.locator('.wk-mark').count() == 1
    page.click('#lang'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for(); assert 'με τα πόδια' in page.inner_text(BOX)
    page.click(f'{BOX} [data-reach=again]'); page.locator('.wk-pick').wait_for(state='attached'); assert page.locator('.wk-mark').count() == 0
    page.click(f'{BOX} [data-reach=back]'); assert page.locator('.wk-pick').count() == 0 and page.locator(f'{BOX} [data-found=fits]').is_visible() and page.evaluate('document.activeElement.dataset.reach') == 'ask'
    page.click(f'{BOX} [data-reach=ask]'); start(page, 23.7355, 37.9500); page.click('#m-walk'); page.wait_for_function(f'!{roads}'); assert page.locator('.wk-mark').count() == 0
    # the point stays on the visitor's device
    assert not [x for x in asked if x[1] or '23.7' in x[0] or '37.9' in x[0]] and page.evaluate("JSON.stringify({...localStorage}) + location.href").count('37.9') == 0 and not page.problems

def test_far_from_every_street_and_with_the_keyboard(visit):
    page = visit(town='dafni-ymittos'); opened(page); page.evaluate('held.setView([37.99, 23.90], 15, {animate: false})'); page.focus('#map'); page.keyboard.press('Enter'); page.get_by_text('No mapped street within 100 m').wait_for()
    page.evaluate('held.setView([37.95, 23.7355], 17, {animate: false})'); page.focus('#map'); page.keyboard.press('Enter'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for(); assert page.locator('#card').is_hidden() and not page.problems

def test_on_a_slow_connection_it_says_that_it_loads_and_the_keyboard_goes_on(visit):
    page = visit(town='dafni-ymittos'); waiting = []; page.route('**/reach.js', waiting.append); ready(page, False); page.click('#m-who-fits'); page.click(f'{BOX} [data-reach=ask]')
    page.wait_for_function(f"document.querySelector('{BOX}').innerText.includes('Loading')"); waiting[0].continue_()
    page.wait_for_function("document.activeElement.dataset.reach === 'back'"); assert not page.problems

def test_a_streets_file_that_does_not_load_is_said(visit):
    page = visit(town='dafni-ymittos', block='dafni-ymittos-paths'); opened(page); b = page.locator('#map').bounding_box(); page.mouse.click(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
    page.wait_for_function(f"document.querySelector('{BOX}').innerText.includes('load')"); assert page.locator(f'{BOX} .k').count() == 0

@pytest.mark.parametrize('width', [320, 390])
def test_it_fits_a_phone_in_greek_and_promises_nothing(visit, width):
    page = visit(width=width, height=844, locale='el-GR', town='dafni-ymittos'); opened(page); start(page, 23.7355, 37.9500); page.click(f'{BOX} .rest summary'); text = page.inner_text(BOX)
    assert 'δεν σημαίνει ότι μπορείτε να περάσετε' in text and '1,2 μ.' in text and not english(page) - {'Walkable', 'Athens', 'OpenStreetMap'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems

# ---- a start that is typed

def typed(page, name): page.fill('#reach-from', name); page.press('#reach-from', 'Enter')
def offers(page): page.locator(f'{BOX} .wk-ask .b button').first.wait_for(); return page.locator(f'{BOX} .wk-ask .b button').all_inner_texts()

@pytest.mark.parametrize('locale, width', [('el-GR', 390), ('en-GB', 320)])
def test_a_hospital_is_a_start_and_the_page_says_that_its_entrance_is_not_recorded(visit, locale, width):
    lang = locale[:2]; page = visit(width, 844, locale=locale, town='athens-1'); opened(page); typed(page, 'Νοσοκομείο Ευαγγελισμός'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for()
    before, after = TEXT['who-fits.reach.gate'][lang].split('{name}'); said = page.inner_text(BOX)
    assert before in said and after in said and ('Ευαγγελισμός' if lang == 'el' else 'Evangelismos') in said and page.evaluate('document.documentElement.scrollWidth') == width
    assert page.evaluate("document.activeElement.dataset.reach") == 'again'
    page.click(f'{BOX} [data-reach=again]'); page.locator('#reach-from').wait_for(); page.locator('.wk-pick').wait_for(state='attached'); start(page, 23.7355, 37.9850); assert before not in page.inner_text(BOX) and not page.problems      # a pressed point has no name

def test_a_typed_street_gives_what_its_middle_gives_and_nothing_typed_leaves_the_browser(visit):
    page = visit(town='dafni-ymittos'); opened(page); page.locator('#reach-from').wait_for(); asked = []; page.on('request', lambda r: asked.append((r.url, r.post_data)))
    typed(page, 'Μετρό Δάφνη'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for(); station = says(page); page.click(f'{BOX} [data-reach=again]'); page.locator('#reach-from').wait_for(); typed(page, 'Πλατεία')
    assert len(offers(page)) > 1 and page.inner_text('#reach-line') == TEXT['who-fits.reach.which']['en']; page.locator(f'{BOX} .wk-ask .b button').first.click(); page.locator(f'{BOX} .k[data-reach=sure]').wait_for()
    assert says(page) != station and all(not data and '%CE' not in url for url, data in asked) and not page.problems

def test_a_slip_is_offered_and_what_is_elsewhere_or_unknown_is_said(visit):
    page = visit(town='athens-1'); opened(page); page.locator('#reach-from').wait_for(); line = 't => document.getElementById("reach-line").textContent.includes(t)'
    typed(page, 'Σολωμνος'); assert any(n.startswith('Solonos') for n in offers(page)) and page.locator(f'{BOX} .k[data-reach=sure]').count() == 0
    typed(page, 'Τζάνειο'); page.wait_for_function(line, arg='is in Piraeus'); typed(page, 'qwrtzp'); page.wait_for_function(line, arg=TEXT['who-fits.reach.none']['en']); assert not page.problems

@pytest.mark.parametrize('locale, far', [('en-GB', 'about 360 m from the place'), ('el-GR', 'περίπου 360 μ. από το ίδιο')])
def test_how_far_the_street_is_from_a_place_deep_in_its_grounds_is_told(visit, locale, far):
    """Σωτηρία lies in a park, and the page said only that it starts on the nearest street."""
    page = visit(town='athens-1', locale=locale); opened(page); typed(page, 'Νοσοκομείο Σωτηρία'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for(); assert far in page.inner_text(BOX)
    page.click(f'{BOX} [data-reach=again]'); page.locator('#reach-from').wait_for(); typed(page, 'Σόλωνος'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for(); assert far[-9:] not in page.inner_text(BOX) and not page.problems      # a street is its own start

def test_a_place_that_did_not_come_is_not_told_as_unknown(visit):
    page = visit(town='athens-1', block='landmarks.json'); opened(page); page.locator('#reach-from').wait_for(); typed(page, 'qwrtzp')
    page.wait_for_function('t => document.getElementById("reach-line").textContent === t', arg=TEXT['street.some_missing']['en']); assert not page.problems

def test_the_centre_of_a_town_without_a_point_for_it_is_told(visit):
    page = visit(town='athens-1'); opened(page); page.locator('#reach-from').wait_for(); typed(page, 'Κέντρο')
    page.wait_for_function('t => document.getElementById("reach-line").textContent === t', arg=TEXT['street.no_centre']['en'])
    assert page.locator('#reach-line + [role=group] button').count() == 0 and not page.problems
