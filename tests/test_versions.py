"""A page that is open while a new version of the site goes online keeps working: it gets the files of its own version (scripts/build_versions.py, scripts/keep_older.py)."""
import datetime, json, re, shutil, subprocess
from pathlib import Path
import pytest
import build_versions, keep_older
from test_map import ready
from test_offline import Host, unfold

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
DAY = datetime.timedelta(days=1)

@pytest.fixture
def host():
    h = Host(); h.faults = []; yield h; h.server.shutdown()

@pytest.fixture
def phone(browser, host):
    contexts = []
    def go(link='#rafina', wait=True):
        c = browser.new_context(viewport={'width': 1280, 'height': 800}, locale='en-GB'); contexts.append(c); page = c.new_page(); page.opened = []
        page.on('request', lambda r: host.faults.append(r.post_data_json['message']) if r.url.endswith('/api/fault') else page.opened.append(r.url) if r.is_navigation_request() else None)
        page.goto(host.url + link)
        if wait: ready(page, False)
        return page
    yield go
    for c in contexts: c.close()

@pytest.fixture
def later(tmp_path):
    """The next version of the site: the report of a town asks for a text that is new, and every other script is changed as well."""
    out = tmp_path / 'later'; (out / 'features').mkdir(parents=True); (out / 'v').mkdir()
    for f in [*SITE.glob('*.js'), *SITE.glob('later-*.json'), SITE / 'lists.json', *(SITE / 'features').glob('*')]: shutil.copy2(f, out / f.relative_to(SITE))
    for p in build_versions.MAP: shutil.copy2(SITE / p, out / p); (out / p).write_text(re.sub(r'/v/\w{8}/', '', (out / p).read_text(encoding='utf8')), encoding='utf8')
    for f in [*out.glob('*.js'), *(out / 'features').glob('*.js')]:
        with open(f, 'a') as o: o.write('\nself.later = 1;\n')
    f = out / 'report.js'; code = f.read_text(encoding='utf8'); assert code.count("'council.question_law'") == 1; f.write_text(code.replace('council.question_law', 'council.of_later'), encoding='utf8')
    f = out / 'later-council.json'; f.write_text(f.read_text(encoding='utf8').replace('council.question_law', 'council.of_later'), encoding='utf8')
    build_versions.build(out); return out

def publish(host, out):
    """Puts a build online in the place of the one before, whose own files are gone."""
    host.new.update({f.relative_to(SITE).as_posix(): None for f in (SITE / 'v').rglob('*') if f.is_file()})
    host.new.update({f.relative_to(out).as_posix(): f.read_bytes() for f in out.rglob('*') if f.is_file()}); host.new[''] = (out / 'index.html').read_bytes()

def report(page):
    ready(page); page.evaluate('() => { window.asked = 0; window.print = () => { window.asked++ } }'); page.click('#sum summary'); page.click('#sum-print')

def test_the_map_asks_only_for_scripts_with_a_version(host, phone):
    for link in ('#rafina', '#athens-3', '#agios-nikolaos'):
        page = phone(link)
        for b in page.locator('.views button:visible').all(): b.click(); ready(page, False)
        unfold(page); page.wait_for_load_state('networkidle'); unfold(page); page.wait_for_load_state('networkidle')
    code = {p for p in host.asked if re.search(r'\.js$|^(v/\w+/)?(later-|lists|features/).*json$', p) and not p.startswith('vendor/')}
    assert len(code) > 25 and not [p for p in code if not p.startswith('v/')] and not host.faults

def test_the_copies_ask_for_each_other_by_version():
    known = json.loads((SITE / 'v/index.json').read_text()); names = {a.split('/', 2)[2] for a in known}; assert set(known.values()) == {None}
    assert {f'features/{f.name}' for f in (ROOT / 'site/features').glob('*.js')} <= names and {'route.js', 'follow.js', 'poster.js', 'reach-picture.js', 'later-walk.json', 'lists.json'} <= names
    for a in known:
        b = (SITE / a).read_bytes(); assert build_versions.fingerprint(b) == a.split('/')[1]
        for m in re.finditer(r'''['"]([./]*)([\w/-]+\.js)['"]''', b.decode()) if a.endswith('.js') else ():
            assert m[2] in known or m[0][1:-1].startswith('/vendor/') or m[2] in ('sw.js', 'embed.js'), f'{a} asks for {m[0]}'
        assert not re.search(r'''(script|import)\([^)'"]*\+|import\(`''', b.decode()), f'{a} puts the name of a script together'

def readable(place):
    done = subprocess.run(['node', ROOT / 'scripts/readable.js', place], capture_output=True, text=True); assert done.returncode == 0, done.stderr
    return done.stdout.split('\n', 1)

def test_what_visitors_get_has_no_comments_and_the_plain_file_keeps_them():
    for a in json.loads((SITE / 'v/index.json').read_text()):
        name = a.split('/', 2)[2]
        if name.endswith('.js'): small, plain = (SITE / a).read_text(encoding='utf8'), (SITE / name).read_text(encoding='utf8'); assert small.count('\n') < 3 + plain.count('`') and len(small) < len(plain), name
    assert '/**' in (SITE / 'route.js').read_text(encoding='utf8')

def test_the_place_of_a_fault_leads_to_the_readable_code(host, phone):
    """The browser itself says where: in the page, in a script and in a feature."""
    page = phone(); code = (ROOT / 'site/index.html').read_text(encoding='utf8')
    where = lambda run, frame='': re.search(r'([\w-]*(?:\.js)?):(\d+):(\d+)\)?$', page.evaluate("async ([run, frame]) => { try { await eval(run) } catch (e) { return e.stack.split('\\n').find(l => l.includes(frame) && /:\\d+:\\d+/.test(l)) } }", [run, frame]), re.M)
    m = where('num({}, 2)', 'at num '); file, line = readable(f'page:{m[2]}:{m[3]}'); assert file.startswith('index.html-') and 'num=' in line and line.strip()[:60] in code
    m = where('Data.unpack({ n: 1, cols: {}, lines: {} })'); assert m[1] == 'data.js'; file, line = readable(m[0].rstrip(')')); n = int(re.search(r'line (\d+)', file)[1])
    assert file.startswith('data.js, ') and line.strip()[:60] in (SITE / 'data.js').read_text(encoding='utf8').split('\n')[n - 1]
    a = next(a for a in json.loads((SITE / 'v/index.json').read_text()) if a.endswith('features/who-fits.js'))
    m = where(f"import('/{a}').then(m => m.default.map(null, null))"); assert m[1] == 'who-fits.js'; file, _ = readable(m[0].rstrip(')')); assert file.startswith('features/who-fits.js, ')

def test_a_fault_says_the_line_and_the_column(host, phone):
    page = phone(); told = []; page.on('request', lambda r: told.append(r.post_data_json) if r.url.endswith('/api/fault') else None)
    page.add_script_tag(url=host.url + 'features.js'); page.wait_for_timeout(300); assert re.fullmatch(r'features\.js:\d+:\d+', told[0]['place'])

def test_a_page_that_is_open_gets_the_files_of_its_own_version(host, phone, later):
    page = phone(); assert keep_older.keep(host.url[:-1], later) > 50; publish(host, later); host.asked.clear()
    report(page); page.wait_for_function('window.asked === 1'); said = page.locator('#paper-question').text_content()
    unfold(page); page.wait_for_load_state('networkidle'); assert not host.faults and page.locator('body', has_text='did not load').count() == 0
    mine = set(json.loads((SITE / 'v/index.json').read_text())); assert {p for p in host.asked if p.startswith('v/')} <= mine
    fresh = phone(); report(fresh); fresh.wait_for_function('window.asked === 1'); assert fresh.locator('#paper-question').text_content() == said and not host.faults      # and the next visit has the new one
    assert [p for p in host.asked if p.endswith('/report.js') and p not in mine]

def late(host, times, only='', folder='v/'):
    """The machine that answers has the new version only after some requests for each file."""
    read, left = host.read, {}
    def slow(path):
        if path.startswith(folder) and only in path:
            left[path] = left.get(path, times) - 1
            if left[path] >= 0: return None
        return read(path)
    host.read = slow

def test_a_page_whose_first_scripts_are_not_there_yet_opens_again(host, phone):
    late(host, 2, '/draw.js'); page = phone('#rafina', False); page.wait_for_function("document.getElementById('town').dataset.town === 'rafina' && !document.getElementById('ttl').textContent.includes('…')", timeout=20000); ready(page, False)
    assert len(page.opened) == 2 and page.url.endswith('#rafina') and not host.faults

def test_a_page_whose_scripts_never_come_does_not_open_again_for_ever(host, phone):
    late(host, 1000, '/draw.js'); page = phone('#rafina', False); page.wait_for_timeout(10000); opened = len(page.opened); page.wait_for_timeout(3000)
    assert opened == len(page.opened) == 4 and any('draw.js' in f for f in host.faults)

def test_a_file_that_is_not_there_yet_is_asked_for_again_and_the_page_stays_open(host, phone):
    page = phone(); late(host, 2, ''); report(page); page.wait_for_function('window.asked === 1', timeout=20000)
    page.evaluate("document.getElementById('g-town').open = true; document.getElementById('feature-town-offline').open = true"); page.locator('#offline-keep').wait_for(timeout=20000)
    assert len(page.opened) == 1 and not host.faults

@pytest.mark.parametrize('file', ['lamia.json', 'about-lamia.json'])
def test_a_town_whose_data_is_not_there_yet_opens_a_little_later(host, phone, file):
    late(host, 2, file, file); page = phone('#lamia', False); page.wait_for_function("document.getElementById('town').dataset.town === 'lamia'", timeout=20000); ready(page, False)
    assert len(page.opened) == 1 and not host.faults

PAGES = ['duel', 'homes', 'compare', 'schools', 'school#athens', 'hospital#athens', 'stop#athens', 'el/duel', 'el/compare']

def beside(browser, host, path):
    page = browser.new_page(); page.problems, page.opened = [], []; page.on('pageerror', lambda e: page.problems.append(str(e))); page.on('request', lambda r: page.opened.append(r.url) if r.is_navigation_request() else None)
    page.goto(host.url + path); page.wait_for_load_state('networkidle'); return page

@pytest.mark.parametrize('path', [*PAGES, 'el/school'])
def test_the_pages_beside_the_map_ask_only_for_scripts_with_a_version(host, browser, path):
    if path == 'el/school': path = next((SITE / path).rglob('*.html')).relative_to(SITE).as_posix().removesuffix('.html')
    page = beside(browser, host, path)
    if 'compare' in path: page.locator('details:has(.mine) > summary:visible').first.click(); page.locator('.mine input:visible').first.wait_for()
    code = [p for p in host.asked if p.endswith(('.js', 'known.json', 'my-street.json'))]; page.close()
    assert len(code) > 2 and not [p for p in code if not p.startswith('v/')] and not page.problems and len(page.opened) == 1

@pytest.mark.parametrize('path, file', [('duel', 'latin.js'), ('duel', 'duel.js'), ('duel', 'features/whole-street.js'), ('school#athens', 'school.js'), ('schools', 'place-pick.js'), ('homes', 'pick.js')])
def test_a_page_beside_the_map_whose_first_scripts_are_not_there_yet_opens_again(host, browser, path, file):
    late(host, 1, file); page = beside(browser, host, path); page.wait_for_timeout(1500); page.wait_for_load_state('networkidle')
    page.problems.clear(); page.locator('select:visible, input:visible').first.wait_for(); assert len(page.opened) == 2 and not page.problems; page.close()

EMBED = 'embed?town=rafina&lang=en'
def one_street():
    s = next(s for s in json.loads((SITE / 'data/v1/towns/rafina.json').read_text(encoding='utf8'))['stretches'] if s['street_name']); a, b = s['line'][0], s['line'][-1]
    return s['street_name'], f"{EMBED}&street={s['id']}&at={(a[1] + b[1]) / 2:.5f},{(a[0] + b[0]) / 2:.5f}"

def test_the_map_in_an_article_asks_only_for_scripts_with_a_version(host, browser):
    name, street = one_street(); page = beside(browser, host, street); page.locator('html[data-ready]').wait_for(state='attached'); assert page.locator('h1').inner_text() == name
    code = [p for p in host.asked if p.endswith('.js') and not p.startswith('vendor/')]; page.close()
    assert len(code) == 6 and [p for p in code if not p.startswith('v/')] == ['guard.js'] and not page.problems and len(page.opened) == 1
    assert '<script>' not in (SITE / 'embed.html').read_text(encoding='utf8'), 'its rules allow no script inside the page'

@pytest.mark.parametrize('file, opened', [('draw.js', 2), ('embed.js', 2), ('share.js', 1), ('picture.js', 1)])
def test_the_map_in_an_article_waits_for_scripts_that_are_not_there_yet(host, browser, file, opened):
    late(host, 1, file); name, street = one_street(); page = beside(browser, host, street); page.locator('html[data-ready]').wait_for(state='attached', timeout=15000)
    assert page.locator('h1').inner_text() == name and len(page.opened) == opened; page.close()

def test_the_map_in_an_article_works_without_the_file_that_waits(host, browser):
    host.new['guard.js'] = None; name, street = one_street(); page = beside(browser, host, street); page.locator('html[data-ready]').wait_for(state='attached'); assert page.locator('h1').inner_text() == name and not page.problems; page.close()

def test_a_box_on_the_page_of_the_grades_waits_for_its_scripts(host, browser):
    late(host, 1); page = beside(browser, host, 'compare'); page.locator('details:has(.mine) > summary:visible').first.click()
    page.locator('.mine input:visible').first.wait_for(timeout=25000); assert len(page.opened) == 1 and not page.problems; page.close()

def test_the_texts_of_a_school_are_waited_for(host, browser):
    path = next((SITE / 'el/school').rglob('*.html')).relative_to(SITE).as_posix().removesuffix('.html'); late(host, 1, 'known.json'); page = beside(browser, host, path)
    page.locator('select:visible').first.wait_for(timeout=15000); assert len(page.opened) == 1 and not page.problems; page.close()

def test_a_kept_town_has_no_scripts_of_other_pages():
    names = {p.split('/', 2)[-1] for p in json.loads((SITE / 'kept/rafina.json').read_text()) if p.startswith('v/')}
    assert {'route.js', 'poster.js', 'features/who-fits.js', 'features/who-fits.json', 'later-poster.json'} <= names and not {'duel.js', 'homes.js', 'school.js', 'pick.js', 'my-street.js', 'my-street.json', 'picture.js'} & names

def test_older_files_stay_for_some_days(host, later):
    now = datetime.datetime(2027, 1, 10, tzinfo=datetime.timezone.utc); online = json.loads(host.read('v/index.json')); a, b, c, d, *_ = [x for x in online if x.endswith('.js')]
    new = set(json.loads((later / 'v/index.json').read_text()))
    host.new['v/index.json'] = json.dumps({**online, a: (now - DAY).isoformat(), b: (now - 4 * DAY).isoformat(), '../../etc/passwd.js': None}).encode(); host.new[c] = b'something else'; host.new[d] = None
    keep_older.keep(host.url[:-1], later, now); got = json.loads((later / 'v/index.json').read_text())
    assert got[a] == (now - DAY).isoformat() and not {b, c, d, '../../etc/passwd.js'} & set(got) and {got[x] for x in new} == {None}
    assert {got[x] for x in set(online) - {a, b, c, d} - new} == {now.isoformat()}
    assert all(build_versions.fingerprint((later / x).read_bytes()) == x.split('/')[1] for x in got) and not (later / b).exists()

def test_a_site_without_such_a_list_is_no_obstacle(host, later):
    host.new['v/index.json'] = None; before = (later / 'v/index.json').read_text(); assert keep_older.keep(host.url[:-1], later) == 0 and (later / 'v/index.json').read_text() == before

def test_there_is_a_limit_to_the_older_files(host, later, monkeypatch):
    monkeypatch.setattr(keep_older, 'MOST', 3); assert keep_older.keep(host.url[:-1], later) == 3

def test_scripts_that_fetch_each_other_stop_the_build(tmp_path):
    for n, text in (('index.html', '<script src="a.js"></script>'), ('el.html', ''), ('a.js', "import('./b.js')"), ('b.js', "import('./a.js')")): (tmp_path / n).write_text(text)
    with pytest.raises(SystemExit, match='a.js > b.js > a.js'): build_versions.build(tmp_path)
