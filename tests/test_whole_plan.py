"""The whole street, as planned: worked out again here, from the data, for every named street of some towns, and compared with the page."""
from collections import defaultdict
import json, math, re
from pathlib import Path
import pytest
from shapely.geometry import LineString
from conftest import choose, find
from test_map import ready
from figures import figure

ROOT = Path(__file__).parent.parent
TOWNS = json.loads(re.match(r'// (.*)', (ROOT / 'site/features/whole-plan.js').read_text(encoding='utf8'))[1])['towns']
TEXT = json.loads((ROOT / 'site/text/whole-plan.json').read_text(encoding='utf8'))
WIDTH, GAP = 'city_plan_street_width_m', 300
streets = lambda town: json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']
on_foot = lambda p: bool(p.get('survey_pedestrian_street')) or p['road_class'] in ('pedestrian', 'steps')

def expected(town, WIDTH=WIDTH):
    """For each stretch of a named street: [metres of its street, its smallest and largest planned width, metres without one, whether the name is elsewhere too]."""
    by, out = defaultdict(list), {}
    for f in streets(town):
        if f['properties']['street_name']: by[f['properties']['street_name']].append((f['properties'], f['geometry']['coordinates']))
    for all in by.values():
        k = math.cos(math.radians(all[0][1][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in line]) for _, line in all]; left = set(range(len(all)))
        while left:
            street = [left.pop()]
            for a in street:
                for b in [b for b in left if flat[a].distance(flat[b]) <= GAP]: left.discard(b); street.append(b)
            rows = [all[i][0] for i in street]; walked = [p for p in rows if not on_foot(p)]; w = [p[WIDTH] for p in walked if p[WIDTH]]
            says = [sum(p['length_m'] for p in rows), min(w, default=None), max(w, default=None), sum(p['length_m'] for p in walked if not p[WIDTH]), len(street) < len(all)]
            for p in rows: out[p['id']] = says
    return out

# the function of the feature for every named street of the town
EVERY = '''async town => {
  const { plan } = await import('./features/whole-plan.js'), rows = Data.unpack(await (await fetch(town + '.json')).json()), out = {}, sum = v => v.reduce((s, o) => s + o.m, 0);
  for (const p of rows) if (p.street_name && !out[p.id]) {
    const { parts, elsewhere } = plan(p, rows, tools.onFoot), on = parts.flatMap(o => o.on.map(s => s.p.id)), w = parts.flatMap(o => o.plan || []);
    if (new Set(on).size !== on.length || !on.includes(p.id)) throw Error('a stretch is there twice or not at all: ' + p.street_name);
    for (const id of on) out[id] = [sum(parts), w.length ? Math.min(...w) : null, w.length ? Math.max(...w) : null, sum(parts.filter(o => !o.plan && !o.foot)), elsewhere];
  }
  return out; }'''

@pytest.mark.parametrize('town', ['patras', 'penteli', 'syros-ermoupoli', 'keratsini-drapetsona', 'voula'])
def test_every_street_is_what_the_data_gives(visit, town):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page); got, want = page.evaluate(EVERY, town), expected(town)
    assert got.keys() == want.keys() and len(got) > 300
    off = {i: (got[i], want[i]) for i in want if got[i][1:3] != want[i][1:3] or got[i][4] != want[i][4] or any(abs(got[i][n] - want[i][n]) > 1 for n in (0, 3))}
    assert not off, (len(off), list(off.items())[:3])

@pytest.mark.parametrize('town', TOWNS)
def test_every_town_has_planned_widths_and_none_of_today(town):
    filled = {key for f in streets(town) for key, value in f['properties'].items() if key.endswith(('_width_m', '_class_m', '_left_m', '_right_m')) and value not in (None, '')}
    assert WIDTH in filled and not [key for key in filled if key.startswith('survey')]

def test_every_text_with_a_width_says_that_it_is_planned():
    for key in ('street', 'planned', 'range', 'same', 'nothing', 'blank', 'below', 'width', 'unknown', 'narrowest', 'method', 'written'):
        said = TEXT[f'whole-plan.{key}']
        assert 'plan' in said['en'].lower() and re.search('σχέδι|σχεδί|προβλεπ|προβλέπ', said['el'].lower()), key

def test_every_text_is_used_and_every_text_asked_for_exists():
    script = (ROOT / 'site/features/whole-plan.js').read_text(encoding='utf8'); keys = {k.split('.')[1] for k in TEXT}
    assert keys - {'street'} == {k for k in keys if f'${{name}}.{k}`' in script or f"'{k}'" in script} - {'street'}
    assert set(re.findall(r'\$\{name\}\.(\w+)`', script)) <= keys

def opened(page, street):
    find(page, street); page.click('#feature-street-whole-plan summary'); page.wait_for_selector('#feature-street-whole-plan .rk'); return page.locator('#feature-street-whole-plan')

def longest(town):
    """The street with the most metres of those with several planned widths."""
    want, name = expected(town), {f['properties']['id']: f['properties']['street_name'] for f in streets(town)}
    several = [i for i, (_, low, high, _, elsewhere) in want.items() if low and low < 6 and high > 9 and not elsewhere]
    best = max(several, key=lambda i: want[i][0]); return name[best], want[best]

def test_the_list_gives_the_range_and_opens_the_narrowest_part(visit):
    name, (metres, low, high, blank, _) = longest('patras'); page = visit(town='patras'); ready(page); box = opened(page, name); said = box.inner_text()
    top = page.inner_text('#named'); assert f'{low:.1f}–{high:.1f} m' in top and f'all {round(metres)} m' in top and f'{low:.1f}–{high:.1f} m' not in said      # said once
    assert f'All {round(metres)} m' in said and 'not today’s' in box.locator('.un').inner_text()
    assert 'The plan gives' in top and 'narrowest parts in the plan' in top and f'{low:.1f} m' in page.inner_text('#card dl') and ('no planned width was found' in top) == bool(blank) and page.locator('path.find-band').count() >= box.locator('.rk').count()
    assert abs(sum(float(t.split()[0]) for t in box.locator('.rk > span:last-child').all_inner_texts()) - metres) <= box.locator('.rk').count()
    narrow = box.locator('.rk', has_text=TEXT['whole-plan.narrowest']['en']).first; narrow.click()
    page.wait_for_function("t => [...document.querySelectorAll('#feature-street-whole-plan .rk[aria-current]')].some(b => b.textContent.includes(t))", arg=TEXT['whole-plan.narrowest']['en'])
    assert page.inner_text('#card h3') == name and f'{low:.1f} m' in page.inner_text('#card dl') and not page.problems

def test_it_works_on_a_phone_in_greek_and_stays_away_where_widths_are_of_today_or_between_properties(visit):
    page = visit(width=390, height=800, locale='el-GR', town='patras'); ready(page); box = opened(page, longest('patras')[0])
    assert 'Προβλέπονται' in box.inner_text() and 'μ..' not in box.inner_text() and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for town in ('corfu', 'chania'):
        choose(page, town); page.wait_for_function('t => location.hash === "#" + t', arg=town); assert box.is_hidden()
    assert not page.problems

NAMED = """async town => {
  const { default: { named } } = await import('./features/whole-plan.js'), rows = Data.unpack(await (await fetch(town + '.json')).json()), by = new Map(), out = {};
  for (const p of rows) if (p.street_name) (by.get(p.street_name) || by.set(p.street_name, []).get(p.street_name)).push(p);
  for (const [name, all] of by) { const x = named(all, rows, tools); out[name] = x && x.p.id; }
  return out; }"""

@pytest.mark.parametrize('town', ['patras', 'syros-ermoupoli'])
def test_a_street_that_is_looked_up_opens_where_the_plan_is_narrowest(visit, town):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page); got, want = page.evaluate(NAMED, town), expected(town); by = defaultdict(list)
    for f in streets(town):
        if f['properties']['street_name']: by[f['properties']['street_name']].append(f['properties'])
    assert got.keys() == by.keys() and sum(map(bool, got.values())) > 20
    for name, all in by.items():
        longest = max(want[p['id']][0] for p in all); mine = [p for p in all if longest - want[p['id']][0] < 1]
        if got[name]: p = next(p for p in mine if p['id'] == got[name]); assert p[WIDTH] == want[p['id']][1], name
        else: assert len(mine) == 1 or any(want[p['id']][1] is None for p in mine), name

def test_corfu_speaks_of_property_lines_and_never_of_a_plan(visit):
    lines = json.loads((ROOT / 'site/text/whole-lines.json').read_text(encoding='utf8')); assert {k.split('.')[1] for k in lines} == {k.split('.')[1] for k in TEXT} - {'written'}
    assert not any(re.search('plan|σχέδι|σχεδί|προβλεπ|προβλέπ', t.lower()) for v in lines.values() for t in v.values())
    by = defaultdict(list)
    for f in streets('corfu'):
        p = f['properties']
        if p['street_name']: by[p['street_name']].append(p)
    want = expected('corfu', 'property_line_street_width_m'); name, on = max(((n, v) for n, v in by.items() if want[v[0]['id']][1] and want[v[0]['id']][1] < want[v[0]['id']][2] and not want[v[0]['id']][4]), key=lambda x: want[x[1][0]['id']][0])
    metres, low, high, *_ = want[on[0]['id']]
    for locale, words, dot in (('en-GB', 'Between property lines it is', '.'), ('el-GR', 'Ανάμεσα στις ιδιοκτησίες έχει πλάτος', ',')):
        page = ready(visit(390, 844, town='corfu', locale=locale), False); find(page, name); top = page.inner_text('#named'); w = f'{low:.1f}–{high:.1f}'.replace('.', dot)
        assert words in top and w in top and figure(round(metres), locale[:2]) in top and f'{low:.1f}'.replace('.', dot) in page.inner_text('#card dl')
        page.click('#feature-street-whole-lines summary'); page.locator('#feature-street-whole-lines .rk').first.wait_for(); assert page.locator('#feature-street-whole-plan').is_hidden()
        assert w not in page.inner_text('#feature-street-whole-lines > div > p') and page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems

def test_a_width_that_the_municipality_writes_is_not_called_measured(visit):
    for town, key in (('voula', 'written'), ('patras', 'method')):
        page = ready(visit(town=town), False); find(page, next(f['properties']['street_name'] for f in streets(town) if f['properties']['street_name'] and f['properties'][WIDTH]))
        page.click('#feature-street-whole-plan summary'); page.locator('#feature-street-whole-plan .rk').first.wait_for(); assert TEXT[f'whole-plan.{key}']['en'] in page.inner_text('#feature-street-whole-plan') and not page.problems
