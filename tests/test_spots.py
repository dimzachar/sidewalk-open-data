"""What the mobility plan of Chania marks at exact places on its sidewalks: in the data, on the card of a street, and in the letters to the municipality."""
from collections import Counter, defaultdict
import json, math, re, sys
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point
import town_files
from conftest import unfold
from test_ask_town import BOX
from test_map import english, ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
sys.path.insert(0, str(ROOT / 'scripts'))
import build_chania as chania
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
FEATURES = json.loads((ROOT / 'data/chania.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
PLACES, LENGTHS = ('obstacle', 'steps', 'raised', 'kiosk'), ('problem', 'rough', 'bad', 'taken', 'broken_off', 'missing')
SIDES = ('left', 'right')

def read(p, d):
    """{kind: [(from, to)]} of one side."""
    return {k.split(':')[0]: [(int(x.split('-')[0]), int(x.split('-')[-1])) for x in k.split(':')[1].split('|')] for k in (p[f'survey_marks_{d}'] or '').split(';') if k}
def text(key, lang='el', **v): return re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), TEXT[key][lang])
def name(kind, n, lang='el'): return text(f"way.{kind}{'.one' if kind in PLACES and n == 1 else ''}.chania", lang, n=n)
def amount(kind, at): return len(at) if kind in PLACES else sum(b - a for a, b in at)
ONCE = {n for n, k in Counter(p['street_name'] for p in ROWS).items() if k == 1}

def stretch(page, wanted):
    f = next(f for f in FEATURES if f['properties']['street_name'] and wanted(f['properties'])); (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#chania/{f['properties']['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=f['properties']['street_name']); unfold(page); return f

at = lambda c: tuple(f'{v:.5f}' for v in c)      # to a metre, as the page joins streets
def ends(f):
    """The other streets with a name at the first and at the last point of a stretch."""
    return [MEET[at(c)] - {f['properties']['street_name']} for c in (f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1])]
MEET = defaultdict(set)
for f in FEATURES:
    if f['properties']['street_name']:
        for c in (f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]): MEET[at(c)].add(f['properties']['street_name'])

def test_every_mark_is_on_its_stretch_and_never_on_a_side_without_a_sidewalk():
    for p in ROWS:
        for d in SIDES:
            v = p[f'survey_marks_{d}']; assert v is None or v, p['id']
            if not v: continue
            here = read(p, d); assert list(here) == [k for k in PLACES + LENGTHS if k in here] and not p['survey_pedestrian_street'], p['id']
            assert p[f'survey_sidewalk_{d}_max_m'] != 0, p['id']
            for k, at in here.items():
                assert at == sorted(at) and all(0 <= a <= b <= math.ceil(p['length_m']) for a, b in at) and all((a == b) == (k in PLACES) for a, b in at), p['id']
                if k in LENGTHS: assert all(x[1] + 1 < y[0] for x, y in zip(at, at[1:])), p['id']

def test_a_mark_on_the_middle_of_the_street_gets_no_side():
    line, there = LineString([(0, 0), (80, 0)]), lambda y: chania.marks([(dict(gid=1, typos='ΕΜΠΟΔΙΟ'), Point(30, y))], [], [True], [line])
    assert there(3)[0] == {(0, 'left'): {'obstacle': [30]}} and there(-3)[0] == {(0, 'right'): {'obstacle': [30]}}
    assert all(not there(y)[0] and there(y)[1] == {'mark on the middle of a street': 1} for y in (0, .02, -.8))
    assert next(p for p in ROWS if p['id'] == 'cha-30')['survey_marks_right'] == 'obstacle:48'      # the plan draws three more on its line

def test_the_page_gives_the_figures_of_the_data():
    n = sum(len(at) for p in ROWS for d in SIDES for k, at in read(p, d).items() if k in PLACES); km = sum(amount(k, at) for p in ROWS for d in SIDES for k, at in read(p, d).items() if k in LENGTHS) / 1000
    assert f'marks {n:,} places and {km:.1f} km' in TEXT['read.chania_marks']['en'] and f'{n:,}'.replace(',', '.') + ' σημεία και ' + f'{km:.1f}'.replace('.', ',') in TEXT['read.chania_marks']['el']
    assert n > 3500      # nearly all of the 3,616 points of the source found their street

def test_every_kind_has_its_texts_and_none_claims_a_width_or_a_date():
    for k in PLACES + LENGTHS:
        for key in (f'way.{k}.chania', *([f'way.{k}.one.chania'] if k in PLACES else [])): assert all(TEXT[key][l] for l in ('en', 'el'))
    assert '(2019)' in TEXT['way.line.chania']['en'] and 'unknown' in TEXT['way.line.chania']['en'] and '(2019)' in TEXT['way.line.chania']['el'] and 'άγνωστο' in TEXT['way.line.chania']['el']

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_says_what_is_marked_and_how_far_from_which_street(visit, lang, locale):
    page = visit(390, 844, town='chania', locale=locale); ready(page, False)
    by = {f['properties']['id']: ends(f) for f in FEATURES if all(read(f['properties'], d) for d in SIDES)}
    for back in (False, True):      # the second is told from its last point, because no other street begins at the first
        f = stretch(page, lambda p: p['id'] in by and by[p['id']][back] and not (back and by[p['id']][0]) and (back or len(read(p, 'left')) > 2)); p = f['properties']
        page.wait_for_selector('#in-way'); said = page.inner_text('#in-way'); m = round(p['length_m']); assert any(n in page.locator('#in-way').inner_html() for n in by[p['id']][back]) and '..' not in said
        for d in SIDES:
            here = read(p, d); first = list(here.items())[:2]; assert ', '.join(name(k, amount(k, at), lang) for k, at in first) + (f' +{len(here) - 2}' if len(here) > 2 else '') in said
            all_ = [x for at in here.values() for ab in at for x in ab]; a, b = min(all_), max(all_); a, b = (max(0, m - b), max(0, m - a)) if back else (a, b)
            assert (text('way.at.chania', lang, a=a) if a == b else text('way.between.chania', lang, a=a, b=b)) in said, (p['id'], d, said)
            assert page.get_attribute(f'#in-way .sd[data-side={d}]', 'aria-label') == TEXT['walk.' + p[d + '_side_is']][lang]
    if lang == 'el': assert not english(page) - {'CC', 'BY'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_a_stretch_without_a_crossing_street_is_measured_from_its_compass_end(visit):
    page = visit(town='chania'); ready(page, False); alone = {f['properties']['id'] for f in FEATURES if any(read(f['properties'], d) for d in SIDES) and not any(ends(f))}
    f = stretch(page, lambda p: p['id'] in alone); said = page.inner_text('#in-way'); (x, y), (u, v) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    end = re.search(r'from its ([\w-]+) end', said)[1]; assert ('north' in end) <= (y > v) and ('south' in end) <= (y < v) and ('east' in end) <= (x > u) and ('west' in end) <= (x < u) and not page.problems

def test_nothing_is_said_where_nothing_is_marked_and_no_other_town_asks_for_it(visit):
    page = visit(town='chania'); ready(page, False); stretch(page, lambda p: not any(read(p, d) for d in SIDES)); assert page.locator('#in-way').count() == 0 and page.evaluate('!!self.Spots')
    page = visit(town='lamia'); ready(page, False); assert not page.evaluate('!!self.Spots') and not page.problems

def letter(page):
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); return page.input_value('#ask-body')

def test_the_map_does_not_wait_for_the_script_after_the_streets(visit):
    """Fetched only once the streets were there, it held up the map of Chania by a round trip to the server, 0.2 s on a phone."""
    page = visit(town=''); held = []; page.goto('about:blank'); page.route('**/chania.json', held.append)
    with page.expect_response('**/spots.js'): page.goto(page.site + '#chania')
    assert held; held[0].continue_(); ready(page, False); assert page.evaluate('!!self.Spots') and not page.problems

def test_a_town_has_the_text_that_brings_the_script_exactly_when_it_has_marks():
    marked = {t for t in town_files.towns(ROOT / 'data') if (f := ROOT / f'data/{t}.csv').exists() and 'survey_marks_left' in f.open(encoding='utf8').readline()}
    assert marked == {k.split('.')[2] for k in TEXT if k.startswith('way.between.')} and 'chania' in marked

@pytest.mark.parametrize('narrow', [True, False])
def test_the_letter_names_every_kind_with_its_place(visit, narrow):
    page = visit(town='chania'); ready(page, False)
    least = lambda p: [p[f'survey_sidewalk_{d}_min_m'] for d in SIDES]
    f = stretch(page, lambda p: p['street_name'] in ONCE and any(read(p, d) for d in SIDES) and None not in least(p) and (min(least(p)) < 1.5) == narrow); p = f['properties']; body = letter(page)
    first, last = ends(f); back = not first and bool(last); m = round(p['length_m'])
    for d in SIDES:
        for k, at in read(p, d).items():
            a, b = min(x[0] for x in at), max(x[1] for x in at); a, b = (max(0, m - b), max(0, m - a)) if back else (a, b)
            assert f"{name(k, amount(k, at))} ({text('way.at.chania', a=a) if a == b else text('way.between.chania', a=a, b=b)})" in body
    assert 'Δείχνουν την κατάσταση του 2019' in body and 'ή πόσο πλάτος μένει εκεί' in body and TEXT['way.source.chania']['el'] in body and '..' not in body and 'μετακιν' not in body and TEXT['ask-town.ask' if narrow else 'ask-town.ask_marked']['el'] in body
    assert not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', body) and not page.problems

@pytest.mark.parametrize('lacks, key, parts', [(False, 'spots_worst', 3), (True, 'spots_two', 2)])
def test_a_long_street_names_the_worst_parts(visit, lacks, key, parts):
    """A street with five marked stretches, and the one with the most, whose letter also names crossings that lack a ramp and so has room for one part less."""
    crossed = {i for x in json.loads((ROOT / 'data/chania-crossings.geojson').read_text(encoding='utf8'))['features'] if x['properties']['ramps'] != 'both_ends' for i in x['properties']['stretches']}; names = {p['street_name'] for p in ROWS if p['id'] in crossed}
    n = Counter(p['street_name'] for p in ROWS if any(read(p, d) for d in SIDES) and (p['street_name'] in names) == lacks); long = n.most_common(1)[0][0] if lacks else next(k for k in n if n[k] == 5)
    page = visit(town='chania'); ready(page, False); stretch(page, lambda p: p['street_name'] == long and any(read(p, d) for d in SIDES)); body = letter(page)
    part = body[body.index(TEXT[f'ask-town.{key}']['el']):].split('\n\n')[0]; assert part.count('\n- ') == parts and not page.problems

@pytest.mark.parametrize('kind', ['school', 'hospital', 'stop'])
def test_the_letters_about_a_place_count_only_what_is_near_it(visit, kind):
    t = json.loads((SITE / f'{kind}/chania.json').read_text(encoding='utf8')); some = [x for x in t['places'] if x.get('spots')]; all_ = {}
    for p in ROWS:
        for d in SIDES: all_.setdefault(p['street_name'], Counter()).update({k: amount(k, at) for k, at in read(p, d).items()})
    for x in t['places']:
        assert all(len(s) == 5 for s in x['streets'])      # a page of an older version reads these
        for i, a, b, kinds in x.get('spots', []):
            assert 0 <= a <= b <= 150 and kinds and all(0 < n <= all_[x['streets'][i][0]][k] + 1 for k, n in kinds)
    if not some: return
    x = max(some, key=lambda x: len(x['spots'])); page = visit(390, 844, town=''); page.goto(f"{page.site}{kind}#chania/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for(); body = page.input_value('#body')
    for i, a, b, kinds in x['spots'][:3]:
        if i < 8: assert f"{a} έως {b} μ.): " + ', '.join(name(k, n) for k, n in kinds) in body or a == b
    assert 'Δείχνουν την κατάσταση του 2019' in body and '..' not in body and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', body) and not page.problems

def test_other_towns_have_no_such_marks():
    for kind in ('school', 'hospital', 'stop'):
        t = json.loads((SITE / f'{kind}/athens.json').read_text(encoding='utf8')); assert 'spots' not in t and not any('spots' in x for x in t['places'])
