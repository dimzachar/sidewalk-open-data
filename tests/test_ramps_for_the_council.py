"""The ramps in the texts for the council, the town report and the councillor's question: how many are missing or in poor condition (Athens) or rated not adequate (Chania) on the stretches that those texts already
count, together. Counted again here from the data, and worded as in the letters."""
import json, re
from collections import Counter
import pytest
from test_figures import amount
from test_map import ready
from test_ramps_in_letters import PLAN, RECORDS, ROOT, STREETS, T, TEXT, counted, state, told, walked
from test_report import report, section, streets, text

SIDES = ('left', 'right')
asked = lambda town: json.loads((ROOT / f'_site/{town}-question.json').read_text(encoding='utf8'))

def there(town, ids):
    """What is recorded where one crosses these stretches: of the crossings (or of the ramps that are rated), and of the ramps there. Each once, also one that belongs to two stretches."""
    here = [x for x in RECORDS[town] if counted(x) and ids & set(x['properties']['stretches'])]; return Counter(v for x in here if (v := told(x))), Counter(v for x in here if (v := state(x)))

def lines(town, ids, lang):
    """The words of the letter about a street, the worst first."""
    n, built = there(town, ids); every = sum(n.values())
    return ', '.join(T(f'ask-town.{key}', lang, n=k, all=of) for key, k, of in (('ramps_none', n['none'], every), ('ramps_one', n['one_end'], every), ('ramps_poor', built['poor'], sum(built.values()))) if k)

def crossings(ids, key, lang):
    """The sentence about the crossings that Chania's plan draws beside the ramps that it rates, or nothing."""
    n = Counter({p['id']: p['ramps'] for i in ids for p in PLAN[i]}.values()); every = sum(n.values())
    all_ = ', '.join(T(f'ask-town.{k}', lang, n=n[v], all=every) for k, v in (('plan_none', 'none'), ('plan_one', 'one_end')) if n[v]); return T(key, lang, year='2019', all=all_) + ' ' if all_ else ''

def question_ids(town):
    """The stretches of the five streets of the question where no side is wide enough."""
    names = re.findall(r'^\d\. (.*): ([\d.]+) ', asked(town)['el'][2], re.M); assert len(names) == 5; out = set()
    bad = lambda p, d: p[f'survey_sidewalk_{d}_class_m'] in ('none', '<1.0') if town == 'athens' else p[f'survey_sidewalk_{d}_min_m'] is not None and p[f'survey_sidewalk_{d}_min_m'] < 1.5
    for name, m in names:
        here = [p for x in STREETS[town] if (p := x['properties'])['street_name'] == name and p['settlement'] == town and p['road_class'] not in ('pedestrian', 'steps') and all(bad(p, d) for d in SIDES)]
        assert abs(sum(p['length_m'] for p in here) - amount(m)) <= 1, name
        out |= {p['id'] for p in here}
    return out

@pytest.mark.parametrize('town', RECORDS)
def test_the_question_counts_the_ramps_on_the_stretches_of_its_five_streets(town):
    ids = question_ids(town); n, _ = there(town, ids)
    for lang, said in asked(town).items():
        want = T('question.text.ramps', lang, year='2022', all=lines(town, ids, lang)) if town == 'athens' else crossings(ids, 'question.text.crossings', lang) + T('question.text.ramps_rated', lang, year='2019', bad=n['not_adequate'], all=sum(n.values()))
        assert said[4] == want and T('question.text.plan_ramps', lang) in said[5] and T('question.text.plan', lang) not in said[5]
        for k in ('source', 'crossings'): assert (TEXT[f'ramps.{k}.chania'][lang] in said[6]) == (town == 'chania')
    assert town != 'chania' or crossings(ids, 'question.text.crossings', 'el')

def test_a_town_without_such_records_is_asked_about_sidewalks_only():
    said = asked('rafina')['en']; assert 'ramp' not in ' '.join(said).lower() and T('question.text.plan', 'en') in said[-3]

@pytest.mark.parametrize('town, button, locale', [('athens-7', '#sum-print', 'el-GR'), ('athens-4', '#sum-print', 'el-GR'), ('athens-2', '#sum-all', 'en-GB'), ('chania', '#sum-print', 'el-GR'), ('chania', '#sum-print', 'en-GB')])
def test_the_report_counts_them_for_the_streets_to_look_at_first(visit, town, button, locale):
    page = ready(visit(town=town, locale=locale)); pages = len(report(page, button)); name, _, part = town.partition('-'); lang = locale[:2]; fix = section(page, 'fix'); part = part if button == '#sum-print' else ''
    assert pages <= 4; said = text(fix.locator('.slopes')); names = set(streets(fix)); judged = [p for x in STREETS[name] if (p := x['properties'])['settlement'] == name and (not part or str(p['district']) == part) and p['road_class'] not in ('pedestrian', 'steps')]
    known = lambda p: all(p[f'survey_sidewalk_{d}_class_m'] for d in SIDES) and walked(p) if name == 'athens' else all(p[f'survey_sidewalk_{d}_min_m'] is not None for d in SIDES)
    if lang == 'el':      # the names of the data. The English page writes them in Latin letters
        ids = {p['id'] for p in judged if p['street_name'] in names and known(p)}; n, _ = there(name, ids)
        want = T('council.ramps', lang, year='2022', all=lines(name, ids, lang)) if name == 'athens' else crossings(ids, 'council.crossings', lang) + T('council.ramps_rated', lang, year='2019', bad=n['not_adequate'], all=sum(n.values())); assert said == re.sub('<.*?>', '', want)
    assert re.search(r'\d+ (?:of|από) \d+', said) and not re.search(r'[{}]|undefined', said) and not page.problems

def test_a_report_is_printed_without_them_when_they_do_not_load(visit):
    page = ready(visit(town='athens-2')); page.route('**/athens-2-access.json', lambda r: r.abort()); assert len(report(page)) <= 4 and section(page, 'fix').locator('.slopes').count() == 0

def test_a_report_of_a_town_without_such_records_says_nothing(visit):
    page = ready(visit(town='rafina')); report(page); assert section(page, 'fix').count() == 1 and section(page, 'fix').locator('.slopes').count() == 0 and not page.problems
