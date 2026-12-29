"""A walking route in Athens that leaves the open district: the streets of every district it goes through are drawn, and only those are fetched."""
import re
from test_map import ready
from test_names import names

FIGURES = "[document.querySelector('#ttl').textContent, document.querySelector('#share').textContent, document.querySelector('#keys').textContent, document.querySelector('#part').value]"
# from Acharnon to a school near it: districts 4 and 6, while district 1 is open
ROUTE = 'athens-1/route/38.007336,23.727915,38.006731,23.723901/unknown'
rows = lambda asked: sorted({n for n in asked if re.fullmatch(r'athens-\d\.json', n)})
data = "async () => Object.fromEntries(await Promise.all([1,2,3,4,5,6,7].map(async n => [n, [...new Set(Data.unpack(await (await fetch(`athens-${n}.json`)).json()).map(p => p.street_name))]])))"

def press(page, view):
    """Choose a view and wait until its own colours are listed. The page was idle before, so waiting for an idle network alone does not wait for the files of the view."""
    before = page.inner_text('#keys'); page.click(f'#m-{view}'); page.wait_for_function("before => document.querySelector('#keys').innerText !== before", arg=before)
    page.wait_for_load_state('networkidle'); page.wait_for_timeout(100)

def follow(visit, address=ROUTE, hold=None):
    page = visit(town='agios-nikolaos'); ready(page, False); page.asked = []
    page.on('request', lambda r: page.asked.append(r.url.rsplit('/', 1)[-1].split('#')[0]))
    if hold: page.route(hold, lambda r: r.abort())
    page.goto('about:blank'); page.goto(page.site + '#' + address); page.locator('#wk-out').wait_for(); page.wait_for_load_state('networkidle')
    return page

def test_only_the_districts_of_the_route_are_fetched_and_drawn(visit):
    page = follow(visit); got = rows(page.asked)
    assert 'athens-1.json' in got and 1 < len(got) <= 4, got
    parts = {n[7] for n in got} - {'1'}
    shown = {n['name'] for n in names(page, 'out')}; by = page.evaluate(data)
    assert len(shown - set(by['1'])) >= 5 and shown <= set().union(*(by[p] for p in parts | {'1'})), shown
    assert not page.problems

def test_figures_stay_those_of_the_open_district_in_every_view(visit):
    page = ready(visit(town='athens-1'), False); alone = {}
    views = ('fix', 'steps', 'road', 'walk')
    for v in views: press(page, v); alone[v] = page.evaluate(FIGURES)
    page = follow(visit)
    for v in views: press(page, v); assert page.evaluate(FIGURES) == alone[v], v
    parts = {n[7] for n in rows(page.asked)}; assert {n for n in page.asked if n.endswith('-access.json')} == {f'athens-{p}{end}-access.json' for p in parts for end in ('', '-border')}
    assert page.locator('#wk-out').is_visible() and not page.problems

def test_a_street_of_another_district_opens_there_and_the_route_stays(visit):
    page = follow(visit); page.click('#wk-streets > summary'); page.locator('#wk-list button').first.click()
    page.wait_for_function("document.querySelector('#part').value !== '1' && document.querySelector('#card h3')")
    assert page.locator('#wk-out').is_visible() and page.input_value('#part') in {n[7] for n in rows(page.asked)} and not page.problems
    # the same by pressing the map beside the end of the route
    page = follow(visit); page.wait_for_timeout(300); box = page.locator('#map').bounding_box()
    for r in range(0, 300, 12):
        page.mouse.click(box['x'] + box['width'] / 2 + r, box['y'] + box['height'] / 2)
        if page.locator('#card h3').count(): break
    page.wait_for_function("document.querySelector('#card h3') && document.querySelector('#part').value !== '1'")
    assert page.locator('#wk-out').is_visible() and not page.problems

def test_clearing_the_route_leaves_the_open_district_alone_on_the_map(visit):
    page = follow(visit); page.click('#wk-clear'); by = page.evaluate(data)
    page.evaluate("self.wrote = undefined"); page.wait_for_timeout(200)
    page.evaluate("() => {const under=Names.prototype._under;Names.prototype._under=function(...a){under.apply(this,a);self.wrote=this.shown}}"); page.click('.leaflet-control-zoom-out'); page.wait_for_timeout(600)
    assert {n['name'] for n in page.evaluate('self.wrote')} <= set(by['1']) and not page.problems

def test_a_route_inside_the_open_district_fetches_no_other(visit):
    page = follow(visit, 'athens-1/route/37.979500,23.733500,37.978000,23.735500/unknown')
    assert rows(page.asked) == ['athens-1.json'] and not page.problems

def test_a_district_that_does_not_load_is_said_and_the_route_stays(visit):
    page = follow(visit, hold='**/athens-6.json')
    page.wait_for_function("document.querySelector('#wk-msg').textContent.includes('did not load')")
    assert page.locator('#wk-out').is_visible() and page.input_value('#part') == '1'
