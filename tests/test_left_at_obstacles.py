"""The width left at the narrowest point of each side of a block (Piraeus), in the letter about a street and in the report of the town. The figures are worked out again from the table of the plan."""
import csv, json, os, re
from pathlib import Path
import pytest
import town_files
from test_ask_town import WORDS
from test_letters_as_read import asked_first
from test_map import ready
from test_report import report, section, text
from figures import figure

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
ROWS = [f['properties'] for f in json.loads((ROOT / 'data/piraeus.geojson').read_text(encoding='utf8'))['features']]
PLAN = list(csv.DictReader(open(ROOT / 'data/piraeus_readings.csv', encoding='utf-8-sig', newline='')))
NEED, SIDES = .9, ('left', 'right')
ENDS = {(r['street'], f"{r['start']} – {r['end']}", r['side']) for r in PLAN if 'δεν υπάρχει πεζοδρόμιο' in r['at_obstacles']}      # the plan says that the sidewalk itself ends: nothing to clear

def sides(rows):
    """{(block, compass side): (left there, least and most of the sidewalk, page)}, each block side once."""
    return {(p[f'survey_block_{d}'], p[f'{d}_side_is']): (p[f'survey_at_obstacles_{d}_m'], p[f'survey_sidewalk_{d}_min_m'], p[f'survey_sidewalk_{d}_max_m'], p[f'survey_page_{d}'])
            for p in rows for d in SIDES if p[f'survey_at_obstacles_{d}_m'] is not None}

MEASURED = {n: sides([p for p in ROWS if p['street_name'] == n]) for n in sorted({p['street_name'] for p in ROWS})}
STREETS = {n: found for n, found in MEASURED.items() if any(v[0] < NEED for v in found.values())}

# the letter for the first stretch of every street under which the page offers it
EVERY = '''async () => {
  const { default: feature } = await import('./features/ask-town.js'), out = {}; Object.assign(TEXT, await (await fetch('features/ask-town.json')).json());
  const rows = Data.unpack(await (await fetch('piraeus.json')).json()), tight = c => c === 'none' || !'>≥'.includes(c[0]) && +c.replace(/^[<≤]/, '').split('-').at(-1) <= 1.5;
  for (const p of rows) if (p.street_name && !out[p.street_name]) { const box = document.createElement('div'); await feature.street(box, { ...tools, tight, town: 'piraeus', part: null, rows, street: p }); const el = box.querySelector('textarea')?.value; if (el) out[p.street_name] = { el, en: box.querySelector('#ask-english').textContent }; }
  return out; }'''

@pytest.fixture
def letters(visit):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript')); page.goto('about:blank'); page.goto(f'{page.site}#piraeus'); ready(page)
    found = page.evaluate(EVERY); assert not page.problems
    if os.environ.get('SHOW'): Path(os.environ['SHOW']).write_text(json.dumps(found, ensure_ascii=False), encoding='utf8')
    return found

def test_every_letter_of_piraeus_says_what_the_plan_measured(letters):
    assert set(STREETS) <= set(letters)
    for name, both in letters.items():
        found = STREETS.get(name, {}); little = {k: v for k, v in found.items() if v[0] < NEED}; free = lambda k, least: least >= NEED and (name, *k) not in ENDS; room = any(free(k, v[1]) for k, v in little.items())
        for l, said in both.items():
            T = lambda key, **v: re.sub(r'\{(\w+)\}', lambda m: figure(v[m[1]], l) if isinstance(v[m[1]], int) else str(v[m[1]]), TEXT[f'ask-town.{key}'][l]); num = lambda v: f'{v:g}'.replace('.', ',' if l == 'el' else '.')
            assert len(said.split()) <= WORDS and not re.search(r'undefined|NaN|null|[{}<>]', said), (name, len(said.split()))
            assert (T('ask_clear') in said) == room, name
            if not little: assert T('left', all=len(found)) not in said; continue
            assert T('left', all=len(found)) in said
            for key, n in (('left_none', sum(v[0] == 0 for v in little.values())), ('left_little', sum(v[0] > 0 for v in little.values()))): assert (f"- {T(key, n=n, w=num(NEED))}\n" in said) == bool(n), (name, key)
            named = [r for r in said.split('\n') if re.search(r'\((σελίδα PDF|PDF page) \d+\)$', r)]; assert len(named) == min(3, len(little)) or len(named) == 2 < len(little)
            want = {f"- {b}, {TEXT[f'walk.{at}'][l]}: {T('left_total', w=num(lo) if lo == hi else f'{num(lo)}–{num(hi)}')}, {T('left_some', w=num(v)) if v else T('left_nothing')} ({T('left_page', page=page)})": free((b, at), lo) for (b, at), (v, lo, hi, page) in little.items()}
            assert set(named) <= set(want) and sum(want[r] for r in named) == min(len(named), sum(want.values())), name      # first those where the sidewalk itself is wide enough

def test_the_letter_asks_to_free_these_points_before_it_gives_figures(letters):
    for name in ('Χειμάρρας', 'Αγίας Μαρίνας'):      # a narrow street, and one where every sidewalk is wide
        for l, said in letters[name].items(): asked_first(said, [TEXT['ask-town.ask_clear'][l]], TEXT['ask-town.forward'][l]); assert said.count('https://piraeus.gov.gr/') == 1

def test_a_sidewalk_that_ends_is_no_point_to_clear(letters):
    """On Dafniou the only sidewalk that is wide enough has no width left because it ends there."""
    assert {tuple(x) for x in town_files.towns(ROOT / 'data')['piraeus']['ends']} == ENDS and {n for n, *_ in ENDS} == {'Μεθώνης', 'Δαφνίου'}
    for name in ('Μεθώνης', 'Δαφνίου'):
        for l, said in letters[name].items(): asked_first(said, [TEXT['ask-town.ask'][l]], TEXT['ask-town.forward'][l]); assert TEXT['ask-town.ask_clear'][l] not in said

def test_the_named_pages_are_those_of_the_plan():
    """A block side of the map is a row of the table, with its page and what is left."""
    table = {(r['street'], f"{r['start']} – {r['end']}", int(r['page']), float(r['narrowest_m'])) for r in PLAN if r['narrowest_m']}
    assert all((n, b, v[3], v[0]) in table for n, found in STREETS.items() for (b, _), v in found.items())

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_the_report_says_it_for_the_streets_to_look_at_first(visit, locale):
    page = ready(visit(town='piraeus', locale=locale)); l = locale[:2]; pdf = report(page); fix = section(page, 'fix'); assert len(pdf) <= 4 and TEXT['council.left_note'][l].split('{')[0] in text(fix)
    rows = fix.locator('tbody tr').evaluate_all("v => v.map(r => [r.querySelector('b').textContent, r.querySelector('.hinder')?.textContent || ''])"); assert sum(bool(s) for _, s in rows) > 3
    plain = lambda key: re.sub('<[^>]+>', '', TEXT[f'council.{key}'][l])
    for _, said in rows:
        if not said: continue
        n = [int(x) for x in re.findall(r'\d+', said)]; assert 0 < sum(n[1:]) <= n[0] and said.replace('\u00a0', ' ').startswith(plain('left').split('{')[0]), said
    assert not page.problems
