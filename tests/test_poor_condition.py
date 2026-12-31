"""The sidewalks of Athens that the survey rates in poor condition, in the letters about a street, a school, a hospital and a bus stop, in the report and in the councillor's question. Counted again here from the data."""
import json, re
from collections import defaultdict
import in_the_way, pytest
from test_in_the_way import ONCE, OWN, ROOT, ROWS, SIDES, TEXT, is_poor, kinds, letter, stretch, told
from test_map import ready
from test_report import report, section, streets, text
from test_figures import amount
from figures import put
from conftest import plain

RATED = ('poor', 'fair', 'good')
T = lambda key, lang='el', **v: put(TEXT[key][lang], lang, v)
state = lambda p, d: p[f'survey_sidewalk_{d}_condition']
driven = lambda p: p['road_class'] not in ('pedestrian', 'steps') and not p['survey_pedestrian_street'] and not p['survey_steps']
read = lambda path: json.loads((ROOT / '_site' / path).read_text(encoding='utf8'))
PLACES = {kind: read(f'{kind}/athens.json') for kind in ('school', 'hospital', 'stop')}
WHY = {'en': 'serious faults and damage that are a danger to pedestrians', 'el': 'σοβαρές κακοτεχνίες και φθορές που είναι κίνδυνος για τους πεζούς'}      # the legend of A_273 on the survey's own site

def metres(sides):
    """[rated poor, rated] of some sides of blocks."""
    sides = [(p, d) for p, d in sides if state(p, d) in RATED]; return [sum(p['length_m'] for p, d in some) for some in ([x for x in sides if is_poor(*x)], sides)]
both = lambda rows: [(p, d) for p in rows for d in SIDES]
near = lambda a, b: all(abs(x - y) <= 1 for x, y in zip(a, b, strict=True))

def test_every_text_says_what_poor_means_and_that_it_is_an_average():
    for key in ('ask-town.poor', 'ask-town.poor_again', 'school.poor', 'question.text.poor', 'council.poor'):
        for lang, word in (('en', 'average'), ('el', 'μέσ')): assert WHY[lang] in TEXT[key][lang] and word in TEXT[key][lang] and '{n}' in TEXT[key][lang] and '{all}' in TEXT[key][lang], (key, lang)

@pytest.mark.parametrize('damage', [True, False])
def test_the_letter_about_a_street_says_it_once(visit, damage):
    """With and without the mark "serious damage": the condition is there, and the mark is not named beside it."""
    fits = lambda p: p['street_name'] in ONCE and driven(p) and all(is_poor(p, d) and ('damage' in kinds(p, d)) == damage and told(p, d) for d in SIDES)
    p = next(p for p in ROWS if fits(p)); page = visit(town=f"athens-{p['district']}"); ready(page, False); stretch(page, p['district'], fits); said = letter(page); m = round(2 * p['length_m'])
    page.locator('#feature-street-ask-town #ask-translated summary').click(); english = page.inner_text('#ask-english')
    for lang, body in (('el', said), ('en', english)):
        found = re.search(re.escape(WHY[lang]), body); assert found and body.count(WHY[lang]) == 1 and re.search(rf'\b{m} (?:από|of) {m} ', body) and TEXT['condition.poor'][lang] + ', ' in body and TEXT['way.damage.athens'][lang] not in body
        assert len(body.split()) <= 430 and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', body)
    assert not page.problems

def test_wide_sidewalks_with_nothing_but_a_poor_rating_get_a_letter(visit):
    fits = lambda p: p['street_name'] in ONCE and driven(p) and any(is_poor(p, d) for d in SIDES) and all(p[f'survey_sidewalk_{d}_class_m'] in ('>2.0', '1.0-2.0') and not told(p, d) and state(p, d) in RATED for d in SIDES)
    p = next(p for p in ROWS if fits(p)); page = visit(town=f"athens-{p['district']}"); ready(page, False); stretch(page, p['district'], fits); said = letter(page); poor, all_ = metres(both([p]))
    assert T('ask-town.poor', year='2022', source='§', n=round(poor), all=round(all_)).split('§)')[1] in said and 'τι δυσκολεύει' not in said and TEXT['ask-town.ask_state']['el'] in said and said.replace(OWN, '').count('https://walkable') == 1 and not page.problems

def test_a_street_that_is_not_poor_says_nothing_of_it(visit):
    fits = lambda p: p['street_name'] in ONCE and driven(p) and p['survey_sidewalk_left_class_m'] == '<1.0' and all(state(p, d) in ('fair', 'good') for d in SIDES)
    p = next(p for p in ROWS if fits(p)); page = visit(town=f"athens-{p['district']}"); ready(page, False); stretch(page, p['district'], fits); assert WHY['el'] not in letter(page) and not page.problems

@pytest.mark.parametrize('kind', PLACES)
def test_the_metres_near_a_place_are_those_of_the_same_blocks_as_its_marks(kind):
    """A street that is one stretch in the whole town counts whole, also beyond the 150 m."""
    own, seen = {p['street_name']: p for p in ROWS if p['street_name'] in ONCE}, 0; by = defaultdict(list)
    for p in ROWS: by[p['street_name']].append(p)
    for x in PLACES[kind]['places']:
        got = {i: n for i, *n in x.get('poor', [])}
        for i, (name, *_) in enumerate(x['streets']):
            name = plain(name)
            if name in own: want = metres(both([own[name]])); assert near(got[i], want) if i in got else not want[0], (x['name'], name); seen += i in got
            elif i in got: most = metres(both(by[name])); assert 0 < got[i][0] <= got[i][1] <= most[1] + 1 and got[i][0] <= most[0] + 1, (x['name'], name)
    assert seen > (20 if kind == 'school' else 0) and all('poor' not in x for f in (ROOT / f'_site/{kind}').glob('*.json') if f.stem != 'athens' for x in read(f'{kind}/{f.name}')['places'])

@pytest.mark.parametrize('kind', PLACES)
def test_the_letter_about_a_place_adds_up_the_streets_that_it_names(visit, kind):
    """The place with the most streets, whose letter names some of them, and one with few."""
    named = [x for x in PLACES[kind]['places'] if x['name'] and x.get('poor')]
    for x in (max(named, key=lambda x: len(x['streets'])), min(named, key=lambda x: len(x['streets']))):
        page = visit(390, 844, town=''); page.goto(f"{page.site}{kind}#athens/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for()
        for lang, body in (('el', page.input_value('#body')), ('en', page.locator('main:visible .english').text_content())):
            rows = len(re.findall(r'^- .* \([\d.]+ (?:μ\.|m)\): ', body.split('Walkable')[0], re.M)); some = [n for i, *n in x['poor'] if i < rows]; assert min(3, len(x['streets'])) <= rows
            assert T('school.poor', lang, year='2022', n=sum(n[0] for n in some), all=sum(n[1] for n in some)) in body and len(body.split()) <= 430 and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n|\.\.', body)
        assert not page.problems

def test_the_question_counts_the_stretches_of_its_five_streets():
    asked = read('athens-question.json'); names = re.findall(r'^\d\. (.*): [\d.]+ ', asked['el'][2], re.M); assert len(names) == 5
    here = [p for p in ROWS if p['street_name'] in names and p['road_class'] not in ('pedestrian', 'steps') and all(p[f'survey_sidewalk_{d}_class_m'] in ('none', '<1.0') for d in SIDES)]; want = metres(both(here))
    for lang in asked: assert asked[lang][3].startswith(T('question.text.poor', lang, year='2022', n=round(want[0]), all=round(want[1]))), lang
    assert not any(WHY['en'] in ' '.join(read(f'{t}-question.json')['en']) for t in ('rafina', 'chania'))

@pytest.mark.parametrize('town, button', [('athens-3', '#sum-print'), ('athens-7', '#sum-all')])
def test_the_report_counts_the_streets_to_look_at_first(visit, town, button):
    page = visit(town=town, locale='el-GR'); assert len(report(page, button)) <= 4; fix = section(page, 'fix'); names, part = set(streets(fix)), town[-1] if button == '#sum-print' else None
    here = [p for p in ROWS if p['street_name'] in names and part in (None, str(p['district'])) and driven(p) and all(p[f'survey_sidewalk_{d}_class_m'] for d in SIDES)]
    said = text(fix.locator('.poor')); assert near([amount(n) for n in re.search(r'([\d.]+) από ([\d.]+) μ', said).groups()], metres(both(here))) and WHY['el'] in said and not page.problems

def test_the_report_of_a_town_without_a_rating_says_nothing(visit):
    page = visit(town='rafina'); ready(page); report(page); assert section(page, 'fix').locator('.poor').count() == 0 and not page.problems

def test_the_metres_do_not_depend_on_the_order_of_the_sides():
    """These add up to 260.5 m. Added one by one, some orders give a little more, and a letter could say "261 of 260 m". The order of a set changes with the names in it."""
    for k in range(300):
        state = {(f'{k}-{i}', d): (m, 'poor') for i, m in enumerate((49.1, 16.9, 71.0, 37.2)) for d in SIDES if not (i in (1, 2) and d == 'left')}
        assert in_the_way.poor(state, set(state)) == [260, 260], k
