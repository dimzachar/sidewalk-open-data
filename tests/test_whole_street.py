""""The whole street": worked out again here, from the data, for every named street of some towns, and compared with the page."""
from collections import defaultdict
import json, math
from pathlib import Path
import pytest
from shapely.geometry import LineString
import town_files
from conftest import choose, find
from test_ends import divided
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
GAP = 300
LEAST = lambda c: (-1 if c == 'none' else 0 if c[0] in '<≤' else float(c.strip('>≥').split('-')[0]) + (.01 if c[0] == '>' else 0))

def in_class(w): return 'none' if w == 0 else '<1.0' if w < 1 else '1.0-1.5' if w < 1.5 else '1.5-2.1' if w <= 2.1 else '2.1-3.0' if w <= 3 else '>3.0'

def side(p, s):
    """The class of a side, or None for unknown. The study of 2021 is newer than the survey."""
    study, low, high = p.get(f'existing_sidewalk_{s}_min_m'), p.get(f'survey_sidewalk_{s}_min_m'), p.get(f'survey_sidewalk_{s}_max_m')
    if study is not None: return '<1.0' if study == 0 and p[f'existing_sidewalk_{s}_max_m'] else in_class(study)
    if p.get(f'survey_sidewalk_{s}_class_m'): return p[f'survey_sidewalk_{s}_class_m']
    if low == 0 and high: return '<1.0'
    w = p.get(f'outline_sidewalk_{s}_width_m') or p.get(f'basemap_sidewalk_{s}_m') or low
    return None if w is None else in_class(w)

def expected(town, district=None):
    """For each stretch of a named street: (metres of its street, its narrowest class or None, metres with that class, metres with an unread side, whether the name is elsewhere too)."""
    t = TOWNS[town]; names = load(t['names'] + '.json') if 'names' in t else {}; by, out = defaultdict(list), {}
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if name and p['settlement'] == town and district in (None, p.get('district')): by[name].append((p, f['geometry']['coordinates']))
    for all in by.values():
        k = math.cos(math.radians(all[0][1][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in line]) for _, line in all]; left = set(range(len(all)))
        while left:
            street = [left.pop()]
            for a in street:
                for b in [b for b in left if flat[a].distance(flat[b]) <= GAP]: left.discard(b); street.append(b)
            lines = [all[i][1] for i in street]; said = []
            for i in street:
                p, line = all[i]
                if p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps'): said.append((p['length_m'], [])); continue
                v = {s: side(p, s) for s in ('left', 'right')}
                if not any(v.values()) and p.get('survey_sidewalk_narrower_m') is not None: said.append((p['length_m'], [in_class(p['survey_sidewalk_narrower_m']), in_class(p['survey_sidewalk_wider_m'])])); continue
                said.append((p['length_m'], [c for s, c in v.items() if not (c in (None, 'none') and divided(line, s, [o for o in lines if o is not line]))]))
            read = {c for _, v in said for c in v if c}; low = min(read, key=LEAST, default=None)
            for i in street: out[all[i][0]['id']] = (round(sum(m for m, _ in said)), low, round(sum(m for m, v in said if low and low in v)), round(sum(m for m, v in said if None in v)), len(street) < len(all))
    return out

# the function of the feature for every named street of the town, with the tools that the page hands it
EVERY = '''async file => {
  const { whole, classes, unread } = await import('./features/whole-street.js'), least = c => c === 'none' ? -1 : '<≤'.includes(c[0]) ? 0 : parseFloat(c.replace(/[>≥]/, '')) + (c[0] === '>' ? .01 : 0);
  let rows = Data.unpack(await (await fetch(file + '.json')).json()); const town = document.getElementById('town').dataset.town, out = {}, sum = v => v.reduce((s, o) => s + o.m, 0);
  rows = rows.filter(p => p.settlement === town); if (window.names) for (const p of rows) p.street_name = names[p.id];
  for (const p of rows) if (p.street_name && !out[p.id]) {
    const { parts, elsewhere } = whole(p, rows, tools), low = [...new Set(parts.flatMap(classes))].sort((a, b) => least(a) - least(b))[0] ?? null, on = parts.flatMap(o => o.on.map(s => s.p.id));
    if (new Set(on).size !== on.length || !on.includes(p.id)) throw Error('a stretch is there twice or not at all: ' + p.street_name);
    for (const id of on) out[id] = [sum(parts), low, sum(parts.filter(o => classes(o).includes(low))), sum(parts.filter(unread)), elsewhere].map(v => typeof v === 'number' ? Math.round(v) : v);
  }
  return out; }'''

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('athens', '1'), ('rafina', None), ('larissa', None), ('thessaloniki', None), ('ilioupoli', None), ('lamia', None)])
def test_every_street_is_what_the_data_gives(visit, town, district):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(f'{page.site}#{town}' + (f'-{district}' if district else '')); ready(page); t = TOWNS[town]
    if 'names' in t: page.evaluate("async f => { window.names = await (await fetch(f + '.json')).json(); }", t['names'])
    got, want = page.evaluate(EVERY, t.get('file', 'segments') + (f'-{district}' if district else '')), expected(town, district)
    assert got.keys() == want.keys()
    off = {i: (got[i], want[i]) for i in want if got[i][1] != want[i][1] or got[i][4] != want[i][4] or any(abs(got[i][n] - want[i][n]) > 1 for n in (0, 2, 3))}
    assert not off, (len(off), list(off.items())[:3])

def opened(page, street):
    find(page, street); page.click('#feature-street-whole-street summary'); page.wait_for_selector('#feature-street-whole-street .rk'); return page.locator('#feature-street-whole-street')

def test_the_list_goes_along_the_street_and_opens_each_part(visit):
    page = visit(); page.goto('about:blank'); page.goto(page.site + '#athens-1'); ready(page); box = opened(page, 'Ακαδημίας'); titles = box.locator('.rk > span > b:first-child').all_inner_texts()
    assert 'from its north end' in box.inner_text() and titles[0].endswith('Κιάφας') and titles[-1].endswith('Βασιλίσσης Σοφίας')
    assert all(a.split(' to ')[1] == b.split(' to ')[0] for a, b in zip(titles, titles[1:]))       # each part begins where the one before it ends
    assert 'Narrowest: 1.0–2.0 m' in box.inner_text() and page.locator('path.find-band').count() > len(titles)
    here = box.locator('[aria-current]'); assert here.count() == 1 and 'Shown in the card' in here.inner_text()
    last = box.locator('.rk').last; last.click(); page.wait_for_function("document.querySelector('#feature-street-whole-street .rk:last-of-type').hasAttribute('aria-current')")
    assert page.inner_text('#card h3') == 'Ακαδημίας' and not page.problems

def test_it_works_on_a_phone_in_greek_and_stays_away_without_sidewalk_widths(visit):
    page = ready(visit(width=390, height=800, locale='el-GR')); box = opened(page, 'Πλαστήρα')
    assert 'Στενότερο' in box.inner_text() and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    choose(page, 'heraklion'); page.wait_for_function("location.hash === '#heraklion'"); assert box.is_hidden() and not page.problems
