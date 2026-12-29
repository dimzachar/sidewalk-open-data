"""Vehicles parked illegally on the sidewalk, as the mobility plan of Chania counted them: in the data, on the card of a street, and in the letters to the municipality."""
from collections import Counter, defaultdict
import json, re, sys
from pathlib import Path
import pytest
from shapely.geometry import LineString
import town_files
from conftest import unfold
from test_ask_town import BOX
from test_cant_pass import numbers
from test_map import english, ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
sys.path.insert(0, str(ROOT / 'scripts'))
import build_chania as chania
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
FEATURES = json.loads((ROOT / 'data/chania.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
SIDES = ('left', 'right')
KINDS = ('school', 'hospital', 'stop')
ASK = {'street': 'ask-town.ask_vehicles', **{k: 'school.ask_vehicles' for k in KINDS}}
stood = lambda p, d: p[f'survey_parked_on_sidewalk_{d}']
block = lambda p, d: p[f'survey_parked_block_{d}']
BLOCKS = defaultdict(list)
for p in ROWS:
    for d in SIDES:
        if stood(p, d): BLOCKS[block(p, d)].append((p, d))
COUNT = {b: stood(*on[0]) for b, on in BLOCKS.items()}
OF = defaultdict(set)      # the counts of each street
for b, on in BLOCKS.items(): OF[on[0][0]['street_name']].add(b)

def text(key, lang='el', **v): return re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), TEXT[key][lang])
def clean(body): return '..' not in body and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', body)

def stretch(page, wanted):
    f = next(f for f in FEATURES if f['properties']['street_name'] and wanted(f['properties'])); at = LineString(f['geometry']['coordinates']).interpolate(.5, normalized=True)
    page.goto('about:blank'); page.goto(f"{page.site}#chania/{f['properties']['id']}/{at.y:.5f},{at.x:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=f['properties']['street_name']); unfold(page); return f['properties']

def letter(page):
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); return page.input_value('#ask-body')

def test_every_count_of_the_plan_is_there_once():
    assert sum(COUNT.values()) == sum(n[1] for n in chania.ZONES.values()) == 150 and [sum(n[k] for n in chania.ZONES.values()) for k in range(3)] == [1487, 150, 23]      # table 25
    for b, on in BLOCKS.items(): assert len({(p['street_name'], stood(p, d)) for p, d in on}) == 1 and len({p['id'] for p, _ in on}) == len(on), b      # one street, one number, one side
    for p in ROWS:
        for d in SIDES: assert (stood(p, d) is None) == (block(p, d) is None) and stood(p, d) != 0, p['id']

def zones(**more):
    """A count that agrees with the table of the plan: one line far from every street for each zone, and one beside a street."""
    far = LineString([(9000, 9000), (9050, 9000)]); row = lambda gid, zone, odo, pezo, dipl, name='ΑΛΛΟΥ': dict(gid=gid, park_zon=zone, par_odo=odo, par_pezo=pezo, par_dipl=dipl, name_gr=name)
    rows = [(row(z, z, *n), far) for z, n in chania.ZONES.items()]; odo, pezo, dipl = chania.ZONES[1]; rows[0] = (row(1, 1, odo, pezo - 4, dipl), far)
    return rows + [(row(8, 1, 0, more.get('n', 4), None, 'Α'), more['line'])]

def test_a_count_goes_to_every_stretch_along_its_side_and_the_build_stops_when_the_table_differs():
    lines = [LineString([(0, 0), (60, 0)]), LineString([(120, 0), (60, 0)]), LineString([(120, 0), (125, 0)]), LineString([(0, 6), (120, 6)])]; names = ['Α', 'Α', 'Α', 'Β']
    found, lost = chania.parked(zones(line=LineString([(3, 4), (122, 4)])), names, lines)
    assert found == {(0, 'left'): (4, 8), (1, 'right'): (4, 8)}      # drawn in opposite directions, and the third has too little of it
    assert chania.parked(zones(line=LineString([(3, -4), (50, -4)])), names, lines)[0] == {(0, 'right'): (4, 8)}
    assert sum(lost.values()) == 146      # those of no street are counted as lost, and nothing is guessed for them
    with pytest.raises(SystemExit): chania.parked(zones(line=LineString([(3, 4), (50, 4)]), n=5), names, lines)

def test_the_page_gives_the_figures_and_the_date_of_the_plan():
    for l in ('en', 'el'):
        assert f'150 ' in TEXT['from.chania_parked'][l] and f' {len(BLOCKS)} ' in TEXT['from.chania_parked'][l]
        for key in ('way.parked.chania', 'ask-town.vehicles', 'school.vehicles', 'read.chania_parked'): assert '2019' in TEXT[key][l]

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_says_how_many_stood_on_which_side(visit, lang, locale):
    page = visit(390, 844, town='chania', locale=locale); ready(page, False)
    for wanted in (lambda p: stood(p, 'left') and stood(p, 'right'), lambda p: stood(p, 'left') == 1 and not stood(p, 'right')):
        p = stretch(page, wanted); page.wait_for_selector('#on-sidewalk'); said = page.inner_text('#on-sidewalk'); assert '2019' in said
        for d in SIDES:
            n = stood(p, d); mark = page.locator(f'#on-sidewalk .sd[data-side={d}]'); assert mark.count() == bool(n)
            if n: assert mark.get_attribute('aria-label') == TEXT['walk.' + p[d + '_side_is']][lang] and text(f"way.vehicles{'.one' if n == 1 else ''}.chania", lang, n=n) in said
    if lang == 'el': assert not english(page) - {'CC', 'BY'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390
    stretch(page, lambda p: not stood(p, 'left') and not stood(p, 'right') and p['survey_marks_left']); page.wait_for_selector('#in-way'); assert page.locator('#on-sidewalk').count() == 0 and not page.problems

def test_the_letter_of_every_such_street_counts_each_side_once(visit):
    page = visit(town='chania'); numbers(page); ready(page, False)      # one visitor who opens 45 streets in a minute meets the limit on asking for the presses
    for name, blocks in OF.items():
        p = stretch(page, lambda p: p['street_name'] == name and any(stood(p, d) for d in SIDES)); body = letter(page); n = sum(COUNT[b] for b in blocks)
        assert clean(body) and text('ask-town.vehicles', n=n, source=TEXT['way.parked_source.chania']['el']) in body and len(body.split()) <= 430, name
        part = body[body.index(TEXT['way.parked_source.chania']['el']):].split('\n\n')[0]; rows = re.findall(r'\n- .*: (\d+)$', part, re.M)
        assert [int(x) for x in rows] == sorted((COUNT[b] for b in blocks), reverse=True)[:len(rows)] and rows, name
        assert body.index(TEXT[ASK['street']]['el']) < body.index(TEXT['ask-town.forward']['el']) < body.index(TEXT['way.parked_source.chania']['el']), name
    p = stretch(page, lambda p: p['street_name'] and p['street_name'] not in OF and any(p[f'survey_marks_{d}'] for d in SIDES)); body = letter(page)
    assert TEXT[ASK['street']]['el'] not in body and 'σταθμευμένα' not in body and not page.problems

@pytest.mark.parametrize('kind', KINDS)
def test_the_letters_about_a_place_count_what_is_near_it(visit, kind):
    t = json.loads((SITE / f'{kind}/chania.json').read_text(encoding='utf8')); some = [x for x in t['places'] if x.get('parked') and x['streets']]
    for x in t['places']:
        rows = x.get('parked', []); assert rows == sorted(rows, key=lambda r: (-r[1], r[0]))
        for name, n in rows: assert 0 < n <= sum(COUNT[b] for b in OF[name])
    if not some: return
    page = visit(390, 844, town='')
    for x in sorted(some, key=lambda x: -len(x['parked']))[:2]:
        page.goto('about:blank'); page.goto(f"{page.site}{kind}#chania/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for(); body = page.input_value('#body'); near = x['parked']
        assert clean(body) and len(body.split()) <= 430 and text('school.vehicles', near=150, n=sum(n for _, n in near), source=t['parked']['el']) in body and ', '.join(f'{name} ({n})' for name, n in near[:3]) in body
        assert body.index(TEXT[ASK[kind]]['el']) < body.index(t['parked']['el'])
    assert not page.problems

def test_other_towns_have_no_such_count():
    for kind in KINDS:
        t = json.loads((SITE / f'{kind}/athens.json').read_text(encoding='utf8')); assert 'parked' not in t and not any('parked' in x for x in t['places'])
