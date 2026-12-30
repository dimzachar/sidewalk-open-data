"""The guide path for blind people (Athens) and the condition of the sidewalks (Irakleio in Attica) in the letters about a school, a hospital and a bus stop: the figures are those of the data, by the rule of the
letter about a street, and only for the streets that the letter names anyway."""
import json, re
from collections import Counter, defaultdict
from pathlib import Path
import pytest
from conftest import plain
from shapely.geometry import LineString, Point
from pyproj import Transformer
import town_files
from test_guide_path import said
from figures import put

ROOT = Path(__file__).parent.parent
SITE, TEXT, SIDES = ROOT / '_site', town_files.texts(ROOT / 'data', ROOT / 'site'), ('left', 'right')
KINDS = ('school', 'hospital', 'stop')
read = lambda kind, town: json.loads((SITE / f'{kind}/{town}.json').read_text(encoding='utf8'))
rows = lambda town: json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']
metres = Transformer.from_crs(4326, 2100, always_xy=True).transform
PATHS, STATES = ('none', 'part', 'whole'), ('poor', 'worn', 'fair', 'good_obstacles')

def by_street(town):
    out = defaultdict(list)
    for x in rows(town): out[x['properties']['street_name']].append((x['properties'], LineString([metres(*c) for c in x['geometry']['coordinates']])))
    return out

def states(p): return [p.get(f'survey_sidewalk_{d}_condition') for d in ('left', 'right', 'narrower', 'wider')]

def within(place, line, lines):
    """How far a line is from what the map of the place shows of its grounds."""
    v = place['ground']; x0, y0 = metres(*reversed(place['at'])); at = [(x + x0, y + y0) for x, y in zip(v[::2], v[1::2])]
    return min(line.distance(Point(p)) for p in at) if at else line.distance(Point(x0, y0))

@pytest.mark.parametrize('kind', KINDS)
@pytest.mark.parametrize('town, key, values, of', [('athens', 'guide', PATHS, lambda p: [said(p, d) for d in SIDES]), ('irakleio', 'state', STATES, states), ('orestiada', 'state', STATES, states)])
def test_the_metres_are_those_of_the_blocks_near_the_place(kind, town, key, values, of):
    """Counted again from the data for every street that is no divided road: there a block counts by the outer side of both carriageways. The edge of the 150 m is left some room."""
    if not (SITE / f'{kind}/{town}.json').exists() or not any(p['streets'] for p in read(kind, town)['places']): pytest.skip('no such place there')
    streets, seen, wrong = by_street(town), 0, []
    for place in read(kind, town)['places']:
        got = {i: n for i, *n in place.get(key, [])}
        for i, (name, *_) in enumerate(place['streets']):
            if not plain(name) or any(p['road_class'] in ('primary', 'secondary', 'trunk', 'tertiary') for p, _ in streets[name]) and town == 'athens': continue
            sure, most = Counter(), Counter()
            for p, line in streets[name]:
                far = within(place, line, None)
                if far > 155 or p['road_class'] in ('pedestrian', 'steps') or p.get('survey_pedestrian_street') or p.get('survey_steps'): continue
                for v in of(p):
                    most[v] += p['length_m']
                    if far < 100: sure[v] += p['length_m']
            n = got.get(i, [0] * len(values)); lacking = values[:2] if key == 'guide' else values
            if i not in got and not any(sure[v] for v in lacking): continue
            seen += 1
            if not all(sure[v] - 1 <= m <= most[v] + 1 for v, m in zip(values, n)): wrong.append((place['name'], name, n, dict(sure), dict(most)))
    assert seen and len(wrong) <= seen * .03, (seen, wrong[:5])

def test_only_these_towns_have_it_and_each_row_has_something_to_report():
    for kind in KINDS:
        for f in (SITE / kind).glob('*.json'):
            t = json.loads(f.read_text(encoding='utf8'))
            if not any(p['streets'] for p in t['places']): continue
            guide, state = ([p[k] for p in t['places'] if k in p] for k in ('guide', 'state'))
            assert bool(guide) == ('guide' in t) == (f.stem == 'athens') and bool(state) == ('state' in t) == (f.stem in ('irakleio', 'orestiada')), (kind, f.stem)
            assert all(n[1] + n[2] for some in guide for n in some) and all(any(n[1:]) for some in state for n in some)

def letters(visit, kind, town, x):
    page = visit(390, 844, town=''); page.goto(f"{page.site}{kind}#{town}/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for()
    both = {'el': page.input_value('#body'), 'en': page.locator('main:visible .english').text_content()}; assert not page.problems
    for text in both.values(): assert not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n|\.\.', text)
    return both

def rest(text, start): return text[text.index(start):].split('\n\n')[0].split('\n')

def words(key, lang, **v): return put(TEXT[key][lang], lang, v)

@pytest.mark.parametrize('kind', KINDS)
def test_the_letter_names_the_streets_without_a_path_the_worst_first(visit, kind):
    """A place with so few streets that the letter has room for each."""
    x = min((p for p in read(kind, 'athens')['places'] if p['name'] and len(p['streets']) <= 2 and p.get('guide')), key=lambda p: len(p['streets']) + len(p.get('slopes', []))); most = sorted(x['guide'], key=lambda n: -n[1] - n[2])
    for lang, text in letters(visit, kind, 'athens', x).items():
        intro, *lines, last = rest(text, words('school.guide', lang)); assert len(lines) == len(most) and words('school.blocks', lang, near=150) == last and 'https://walkable' in text and '2022' in text
        assert words('school.ask_both' if 'slopes' in x else 'school.ask_guide', lang) in text and words('ask-town.ask_guide', lang) not in text
        for line, (i, *n) in zip(lines, most):
            for v, m in zip(PATHS, n): assert (words(f'ask-town.guide_{v}', lang, n=m).rstrip('.') in line) == bool(m), (line, n)
        if lang == 'el': assert [l[2:].split(': ')[0] for l in lines] == [x['streets'][n[0]][0] or TEXT['school.street']['el'] for n in most]

@pytest.mark.parametrize('kind', KINDS)
def test_a_letter_with_many_streets_gives_the_path_for_all_that_it_names_together(visit, kind):
    x = max((p for p in read(kind, 'athens')['places'] if p['name']), key=lambda p: len(p.get('guide', [])))
    for lang, text in letters(visit, kind, 'athens', x).items():
        n = len(re.findall(r'^- .* \([\d.]+ (?:μ\.|m)\): ', text.split('Walkable')[0], re.M)); some = [g for g in x['guide'] if g[0] < n]; assert some; intro, *lines = rest(text, next(s for s in (words(f'school.{k}', lang, near=150) for k in ('guide_short', 'guide_least')) if s in text))      # in fewer words in the longest letters
        assert lines == [f"- {words(f'ask-town.guide_{v}', lang, n=m)}" for v, m in zip(PATHS[:2], (sum(g[k] for g in some) for k in (1, 2))) if m]

@pytest.mark.parametrize('kind', ['school', 'stop'])
def test_the_letter_of_irakleio_gives_the_condition(visit, kind):
    t = read(kind, 'irakleio'); x = max(t['places'], key=lambda p: len(p.get('state', [])))
    for lang, text in letters(visit, kind, 'irakleio', x).items():
        intro, *lines, last = rest(text, TEXT['school.state'][lang]); assert len(lines) == min(3, len(x['state'])) and all(TEXT['condition.worn'][lang] in l for l in lines) and TEXT['school.blocks'][lang].split('{')[0] in last
        for i, _, worn, *_ in x['state'][:3] if len(x['state']) <= 3 else []: assert re.search(rf"^- .*: {worn} (?:μ\.|m) {TEXT['condition.worn'][lang]}", '\n'.join(lines), re.M)

def test_a_place_without_such_a_street_says_nothing_of_it(visit):
    x = next(p for p in read('school', 'athens')['places'] if p['streets'] and 'guide' not in p)
    for lang, text in letters(visit, 'school', 'athens', x).items(): assert not any(TEXT[f'school.{k}'][lang].split('{')[0] in text for k in ('guide', 'guide_short', 'ask_guide', 'ask_both')) and TEXT['school.blocks'][lang].split('{')[0] not in text

def test_the_condition_is_introduced_as_in_the_letter_about_a_street():
    for lang in ('en', 'el'): assert TEXT['school.state'][lang].split('. ')[0] == TEXT['ask-town.state_rated'][lang].split('. ')[0]
