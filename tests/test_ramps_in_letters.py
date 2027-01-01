"""The ramps in the letters to the municipality: how many places to cross a street have none, or one on one side only (Athens), how many ramps there are in poor condition (Athens), and how many ramps are rated not adequate (Chania). Counted again here from the data."""
import json, re
from collections import Counter, defaultdict
from pathlib import Path
import again
import pytest
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import LineString, Point, Polygon
import in_the_way, town_files
from conftest import plain, stretch as open_stretch
from test_in_the_way import ONCE, letter, stretch
from test_map import ready
from figures import put

ROOT = Path(__file__).parent.parent
TEXT, KINDS = town_files.texts(ROOT / 'data', ROOT / 'site'), ('school', 'hospital', 'stop')
LONGEST = 430      # words, as for the letter about a street (test_ask_town.py)
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform
load = lambda n: again.read(ROOT / f'data/{n}.geojson')['features']
STREETS, RECORDS = ({t: load(t + end) for t in ('athens', 'chania')} for end in ('', '-access'))
read = lambda kind, town: json.loads((ROOT / f'_site/{kind}/{town}.json').read_text(encoding='utf8'))
T = lambda key, lang='el', **v: put(TEXT[key][lang], lang, v)

def told(x):
    """What a record says that a letter counts, or None."""
    p = x['properties']; return p.get('rating') or (p.get('ramps') if p.get('place') in ('junction', 'mid_block', 'pedestrian_street') else None)

REBUILT = town_files.rebuilt(ROOT / 'data')
counted = lambda x: not set(x['properties']['stretches']) & set(REBUILT)      # not from before the street was rebuilt (docs/rebuilt.md)

def of_stretch(town):
    out = defaultdict(list)
    for x in filter(counted, RECORDS[town]):
        for i in x['properties']['stretches']: out[i].append(x)
    return out
BY = {t: of_stretch(t) for t in RECORDS}
PLAN = defaultdict(list)      # the crossings that Chania's plan draws apart from the ramps that it rates (test_chania_crossings.py)
for x in filter(counted, load('chania-crossings')):
    for i in x['properties']['stretches']: PLAN[i].append(x['properties'])
count = lambda town, p: Counter(v for x in BY[town][p['id']] if (v := told(x)))
state = lambda x: x['properties'].get('condition')      # of a ramp in Athens: poor, good or works
built = lambda p: Counter(v for x in BY['athens'][p['id']] if (v := state(x)))

@pytest.mark.parametrize('town', RECORDS)
@pytest.mark.parametrize('kind', KINDS)
def test_the_figures_of_a_place_are_those_of_the_crossings_near_it(kind, town):
    ids, foot, seen = defaultdict(set), set(), 0; t = read(kind, town); rated = town == 'chania'; assert ('source' in t['ramps']) == rated and t['ramps'].get('year') == ('2019' if rated else '2022')
    for x in STREETS[town]:
        p = x['properties']; ids[p['street_name']].add(p['id'])
        if p['road_class'] in ('pedestrian', 'steps') or p.get('survey_pedestrian_street') or p.get('survey_steps'): foot.add(p['id'])
    shape = {x['properties']['id']: Point(to_m(*c)) if x['geometry']['type'] == 'Point' else LineString([to_m(*q) for q in c]) for x in RECORDS[town] for c in [x['geometry']['coordinates']]}
    for x in t['places']:
        v, (x0, y0) = x['ground'], to_m(*reversed(x['at'])); at = [(a + x0, b + y0) for a, b in zip(v[::2], v[1::2])]; ground = make_valid(Polygon(at)) if len(at) > 2 else Point(x0, y0); got = {i: n for i, *n in x.get('slopes', [])}; before = set()
        for i, (name, *_) in enumerate(x['streets']):
            if not plain(name): continue
            near, inner = ({y['properties']['id']: told(y) for s in ids[name] - foot for y in BY[town][s] if told(y) and shape[y['properties']['id']].distance(ground) <= far} for far in (152, 148)); sure, most = Counter(inner.values()), Counter(near.values())
            keys = ('not_adequate',) if rated else ('none', 'one_end')
            if not rated:      # the ramps in poor condition and all, then without those of a street before it
                near2, inner2 = ({y['properties']['id']: state(y) for s in ids[name] - foot for y in BY[town][s] if state(y) and shape[y['properties']['id']].distance(ground) <= far} for far in (152, 148))
                if i in got:
                    poor, ramps, poor_new, ramps_new = got[i][3:]
                    assert sum(v == 'poor' for v in inner2.values()) <= poor <= sum(v == 'poor' for v in near2.values()) and len(inner2) <= ramps <= len(near2) and poor_new <= poor and ramps_new <= ramps
                    if not before & set(near2): assert (poor_new, ramps_new) == (poor, ramps)
                    elif set(near2) == set(inner2): fresh = set(near2) - before; assert len(fresh) <= ramps_new <= len(near2) and poor_new >= sum(near2[k] == 'poor' for k in fresh)
                elif got: assert not inner2, (x['name'], name)
                else: assert 'poor' not in inner2.values(), (x['name'], name)
                before |= set(near2)
            if i not in got: assert not any(sure[k] for k in keys), (x['name'], name); continue
            *n, every = got[i][:len(keys) + 1]; seen += any(n)
            assert all(sure[k] <= m <= most[k] for k, m in zip(keys, n, strict=True)) and max(sum(n), len(inner)) <= every <= len(near), (x['name'], name, got[i], sure, most)
    assert seen > (5 if rated else 50) or kind == 'hospital'

def test_what_is_not_known_or_needs_no_ramp_is_never_counted():
    t = {'map': {'access': 'athens-access'}}; found = in_the_way.ramps(ROOT / 'data', t); kept = {i for some in found.values() for i, *_ in some}
    for x in RECORDS['athens']:
        p = x['properties']
        if p['stretches']: assert (p['id'] in kept) == bool(told(x) or state(x)), p
    assert sum(x['properties'].get('place') == 'pedestrian_street' and not x['properties']['ramps'] for x in RECORDS['athens']) > 2000 and not in_the_way.ramps(ROOT / 'data', {'map': {}})

@pytest.mark.parametrize('town', ['lamia', 'rafina', 'irakleio'])
def test_a_town_without_such_records_says_nothing(town):
    for kind in KINDS:
        if (ROOT / f'_site/{kind}/{town}.json').exists(): t = read(kind, town); assert 'ramps' not in t and not any('slopes' in x for x in t['places'])

def walked(p): return p['road_class'] not in ('pedestrian', 'steps') and not p['survey_pedestrian_street'] and not p['survey_steps']

@pytest.mark.parametrize('wanted', [{'none', 'one_end'}, {'none'}, {'one_end'}])
def test_the_letter_about_a_street_counts_the_places_to_cross_it(visit, wanted):
    fits = lambda p: p['district'] == '6' and p['street_name'] in ONCE and walked(p) and set(count('athens', p)) - {'both_ends'} == wanted and 'none' != p['survey_obstacles_left'] != None
    page = visit(town='athens-6'); ready(page, False); p = stretch(page, '6', fits); text = letter(page); n = count('athens', p); page.locator('#feature-street-ask-town #ask-translated summary').click(); english = page.inner_text('#ask-english')
    for lang, said in (('el', text), ('en', english)):
        assert T('ask-town.ramps', lang, year='2022') in said and T('ask-town.ask_both' if TEXT['ask-town.guide_again'][lang] in said else 'ask-town.ask_ramps', lang) in said
        for v, key in (('none', 'ramps_none'), ('one_end', 'ramps_one')): line = '- ' + T(f'ask-town.{key}', lang, n=n[v], all=sum(n.values())); assert (line in said) == bool(n[v]), (line, said)
        r = built(p); line = '- ' + T('ask-town.ramps_poor', lang, n=r['poor'], all=sum(r.values())); assert (line in said) == bool(r['poor']) and (not r['poor'] or said.index(line) > max(said.rfind(T('ask-town.ramps', lang, year='2022')), *(said.rfind(TEXT[f'ask-town.{k}'][lang].split(':')[0]) for k in ('ramps_none', 'ramps_one')))), (line, said)
    own = json.loads((ROOT / '_site/findings.json').read_text(encoding='utf8'))['athens']['url']; assert text.replace(own, '').count('https://walkable') == 1 and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', text) and not re.search('προσβάσιμ|ασφαλ', text) and not page.problems

def test_the_letter_names_the_streets_where_a_ramp_is_missing(visit):
    """The junction of the crossing, by the street that meets this one there."""
    page = visit(town='athens-6', locale='el-GR'); ready(page, False); fits = lambda p: p['district'] == '6' and p['street_name'] in ONCE and walked(p) and count('athens', p)['none'] and p['survey_obstacles_left'] not in (None, 'none')
    p = stretch(page, '6', fits); at = re.search(r'σε καμία άκρη: .* \((?:ανάμεσά τους )?στη συμβολή με: (.+)\)$', letter(page), re.M)[1].split(', '); own = next(x for x in STREETS['athens'] if x['properties']['id'] == p['id'])['geometry']['coordinates']
    ends = {x['properties']['street_name'] for x in STREETS['athens'] for c in (x['geometry']['coordinates'][0], x['geometry']['coordinates'][-1]) if c in (own[0], own[-1])}; assert 0 < len(at) <= 3 and set(at) <= ends - {p['street_name']} and not page.problems

def test_a_street_where_only_the_condition_is_poor_says_that_and_no_more(visit):
    """Every place to cross has its ramps, but one is in poor condition."""
    poor = lambda p: p['street_name'] in ONCE and walked(p) and built(p)['poor'] and count('athens', p)['both_ends'] and not count('athens', p)['none'] + count('athens', p)['one_end'] and p['survey_obstacles_left'] not in (None, 'none')
    p = next(x['properties'] for x in STREETS['athens'] if poor(x['properties'])); page = visit(town=f"athens-{p['district']}"); ready(page, False); stretch(page, p['district'], poor); text = letter(page); n = built(p)
    assert T('ask-town.ramps', year='2022') + '\n- ' + T('ask-town.ramps_poor', n=n['poor'], all=sum(n.values())) in text and T('ask-town.ask_both' if TEXT['ask-town.guide_again']['el'] in text else 'ask-town.ask_ramps') in text and 'σε καμία άκρη' not in text and not page.problems

def test_a_street_with_only_level_crossings_is_not_told_to_need_a_ramp(visit):
    level = lambda p: p['street_name'] in ONCE and walked(p) and BY['athens'][p['id']] and not count('athens', p) and not built(p)['poor'] and p['survey_obstacles_left'] not in (None, 'none')
    p = next(x['properties'] for x in STREETS['athens'] if level(x['properties'])); page = visit(town=f"athens-{p['district']}"); ready(page, False); stretch(page, p['district'], level); text = letter(page)
    assert T('ask-town.ramps', year='2022') not in text and T('ask-town.ask_ramps') not in text and T('ask-town.ask_both') not in text and not page.problems

def test_the_letter_is_there_when_the_ramps_do_not_load(visit):
    page = visit(town='athens-6'); ready(page, False); page.route('**/athens-6-access.json', lambda r: r.abort()); stretch(page, '6', lambda p: p['street_name'] in ONCE and walked(p) and count('athens', p)['none'] and p['survey_obstacles_left'] not in (None, 'none')); text = letter(page)
    assert T('ask-town.map', url='') in text and T('ask-town.ask_ramps') not in text and T('ask-town.ask_both') not in text

def test_chania_gives_the_rating_of_the_plan_and_what_it_does_not_say(visit):
    ids = defaultdict(set); page = visit(town='chania'); ready(page, False)
    for x in STREETS['chania']:
        if x['properties']['road_class'] not in ('pedestrian', 'steps'): ids[x['properties']['street_name']].add(x['properties']['id'])
    whole = lambda n: not any(c['ramps'] != 'both_ends' for i in ids[n] for c in PLAN[i])      # with a ramp at both ends of every crossing. The others are in test_chania_crossings.py
    fits = lambda p: p['settlement'] == 'chania' and p['street_name'] and p['id'] in ids[p['street_name']] and count('chania', p)['not_adequate'] and (p['survey_sidewalk_left_min_m'] or 9) < 1.5 and whole(p['street_name'])
    p = next(x['properties'] for x in STREETS['chania'] if fits(x['properties'])); open_stretch(page, 'chania', fits); n = Counter({x['properties']['id']: told(x) for i in ids[p['street_name']] for x in BY['chania'][i]}.values()); text = letter(page)
    assert T('ask-town.ramps_rated', year='2019', source=TEXT['ramps.source.chania']['el'], bad=n['not_adequate'], all=sum(n.values())) in text and T('ask-town.ask_ramps') in text and 'χαρακτήρισε το 2019' in text and 'πότε ή με' not in text and '2022' not in text and not page.problems

def place(visit, kind, town, x):
    page = visit(390, 844, town=''); page.goto(f"{page.site}{kind}#{town}/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for()
    both = {'el': page.input_value('#body'), 'en': page.locator('main:visible .english').text_content()}; assert not page.problems
    for text in both.values(): assert not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n|\.\.', text) and len(text.split()) <= LONGEST, len(text.split())
    return both

@pytest.mark.parametrize('town', RECORDS)
@pytest.mark.parametrize('kind', KINDS)
def test_the_letter_about_a_place_names_the_worst_streets(visit, kind, town):
    """A place with few enough streets that the letter has room for all of them."""
    t = read(kind, town); alone = lambda x: not any(n[3] or n[4] for n in x.get('slopes', []))      # without a crossing of Chania's plan to name
    x = next(x for x in t['places'] if 1 < len(x.get('slopes', [])) <= 3 and len(x['streets']) <= 3 and 'guide' not in x and any(n[4] for n in x['slopes'])) if town == 'athens' else max(t['places'], key=lambda x: sum(n[1] > 0 for n in x.get('slopes', [])) if len(x['streets']) < 8 and alone(x) else -1)
    for lang, text in place(visit, kind, town, x).items():
        intro = T('school.ramps_rated', lang, year='2019', source=TEXT['ramps.source.chania'][lang], near=150) if town == 'chania' else T('school.ramps', lang, year='2022', near=150); lines = text.split(intro + '\n')[1].split('\n\n')[0].split('\n'); assert T('school.ask_ramps', lang) in text
        said = [', '.join([T('school.ramps_bad', lang, n=n[0], all=n[1])] if town == 'chania' else [T(f'school.{key}', lang, n=m, all=every) for key, m, every in (('ramps_none', n[0], n[2]), ('ramps_one', n[1], n[2]), ('ramps_poor', n[3], n[4])) if m]) for _, *n in x['slopes'] if (n[0] if town == 'chania' else n[0] + n[1] + n[3])]
        rows = [l.split(': ', 1)[1] for l in lines if l.startswith('- ')]; assert len(rows) == min(3, len(said)) and set(rows) <= set(said)

@pytest.mark.parametrize('kind', KINDS)
def test_the_longest_letters_are_short_enough_and_give_the_sum(visit, kind):
    t = read(kind, 'athens')
    for x in sorted((x for x in t['places'] if x['name']), key=lambda x: -len(x['streets']) - len(x.get('guide', [])))[:2]:
        for lang, text in place(visit, kind, 'athens', x).items():
            rows = len(re.findall(rf"^- .* \([\d.]+ {'μ' if lang == 'el' else 'm'}\.?\): ", text.split('Walkable')[0], re.M)); assert 3 <= rows < len(x['streets']) and T('school.worst', lang, n=rows) in text
            some = [n for n in x['slopes'] if n[0] < rows]; none, one, every, poor, ramps = (sum(n[k] for n in some) for k in (1, 2, 3, 6, 7))
            for key, n, of in (('ramps_none', none, every), ('ramps_one', one, every), ('ramps_poor', poor, ramps)): assert (f"- {T(f'school.{key}', lang, n=n, all=of)}\n" in text) == bool(n)

def test_a_street_at_the_border_of_two_districts_keeps_the_crossings_that_the_other_counts(visit):
    """The survey counts a crossing to one district, and the street that it crosses can lie in another."""
    away = lambda p: sum(bool(told(x)) and x['properties']['district'] != p['district'] for x in BY['athens'][p['id']])
    border = lambda p: p['street_name'] in ONCE and walked(p) and away(p) and count('athens', p)['none'] and p['survey_obstacles_left'] not in (None, 'none')
    p = next(x['properties'] for x in STREETS['athens'] if border(x['properties'])); page = visit(town=f"athens-{p['district']}"); ready(page, False); p = stretch(page, p['district'], lambda x: x['id'] == p['id']); n = count('athens', p)
    assert '- ' + T('ask-town.ramps_none', n=n['none'], all=sum(n.values())) in letter(page) and not page.problems
