"""The pedestrian crossings of Chania's mobility plan on the map, on the card of a street and in the letters: at how many the plan shows no ramp. Counted again here from the data, apart from the ramps that the plan rates."""
import json, re
from collections import Counter
import pytest
import build_walk, in_the_way
from conftest import stretch as open_stretch
from test_in_the_way import letter
from test_map import details, painted, ready
from test_ramps_in_letters import KINDS, LONGEST, PLAN, REBUILT, ROOT, STREETS, T, TEXT, count, counted, load, place, read

CROSSINGS, RAMPS = load('chania-crossings'), load('chania-access'); N = Counter(x['properties']['ramps'] for x in CROSSINGS)
SOURCE = {k: TEXT[f'ramps.{n}.chania'] for k, n in (('crossings', 'crossings'), ('ramps', 'source'))}
plan = lambda p: Counter(x['ramps'] for x in PLAN[p['id']])
known = lambda p: p['settlement'] == 'chania' and p['road_class'] not in ('pedestrian', 'steps')

def of_street(name, records, key):
    """What the records say on all stretches of a street, each once: the letter is about the whole street."""
    ids = {x['properties']['id'] for x in STREETS['chania'] if x['properties']['street_name'] == name and known(x['properties'])}; return Counter(x['properties'][key] for x in records if counted(x) and ids & set(x['properties']['stretches']))
crossings_of, ramps_of = (lambda name: of_street(name, CROSSINGS, 'ramps')), (lambda name: of_street(name, RAMPS, 'rating'))

def test_the_crossings_and_the_rated_ramps_are_counted_apart():
    found = in_the_way.ramps_on(in_the_way.ramps(ROOT / 'data', {'map': {'access': 'chania-access', 'crossings': 'chania-crossings'}}), [x['properties']['id'] for x in STREETS['chania']])
    rated = Counter(x['properties']['rating'] for x in RAMPS if x['properties']['stretches'] and counted(x)); drawn = Counter(x['properties']['ramps'] for x in CROSSINGS if x['properties']['stretches'] and counted(x))
    assert in_the_way.ramps_told(found, 'rated') == [rated['not_adequate'], sum(rated.values())] and in_the_way.ramps_told(found, 'crossings') == [drawn['none'], drawn['one_end'], sum(drawn.values())]

def test_the_page_has_both_and_the_routes_are_as_before():
    shown = json.loads((ROOT / '_site/chania-access.json').read_text(encoding='utf8')); assert Counter(x['kind'] for x in shown) == {'ramp': len(RAMPS), 'crossing': len(CROSSINGS)}
    assert json.loads((ROOT / '_site/chania-walk.json').read_text(encoding='utf8'))['crossings'] == json.loads(json.dumps(build_walk.crossings(STREETS['chania'], list(filter(counted, RAMPS)))))

def test_ramps_from_before_a_street_was_rebuilt_are_on_the_map_and_count_nowhere(visit):
    """Also at the corner of a street that was not: Πηγά Μελετίου had a ramp rated not adequate at Πειραιώς, where the sidewalks are new."""
    old = {x['properties']['id'] for x in RAMPS + CROSSINGS if not counted(x)}; assert any(set(x['properties']['stretches']) - set(REBUILT) and x['properties']['rating'] == 'not_adequate' for x in RAMPS if x['properties']['id'] in old)
    shown = json.loads((ROOT / '_site/chania-access.json').read_text(encoding='utf8')); assert {x['id'] for x in shown if x.get('rebuilt')} == old
    assert not set(json.loads((ROOT / '_site/chania-walk.json').read_text(encoding='utf8'))['crossings']) & {'cha-5', 'cha-52', 'cha-55'}
    name, every = 'Πηγά Μελετίου', lambda key, of: Counter(x['properties'][key] for x in of if {s['properties']['id'] for s in STREETS['chania'] if s['properties']['street_name'] == 'Πηγά Μελετίου'} & set(x['properties']['stretches']))
    assert every('rating', RAMPS)['not_adequate'] > ramps_of(name)['not_adequate']
    page = visit(town='chania'); ready(page, False); open_stretch(page, 'chania', lambda p: p['id'] == 'cha-1158'); text, bad = letter(page), ramps_of(name)
    said = T('ask-town.plan_bad', n=every('rating', RAMPS)['not_adequate'], all=sum(every('rating', RAMPS).values())); assert name.split()[0] in text and said not in text and (not bad['not_adequate'] or str(bad['not_adequate']) in text) and not page.problems

def test_the_view_and_the_card_say_what_the_plan_shows(visit):
    page = ready(visit(town='chania')); page.click('#m-steps'); page.wait_for_function("document.getElementById('few').textContent.includes('pedestrian crossings')"); painted(page)
    assert f"draws {len(CROSSINGS)} pedestrian crossings: at {N['none']} it shows no ramp at either end, and at {N['one_end']} a ramp at one end only" in page.inner_text('#few') and 'within 6 m of its ends' in page.inner_text('#steps')
    for k, v in (('w0', 'none'), ('w2', 'one_end'), ('w4', 'both_ends')): assert page.locator(f'#k-{k} b').last.inner_text() == str(N[v])
    fits = lambda p: known(p) and p['street_name'] and plan(p)['none'] and count('chania', p)['not_adequate']; p = next(x['properties'] for x in STREETS['chania'] if fits(x['properties'])); open_stretch(page, 'chania', fits); ready(page); page.click('#m-steps'); page.locator('#card .t:has-text("Crossings and ramps here")').wait_for(); card = details(page)
    assert card.count('Crossing, the mobility plan shows no ramp at either end') == plan(p)['none'] and 'Ramp, rated not adequate by the mobility plan' in card and 'undefined' not in card and not page.problems

@pytest.mark.parametrize('rated', [True, False])
def test_the_letter_about_a_street_counts_them_apart_from_the_ramps(visit, rated):
    fits = lambda p: known(p) and p['street_name'] and plan(p)['none'] + plan(p)['one_end'] and bool(ramps_of(p['street_name'])['not_adequate']) == rated
    page = visit(town='chania'); ready(page, False); p = next(x['properties'] for x in STREETS['chania'] if fits(x['properties'])); open_stretch(page, 'chania', fits); n, ramps, text = crossings_of(p['street_name']), ramps_of(p['street_name']), letter(page); page.locator('#feature-street-ask-town #ask-translated summary').click()
    for lang, said in (('el', text), ('en', page.inner_text('#ask-english'))):
        crossings, source = (SOURCE[k][lang] for k in ('crossings', 'ramps')); intro = T('ask-town.crossings_rated', lang, year='2019', crossings=crossings, source=source) if rated else T('ask-town.crossings', lang, year='2019', source=crossings)
        lines = said.split(intro + '\n')[1].split('\n\n')[0].split('\n'); want = [T(f'ask-town.{k}', lang, n=m, all=of) for k, m, of in (('plan_none', n['none'], sum(n.values())), ('plan_one', n['one_end'], sum(n.values())), ('plan_bad', ramps['not_adequate'], sum(ramps.values()))) if m]
        assert [re.sub(r' \(.*\)$', '', x) for x in lines] == ['- ' + x for x in want] and T('ask-town.ask_ramps', lang) in said and len(said.split()) <= LONGEST and not re.search(r'undefined|NaN|[{}<>]', said)
    assert not page.problems

def test_the_longest_letter_keeps_to_its_length(visit):
    """The street with the most marks among those with such a crossing: details go, the crossings and the ramps stay."""
    marks = lambda x: sum(len(re.findall(r'\d+(?:-\d+)?', x['properties'][f'survey_marks_{d}'] or '')) for d in ('left', 'right')); by = Counter()
    for x in STREETS['chania']: by[x['properties']['street_name']] += marks(x)
    lacks = {x['properties']['street_name'] for x in STREETS['chania'] if known(x['properties']) and plan(x['properties'])['one_end'] + plan(x['properties'])['none']}; name = max(lacks - {None}, key=lambda n: by[n])
    page = visit(town='chania'); ready(page, False); open_stretch(page, 'chania', lambda p: known(p) and p['street_name'] == name and plan(p)['one_end'] + plan(p)['none']); text = letter(page)
    assert SOURCE['crossings']['el'] in text and SOURCE['ramps']['el'] in text and len(text.split()) <= LONGEST and not page.problems

@pytest.mark.parametrize('kind', ['school', 'stop'])
def test_the_letter_about_a_place_names_them(visit, kind):
    x = max(read(kind, 'chania')['places'], key=lambda x: sum(n[3] + n[4] for n in x.get('slopes', []))); some = [n for n in x['slopes'] if n[1] or n[3] or n[4]]; assert any(n[3] or n[4] for n in some)
    for lang, text in place(visit, kind, 'chania', x).items():
        lines = text.split(T('school.ramps_plan', lang, year='2019', crossings=SOURCE['crossings'][lang], source=SOURCE['ramps'][lang], near=150) + '\n')[1].split('\n\n')[0].split('\n')
        want = {', '.join(T(f'school.{k}', lang, n=m, all=of) for k, m, of in (('ramps_bad', bad, every), ('plan_none', none, all_), ('plan_one', one, all_)) if m) for _, bad, every, none, one, all_ in some}
        got = [l.split(': ', 1)[1] for l in lines if l.startswith('- ')]; assert got and set(got) <= want and T('school.ask_ramps', lang) in text

@pytest.mark.parametrize('kind', KINDS)
def test_the_crossings_near_a_place_are_those_of_its_streets(kind):
    names = {x['properties']['id']: x['properties']['street_name'] for x in STREETS['chania']}; all_ = Counter()
    for x in CROSSINGS: all_.update({names[i] for i in x['properties']['stretches']})
    for x in read(kind, 'chania')['places']:
        for i, *_, none, one, every in x.get('slopes', []): assert none + one <= every <= all_[x['streets'][i][0]] or not x['streets'][i][0]
