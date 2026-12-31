"""Walking routes in towns of which only planned widths are known: the shortest, and one without the steps that OpenStreetMap marks."""
import json, random
from pathlib import Path
import again, pytest, town_files
from conftest import choose, with_routes
from test_map import english, ready
from test_route_link import follow, link

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
WITH = [n for n, t in TOWNS.items() if 'stepless' in t['tools']]
rows = lambda name: again.read(ROOT / f'data/{name}.geojson')['features']
# many pairs at once, as the panel looks for them: [metres without steps, metres of the shortest, its metres of steps, the metres of steps in the first]
PAIRS = """async ([town, links, trips]) => {const get = async f => Data.unpack(await (await fetch(f + '.json')).json()), as = k => p => Object.assign(p, {[k]: true});
  const net = Walk.network([...await get(town), ...(await get(town + '-paths')).map(as('footpath')), ...(links ? await get(links) : []).map(as('link'))]), flat = {noSteps: true, avoidUnknown: false}, any = {avoidUnknown: false};
  return trips.map(([a, b]) => {const e = Walk.ends(net, a, b, flat), f = e && Walk.find(net, e.A, e.B, flat), p = e || Walk.ends(net, a, b, any), s = p && Walk.find(net, p.A, p.B, any); return [f && f.m, s && s.m, s && (s.by.steps || 0), f && (f.by.steps || 0)]})}"""

def trips(name, n=150):
    """Street corners 250 to 700 m apart in a straight line."""
    ends = sorted({tuple(f['geometry']['coordinates'][i]) for f in rows(name) for i in (0, -1) if f['properties']['road_class'] != 'steps'}); r = random.Random(1); out = []
    while len(out) < n:
        a, b = r.sample(ends, 2)
        if 250 < (((a[0] - b[0]) * 87000) ** 2 + ((a[1] - b[1]) * 110950) ** 2) ** .5 < 700: out.append([a, b])
    return out

def test_only_towns_without_known_sidewalks_have_it():
    assert {'kastoria', 'syros-ermoupoli'} <= set(WITH)
    for n in WITH: assert 'walk' not in TOWNS[n]['views'] and 'routes' not in TOWNS[n]['tools'], n

@pytest.mark.parametrize('name', WITH)
def test_steps_matter_there_and_the_first_route_has_none(visit, name):
    page = with_routes(ready(visit(town=name))); found = page.evaluate(PAIRS, [name, TOWNS[name].get('links'), trips(name)])
    known = [x for x in found if x[1]]; assert len(known) > .75 * len(found), 'the streets do not join'
    assert all(not x[3] and x[0] >= x[1] - .01 for x in known if x[0]) and all(x[2] for x in known if x[0] is None)
    assert sum(x[2] > 0 for x in known) > .07 * len(known)

def test_footpaths_come_from_openstreetmap_and_stay_out_of_the_widths():
    for n in WITH:
        F, ids = rows(f'footpaths/{n}'), {f['properties']['id'] for f in rows(n)}
        assert F and all(f['properties']['source'] == 'osm' and f['properties']['date'] and f['properties']['id'] not in ids for f in F), n

def opened(page, trip, name):
    (a, b) = trip; follow(page, f'{page.site}{name}?route={a[1]},{a[0]},{b[1]},{b[0]}&with=steps'); page.locator('#wk-out').wait_for()


def one(page, name, fits):
    T = trips(name); found = with_routes(page).evaluate(PAIRS, [name, TOWNS[name].get('links'), T]); return next(t for t, x in zip(T, found) if x[1] and fits(x))

def test_the_panel_compares_the_two_and_promises_nothing(visit):
    page = ready(visit(town='kastoria')); opened(page, one(page, 'kastoria', lambda x: x[2] > 20 and x[0] and x[0] > x[1] + 30), 'kastoria')
    said = page.inner_text('#wk-sum'); assert 'avoids steps is about' in said and 'of steps' in said
    assert page.inner_text('#wk-more') == 'Avoids steps' and page.locator('#wk-tab .st-key').count() == 1 and 'Left out: the steps' in page.inner_text('#wk-note')
    out = page.inner_text('#walk'); assert 'does not say that a wheelchair or a pram can use the route' in out and 'only planned widths are known' in out and 'today’s sidewalk unknown' in out
    for i in ('#wk-kind', '#wk-opts', '#wk-school'): assert page.locator(i).is_hidden()
    assert 'more sidewalk' not in out and page.inner_text('#walk > summary') == 'Walking routes that avoid steps'
    page.click('#wk-short'); assert 'Left out: the steps' not in page.inner_text('#wk-note') and link(page).endswith('&with=steps-short')
    again_ = link(page); follow(page, again_); page.locator('#wk-out').wait_for(); assert page.get_attribute('#wk-short', 'aria-pressed') == 'true' and not page.problems

def test_it_says_when_every_way_has_steps(visit):
    page = ready(visit(town='syros-ermoupoli')); opened(page, one(page, 'syros-ermoupoli', lambda x: x[0] is None), 'syros-ermoupoli')
    assert 'do not connect these two points without steps' in page.inner_text('#wk-sum') and 'Left out' not in page.inner_text('#wk-note') and page.locator('#wk-which').is_hidden()
    page.evaluate("document.getElementById('wk-method').open = true"); assert page.inner_text('#wk-links') == TEXT['route.plan.links']['en'] and not page.problems

def test_it_reads_well_in_greek_on_a_phone_and_goes_back_in_another_town(visit):
    page = ready(visit(width=390, height=844, locale='el-GR', town='kastoria')); opened(page, one(page, 'kastoria', lambda x: x[2] > 20 and x[0]), 'kastoria')
    assert 'δεν σημαίνει ότι μπορεί να περάσει αμαξίδιο' in page.inner_text('#wk-limits') and not english(page) - {'Walkable', 'Athens', 'OpenStreetMap'}
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    choose(page, 'lamia'); page.wait_for_function("location.hash.startsWith('#lamia') && document.querySelector('#walk > summary').dataset.t === 'route.title'")
    page.evaluate("document.getElementById('walk').open = true"); page.locator('#wk-kind').wait_for(); assert page.locator('#wk-opts').is_visible() and not page.problems

@pytest.mark.parametrize('name', ['neapoli-sykies', 'syros-ermoupoli', 'mytilene'])
def test_from_one_end_of_steps_to_the_other_the_shortest_way_still_tells_of_them(visit, name):
    """The route without steps may start on another street then, but the steps between the two places are not hidden."""
    F = sorted((f for f in rows(name) if f['properties']['road_class'] == 'steps'), key=lambda f: -f['properties']['length_m'])[0]['geometry']['coordinates']
    page = ready(visit(town=name)); opened(page, (F[0], F[-1]), name); said = page.inner_text('#wk-sum')
    assert 'of steps' in said and 'has no steps' not in said and 'about under' not in said and page.locator('#wk-tab .st-key').count() == 1
    if 'do not connect' not in said: page.click('#wk-short'); assert page.locator('#wk-tab tbody tr').count() > 1
    assert not page.problems
