"""Run the built site as Cloudflare would: the real Worker and local databases. Build first with `npm run build`."""
import json, os, shutil, signal, socket, subprocess, sys, time, urllib.request
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))      # so that every test can import them, such as town_files
DATABASES = {'reports': 'REPORTS-sidewalk-map', 'backups': 'BACKUPS-sidewalk-map'}
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def choose(page, town):
    """Open a town as a visitor does, from the list under the search box."""
    page.click('#town'); page.click(f'#a-{town}')

def find(page, street):
    """Open a street as a visitor does: type it in the search box and press Enter on the first street in the list."""
    page.fill('#town', street); first = page.locator('#town-list li[data-street]').first; first.wait_for()
    at = page.evaluate("[...document.querySelectorAll('#town-list li')].findIndex(e => e.dataset.street)"); name = first.get_attribute('data-street')
    for _ in range(at): page.press('#town', 'ArrowDown')
    page.press('#town', 'Enter')
    page.wait_for_function("n => document.querySelector('#card h3').textContent === n", arg=name)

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
    shutil.rmtree(ROOT / '.cloudflare/state', ignore_errors=True)      # start with empty local databases
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
    log = tmp_path_factory.mktemp('site') / 'log'
    p = subprocess.Popen(['npx', '--no-install', 'vp', 'preview', '--host', '127.0.0.1', '--port', str(port), '--strictPort'], cwd=ROOT,
                         stdout=log.open('w'), stderr=subprocess.STDOUT, start_new_session=True)
    try:
        site = Site(f'http://127.0.0.1:{port}/')
        for _ in range(120):
            try: site.get(''); break
            except OSError: time.sleep(.5)
            assert p.poll() is None, log.read_text()
        for name in DATABASES:
            for f in sorted((ROOT / 'migrations' / name).glob('*.sql')): site.sql(name, f.read_text(encoding='utf8'))
        yield site
    finally:
        if p.poll() is None: os.killpg(p.pid, signal.SIGTERM)

@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        yield b
        b.close()

@pytest.fixture
def visit(browser, site):
    """Open the page. Only the site's own files may load, so the test proves that the map needs nobody else's server."""
    contexts, url = [], site.url
    def go(width=1280, height=800, block=None, locale='en-GB'):
        c = browser.new_context(viewport={'width': width, 'height': height}, locale=locale); contexts.append(c)
        page = c.new_page(); page.problems = []; page.site = url
        page.on('pageerror', lambda e: page.problems.append(str(e)))
        page.on('response', lambda r: r.status >= 400 and page.problems.append(f'{r.status} {r.url}'))
        page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) and not (block and block in r.request.url) else r.abort())
        page.goto(url)
        return page
    yield go
    for c in contexts: c.close()
