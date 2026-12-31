"""The ramps and guide paths that the drawing of Corinth's traffic study marks: site/features/ramps-drawn.js."""
import csv, json, math, re
from collections import Counter
from pathlib import Path
import pytest
from test_map import ready

ROOT = Path(__file__).parent.parent; AT = '#feature-town-ramps-drawn'
load = lambda n: json.loads((ROOT / n).read_text(encoding='utf8'))
MARKS, STREETS, T = load('data/corinth-marks.geojson')['features'], {f['properties']['id']: f for f in load('data/corinth.geojson')['features']}, load('site/text/ramps-drawn.json')
of = lambda kind: [f for f in MARKS if f['properties']['kind'] == kind]
flat = lambda c: (c[0] * 87800, c[1] * 110990)
def off(q, line):
    """Metres from a place to a line."""
    def one(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]; t = max(0, min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / (dx * dx + dy * dy or 1))); return math.dist(q, (a[0] + t * dx, a[1] + t * dy))
    return min(one(a, b) for a, b in zip(line, line[1:]))
street = lambda i: [flat(c) for c in STREETS[i]['geometry']['coordinates']]

def test_every_mark_of_the_drawing_is_there():
    with open(ROOT / 'data/corinth_marks.csv', encoding='utf-8-sig', newline='') as f: rows = list(csv.DictReader(f))
    assert Counter(r['kind'] for r in rows) == {'ramp': 168, 'guide_path': 25} == Counter(f['properties']['kind'] for f in MARKS)
    metres = sum(math.dist(a, b) for r in rows if r['kind'] == 'guide_path' for p in [[tuple(map(float, x.split(','))) for x in r['points'].split()]] for a, b in zip(p, p[1:])); assert 1600 < metres < 1680

def test_each_lies_at_the_streets_it_names():
    for f in of('ramp'): assert f['properties']['stretches'] and all(off(flat(f['geometry']['coordinates']), street(i)) < 14.5 for i in f['properties']['stretches']), f['properties']['id']
    for f in of('guide_path'): c = [flat(x) for x in f['geometry']['coordinates']]; assert all(min(off(q, street(i)) for q in c + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(c, c[1:])]) < 14.5 for i in f['properties']['stretches']), f['properties']['id']

def test_a_side_with_a_guide_path_has_a_line_on_that_side():
    lines = [[flat(c) for c in f['geometry']['coordinates']] for f in of('guide_path')]; seen = Counter()
    for i, f in STREETS.items():
        for side in ('left', 'right'):
            if not f['properties'][f'survey_sidewalk_{side}_guide_path']: continue
            a, b = street(i)[0], street(i)[-1]; n = math.dist(a, b); assert f['properties'][f'survey_sidewalk_{side}_guide_path'] == 'present' and n; turn = 1 if side == 'left' else -1
            beside = [((a[0] + b[0]) / 2 - (b[1] - a[1]) / n * d * turn, (a[1] + b[1]) / 2 + (b[0] - a[0]) / n * d * turn) for d in (3, 5, 7, 9, 11)]; seen[f['properties']['street_name']] += 1
            assert min(off(q, l) for q in beside for l in lines) < 3, (i, side)
    assert set(seen) == {'Αράτου', 'Γεωργίου Παπανδρέου', 'Εθνικής Ανεξαρτησίας', 'Ιωνίας', 'Σ. Πυλαρινού', 'Σίσυφου'}

def test_nothing_says_that_a_ramp_is_missing():
    assert not [t for x in T.values() for t in x.values() if re.search(r'\bno ramps?\b|without a ramp|χωρίς ράμπ|δεν υπάρχει ράμπ', t, re.I)] and 'unknown' in T['ramps-drawn.unknown']['en'] and 'άγνωστη' in T['ramps-drawn.unknown']['el']
    assert not [i for i, f in STREETS.items() if any('ramp' in k for k in f['properties'])]

def test_every_text_is_asked_for_and_there():
    code = (ROOT / 'site/features/ramps-drawn.js').read_text(encoding='utf8'); assert {k.removeprefix('ramps-drawn.') for k in T} == {'title', *re.findall(r"T\('ramps-drawn\.([a-z_]+)'", code)}

INK = "() => { const c = document.querySelector('.leaflet-ramps-drawn-pane canvas'); if (!c) return []; const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < d.length; i += 4) if (d[i + 3] === 255) s.add('#' + [0, 1, 2].map(k => d[i + k].toString(16).padStart(2, '0')).join('')); return [...s]; }"
@pytest.mark.parametrize('width, locale', [(320, 'el-GR'), (1280, 'en-GB')])
def test_the_page_draws_them_until_it_closes(visit, width, locale):
    page = visit(width, 780, town='corinth', locale=locale); ready(page); page.click(f'{AT} > summary'); box = page.locator(AT); box.locator('.k').first.wait_for()
    assert all(w in box.text_content() for w in (('168', '1,6 χλμ.', 'Ιωνίας', 'άγνωστη') if locale == 'el-GR' else ('168', '1.6 km', 'Ionias', 'unknown')))
    page.wait_for_function(f"want => {{ const seen = ({INK})(); return want.every(c => seen.includes(c)); }}", arg=['#377eb8', '#000000'])
    assert page.evaluate('document.documentElement.scrollWidth') <= width; page.click(f'{AT} > summary'); page.wait_for_function(f"!({INK})().length"); assert page.evaluate("document.querySelector('.leaflet-roads-pane').style.filter") == '' and not page.problems
