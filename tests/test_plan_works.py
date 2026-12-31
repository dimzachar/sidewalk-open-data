"""The sidewalks and ramps that Irakleio's accessibility plan proposes: as the plan has them, called proposals of March 2023, and used by nothing else."""
from collections import Counter
import json, math, re
from pathlib import Path
import pytest
from test_map import ready

ROOT = Path(__file__).parent.parent
AT = '#feature-town-plan-works'
load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
WORKS, T = load('data/works/irakleio.json'), load('site/text/plan-works.json')
flat = lambda c: (c[0] * 87700, c[1] * 110990)
def long(kind): return sum(math.dist(flat(a), flat(b)) for x in WORKS['lines'] if x['k'] == kind for a, b in zip(x['xy'], x['xy'][1:]))

def test_the_plan_is_all_there():
    """Its text says 105 places for new ramps, 15 ramps to improve, 256.09 m of new and 4,143.43 m of rebuilt sidewalks. Its tables have 3 and 13 parts of streets."""
    assert {k: len(v) for k, v in WORKS['points'].items()} == {'ramp': 105, 'ramp_improve': 15} and WORKS['plan']['metres'] == {'new': 256, 'rebuild': 4143}
    assert Counter(p['k'] for p in WORKS['parts']) == {'new': 3, 'rebuild': 13}
    assert {(p['k'], p['street']) for p in WORKS['parts']} == {(x['k'], x['street']) for x in WORKS['lines']}      # every street of the tables is drawn, and no other

def test_the_lines_are_as_long_as_the_plan_says():
    """The plan counts sidewalks, one or two to a street, and a line here is a street."""
    assert 256 / 2 < long('new') < 256 and 4143 / 2 < long('rebuild') < 4143

def test_the_ramps_lie_at_the_works():      # their places are numbers in the plan, those of the lines are read off its maps: the two agree
    ends = [flat(c) for x in WORKS['lines'] for a, b in zip(x['xy'], x['xy'][1:]) for i in range(11) for c in [[a[0] + (b[0] - a[0]) * i / 10, a[1] + (b[1] - a[1]) * i / 10]]]
    off = sorted(min(math.dist(flat(c), e) for e in ends) for v in WORKS['points'].values() for c in v); assert off[int(.9 * len(off))] < 20 and off[-1] < 65, off[-12:]      # two on Irakleiou stand beyond the work on the map of the plan too

def test_only_the_council_question_uses_them_too():
    for f in (ROOT / '_site/data').rglob('*irakleio*'):
        if f.is_file() and f.suffix in ('.json', '.csv', '.geojson'): assert 'ramp_improve' not in f.read_text(encoding='utf8'), f
    for lang in ('el', 'en'): assert sum('105' in p or '4.143' in p or '4143' in p for p in load('_site/irakleio-question.json')[lang]) == 1      # the council question, below

NEVER = r'\bnot (?:been )?built\b|\bunbuilt\b|\boverdue\b|\blate\b|εκπρόθεσμ|καθυστ|δεν έγιναν|δεν έχουν γίνει'
def test_no_text_says_that_they_were_built_or_were_not():
    assert not [t for x in T.values() for t in x.values() if re.search(NEVER, t, re.I)] and 'not what is there today' in T['plan-works.not_today']['en'] and 'όχι η σημερινή κατάσταση' in T['plan-works.not_today']['el']

def test_every_text_is_asked_for_and_there():
    code = (ROOT / 'site/features/plan-works.js').read_text(encoding='utf8'); assert {k.removeprefix('plan-works.') for k in T} == {'title', 'new', 'rebuild', 'ramp', 'ramp_improve', *re.findall(r"T\('plan-works\.([a-z_]+)'", code)}

INK = "() => { const c = document.querySelector('.leaflet-plan-works-pane canvas'); if (!c) return []; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < d.length; i += 4) if (d[i + 3] === 255) s.add('#' + [0, 1, 2].map(k => d[i + k].toString(16).padStart(2, '0')).join('')); return [...s]; }"
@pytest.mark.parametrize('width, locale', [(320, 'el-GR'), (1280, 'en-GB')])
def test_the_page_says_what_they_are_and_draws_them_until_it_closes(visit, width, locale):
    page = visit(width, 780, town='irakleio', locale=locale); ready(page); page.click(f'{AT} > summary'); box = page.locator(AT); box.locator('[data-kind=ramp]').wait_for(); el = locale == 'el-GR'
    text = box.text_content(); assert all(w in text for w in (('προτάσεις του Μαρτίου 2023', '256 μ.', '4.143 μ.', '105', 'από Μουσσών έως Πολυτεχνείου') if el else ('proposals of March 2023', '256 m', '4143 m', '105', '15'))) and box.locator('li').count() == 16
    page.wait_for_function(f"want => {{ const seen = ({INK})(); return want.every(c => seen.includes(c)); }}", arg=['#ffffff', '#e31a1c']); assert 'grayscale' in page.evaluate("document.querySelector('.leaflet-roads-pane').style.filter")
    assert page.evaluate('document.documentElement.scrollWidth') <= width; page.click(f'{AT} > summary'); page.wait_for_function(f"!({INK})().length"); assert page.evaluate("document.querySelector('.leaflet-roads-pane').style.filter") == '' and not page.problems

@pytest.mark.parametrize('lang, new, rebuild', [('en', '256 m', '4143 m'), ('el', '256 μ.', '4.143 μ.')])
def test_the_council_question_asks_what_became_of_the_works(lang, new, rebuild):
    asked = [x for x in load('_site/irakleio-question.json')[lang] if rebuild in x]; line = asked[0].split('\n')[-1]
    assert len(asked) == 1 and line.startswith('4. ') and f"{len(WORKS['points']['ramp'])} " in line and new in line and '2023' in line and line[-1] == {'en': '?', 'el': ';'}[lang]
    assert [f.name for f in (ROOT / '_site').glob('*-question.json') if line[3:] in f.read_text(encoding='utf8')] == ['irakleio-question.json']
