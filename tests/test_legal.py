"""The terms and the privacy page: they are on every page, and what they say about the site is true. When one of these fails, change the site or the text, not the test."""
import json, math, re, sqlite3
from pathlib import Path
import pytest
import build_legal as L, town_files
from conftest import choose, find, tap
from test_map import ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
read = lambda path: (ROOT / path).read_text(encoding='utf8')
says = lambda key, lang='en': TEXT[f'legal.{key}'][lang]
PAGES = [f for f in SITE.rglob('*.html') if f not in (SITE / 'index.html', SITE / 'el.html') and '<main' in f.read_text(encoding='utf8')]

def test_every_page_links_both_in_its_own_language():
    # the map page has them in a group of its own, see the next test
    assert len(PAGES) > 100
    for f in PAGES:
        for tag, lang, body in re.findall(r'(<main(?: lang="(\w+)")?[^>]*>)(.*?)</main>', f.read_text(encoding='utf8'), re.S):
            lang = lang or re.search('<html lang="(..)"', f.read_text(encoding='utf8'))[1]
            own = 'el/' if f.is_relative_to(SITE / 'el') else ''      # the Greek editions link each other
            assert all(f'<a href="/{own}{p}">{TEXT[f"legal.{p}"][lang]}</a>' in body for p in L.OPEN), (f, lang)

@pytest.mark.parametrize('size', [(390, 844), (1280, 800)])
@pytest.mark.parametrize('locale, lang', [('en-GB', 'en'), ('el-GR', 'el')])
@pytest.mark.parametrize('town', ['', 'athens-1'])
def test_the_home_page_and_a_town_show_both_links_without_opening_anything(visit, size, locale, lang, town):
    page = ready(visit(*size, locale=locale, town=town), False); assert page.locator('.group[open]:not(html.start #g-town)').count() == 0
    if not town: page.locator('.spot').first.wait_for()
    for name in L.OPEN:
        link = page.locator(f'#legal a[href="{name}"]'); assert link.is_visible() and link.inner_text() == says(name, lang) and link.bounding_box()['height'] >= 44
    assert page.evaluate("(() => {const e = document.getElementById('legal').getBoundingClientRect(); return [...document.querySelectorAll('.group, #maps')].every(g => !g.checkVisibility() || g.getBoundingClientRect().bottom <= e.top + 1 || g.getBoundingClientRect().right <= e.left + 1)})()")
    page.click('#legal a[href="privacy"]'); page.wait_for_url('**/privacy'); assert not page.problems

def test_the_report_form_leads_to_what_happens_with_a_report(visit):
    page = visit(); ready(page)
    find(page, 'Πλαστήρα'); page.locator('#card a[href="privacy#report"]').wait_for(state='attached')
    page.goto(page.site + 'privacy#report'); assert page.locator('#report-en').get_attribute('open') is not None and not page.problems

@pytest.mark.parametrize('locale, lang', [('en-GB', 'en'), ('el-GR', 'el')])
@pytest.mark.parametrize('name', L.OPEN)
def test_a_page_says_who_runs_the_site_and_leaves_no_gap(visit, name, locale, lang):
    page = visit(locale=locale); page.goto(page.site + name); main = page.locator('main:visible'); who = L.operator(ROOT / 'data')
    assert page.title() == main.locator('h1').inner_text() == says(name, lang) and who['name'] in main.inner_text()
    assert not re.search(r'\{\w+\}|\*\*|\]\(', main.text_content())
    for a in main.locator('a').evaluate_all('v => v.map(a => a.getAttribute("href"))'):
        if a.startswith('/'): assert (SITE / a[1:]).is_file() or (SITE / f'{a[1:]}.html').is_file(), a

def test_every_text_is_used():
    used = {f'legal.{n}.{k}.{x}' for n in L.OPEN for k in (*L.OPEN[n], *L.FOLDED[n]) for x in ('title', 'text')} | {f'legal.{n}{x}' for n in L.OPEN for x in ('', '.lead')}
    assert {k for k in TEXT if k.startswith('legal.')} == used | {'legal.updated', 'legal.contact.email', 'legal.contact.github', 'legal.contact.issues'}

def test_an_email_and_an_address_replace_the_way_through_github():
    index = {'towns': {}}; who = {'name': 'A', 'url': None, 'email': 'a@example.org', 'address': 'Street 1'}
    fill = L.words(TEXT, who, index, 'en'); assert fill['operator'] == 'A, Street 1' and 'mailto:a@example.org' in fill['contact'] and 'issues' not in fill['contact']

# --- what the privacy page says

def test_the_browser_keeps_only_what_the_page_names():
    code = ''.join(f.read_text(encoding='utf8') for f in [*(ROOT / 'site').rglob('*.js'), *(ROOT / 'site').glob('*.html'), *(ROOT / 'scripts').glob('*.py')] if 'vendor' not in f.parts)
    named = set(re.findall(r'^- `(\w+)`', says('privacy.browser.text'), re.M))
    assert set(re.findall(r"localStorage\.setItem\('(\w+)'", code)) == named and code.count('localStorage.setItem(') == len(re.findall(r"localStorage\.setItem\('\w+'", code))
    assert not re.search(r'document\.cookie|sessionStorage|indexedDB', code)
    # the copy of a town, which only "Keep" makes: tests/test_offline.py shows that nothing is there before it, and nothing after it is removed
    keepers = {str(f.relative_to(ROOT)) for f in [*(ROOT / 'site').rglob('*.js'), *(ROOT / 'site').glob('*.html')] if 'vendor' not in f.parts and re.search(r'serviceWorker\.register|caches\.open|cache\.put', f.read_text(encoding='utf8'))}
    assert keepers == {'site/sw.js', 'site/features/offline.js'} and all(w in says('privacy.browser.text', l) for l in L.LANGS for w in ('Cache Storage', 'service worker'))
    assert not re.search('Set-Cookie', ''.join(f.read_text(encoding='utf8') for f in (ROOT / 'worker').glob('*.ts')), re.I)

def test_every_column_that_a_visitor_fills_is_named():
    """What is stored, column by column, with the words of the page for it. A new column fails here until the page says it."""
    named = {
        'reports': ('report', {'created_at': 'the time', 'segment_id': 'the piece of street', 'part': 'which width is wrong', 'width_m': 'the width you give', 'note': 'your note', 'version': 'the version of the site', 'status': 'what became of the report', 'answer': 'our answer'}),
        'faults': ('faults', {'day': 'one line a day', 'source': 'our own server', 'message': 'the error message', 'place': 'the place in the code', 'version': 'the version of the page', 'count': 'a count', 'last_at': 'the time of the last one'}),
        'misses': ('faults', {'day': 'a daily total', 'kind': 'a search or a route', 'place': 'for that town', 'count': 'one is added'}),
    }
    db = sqlite3.connect(':memory:')
    for f in sorted((ROOT / 'migrations/reports').glob('*.sql')): db.executescript(f.read_text(encoding='utf8'))
    for table, (key, words) in named.items():
        assert {r[1] for r in db.execute(f'PRAGMA table_info({table})')} - {'id'} == set(words), table
        for w in words.values(): assert w in says(f'privacy.{key}.text'), (table, w)
    assert {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} == {*named, 'checks', 'cant_pass', 'cant_pass_days', 'cant_pass_seen', 'cant_pass_salt'}      # checks holds nothing of visitors, and the presses have a text of their own

def test_no_other_server_is_asked_and_no_cookie_is_set(visit):
    page = visit(town=''); asked = set(); page.on('request', lambda r: asked.add(re.sub(r'^(\w+:(?://[^/]+)?).*', r'\1', r.url)))
    ready(page, False); choose(page, 'athens'); page.wait_for_load_state('networkidle')
    for name in ('compare', 'data', 'news', 'streets', 'streets/el/athens', 'terms', 'privacy', 'nowhere', 'embed?town=athens&lang=el'): page.goto(page.site + name); page.wait_for_load_state('networkidle')
    assert asked - {'data:', 'blob:'} == {page.site.rstrip('/')} and page.context.cookies() == []
    page.goto(page.site); assert set(page.evaluate('Object.keys(localStorage)')) <= {'lang', 'town'}

def test_what_the_server_can_tell_about_a_street_or_a_route_is_what_the_page_says(visit):
    page = ready(visit()); asked = []; page.on('request', lambda r: asked.append(r.url.removeprefix(page.site)))
    tap(page); page.wait_for_load_state('networkidle'); assert not [a for a in asked if 'squares/' in a or 'tiles/' in a or 'street=' in a]
    page.click('#street-share'); page.locator('#send img').wait_for(); squares = [a for a in asked if 'squares/' in a and not a.endswith('/index.json')]
    zoom, y = (int(n) for n in re.fullmatch(r'squares/(\d+)-\d+-(\d+)\.json', squares[0]).groups()); assert len(squares) == 1 and zoom <= 16 and not [a for a in asked if 'tiles/' in a]
    y, zoom = y << 16 - zoom, 16      # the smallest that a file can hold: the page promises no less
    # the side of that square: a degree of longitude is shorter the further north it is
    side = 40075017 / 2 ** zoom / math.cosh(math.pi * (1 - 2 * y / 2 ** zoom)); told = int(re.search(r'map square around it, at least about (\d+) m wide', says('privacy.location.text'))[1]); assert abs(side - told) < 20
    # whatever else fetches such a square is named there too
    named = {'site/picture.js': 'sharing.button', 'site/features/to-scale.js': 'to-scale.street', 'site/features/proper-sidewalk.js': 'proper-sidewalk.street', 'site/embed.js': None}
    assert {str(f.relative_to(ROOT)) for f in (ROOT / 'site').rglob('*.js') if 'near(' in (t := f.read_text(encoding='utf8')) and ('Picture.near(' in t or 'squares/index.json' in t)} == set(named)
    assert all(f'“{TEXT[k]["en"]}”' in says('privacy.location.text') for k in named.values() if k) and 'inside an article' in says('privacy.location.text') and TEXT['to-scale.street']['el'] in says('privacy.location.text', 'el')
    link = page.input_value('#share-link'); assert '?street=' in link      # in the query, which a server receives, and not after a #
    assert '?route=' in read('site/route.js') and 'has that street, or the points of that route, in its address' in says('privacy.leave.text')

def test_the_page_says_which_presses_are_kept_with_a_point():
    kept = [json.loads(f.read_text(encoding='utf8')) for f in (SITE / 'cant-pass/names').glob('*.json')]
    assert any(spots for t in kept for name, spots in t.items() if name) and any(t.get('') for t in kept)      # a name that several streets have, and no name
    for l, words in (('en', ('its town and its name', 'several streets in the town have that name', 'or the street has none', 'a point near the middle')), ('el', ('την πόλη και το όνομά του', 'το ίδιο όνομα πολλοί δρόμοι', 'δεν έχει όνομα', 'ένα σημείο κοντά στη μέση'))):
        assert all(w in says('privacy.press.text', l) for w in words), l

def test_no_page_loads_a_file_from_another_server():
    for f in [*SITE.glob('*.html'), *SITE.glob('*.js'), *(SITE / 'vendor').rglob('*.css'), SITE / 'streets/en/athens.html']:
        text = f.read_text(encoding='utf8')
        assert not re.search(r'<(?:script|img|iframe|source)[^>]+src="(?:https?:)?//|<link[^>]+rel="(?:stylesheet|preload|preconnect|icon)"[^>]+href="(?:https?:)?//|url\([\'"]?(?:https?:)?//|@import', text), f

def test_the_databases_hold_only_what_the_page_names(site):
    columns = {t: {c['name'] for c in site.sql('reports', f'PRAGMA table_info({t})')} for t in ('reports', 'faults', 'misses', 'cant_pass', 'cant_pass_days', 'cant_pass_seen', 'cant_pass_salt')}
    assert columns == {'reports': {'id', 'created_at', 'segment_id', 'part', 'width_m', 'note', 'version', 'status', 'answer'},
                       'faults': {'id', 'day', 'source', 'message', 'place', 'version', 'count', 'last_at'}, 'misses': {'day', 'kind', 'place', 'count'},
                       'cant_pass': {'town', 'street', 'spot', 'count', 'since'}, 'cant_pass_days': {'day', 'town', 'street', 'spot', 'count'},
                       'cant_pass_seen': {'day', 'who', 'town', 'street', 'spot'}, 'cant_pass_salt': {'day', 'salt'}}
    tables = {t['name'] for t in site.sql('reports', "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {t for t in tables if not t.startswith(('_', 'sqlite_', 'd1_'))} == {*columns, 'checks'}

def test_the_log_keeps_no_requests_and_the_limits_are_those_of_the_code():
    config = re.sub(r'//.*', '', read('cloudflare.config.ts')); built = json.loads(read('.cloudflare/output/v1/workers/default/worker.config.json'))['observability']
    assert re.search(r'invocationLogs: false', config) and re.search(r'traces: \{ enabled: false', config) and 'false' in json.dumps(built)
    assert re.search(r'KEEP_DAYS = (\d+)', read('worker/backup.ts'))[1] == '30' and '30 days' in says('privacy.report.text')
    assert re.search(r'ASKS: .*limit: (\d+), period: 60', config)[1] == '120' and '120 requests a minute' in says('terms.programs.text')
    assert all('period: 60' in line for line in config.splitlines() if 'rateLimit(' in line) and 'for one minute' in says('privacy.ip.text')

# --- what machines read

def test_llms_txt_has_the_form_that_programs_expect_and_every_address_exists(site):
    text = site.get('llms.txt').read().decode(); lines = text.split('\n')
    assert lines[0].startswith('# ') and lines[2].startswith('> ') and len(re.findall('^# ', text, re.M)) == 1
    lists = re.split('^## .*$', text, flags=re.M)[1:]; assert len(lists) == 4
    for l in ''.join(lists).split('\n'): assert not l or re.fullmatch(r'- \[[^\]]+\]\(https://\S+\): .+', l), l
    for path in re.findall(rf'{L.SITE}/([^)\s,]+)', text):
        assert path == 'mcp' or (SITE / path).is_file() or (SITE / f'{path}.html').is_file(), path

def test_llms_txt_names_the_towns_that_rule_out_commercial_use():
    towns = json.loads((SITE / 'data/v1/index.json').read_text(encoding='utf8'))['towns']; text = (SITE / 'llms.txt').read_text(encoding='utf8'); terms = (SITE / 'terms.html').read_text(encoding='utf8')
    strict = [t['name'] for t in towns.values() if t['commercial_use'] == 'no']; assert strict
    assert all(n['en'] in text and n['en'] in terms and n['el'] in terms for n in strict) and f'{len(towns)} Greek towns' in text

def test_the_code_licence_is_the_one_that_the_terms_and_the_readme_name():
    assert read('LICENSE').startswith('MIT License\n') and json.loads(read('package.json'))['license'] == 'MIT' and '[MIT licence](LICENSE)' in read('README.md')
    assert all('MIT' in says('terms.code.text', l) and '/blob/master/LICENSE' in says('terms.code.text', l) for l in L.LANGS)
