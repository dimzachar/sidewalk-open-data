""""Walk on this side": worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import re
import pytest
import town_files
from conftest import choose, details, street_of
from test_ends import REBUILT, ROOT, TOWNS, divided, load, side
from test_map import ready

def single(town, district=None):
    """Metres by street and by the compass side of the only sidewalk. The name is None for a street without one."""
    out = defaultdict(lambda: defaultdict(float)); lines = defaultdict(list)
    for f in load(TOWNS[town].get('file', 'segments') + '.geojson')['features']:
        p = f['properties']
        if p['settlement'] == town and not (district and p['district'] != district) and p.get('street_name') and not (p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps')): lines[p['street_name']].append(f['geometry']['coordinates'])
    for f in town_files.inside(ROOT / 'data', load(TOWNS[town].get('file', 'segments') + '.geojson')['features']):      # the page leaves out the next municipality
        p = f['properties']; at = {s: side(p, s) for s in ('left', 'right')}
        if p['id'] in REBUILT or p['settlement'] != town or district and p['district'] != district or set(at.values()) != {'none', 'some'}: continue
        if p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps'): continue
        line = f['geometry']['coordinates']
        if divided(line, next(s for s in at if at[s] == 'none'), [x for x in lines[p.get('street_name')] if x is not line]): continue      # the middle of a divided road
        out[p.get('street_name') or None][p[next(s for s in at if at[s] == 'some') + '_side_is']] += p['length_m']
    return out

def opened(page, town):
    choose(page, town); page.wait_for_function("t => document.getElementById('town').dataset.town === t", arg=town); ready(page)
    page.click('#find-oneside summary'); page.wait_for_selector('#find-oneside p, #find-oneside .un'); return page

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('elounda', None), ('athens', '1'), ('rafina', None), ('elefsina', None), ('serres', None)])
def test_the_list_is_what_the_data_gives(visit, town, district):
    want = single(town, district); total = sum(sum(v.values()) for v in want.values()); want.pop(None, None); assert want
    page = opened(ready(visit()), town); box = page.locator('#find-oneside')
    assert abs(float(re.search(r'([\d.]+) km', box.inner_text())[1]) - total / 1000) <= .051
    assert page.locator('path.find-band').count() > 0
    if len(want) > 12: box.locator('.more').click()
    rows = box.locator('.rk'); assert rows.count() == min(60, len(want)); last = float('inf')
    for r in rows.all():
        name, m = street_of(r), int(r.locator('> span').last.inner_text().split()[0]); sides = dict(re.findall(r'([a-z-]+) sides? (\d+)\sm', r.inner_text()))
        assert abs(m - sum(want[name].values())) <= .51 and m <= last; last = m
        top = sorted(want[name].items(), key=lambda x: -x[1])
        if len(top) > 4: top = top[:3] + [('other', sum(m for _, m in top[3:]))]
        assert len(sides) == len(top) and all(abs(int(sides[d]) - m) <= .51 for d, m in top), name
    assert not page.problems

def test_a_side_that_is_not_known_is_not_called_missing(visit):
    page = ready(visit()); choose(page, 'thessaloniki'); page.wait_for_function("document.getElementById('town').dataset.town === 'thessaloniki'"); ready(page)
    assert page.locator('#find-oneside').is_hidden() and page.locator('#find-unread').is_visible()

def test_a_row_opens_the_whole_street_on_a_phone(visit):
    page = opened(ready(visit(width=390, height=800, locale='el-GR')), 'agios-nikolaos'); row = page.locator('#find-oneside .rk').first; name = row.locator('b').inner_text()
    assert re.search(r'Πεζοδρόμιο: \S+ πλευρά \d+\sμ\.', row.inner_text()); row.click()
    assert page.inner_text('#card h3') == name and 'χωρίς πεζοδρόμιο' in details(page)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('#find-oneside summary'); page.wait_for_function("!document.querySelector('path.find-band')"); assert not page.problems

def test_the_lists_are_fetched_when_a_visitor_opens_the_problems(visit):
    """They keep the page small for the many who never look at one, and a failure says so and can be tried again."""
    page = visit(height=500); names = []; page.on('request', lambda r: names.append(r.url.split('/')[-1])); ready(page, False); page.wait_for_load_state('networkidle')
    late = {'finds.js', 'ends.js', 'oneside.js', 'lists.json'}
    assert not late & set(page.evaluate("performance.getEntriesByType('resource').map(r => r.name.split('/').pop())"))
    page.click('#g-problems > summary'); page.click('#find-ends summary'); page.wait_for_selector('#find-ends .rk'); page.click('#find-oneside summary'); page.wait_for_selector('#find-oneside .rk')
    assert all(names.count(n) == 1 for n in late)
    page = ready(visit(block='oneside.js')); page.click('#find-ends summary'); page.wait_for_function("document.getElementById('find-ends').innerText.includes('did not load')")
    page.unroute('**/*'); page.click('#find-ends summary'); page.click('#find-ends summary'); page.wait_for_selector('#find-ends .rk')
