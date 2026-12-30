""""A wider sidewalk close by": the streets it names are worked out again here, from the data, for every stretch of some towns that gets it."""
from collections import defaultdict
import json, math
from pathlib import Path
import pytest
from shapely import STRtree
from shapely.geometry import LineString
import town_files
from conftest import find, many, street_of
from test_ask_town import tight
from test_map import ready
from test_whole_street import in_class, side

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
BOX = '#feature-street-wider-nearby'

def wide(c): return bool(c) and c[0] not in 'n<≤' and float(c.lstrip('>≥').split('-')[0]) >= 1.5
def foot(p): return p.get('survey_pedestrian_street') or p.get('road_class') == 'pedestrian'
def steps(p): return p.get('survey_steps') or p.get('road_class') == 'steps'

def widths(p):
    two = [side(p, 'left'), side(p, 'right')]
    return two if any(two) or p.get('survey_sidewalk_narrower_m') is None else [in_class(p['survey_sidewalk_narrower_m']), in_class(p['survey_sidewalk_wider_m'])]

def expected(town, district=None):
    """For each stretch with a tight side: 'here' when it has a wide one too, else {street: metres away} of those along it, or (streets that can be the nearest, metres) in any direction, or None."""
    t = TOWNS[town]; names = load(t['names'] + '.json') if 'names' in t else {}; all, out = [], {}
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if name and p['settlement'] == town: all.append((p, name, f['geometry']['coordinates']))
    good = [(name, line) for p, name, line in all if not steps(p) and (foot(p) or any(map(wide, widths(p))))]
    k0 = math.cos(math.radians(all[0][2][0][1])) * 111320; tree = STRtree([LineString([(x * k0, y * 110950) for x, y in line]) for _, line in good])
    for p, name, line in all:
        if district not in (None, p.get('district')): continue      # the wide streets may be in any district
        if steps(p) or foot(p) or not any(c and tight(c) for c in widths(p)): continue
        if any(map(wide, widths(p))): out[p['id']] = 'here'; continue
        k = math.cos(math.radians(line[0][1])) * 111320; flat = lambda l: [(x * k, y * 110950) for x, y in l]; own = flat(line)
        others = [good[i] for i in tree.query(LineString([(x * k0, y * 110950) for x, y in line]).buffer(520)) if good[i][0] != name]
        (ax, ay), (bx, by) = own[0], own[-1]; long = math.dist(own[0], own[-1]); parts = defaultdict(list)
        for n, l in others if long else ():
            at = [(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / long, ((y - ay) * (bx - ax) - (x - ax) * (by - ay)) / long) for x, y in flat(l)]       # along the stretch, and away from it
            for a, b in zip(at, at[1:]):
                if a == b or abs((math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + 90) % 180 - 90) > 30: continue
                (s, off), (e, off2) = sorted([a, b]); low, high = max(0, s), min(long, e)
                if high > low and abs(d := off + (off2 - off) * ((low + high) / 2 - s) / (e - s)) <= 150: parts[n].append((low, high, abs(d)))
        found = {}
        for n, v in parts.items():
            points = sorted({x for a, b, _ in v for x in (a, b)}); beside = sum(b - a for a, b in zip(points, points[1:]) if any(s <= a and b <= e for s, e, _ in v))
            if beside >= long / 2 - 1e-6: found[n] = [d for a, b, d in v if b - a >= max(y - x for x, y, _ in v) - .01]
        if found: out[p['id']] = found; continue
        near = [(LineString(own).distance(LineString(flat(l))), n) for n, l in others]; least = min(near, default=(501,))[0]
        out[p['id']] = ({n for d, n in near if d <= least + .01}, least) if least <= 500 else None
    return out

# the feature, called for every stretch under which the page offers it, with the tools that the page hands it
EVERY = '''async ([file, part]) => {
  const { default: feature } = await import('./features/wider-nearby.js'), town = document.getElementById('town').dataset.town, out = {}, marks = L.layerGroup();
  Object.assign(TEXT, await (await fetch('features/wider-nearby.json')).json());
  const rows = Data.unpack(await (await fetch(file + '.json')).json()).filter(p => p.settlement === town), tight = c => c === 'none' || !'>≥'.includes(c[0]) && +c.replace(/^[<≤]/, '').split('-').at(-1) <= 1.5;
  if (window.names) for (const p of rows) p.street_name = names[p.id];
  for (const p of rows) {
    if (!p.street_name || tools.onFoot(p) || ['pedestrian', 'steps'].includes(p.road_class) || !(tools.sides(p).some(c => c && tight(c)) || p.survey_sidewalk_narrower_m < 1.5)) continue;
    const box = document.createElement('div'); marks.clearLayers(); document.body.append(box); await feature.street(box, { ...tools, spell: n => n.replace('&', '&amp;'), town, part, rows, street: p, marks });
    box.remove(); out[p.id] = { say: box.querySelector('p').textContent, text: box.textContent, rows: [...box.querySelectorAll('.rk')].map(r => [r.querySelector('b').textContent, r.lastElementChild.textContent]) };
  }
  return out; }'''

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('athens', '3'), ('athens', '5'), ('larissa', None), ('thessaloniki', None), ('lamia', None), ('chalandri', None), ('piraeus', None)])
def test_it_names_the_streets_that_the_data_gives(visit, town, district):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(f'{page.site}#{town}' + (f'-{district}' if district else '')); ready(page); t = TOWNS[town]
    if 'names' in t: page.evaluate("async f => { window.names = await (await fetch(f + '.json')).json(); }", t['names'])
    got, want = many(page, EVERY, [t.get('file', 'segments') + (f'-{district}' if district else ''), district]), expected(town, district)
    assert got and got.keys() == want.keys(); metres = lambda said: 0 if said == 'meets it' else int(said.removesuffix(' m'))
    for i, g in got.items():
        w = want[i]; assert 'undefined' not in g['text'] and 'NaN' not in g['text'] and 'wider-nearby.' not in g['text']
        if w == 'here': assert 'already has' in g['say'] and not g['rows']
        elif w is None: assert '500 m away' in g['say'] and not g['rows']
        elif isinstance(w, dict):
            assert 'run along' in g['say'] and {n for n, _ in g['rows']} == set(w), (i, g, w)
            away = [metres(m) for _, m in g['rows']]; assert away == sorted(away) and all(any(abs(metres(m) - d) <= 1 for d in w[n]) for n, m in g['rows']), (i, g, w)
        else: assert 'in any direction' in g['say'] and len(g['rows']) == 1 and g['rows'][0][0] in w[0] and abs(metres(g['rows'][0][1]) - w[1]) <= 1, (i, g, w)
    assert not page.problems

def test_a_visitor_opens_the_wider_street_from_the_list(visit):
    page = visit(); p = next(i for i, w in expected('ilioupoli').items() if isinstance(w, dict))
    f = next(f for f in load('ilioupoli.geojson')['features'] if f['properties']['id'] == p); lon, lat = f['geometry']['coordinates'][0]
    page.goto('about:blank'); page.goto(f'{page.site}#ilioupoli/{p}/{lat},{lon}'); ready(page); page.click(f'{BOX} summary'); row = page.locator(f'{BOX} .rk').first; row.wait_for()
    assert page.locator('path.find-band').count() and any(w in row.inner_text() for w in (' m', 'Pedestrian street')) and 'To the ' in row.inner_text(); name = street_of(row); row.click()
    page.wait_for_function("n => { const h = document.querySelector('#card h3'); return (h.querySelector('[title]')?.title || h.textContent) === n; }", arg=name)
    assert not page.problems

def test_it_fits_on_a_phone_in_greek_and_stays_away_from_planned_widths(visit):
    page = ready(visit(width=320, height=700, locale='el-GR')); find(page, 'Νικολάου Πλαστήρα'); page.click(f'{BOX} summary'); page.wait_for_selector(f'{BOX} > div > p')
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 320
    page.goto('about:blank'); page.goto(f'{page.site}#heraklion'); ready(page); assert page.locator(BOX).is_hidden() and not page.problems
