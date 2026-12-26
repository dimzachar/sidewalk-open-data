"""Open the built site in a browser and use it. Needs `python scripts/build_site.py data site _site` first."""
import functools, http.server, json, os, threading
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright

SITE = Path(__file__).parent.parent / '_site'

@pytest.fixture(scope='session')
def url():
    assert (SITE / 'index.html').exists(), 'build the site first'
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}/'
    server.shutdown()

@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        yield b
        b.close()

@pytest.fixture
def visit(browser, url):
    """Open the page. Only the site's own files may load, so the test proves that the map needs nobody else's server."""
    contexts = []
    def go(width=1280, height=800, block=None):
        c = browser.new_context(viewport={'width': width, 'height': height}); contexts.append(c)
        page = c.new_page(); page.problems = []
        page.on('pageerror', lambda e: page.problems.append(str(e)))
        page.on('response', lambda r: r.status >= 400 and page.problems.append(f'{r.status} {r.url}'))
        page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) and not (block and block in r.request.url) else r.abort())
        page.goto(url)
        return page
    yield go
    for c in contexts: c.close()

def ready(page):
    page.wait_for_function("document.getElementById('msg').textContent !== 'Loading the map…'", timeout=30000)
    assert page.inner_text('#msg') == ''
    return page

def colours(page):
    """How many different colours the street layer has painted."""
    return page.evaluate("""() => {const s=new Set;for(const c of document.querySelectorAll('.leaflet-roads-pane canvas')){
        const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=0;i<d.length;i+=4)if(d[i+3]>250)s.add(d[i]<<16|d[i+1]<<8|d[i+2])}return s.size}""")

def test_map_loads_and_draws_the_streets(visit):
    page = ready(visit())
    assert colours(page) > 4
    assert '%' in page.inner_text('#ttl')
    assert page.locator('#pub button').count() == len(json.loads((SITE / 'published_widths.json').read_text(encoding='utf8'))['widths'])
    assert not page.problems

def test_a_street_shows_its_widths_with_source_and_no_clear_passage(visit):
    page = ready(visit())
    page.fill('#q', 'Πλαστήρα'); page.press('#q', 'Enter')
    card = page.locator('#card')
    assert 'Πλαστήρα' in card.locator('h3').inner_text()
    text = card.inner_text()
    assert 'Existing, 2021-01' in text and 'Planned, 2021-01' in text and 'Surveyed, April 2020' in text
    assert card.locator('a[href^="https://www.cna.gr/"]').count() == 2
    assert card.locator('dt:text-is("Clear passage") + dd').inner_text() == 'not measured'
    assert not page.problems

def test_every_view_works_in_both_towns(visit):
    page = ready(visit())
    for town in ('elounda', 'agios-nikolaos'):
        page.click(f'#a-{town}')
        for mode in ('walk', 'fix', 'road', 'src'):
            page.click(f'#m-{mode}')
            assert page.locator('#keys .k').count() >= 5
            assert page.locator('#rank .rk').first.is_visible() == (mode == 'fix')
            assert colours(page) > 2, (town, mode)
    assert not page.problems

def test_downloads_are_the_dataset(visit):
    page = ready(visit())
    for button, name in (('#csv', 'segments.csv'), ('#geo', 'segments.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (SITE / name).read_bytes()

def test_phone_layout_does_not_scroll_sideways(visit):
    page = ready(visit(390, 844))
    assert page.evaluate('document.documentElement.scrollWidth') <= 390
    assert not page.problems

def test_missing_data_is_reported_to_the_visitor(visit):
    page = visit(block='segments.json')
    page.wait_for_function("document.getElementById('msg').textContent.includes('did not load')")
