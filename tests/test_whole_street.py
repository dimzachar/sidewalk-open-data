""""The whole street": worked out again here, from the data, for every named street of some towns, and compared with the page."""
from collections import defaultdict
import json, math
from pathlib import Path
import pytest
from shapely.geometry import LineString
import town_files
from conftest import choose, find
from test_ends import divided, next_door
from test_map import ready
from figures import figure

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
    if p.get(f'visit_sidewalk_{s}_min_m') is not None: return in_class(p[f'visit_sidewalk_{s}_min_m'])
    if low == 0 and high: return '<1.0'
    w = p.get(f'outline_sidewalk_{s}_width_m') or p.get(f'basemap_sidewalk_{s}_m') or low
    return None if w is None else in_class(w)

def expected(town, district=None):
    """For each stretch of a named street: (metres of its street, its narrowest class or None, metres with that class, metres with an unread side, whether the name is elsewhere too, metres for pedestrians only)."""
    t = TOWNS[town]; names = load(t['names'] + '.json') if 'names' in t else {}; by, out = defaultdict(list), {}; away = next_door(town, district)
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if name and p['settlement'] == town and district in (None, p.get('district')): by[name].append((p, f['geometry']['coordinates']))
    for name, all in by.items():
        k = math.cos(math.radians(all[0][1][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in line]) for _, line in all]; left = set(range(len(all)))
        while left:
            street = [left.pop()]
            for a in street:
                for b in [b for b in left if flat[a].distance(flat[b]) <= GAP]: left.discard(b); street.append(b)
            lines = [all[i][1] for i in street]; said = []; foot = 0
            for i in street:
                p, line = all[i]
                if p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps'): said.append((p['length_m'], [])); foot += p['length_m']; continue
                v = {s: side(p, s) for s in ('left', 'right')}
                if not any(v.values()) and p.get('survey_sidewalk_narrower_m') is not None: said.append((p['length_m'], [in_class(p['survey_sidewalk_narrower_m']), in_class(p['survey_sidewalk_wider_m'])])); continue
                said.append((p['length_m'], [c for s, c in v.items() if not (c in (None, 'none') and divided(line, s, [o for o in lines if o is not line] + away[name]))]))
            read = {c for _, v in said for c in v if c}; low = min(read, key=LEAST, default=None)
            for i in street: out[all[i][0]['id']] = (round(sum(m for m, _ in said)), low, round(sum(m for m, v in said if low and low in v)), round(sum(m for m, v in said if None in v)), len(street) < len(all), round(foot))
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
    assert 'from its north end' in box.inner_text() and titles[0].endswith('Kiafas') and titles[-1].endswith('Vasilissis Sofias')
    assert all(a.split(' to ')[1] == b.split(' to ')[0] for a, b in zip(titles, titles[1:]))       # each part begins where the one before it ends
    assert 'Narrowest: 1.0–2.0 m' in page.inner_text('#named') and 'Narrowest: ' not in box.inner_text() and \
        page.locator('path.find-band').count() > len(titles)
    here = box.locator('[aria-current]'); assert here.count() == 1 and 'Shown in the card' in here.inner_text()
    last = box.locator('.rk').last; last.click(); page.wait_for_function("document.querySelector('#feature-street-whole-street .rk:last-of-type').hasAttribute('aria-current')")
    assert page.inner_text('#card h3') == 'Ακαδημίας' and not page.problems

def test_it_works_on_a_phone_in_greek_and_stays_away_without_sidewalk_widths(visit):
    page = ready(visit(width=390, height=800, locale='el-GR')); box = opened(page, 'Πλαστήρα')
    assert 'Στενότερο' in box.inner_text() and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    choose(page, 'heraklion'); page.wait_for_function("location.hash === '#heraklion'"); assert box.is_hidden() and not page.problems

# what opens for every name of the town when it is looked up: {name: [id of the stretch, metres, narrowest class, whether other streets have the name] or null}
NAMED = '''async file => {
  const { default: { named }, whole, classes } = await import('./features/whole-street.js'); let rows = Data.unpack(await (await fetch(file + '.json')).json()); const town = document.getElementById('town').dataset.town, by = new Map(), out = {};
  rows = rows.filter(p => p.settlement === town); if (window.names) for (const p of rows) p.street_name = names[p.id];
  for (const p of rows) if (p.street_name) (by.get(p.street_name) || by.set(p.street_name, []).get(p.street_name)).push(p);
  for (const [name, all] of by) { const x = named(all, rows, tools); out[name] = x && [x.p.id, x.on.size]; }
  return out; }'''

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('athens', '1'), ('rafina', None), ('larissa', None), ('thessaloniki', None), ('piraeus', None)])
def test_a_street_that_is_looked_up_opens_at_its_narrowest_known_stretch(visit, town, district):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(f'{page.site}#{town}' + (f'-{district}' if district else '')); ready(page); t = TOWNS[town]
    if 'names' in t: page.evaluate("async f => { window.names = await (await fetch(f + '.json')).json(); }", t['names'])
    got, want = page.evaluate(NAMED, t.get('file', 'segments') + (f'-{district}' if district else '')), expected(town, district)
    names = load(t['names'] + '.json') if 'names' in t else {}; by = defaultdict(list)
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if name and p['settlement'] == town and district in (None, p.get('district')): by[name].append(p)
    assert got.keys() == by.keys() and sum(map(bool, got.values())) > 5
    for name, all in by.items():
        longest = max(want[p['id']][0] for p in all); mine = [p for p in all if abs(want[p['id']][0] - longest) <= 1]
        if got[name] is None: assert len(mine) == 1 or any(want[p['id']][1] is None for p in mine), name; continue
        p = next(p for p in all if p['id'] == got[name][0]); assert p in mine, name
        two = [side(p, s) for s in ('left', 'right')]
        if not any(two): two = [in_class(p['survey_sidewalk_narrower_m']), in_class(p['survey_sidewalk_wider_m'])]
        assert want[p['id']][1] in two and got[name][1] > 1, name

def test_the_card_of_a_looked_up_street_starts_with_the_whole_street(visit):
    for locale, low, below in (('en-GB', 'Narrowest: under 1.0 m', 'Below is one of'), ('el-GR', 'Στενότερο σημείο: κάτω από 1,0 μ.', 'Πιο κάτω είναι')):
        page = visit(390, 844, locale=locale, town='athens-1'); ready(page, False); find(page, 'Σόλωνος'); said = page.inner_text('#named')
        want = expected('athens', '1')[page.url.split('/')[-2]]; assert want[1] == '<1.0'
        assert low in said and below in said and all(figure(n, locale[:2]) in said for n in (want[0], want[2], want[3]))
        assert page.locator('#card h3').bounding_box()['y'] < page.locator('#named').bounding_box()['y'] < page.locator('#card .t').bounding_box()['y']
        # the fold-out does not say them again. They stay for another stretch of the street, which is not called the narrowest without need
        page.click('#feature-street-whole-street summary'); box = page.locator('#feature-street-whole-street'); box.locator('.rk').first.wait_for()
        assert low not in box.inner_text(); box.locator('.rk:not([aria-current])').first.click(); page.wait_for_function("t => !document.getElementById('named').textContent.includes(t)", arg=below)
        page.click('#street-close'); assert page.locator('#named').count() == 0 and not page.problems

@pytest.mark.parametrize('district, street', [('6', 'Φωκίωνος Νέγρη'), ('1', 'Ερμού')])      # in one district, and in several
def test_the_card_says_how_much_of_the_street_is_for_pedestrians(visit, district, street):
    page = visit(390, 844, locale='el-GR', town=f'athens-{district}'); ready(page, False); find(page, street); want = expected('athens')[page.url.split('/')[-2]]; whole, foot = want[0], want[5]
    assert foot > whole / 2 and f'{figure(whole, "el")} μ. Τα {figure(foot, "el")} μ. είναι πεζόδρομος ή σκάλες. Στενότερο σημείο:' in page.inner_text('#named') and not page.problems

def test_the_line_in_greek_ends_with_one_full_stop(visit):
    page = visit(locale='el-GR', town='athens-1'); ready(page, False); find(page, 'Διονυσίου Αρεοπαγίτου'); said = page.inner_text('#named'); assert 'ίδια κατηγορία πλάτους: ' in said and 'μ.' in said and '..' not in said and not page.problems

def test_a_stretch_from_a_link_has_no_such_line(visit):
    page = ready(visit(town='athens-1'), False); find(page, 'Σόλωνος'); assert page.locator('#named').count() == 1
    link = page.url; page.goto('about:blank'); page.goto(link); page.locator('#card h3').wait_for(); assert page.locator('#named').count() == 0 and not page.problems
    page.click('#street-more > summary'); page.click('#feature-street-whole-street summary'); page.locator('.rk').first.wait_for(); assert 'Narrowest: under 1.0 m' in page.inner_text('#feature-street-whole-street')      # so the fold-out says it

def test_a_street_still_opens_when_the_script_does_not_load(visit):
    page = ready(visit(town='athens-1', block='features/whole-street.js'), False); find(page, 'Σόλωνος')
    assert page.locator('#named').count() == 0 and page.locator('#card .t').count()

# --- a street of Athens in all its districts

CITY = json.loads((ROOT / '_site/athens-city-streets.json').read_text(encoding='utf8'))

def test_the_file_of_the_whole_town_is_what_the_data_gives():
    want, name, at = expected('athens'), {}, {}
    for f in load('athens.geojson')['features']: name[f['properties']['id']] = f['properties']['street_name']; at[f['properties']['id']] = f['properties']['district']
    districts = defaultdict(set)
    for i, n in name.items(): districts[n].add(at[i])
    assert set(CITY) == {n for n, d in districts.items() if n and len(d) > 1}
    for n, streets in CITY.items():
        for m, low, more, thin, missing, where, ids, foot in streets:
            for i in ids:
                a = want[i]; assert name[i] == n and low == a[1] and a[4] == (len(streets) > 1) and all(abs(x - y) <= 1 for x, y in ((m, a[0]), (thin, a[2] if low else 0), (missing, a[3]), (foot, a[5]))), n
            assert set(where) <= districts[n] and bool(where) == bool(low)

def test_the_page_works_out_the_same_from_all_districts(visit):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(page.site + '#athens-1'); ready(page)
    got = page.evaluate("""async names => { const { whole, classes, unread } = await import('./features/whole-street.js'), sum = v => v.reduce((s, o) => s + o.m, 0), out = {};
        const rows = (await Promise.all([1, 2, 3, 4, 5, 6, 7].map(async n => Data.unpack(await (await fetch(`athens-${n}.json`)).json())))).flat().filter(p => names[p.street_name]);
        for (const streets of Object.values(names)) for (const r of streets) { const { parts } = whole(rows.find(p => p.id === r[6][0]), rows, tools), on = new Set(parts.flatMap(o => o.on.map(s => s.p.id)));
            out[r[6][0]] = [Math.round(sum(parts)), Math.round(sum(parts.filter(o => r[1] && classes(o).includes(r[1])))), Math.round(sum(parts.filter(unread))), new Set(parts.flatMap(classes)).size > 1, r[6].every(i => on.has(i)), Math.round(sum(parts.filter(o => o.foot)))]; }
        return out; }""", CITY)
    for streets in CITY.values():
        for m, low, more, thin, missing, where, ids, foot in streets:
            a = got[ids[0]]; assert a[3] == bool(more) and a[4] and all(abs(x - y) <= 1 for x, y in ((m, a[0]), (thin, a[1]), (missing, a[2]), (foot, a[5]))), ids

def test_the_card_sums_up_a_street_in_all_districts_and_says_where_it_is_narrowest(visit):
    LEVEL = lambda c: LEAST(c) if c else 99
    here = {d: expected('athens', d) for d in '1234567'}
    name, row, d = next((n, r, d) for n, streets in CITY.items() if len(streets) == 1 for r in streets for d, i in ((d, i) for i in r[6] for d in here if i in here[d]) if r[1] and r[2] and d not in r[5] and here[d][i][1])
    for locale, says, lead in (('en-GB', 'in another district', 'The whole street, '), ('el-GR', 'σε άλλη δημοτική κοινότητα', 'Ολόκληρος ο δρόμος, ')):
        page = ready(visit(390, 844, locale=locale, town=f'athens-{d}'), False); page.fill('#town', name); page.locator(f'#town-list li[data-street="{name}"][data-part="{d}"]').click(); said = page.locator('#named').inner_text()
        lang = page.get_attribute('html', 'lang'); assert said.startswith(f'{lead}{figure(row[0], lang)}') and says in said and figure(row[3], lang) in said and page.input_value('#part') == d
        assert all(page.evaluate("k => TEXT[k][document.documentElement.lang]", f'part.athens.{n}') in said for n in row[5]) and 'district,' not in said.split('.')[0]
        page.click('#lang'); assert says not in page.inner_text('#named') and not page.problems

def test_without_that_file_the_card_speaks_of_the_district(visit):
    page = ready(visit(town='athens-1', block='athens-city-streets.json'), False); find(page, 'Σόλωνος'); assert 'The whole street in this district, ' in page.inner_text('#named')
