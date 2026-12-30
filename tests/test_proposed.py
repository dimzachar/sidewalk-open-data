"""The works that Xanthi's accessibility plan proposes: drawn as the municipality's own maps have them, called proposals everywhere, and never said to be built or not built."""
from collections import Counter
import json, math, re
from pathlib import Path
import pytest
import town_files
from conftest import find
from latin import latin
from test_choice import HEAR
from test_map import english, ready

ROOT = Path(__file__).parent.parent
AT = '#feature-town-proposed'
load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
PLAN, T = load('data/proposed/xanthi.json'), town_files.texts(ROOT / 'data', ROOT / 'site')
LINES, SPOTS = Counter(x['k'] for x in PLAN['lines']), {k: len(v) for k, v in PLAN['points'].items()}
def km(kind): return sum(math.dist((a[0] * 83850, a[1] * 111050), (b[0] * 83850, b[1] * 111050)) for x in PLAN['lines'] if x['k'] == kind for a, b in zip(x['xy'], x['xy'][1:])) / 1000

# --- the source

def test_every_line_and_point_of_the_two_maps_is_there():
    """Counted in the files of the two maps, saved on 29 December 2026."""
    assert LINES == {'new': 17, 'improve': 393, 'shared': 20, 'surface': 19, 'nothing': 40} and SPOTS == {'ramp': 658, 'ramp_improve': 164, 'crossing': 269, 'crossing_improve': 81}
    assert [round(km(k), 1) for k in ('new', 'improve', 'shared', 'surface', 'nothing')] == [3.1, 34.2, 2.8, 2.5, 3.8]
    assert PLAN['plan']['approved'] == '2024-12-19' and PLAN['plan']['due'] == '2026-12-19' and PLAN['plan']['licence'] == 'CC BY-ND 4.0'

def test_the_page_draws_them_where_the_source_has_them():      # its terms allow no altered version
    page = load('_site/xanthi-proposed.json'); assert page['lines'] == PLAN['lines'] and page['points'] == PLAN['points']
    assert PLAN['lines'][0]['xy'][0] == [24.70479, 41.197429] and PLAN['lines'][0]['k'] == 'surface'      # read in the file of the map

def test_a_street_has_only_works_that_run_along_it():
    """Checked again in another way: a line of each of its kinds has its middle within 25 m of the street."""
    rows = load('data/xanthi.geojson')['features']; flat = lambda c: (c[0] * 83850, c[1] * 111050)
    def off(p, a, b):
        d = math.dist(a, b) or 1; s = max(0, min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / d ** 2)); return math.dist(p, (a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1])))
    middles = [(x['k'], tuple(sum(v) / 2 for v in zip(*max(zip(q, q[1:]), key=lambda e: math.dist(*e))))) for x in PLAN['lines'] for q in [[flat(c) for c in x['xy']]]]
    for name, x in PLAN['streets'].items():
        pieces = [e for f in rows if f['properties']['street_name'] == name for q in [[flat(c) for c in f['geometry']['coordinates']]] for e in zip(q, q[1:])]; assert pieces and (x['kinds'] or x['ramps']) and 'nothing' not in x['kinds'], name
        for k in x['kinds']: assert min(off(m, *e) for kind, m in middles if kind == k for e in pieces) < 25, (name, k)
    assert PLAN['streets']['Κατσώνη']['kinds'] == ['new', 'improve'] and PLAN['streets']['Περικλέους']['ramps'] == 37      # read by eye on the maps

def test_they_are_in_no_file_of_the_open_dataset():
    for f in (ROOT / '_site/data').rglob('*'):
        if f.is_file() and 'xanthi' in f.name: assert 'proposed' not in f.name and 'Κατασκευή Νέου' not in f.read_text(encoding='utf8', errors='ignore'), f
    assert not [k for f in load('data/xanthi.geojson')['features'][:1] for k in f['properties'] if 'propos' in k]

NEVER = r'\bnot (?:been )?built\b|\bunbuilt\b|\boverdue\b|\blate\b|εκπρόθεσμ|καθυστ|δεν έγιναν|δεν έχουν γίνει'
def test_no_text_says_that_they_were_built_or_were_not():
    texts = [v for k, x in T.items() if k.startswith('proposed.') for v in x.values()] + ['\n'.join(p) for p in load('_site/xanthi-question.json').values()] + [x['letter'][l] for x in load('_site/xanthi-proposed.json')['streets'] for l in ('el', 'en')]
    assert not [t for t in texts if re.search(NEVER, t, re.I)] and 'not what is there today' in T['proposed.not_today']['en'] and 'όχι η σημερινή κατάσταση' in T['proposed.not_today']['el']

# --- the question for the council

def test_the_question_gives_the_sums_and_asks_which_are_done():
    for lang, n in (('el', ('3,1 χλμ.', '34,2 χλμ.', '658')), ('en', ('3.1 km', '34.2 km', '658'))):
        _, known, ask, sources, _ = load('_site/xanthi-question.json')[lang]; assert all(w in known for w in n) and T['question.text.measure.works_proposed'][lang] in ask and PLAN['plan']['page'] in sources

# --- the page

def opened(page):
    ready(page); page.click(f'{AT} > summary'); page.locator(f'{AT} .rk').first.wait_for(); return page.locator(AT)

@pytest.mark.parametrize('width, locale', [(320, 'el-GR'), (1280, 'en-GB')])
def test_the_list_says_that_these_are_proposals_and_has_the_figures(visit, width, locale):
    page = visit(width, 780, town='xanthi', locale=locale); box = opened(page); el = locale == 'el-GR'; box.locator('details.rest summary').click(); text = box.inner_text()
    assert all(w in text for w in (('Είναι προτάσεις', '19 Δεκεμβρίου 2024', '19 Δεκεμβρίου 2026', '424/2024') if el else ('These are proposals', '19 December 2024', '19 December 2026', '424/2024')))
    for k in LINES: assert (f'{km(k):.1f}'.replace('.', ',') if el else f'{km(k):.1f}') in box.locator(f'[data-kind={k}]').inner_text()
    for k, n in SPOTS.items(): assert str(n) in box.locator(f'[data-kind={k}]').inner_text()
    links = {a.get_attribute('href') for a in box.locator('a').all()}; assert links == {PLAN['plan'][k] for k in ('url', 'page', 'lines', 'points')}
    if el: assert english(page) <= {'CC', 'BY', 'ND'}
    box.locator('[data-all]').click(); page.wait_for_function(f"document.querySelectorAll('{AT} .rk').length === {len(PLAN['streets'])}")
    assert {r.get_attribute('data-n') for r in box.locator('.rk').all()} == set(PLAN['streets']) and box.locator('.rk').first.get_attribute('data-n') == 'Κατσώνη'
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

INK = "() => { const c = document.querySelector('.leaflet-proposed-pane canvas'); if (!c) return []; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < d.length; i += 4) if (d[i + 3] === 255) s.add('#' + [0, 1, 2].map(k => d[i + k].toString(16).padStart(2, '0')).join('')); return [...s]; }"
def test_the_works_are_on_the_map_in_the_colours_of_the_source_and_go_when_it_closes(visit):
    page = visit(town='xanthi'); box = opened(page); roads = "document.querySelector('.leaflet-roads-pane').style.filter"; want = {PLAN['kinds'][k]['colour'] for k in ('improve', 'nothing', 'ramp')}
    page.wait_for_function(f"want => {{ const seen = ({INK})(); return want.every(c => seen.includes(c)); }}", arg=sorted(want)); assert 'grayscale' in page.evaluate(roads)
    box.locator('[data-show]').click(); page.wait_for_function(f"c => ({INK})().includes(c)", arg=PLAN['kinds']['new']['colour'])      # some of the new sidewalks lie beyond the edge of the town's map
    page.click(f'{AT} > summary'); page.wait_for_function(f"!({INK})().length"); assert page.evaluate(roads) == '' and not page.problems

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_button_says_what_the_map_shows(visit, locale):
    page = visit(town='xanthi', locale=locale); page.add_init_script(HEAR); page.reload(); box = opened(page); page.wait_for_timeout(100)      # HEAR knows a place for messages a moment after it came
    box.locator('[data-show]').focus(); page.keyboard.press('Enter'); page.wait_for_function('heard.length'); said = page.evaluate('heard.at(-1)'); new = [n for n, s in PLAN['streets'].items() if 'new' in s['kinds']]
    assert new and all((n if locale == 'el-GR' else latin(n)) in said for n in new) and (f"{km('new'):.1f}".replace('.', ',') if locale == 'el-GR' else f"{km('new'):.1f}") in said
    assert page.evaluate("document.activeElement.matches('[data-show]')") and not page.problems

def test_a_row_opens_its_street_and_the_letter_asks_which_of_its_works_are_done(visit):
    page = visit(town='xanthi'); opened(page).locator('.rk[data-n="Κατσώνη"]').click(); page.wait_for_function("document.querySelector('#card h3')?.textContent"); ready(page); page.click('#feature-street-ask-town > summary'); area = page.locator('#ask-body'); area.wait_for()
    for lang, text, words in (('el', area.input_value(), ('κατασκευή νέου πεζοδρομίου · βελτίωση', 'νέες ράμπες: 11')), ('en', page.locator('#ask-english').text_content(), ('new sidewalk; improvement', 'new ramps: 11'))):
        assert all(w in text for w in words) and T['ask-town.plan_proposed'][lang] in text and T['ask-town.plan_works'][lang] not in text and PLAN['plan']['page'] in text and len(text.split()) <= 425 and not re.search(NEVER, text, re.I)
    assert not page.problems

def test_a_street_without_works_gets_the_letter_that_it_had(visit):
    page = ready(visit(town='xanthi')); name = 'Σωκράτους'; assert name not in PLAN['streets']; find(page, name); page.click('#feature-street-ask-town > summary'); page.locator('#ask-body').wait_for()
    text = page.input_value('#ask-body'); assert T['ask-town.plan_works']['el'] in text and T['ask-town.plan_proposed']['el'] not in text and 'κατά μήκος αυτού του δρόμου' not in text and not page.problems
