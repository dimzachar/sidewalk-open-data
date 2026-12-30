"""The streets as text: every stretch is there once, each width with its source, and the pages work with a screen reader and on a phone."""
import gzip, html, json, re, urllib.error
from collections import Counter
from pathlib import Path
import pytest
import build_streets as B, pack_tables, town_files

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
EN, EL = (B.Words(TEXT, l) for l in ('en', 'el'))
AXE = ROOT / 'node_modules/axe-core/axe.min.js'
PAGE = 15       # kilobytes after compression

TABLES = pack_tables.unpack(SITE)
read = lambda path: TABLES.get(path) or (SITE / f'{path}.html').read_text(encoding='utf8')
stretches = lambda town: json.loads((SITE / f'data/v1/towns/{town}.json').read_text(encoding='utf8'))['stretches']
pages = lambda town, lang='en': [text for path, text in TABLES.items() if path.startswith(f'streets/{lang}/{town}/')]

ALL = TABLES | {f.relative_to(SITE).as_posix()[:-5]: f.read_text(encoding='utf8') for f in (SITE / 'streets').rglob('*.html')}

def made(id='a', line=((24, 35), (24.001, 35)), widths=(), faces=('north', 'south'), name='Α', on_foot=None):
    return {'id': id, 'street_name': name, 'on_foot': on_foot, 'length_m': 50, 'left_faces': faces[0], 'right_faces': faces[1], 'line': line, 'widths': list(widths)}

def width(low, high, part='sidewalk', side='left', state='existing', kind='surveyed', figure='class', printed=None):
    return dict(part=part, side=side, state=state, kind=kind, figure=figure, min_m=low, max_m=high, as_published=printed)

@pytest.mark.parametrize('town', TOWNS)
def test_every_stretch_is_in_the_tables_once(town):
    """Each row's link names one stretch. Followed by the rows' own rule, the rows together hold every stretch, and all the metres."""
    S = stretches(town); ids = {s['id'] for s in S}
    for lang in B.LANGS:
        linked, metres = [], 0
        for f in pages(town, lang):
            text = f
            linked += [html.unescape(i) for i in re.findall(rf'<tr><th scope="row"><a href="/#{town}(?:-\d+)?/([^/]+)/', text)]
            metres += sum(int(n.replace('.', '')) for n in re.findall(r'<span class="s">\D*(\d[\d.]*) ', text))
        assert len(linked) == len(set(linked)) and set(linked) <= ids
        assert metres == pytest.approx(sum(s['length_m'] for s in S), rel=.01, abs=len(linked) / 2)
    by = {}
    for s in S: by.setdefault(s['street_name'], []).append(s)
    for group in by.values():
        R = B.rows(group, {})
        assert Counter(x['id'] for r in R for x in r['run']) == Counter(s['id'] for s in group)
        assert all(len({B.said(x) for x in r['run']}) == 1 for r in R)

@pytest.mark.parametrize('town', TOWNS)
def test_every_width_says_what_it_is(town):
    kinds = [TEXT[f'list.kind.{k}']['en'] for k in B.KINDS]
    planned = [TEXT[f'list.kind.{k}']['en'] for k in ('city_plan', 'proposal')]
    for f in pages(town):
        for table in re.findall(r'<table.*?</table>', f, re.S):
            columns = re.findall(r'<th scope="col">(.*?)</th>', table)
            for row in re.findall(r'<tr><th scope="row">.*?</tr>', table):
                cells = re.findall(r'<td>(.*?)</td>', row); assert len(cells) == len(columns) - 1 > 0
                for column, cell in zip(columns[1:], cells):
                    assert cell
                    for said in re.split('<br>|; ', html.unescape(cell)):
                        if re.search(r'\d', said) or 'no sidewalk' in said: assert said.endswith(tuple(kinds)), said
                        assert said.endswith(tuple(planned)) <= (column == 'Planned'), said
                        if column == 'Planned' and re.search(r'\d', said): assert said.endswith(tuple(planned)), said

def test_a_cell_says_what_the_source_says_and_no_more():
    cell = lambda col, *w, T=EN, **k: [x.replace('\u00a0', ' ') for x in T.cell(col, made(widths=w, **k))]
    assert cell('sidewalk') == ['unknown'] and cell('road') == ['unknown'] and cell('planned') == ['unknown']
    assert cell('sidewalk', width(None, 1.5, printed='<1.5')) == ['North side: under 1.5 m, surveyed', 'South side: unknown']
    assert cell('sidewalk', width(None, .6, printed='≤0.6'), width(1.5, None, side='right', printed='≥1.5')) == ['North side: up to 0.6 m, surveyed', 'South side: at least 1.5 m, surveyed']
    assert cell('sidewalk', width(0, 0, figure='none'), width(0, 0, side='right', figure='none')) == ['Both sides: no sidewalk, surveyed']
    assert cell('sidewalk', width(1, 2, printed='1.0-2.0'), width(1.2, 1.2, kind='study', figure='single')) == ['North side: 1 to 2 m, surveyed; 1.2 m, from a study', 'South side: unknown']
    assert cell('sidewalk', width(1.2, 1.2, side=None, figure='single')) == ['Side not stated: 1.2 m, surveyed']
    assert cell('sidewalk', width(.9, .9, part='sidewalk_at_obstacles', figure='single')) == ['North side: unknown; 0.9 m left at an obstacle, surveyed', 'South side: unknown']
    assert cell('sidewalk', on_foot='steps') == ['Steps']
    plan = width(12, 12, part='street', side=None, state='planned', kind='city_plan', figure='single')
    assert cell('planned', plan) == ['Whole street 12 m, planned, city plan'] and cell('road', plan) == cell('sidewalk', plan) == ['unknown']
    lines = width(9, 9, part='street', side=None, kind='property_lines', figure='single')
    assert cell('street', lines) == ['9 m, between property lines'] and cell('road', lines) == cell('planned', lines) == ['unknown']
    assert cell('road', width(7.5, 11, part='road', side=None, printed='7.5-11'), T=EL) == ['7,5 έως 11 μ., από αποτύπωση']

def test_a_row_joins_only_stretches_that_follow_each_other_and_say_the_same():
    at = lambda a, b: ((24 + a / 1000, 35), (24 + b / 1000, 35)); w = [width(1, 2)]
    ids = lambda S, crossing={}: [([x['id'] for x in r['run']], r['ends']) for r in B.rows(S, crossing)]
    # drawn the other way, the same side is the right one
    turned = made('b', at(2, 1), [width(1, 2, side='right')], ('south', 'north'))
    crossing = {(24.0, 35): {'Α', 'Β'}, (24.003, 35): {'Α', 'Γ'}}
    assert ids([made('c', at(2, 3), w), turned, made('a', at(0, 1), w)], crossing) == [(['a', 'b', 'c'], ['Β', 'Γ'])]
    assert len(ids([made('a', at(0, 1), w), made('b', at(1, 2), [width(1, 1.5)])])) == 2      # another width
    assert len(ids([made('a', at(0, 1), w), made('b', at(1.5, 2), w)])) == 2                  # a gap
    assert len(ids([made('a', at(0, 1), w), made('b', at(1, 2), w), made('c', ((24.001, 35), (24.001, 35.001)), w)])) == 3      # a fork

def test_the_pages_are_small_and_leave_room_for_the_other_files():
    files = [f for f in SITE.rglob('*') if f.is_file()]
    assert len(files) < 15000, 'Cloudflare takes 20,000 files on the free plan: put more rows on a page of scripts/build_streets.py'
    big = {path: n for path, text in ALL.items() if (n := len(gzip.compress(text.encode(), 6)) / 1000) > PAGE}
    assert not big

def test_every_link_between_the_pages_leads_somewhere():
    seen = {}
    for name, text in {'streets': read('streets'), **ALL}.items():
        for path, anchor in re.findall(r'href="(/streets[^"#]*)(?:#([^"]+))?"', text):
            if path not in seen: assert path[1:] == 'streets' or path[1:] in ALL, (name, path); seen[path] = read(path[1:])
            assert not anchor or f'id="{anchor}"' in seen[path]
    assert {f'/streets/{l}/{t}' for t in TOWNS for l in B.LANGS} <= set(seen)

def test_a_town_page_says_what_is_missing_and_gives_its_terms():
    index = json.loads((SITE / 'data/v1/index.json').read_text(encoding='utf8'))
    for town, t in index['towns'].items():
        parts = {w['part'] for w in t['widths'] if w['state'] == 'existing'}
        for lang in B.LANGS:
            text = html.unescape(read(f'streets/{lang}/{town}'))
            assert t['terms'][lang] in text and t['credit'][lang] in text and TEXT['list.how.clear'][lang] in text and TEXT['list.how.unknown'][lang] in text
            for part in ('sidewalk', 'road'): assert (TEXT[f'list.no.{part}'][lang] in text) == (part not in parts), (town, part)

def test_names_with_terms_of_their_own_are_not_stored_beside_the_widths():
    for town, t in TOWNS.items():
        if 'names' not in t: continue
        names = set(json.loads((ROOT / f"data/{t['names']}.json").read_text(encoding='utf8')).values())
        for f in pages(town): assert not [n for n in names if n in f]

def test_every_text_of_the_lists_is_used():
    script = (ROOT / 'scripts/build_streets.py').read_text(encoding='utf8')
    made_up = ('no.', 'col.', 'on_foot.', 'side.', 'planned.', 'kind.', 'explain.')      # T(f'start.{value}')
    for k in TEXT:
        if k.startswith('list.') and k not in ('list.link', 'list.title', 'list.lead'):
            k = k.removeprefix('list.'); assert f"'{k}'" in script or f'"{k}"' in script or k.startswith(made_up), k

@pytest.mark.parametrize('scheme', ['light', 'dark'])
@pytest.mark.parametrize('path', ['streets', 'streets/en/athens', 'streets/en/athens/3-2', 'streets/el/agios-nikolaos/2', 'streets/el/lamia/1', 'streets/en/piraeus/1', 'streets/el/patras/20', 'streets/en/thessaloniki/3'])
def test_the_accessibility_checker_finds_nothing(visit, path, scheme):
    page = visit(width=390, height=800); page.emulate_media(color_scheme=scheme)
    page.goto(page.site + path); page.wait_for_load_state('networkidle')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'wider than a phone'
    page.evaluate(AXE.read_text(encoding='utf8'))
    found = page.evaluate('axe.run()')
    assert [(v['id'], v['nodes'][0]['html'][:200]) for v in found['violations']] == [] and len(found['passes']) > 10
    assert page.problems == []

def test_a_visitor_goes_from_the_map_to_a_street_as_text_and_back(visit):
    page = visit(locale='el-GR', width=390)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="list.link"]'); page.wait_for_url('**/streets')
    assert page.get_attribute('html', 'lang') == 'el' and page.locator('main:visible').count() == 1
    page.get_by_role('link', name='Αθήνα', exact=True).click(); page.wait_for_url('**/streets/el/athens')
    page.locator('main ul a').first.click(); page.wait_for_selector('main table')
    page.click('#lang'); page.wait_for_url('**/streets/en/athens/1-1')
    row = page.get_by_role('rowheader').get_by_role('link').first; street = page.locator('main h2').first.inner_text()
    row.click(); page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=street)
    assert page.problems == []

def test_the_browser_adds_the_names_that_are_not_stored(visit):
    page = visit(); page.goto(page.site + 'streets/en/lamia/1'); page.wait_for_selector('th a span[lang=el]')
    names = json.loads((ROOT / 'data/lamia-names.json').read_text(encoding='utf8')); a = page.locator('th a:has(span)').first
    assert a.locator('span').inner_text() == names[a.get_attribute('data-id')] and page.problems == []

@pytest.mark.parametrize('town', ['athens', 'rafina', 'larissa', 'kifisia'])
def test_a_row_with_a_missing_or_narrow_sidewalk_leads_to_the_button_for_who_cannot_pass(town):
    """And no other row does: not one with a wide, unknown or only planned width."""
    by = {s['id']: s for s in stretches(town)}; names = 'names' in town_files.towns(ROOT / 'data')[town]; seen = set()
    for f in pages(town, 'el'):
        for id, end in re.findall(rf'<a href="/#{town}(?:-\d+)?/([^/]+)/[\d.,-]+(/here)?"', f):
            s = by[html.unescape(id)]; w = [x for x in s['widths'] if x['part'] == 'sidewalk' and x['state'] == 'existing']
            bad = not s['on_foot'] and bool(s['street_name'] or names) and any(x['figure'] == 'none' or (x['max_m'] or 9) <= 1.5 for x in w)
            assert bool(end) == bad, id; seen.add(bad)
    assert seen == ({False} if town == 'kifisia' else {True, False})

def test_a_page_taken_out_of_its_file_is_like_any_other_page(site):
    """Search engines and old links have these addresses. The page of a town must not start the Worker, so it stays a file."""
    for path in ('streets/el/athens/1-1', 'streets/en/drama/2', max(TABLES, key=lambda p: (len(p.split('/')[-1]), p.split('/')[-1]))):
        r = site.get(path); assert r.read().decode('utf8') == TABLES[path] and r.headers['Content-Type'].startswith('text/html') and r.headers['Content-Security-Policy'] == "frame-ancestors 'self'"
        for end in ('.html?x=1', '/?x=1'): assert site.get(path + end).url == f'{site.url}{path}?x=1'
    for wrong in ('streets/el/drama/999', 'streets/el/drama/0', 'streets/el/nowhere/1', 'streets/el/drama/x', 'streets/el/athens/1'):
        with pytest.raises(urllib.error.HTTPError, match='404') as e: site.get(wrong)
        assert e.value.read() == (SITE / '404.html').read_bytes(), wrong
    assert {f.relative_to(SITE).as_posix() for f in (SITE / 'streets').rglob('*.html')} == {f'streets/{l}/{t}.html' for l in B.LANGS for t in TOWNS}
    assert f'const PAGES = {pack_tables.PAGES};' in (ROOT / 'worker/tables.ts').read_text(encoding='utf8')
