"""Things that can be moved out of a wheelchair's way on a wide sidewalk (Athens): the letters about a street, a school, a hospital and a stop ask to clear them first. Worked out again from the data."""
import json, os, re
from collections import defaultdict
from pathlib import Path
import pytest
from conftest import ask_once, many, plain
from pyproj import Transformer
from shapely.geometry import LineString, Point
import town_files
from test_ask_town import WORDS
from test_letters_as_read import asked_first
from test_map import ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
ROWS = [f['properties'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']]
CAN, SIDES = {'private', 'stalls', 'tables'}, ('left', 'right')
LOOSE = {(p['id'], d): (p, kinds) for p in ROWS for d in SIDES if p[f'survey_sidewalk_{d}_class_m'] == '>2.0' and (kinds := CAN & set((p[f'survey_obstacles_{d}'] or '').split(';')))}

def filled(key, l, **v):
    """A text as a pattern: a number that is not given is any number."""
    return re.sub(r'\\\{(\w+)\\\}', lambda m: re.escape(str(v[m[1]])) if m[1] in v else r'(?P<%s>[^\n]+?)' % m[1], re.escape(TEXT[key][l]))

def found(name, said, l, **v):
    """The request, and the text with the metres. In a longer letter the request says where, and only the metres follow."""
    return next(((a, b) for x, y in (('ask_loose_at', 'loose_short'), ('ask_loose', 'loose')) if (a := re.search(filled(f'{name}.{x}', l), said)) and (b := re.search(filled(f'{name}.{y}', l, **v), said))), (None, None))

# the letters for these stretches of a district, by the name of the street
EVERY = '''async ([part, ids]) => {
  const { default: feature } = await import('./features/ask-town.js'), out = {}; Object.assign(TEXT, await (await fetch('features/ask-town.json')).json());
  const rows = Data.unpack(await (await fetch(`athens-${part}.json`)).json()), tight = c => c === 'none' || !'>≥'.includes(c[0]) && +c.replace(/^[<≤]/, '').split('-').at(-1) <= 1.5;
  for (const p of rows) if (ids.includes(p.id)) { const box = document.createElement('div'); await feature.street(box, { ...tools, tight, town: 'athens', part, rows, street: p }); const el = box.querySelector('textarea')?.value; if (el) out[p.street_name] = { el, en: box.querySelector('#ask-english').textContent }; }
  return out; }'''

def test_only_athens_names_things_that_can_be_moved():
    towns = town_files.towns(ROOT / 'data'); assert {t: set(m['loose']) for t, m in towns.items() if 'loose' in m} == {'athens': CAN}

@pytest.mark.parametrize('part', list('1234567'))
def test_the_letter_about_a_street_asks_to_clear_them_first(visit, part):
    on, first = defaultdict(list), {}; rebuilt = town_files.rebuilt(ROOT / 'data')      # no letter is offered for those
    for (_, _), (p, kinds) in LOOSE.items():
        if str(p['district']) == part and p['street_name'] and p['id'] not in rebuilt: on[p['street_name']].append((p['length_m'], kinds)); first.setdefault(p['street_name'], p['id'])
    others = sorted({p['street_name'] for p in ROWS if str(p['district']) == part and p['street_name'] and p['id'] not in rebuilt} - set(on))[:15]
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript')); page.goto('about:blank'); page.goto(f'{page.site}#athens-{part}'); ready(page)
    ask_once(page); letters = many(page, EVERY, [part, [*first.values(), *(next(p['id'] for p in ROWS if p['street_name'] == n and str(p['district']) == part) for n in others)]]); assert set(on) <= set(letters) and not page.problems
    if os.environ.get('SHOW'): Path(f"{os.environ['SHOW']}-{part}.json").write_text(json.dumps(letters, ensure_ascii=False), encoding='utf8')
    for name, both in letters.items():
        for l, said in both.items():
            assert len(said.split()) <= WORDS and not re.search(r'undefined|NaN|null|[{}<>]', said), (name, len(said.split()))
            asked, counted = found('ask-town', said, l)
            if name not in on: assert not asked and not counted; continue
            asked_first(said, [asked[0]], TEXT['ask-town.forward'][l])
            assert set(asked['kinds'].split(', ')) == {TEXT[f'way.{k}.athens'][l] for _, kinds in on[name] for k in kinds}, name
            # a street name can be there twice in a district, far apart, and the letter is about one of them
            assert 0 < int(counted['n']) <= sum(m for m, _ in on[name]) + 1, name

@pytest.mark.parametrize('kind', ['school', 'hospital', 'stop'])
def test_the_letter_about_a_place_does_too(visit, kind):
    t = json.loads((ROOT / f'_site/{kind}/athens.json').read_text(encoding='utf8')); has = [s for s in t['places'] if s.get('loose')]; assert has and len(has) < len(t['places'])
    named = defaultdict(float)
    for p, _ in LOOSE.values(): named[p['street_name']] += p['length_m']
    for s in has:
        for name, m, kinds in s['loose']: assert set(kinds) <= CAN and 0 < m <= named[plain(name)] + 1
    page = visit(town='')
    for s in [*sorted(has, key=lambda s: -len(s['streets']))[:8], next(s for s in t['places'] if s['streets'] and not s.get('loose'))]:
        page.goto('about:blank'); page.goto(f"{page.site}{kind}#athens/{s['at'][0]},{s['at'][1]}"); page.locator('#body').wait_for(); said = page.input_value('#body'); assert len(said.split()) <= WORDS
        asked, counted = found('school', said, 'el', near=150)
        if not s.get('loose'): assert not asked and not counted; continue
        asked_first(said, [asked[0]], TEXT['school.forward']['el']); assert int(counted['n']) == sum(m for _, m, _ in s['loose']) and any(x in asked[0] + said.split(counted[0])[1].split('\n\n')[0] for x in ([s['loose'][0][0]] if plain(s['loose'][0][0]) else [s['loose'][0][0]['el'], TEXT['school.on_nameless']['el']]))
        assert set(asked['kinds'].split(', ')) == {TEXT[f'way.{k}.athens']['el'] for _, _, kinds in s['loose'] for k in kinds}
    assert not page.problems

@pytest.mark.parametrize('kind', ['school', 'hospital', 'stop'])
def test_every_place_with_such_things_nearby_has_them(kind):
    """The blocks of the drawing are those that count, so a place without any has no such block within its 150 m, also counted by straight distance."""
    to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform; t = json.loads((ROOT / f'_site/{kind}/athens.json').read_text(encoding='utf8'))
    lines = {f['properties']['id']: LineString([to_m(*c) for c in f['geometry']['coordinates']]) for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']}
    on = defaultdict(set)
    for i, d in LOOSE: on[LOOSE[i, d][0]['street_name']].add(i)
    for s in t['places']:
        if s['ground']: continue      # a place with grounds is measured from their edge
        at = Point(to_m(s['at'][1], s['at'][0])); near = {n for n, ids in on.items() if any(lines[i].intersection(at.buffer(149)).length > 12 for i in ids)}
        assert near <= {plain(n) for n, *_ in s.get('loose', [])} and all(any(lines[i].distance(at) < 151 for i in on[plain(n)]) for n, *_ in s.get('loose', [])), s['name']

def test_a_letter_keeps_its_requests_when_it_is_shortened(visit):
    """Fewer streets in a long letter can leave out the only one without a guide path or a ramp. The request stays while any shorter way to say it all fits. No street is called the main one."""
    t = json.loads((ROOT / '_site/school/athens.json').read_text(encoding='utf8')); page = visit(town='')
    for at in ([38.00292, 23.72574], [37.98727, 23.7239], [37.99932, 23.74636], [37.99057, 23.72165], [37.99954, 23.74654]):
        s = next(s for s in t['places'] if s['at'] == at); assert s['loose'] and s['guide']
        page.goto('about:blank'); page.goto(f'{page.site}school#athens/{at[0]},{at[1]}'); page.locator('#body').wait_for(); said = page.input_value('#body')
        assert TEXT['school.ask_both']['el'] in said and TEXT['school.forward']['el'] in said and len(said.split()) <= WORDS and 'κυρίως' not in said, at
        if not plain(s['loose'][0][0]): assert TEXT['school.on_nameless']['el'] in said
    assert not page.problems
