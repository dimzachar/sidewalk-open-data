"""Run the built site as Cloudflare would: the real Worker and local databases. Build first with `npm run build`.

The tests run side by side (see pytest.ini). Each process starts a site of its own, with databases of its own.
"""
import collections, fcntl, itertools, json, os, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright
from too_slow import pytest_runtest_call, pytest_runtest_setup      # a test that takes far too long fails with its name

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))      # so that every test can import them, such as town_files
DATABASES = {'reports': 'REPORTS-sidewalk-map', 'backups': 'BACKUPS-sidewalk-map'}
VISITORS = itertools.count(1)      # each visit has an address of its own, or the site refuses the messages of quick tests as those of one busy visitor
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def _link(a, b):
    """The same file under a second name, so that no copy is made. Only possible on the same disk."""
    try: os.link(a, b)
    except OSError: shutil.copy2(a, b)

def _free(port):
    with socket.socket() as s: return s.connect_ex(('127.0.0.1', port)) != 0

def choose(page, town):
    """Open a town as a visitor does, from the list under the search box."""
    page.click('#town'); page.click(f'#a-{town}')

def find(page, street):
    """Open a street as a visitor does: type it in the search box and press Enter on the first street in the list."""
    page.fill('#town', street); first = page.locator('#town-list li[data-street]').first; first.wait_for()
    at = page.evaluate("[...document.querySelectorAll('#town-list li')].findIndex(e => e.dataset.street)"); name = first.get_attribute('data-street')
    for _ in range(at): page.press('#town', 'ArrowDown')
    page.press('#town', 'Enter')
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=name); unfold(page)

def unfold(page):
    """Open the two groups of the card, "What you can do" and "More about this street". The next street is then shown the same way."""
    page.evaluate("document.querySelectorAll('#card > .group').forEach(e => e.open = true)")

def stretch(page, town, wanted):
    """Open the first stretch of a town for which wanted(its row in the dataset) holds, by its link. find() opens the narrowest stretch of a street instead.
    The page starts again, on its first view. Not for a town with districts or with its street names in a file of their own."""
    import town_files
    rows = json.loads((ROOT / f"data/{town_files.towns(ROOT / 'data')[town].get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']
    f = next(f for f in rows if f['properties']['settlement'] == town and wanted(f['properties'])); (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#{town}/{f['properties']['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=f['properties']['street_name']); unfold(page)

def plain(name):
    """The name of a street as the data has it, None for one without a name: the file of a school, hospital or stop gives that as {en, el}, which say where it is."""
    return None if isinstance(name, dict) else name

def street_of(row):
    """The street of a row in a list, as the data writes it. The English page shows it in Latin letters and has the Greek name as its title."""
    b = row.locator('b').first; greek = b.locator('span[title]'); shown = b.inner_text()
    if not greek.count(): return shown
    name = greek.get_attribute('title'); assert shown == row.page.evaluate('n => latin(n)', name) != name
    return name

def greek_name(element):
    """The name as the data writes it, of a link or a cell that an English page shows in Latin letters."""
    spelled = element.locator('span[title]'); return spelled.get_attribute('title') if spelled.count() else element.inner_text()

def tap(page, says=''):
    """Open a street with press(), and give its card with all sources and details open."""
    press(page, says); return details(page)

def press(page, says=''):
    """Open a street as a visitor does who presses the map: the first one with a name and a known width, from the middle outwards.
    Which one that is depends on the size of the letters. says is what its card must say."""
    box = page.locator('#map').bounding_box(); x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    for r in range(0, 300, 6):
        for dx, dy in ((r, 0), (0, r), (-r, 0), (0, -r)) if r else ((0, 0),):
            if abs(dy) > box['height'] / 2 - 40 or abs(dx) > box['width'] / 2 - 60: continue
            page.mouse.click(x + dx, y + dy)
            if page.locator('#card h3').count() and page.locator('#card .t').count() and 'nnamed' not in page.inner_text('#card h3') and 'νυμος' not in page.inner_text('#card h3') and says in page.inner_text('#card'): return
    raise AssertionError('no street near the middle of the map')

def details(page, says=''):
    """Everything the card says, with its groups open. When no street is chosen yet, one is."""
    if not page.locator('#card h3').count(): return tap(page, says)
    unfold(page)
    return page.inner_text('#card')

def painted(page):
    """Wait until the map has painted what was asked of it so far. It paints with the next frame of the browser, which can be late on a busy machine, so a wait of some time is not enough."""
    page.evaluate("async () => { for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame) }")

def many(page, script, arg=None):
    """page.evaluate() for an answer about every street of a town. It comes as one text, because the browser takes several times longer to hand over thousands of small lists.
    A figure that is no number stops the test, because JSON would turn it into null."""
    return json.loads(page.evaluate("async arg => JSON.stringify(await (" + script + ")(arg), (k, v) => { if (typeof v === 'number' && !Number.isFinite(v)) throw Error(`${k} is ${v}`); return v; })", arg))

def ask_once(page):
    """From here on the page asks for each file once. For a test that goes through thousands of streets, where all need the same few files."""
    page.evaluate("""() => { const real = fetch, had = new Map(); window.fetch = async (what, how) => {
        if (how || typeof what !== 'string') return real(what, how);
        if (!had.has(what)) had.set(what, real(what)); return (await had.get(what)).clone(); }; }""")

def views(page):
    """The views the page offers, by the names in the "views" of a town. Ask with <=, as in {'walk', 'fix'} <= views(page), so that a later view breaks nothing.
    Tools that colour the map their own way, as who-fits.js, stand there too and are left out.
    test_towns.py checks that every town offers exactly the views it has data for."""
    return set(page.locator('.views button:not(.tool):visible').evaluate_all('v => v.map(b => b.id.slice(2))'))

def with_routes(page):
    """The page with Walk, whose script is otherwise fetched when a visitor opens the walking routes."""
    page.add_script_tag(url=page.site + 'route.js'); return page

class Site:
    def __init__(self, url): self.url = url

    def tool(self, path, body):
        r = urllib.request.Request(f'{self.url}cdn-cgi/local/explorer/api/{path}', json.dumps(body).encode(), {'Content-Type': 'application/json'})
        return json.load(_direct.open(r, timeout=20))

    def sql(self, database, sql):
        r = self.tool(f'd1/database/{DATABASES[database]}/raw', {'sql': sql})['result'][-1]['results']
        return [dict(zip(r['columns'], row)) for row in r['rows']]

    def get(self, path):
        return _direct.open(self.url + path, timeout=20)

    def post(self, path):
        return _direct.open(urllib.request.Request(self.url + path, b''), timeout=20)

@pytest.fixture(scope='session')
def site(tmp_path_factory):
    assert (ROOT / '.cloudflare/output').exists(), 'run `npm run build` first'
    # a folder that looks like this one, but with empty local databases: a second site in the same folder would share them
    home = tmp_path_factory.mktemp('home'); (home / '.cloudflare').mkdir()
    for f in ROOT.iterdir():
        if f.name not in ('.cloudflare', '.git'): (home / f.name).symlink_to(f)
    shutil.copytree(ROOT / '.cloudflare/output', home / '.cloudflare/output', copy_function=_link)      # Cloudflare's tool refuses a symbolic link here
    log = tmp_path_factory.mktemp('site') / 'log'
    # the sites start one after the other, because each looks for free ports, also one for its debugger. A list of running sites of its own keeps their databases apart
    with open(Path(tempfile.gettempdir()) / 'sidewalk-tests.lock', 'w') as turn:
        fcntl.flock(turn, fcntl.LOCK_EX)
        port = next(n for n in range(8700, 9200) if _free(n))
        p = subprocess.Popen(['npx', '--no-install', 'vp', 'preview', '--host', '127.0.0.1', '--port', str(port), '--strictPort'], cwd=home,
                             env={**os.environ, 'CLOUDFLARE_DEV_REGISTRY_PATH': str(home / 'registry')},
                             stdout=log.open('w'), stderr=subprocess.STDOUT, start_new_session=True)
        site = Site(f'http://127.0.0.1:{port}/')
        for _ in range(120):
            try: site.get(''); break
            except OSError: time.sleep(.25)
            if p.poll() is not None: break
    try:
        assert p.poll() is None, log.read_text()
        for name in DATABASES:
            for f in sorted((ROOT / 'migrations' / name).glob('*.sql')): site.sql(name, f.read_text(encoding='utf8'))
        yield site
    finally:
        if p.poll() is None: os.killpg(p.pid, signal.SIGTERM); p.wait()
        shutil.rmtree(home)      # removes the links, never what they point to

@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as p:
        engine = os.environ.get('ENGINE', 'chromium')      # webkit is the engine of iPhones
        b = getattr(p, engine).launch(executable_path=os.environ.get('CHROMIUM_PATH') if engine == 'chromium' else None); b.phone = p.devices['iPhone 15']
        yield b
        b.close()

@pytest.fixture
def visit(browser, site):
    """Open the page. Only the site's own files may load, so the test proves that the map needs nobody else's server.
    town='' is a first visit to the address without a town, which starts on the map of Greece."""
    contexts, url = [], site.url
    def go(width=1280, height=800, block=None, locale='en-GB', town='agios-nikolaos'):
        c = browser.new_context(viewport={'width': width, 'height': height}, locale=locale); contexts.append(c)
        page = c.new_page(); page.problems = []; page.site = url
        page.on('pageerror', lambda e: page.problems.append(str(e)))
        page.on('response', lambda r: r.status >= 400 and page.problems.append(f'{r.status} {r.url}'))
        n = next(VISITORS); address = f'10.{n >> 16}.{n >> 8 & 255}.{n & 255}'
        page.route('**/*', lambda r: r.continue_(headers={**r.request.headers, 'cf-connecting-ip': address} if '/api/' in r.request.url else None) if r.request.url.startswith(url) and not (block and block in r.request.url) else r.abort())
        page.goto(url + (f'#{town}' if town else ''))
        return page
    yield go
    for c in contexts: c.close()

def shares(parts):
    """The test files for each of some machines. A file is on one machine only, because reading them all takes half a minute in every process.
    tests/seconds.json says how long the slow files take, so that the machines end together. It decides nothing else: a file that is not in it is tested all the same."""
    seconds = json.loads((ROOT / 'tests/seconds.json').read_text()); files = sorted(f.name for f in (ROOT / 'tests').glob('test_*.py')); out = [[0 if n else 100, []] for n in range(parts)]      # the first machine also tests the Worker and hands over the build
    for f in sorted(files, key=lambda f: -seconds.get(f, 10)): least = min(out, key=lambda o: o[0]); least[0] += seconds.get(f, 10); least[1].append(f)
    return [o[1] for o in out]

def pytest_ignore_collect(collection_path):
    """SHARD=2/3 runs the second of three parts, so that GitHub can share the tests between machines."""
    if os.environ.get('SHARD') and collection_path.name.startswith('test_') and collection_path.suffix == '.py':
        part, parts = map(int, os.environ['SHARD'].split('/')); return True if collection_path.name not in shares(parts)[part - 1] else None

TOOK = collections.Counter()
def pytest_runtest_logreport(report): TOOK[Path(report.location[0]).name] += report.duration

def pytest_terminal_summary(terminalreporter):
    """The seconds of each file on this machine, for tests/seconds.json: GitHub shows them at the end of each part."""
    if os.environ.get('SHARD'): terminalreporter.write_line('seconds ' + json.dumps({f: round(s) for f, s in sorted(TOOK.items())}))
