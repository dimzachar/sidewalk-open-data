"""The street works that the accessibility plan of Papagou-Cholargos proposes: as the municipality's layer has them, called proposals everywhere, and used by nothing else."""
from collections import Counter
import json, math, re
from pathlib import Path
import pytest
from test_map import ready

ROOT = Path(__file__).parent.parent
AT = '#feature-town-street-works'
load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
WORKS, T = load('data/works/papagou-cholargos.json'), load('site/text/street-works.json')
LINES, ROWS = WORKS['lines'], {f['properties']['id']: f for f in load('data/papagou-cholargos.geojson')['features']}
flat = lambda c: (c[0] * 87760, c[1] * 110990)
by = {x['n']: x for x in LINES}

def test_every_line_of_the_layer_is_there():
    """Counted in the layer, saved on 31 December 2026."""
    assert sorted(by) == list(range(1, 39)) and Counter(x['k'] for x in LINES) == {'widen': 10, 'renew': 4, 'clear': 16, 'pedestrian': 1, 'other': 7}
    assert sum(any(w.startswith('ramps') for w in x['works']) for x in LINES) == 37 and sum(any(w.startswith('guide') for w in x['works']) for x in LINES) == 6
    assert round(sum(x['m'] for x in LINES) / 1000, 1) == 17.9 and WORKS['plan']['licence'] == 'CC BY 4.0'
    for x in LINES: assert abs(sum(math.dist(flat(a), flat(b)) for part in x['xy'] for a, b in zip(part, part[1:])) - x['m']) < .01 * x['m'] + 1, x['n']

def test_some_lines_read_by_hand_in_the_layer():
    assert (by[9]['street'], by[9]['works']) == ('Μακεδονίας', ['widen', 'parking_left', 'ramps']) and (by[26]['street'], by[26]['works']) == ('Σακελλάριου', ['pedestrian'])
    assert (by[35]['street'], by[35]['from'], by[35]['to'], by[35]['works']) == ('Κύπρου', 'Μεσογείων', 'Ιωνίας', ['move', 'ramps', 'guide_one_side']) and by[23]['works'] == ['ramps_one_side', 'uproot_junction']

def test_each_line_lies_on_its_street():
    """The stretch that a row opens has the name of the row, and its middle is within 20 m of the line."""
    for x in LINES:
        f = ROWS[x['at']]; assert f['properties']['street_name'] == x['street']; q = [flat(c) for c in f['geometry']['coordinates']]; middle = q[len(q) // 2] if len(q) > 2 else tuple(sum(v) / 2 for v in zip(*q))
        assert min(math.dist(middle, (a[0] + (b[0] - a[0]) * i / 50, a[1] + (b[1] - a[1]) * i / 50)) for part in x['xy'] for a, b in zip(map(flat, part), map(flat, part[1:])) for i in range(51)) < 20, x['n']
        assert {x[k] for k in ('from', 'to') if k in x} <= {f['properties']['street_name'] for f in ROWS.values()}

def test_nothing_else_uses_them():
    for f in (ROOT / '_site/data').rglob('*papagou*'):
        if f.is_file() and f.suffix in ('.json', '.csv', '.geojson'): assert 'uproot' not in f.read_text(encoding='utf8'), f
    assert not [p for v in load('_site/papagou-cholargos-question.json').values() for p in v if '17.9' in p or '17,9' in p]

NEVER = r'\bnot (?:been )?built\b|\bunbuilt\b|\boverdue\b|\blate\b|εκπρόθεσμ|καθυστ|δεν έγιναν|δεν έχουν γίνει'
def test_no_text_says_that_they_were_built_or_were_not():
    assert not [t for x in T.values() for t in x.values() if re.search(NEVER, t, re.I)] and 'not what is there today' in T['street-works.not_today']['en'] and 'όχι η σημερινή κατάσταση' in T['street-works.not_today']['el']

def test_every_text_is_asked_for_and_there():
    code = (ROOT / 'site/features/street-works.js').read_text(encoding='utf8')
    assert {k.removeprefix('street-works.') for k in T} == {'title', *(f"kind.{x['k']}" for x in LINES), *(f'work.{w}' for x in LINES for w in x['works']), *re.findall(r"T\('street-works\.([a-z_]+)'", code)}

INK = "() => { const c = document.querySelector('.leaflet-street-works-pane canvas'); if (!c) return []; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < d.length; i += 4) if (d[i + 3] === 255) s.add('#' + [0, 1, 2].map(k => d[i + k].toString(16).padStart(2, '0')).join('')); return [...s]; }"
def opened(page):
    ready(page); page.click(f'{AT} > summary'); page.locator(f'{AT} .rk').first.wait_for(); return page.locator(AT)

@pytest.mark.parametrize('width, locale', [(320, 'el-GR'), (1280, 'en-GB')])
def test_the_page_says_what_they_are_and_draws_them_until_it_closes(visit, width, locale):
    page = visit(width, 780, town='papagou-cholargos', locale=locale); box = opened(page); el = locale == 'el-GR'
    text = box.text_content(); assert all(w in text for w in (('Είναι προτάσεις', '17,9 χλμ.', '4,4 χλμ.', '38', '37') if el else ('These are proposals', '17.9 km', '4.4 km', '38', '37'))) and {a.get_attribute('href') for a in box.locator('a').all()} == {WORKS['plan']['page']}
    page.wait_for_function(f"want => {{ const seen = ({INK})(); return want.every(c => seen.includes(c)); }}", arg=['#ffffff', '#c2410c', '#0369a1']); assert 'grayscale' in page.evaluate("document.querySelector('.leaflet-roads-pane').style.filter")
    box.locator('[data-all]').click(); page.wait_for_function(f"document.querySelectorAll('{AT} .rk').length === 38"); rows = ' '.join(box.locator('.rk').all_inner_texts())
    assert all(w in rows for w in (('από Κορυτσάς έως Αναστάσεως', 'και ο παράδρομος') if el else ('from Korytsas to Anastaseos', 'and its service road'))) and page.evaluate('document.documentElement.scrollWidth') <= width
    fewer = box.locator('[data-all]'); said = int(re.search(r'\d+', fewer.inner_text())[0]); fewer.click(); page.wait_for_function(f"document.querySelectorAll('{AT} .rk').length === {said}")      # the button says how many rows it leaves
    page.click(f'{AT} > summary'); page.wait_for_function(f"!({INK})().length"); assert page.evaluate("document.querySelector('.leaflet-roads-pane').style.filter") == '' and not page.problems

def test_a_row_opens_its_street(visit):
    page = visit(town='papagou-cholargos'); row = opened(page).locator('.rk').first; row.click(); page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Εθνικής Αμύνης')"); assert not page.problems
