"""Try the move to a new address: what changes in the files, and where the pages of the old address lead."""
import json, re, shutil
from pathlib import Path
from urllib.parse import urlsplit
import pytest
import address, forward, move_site

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
OLD, NEW = 'map.before.example', 'https://map.example'
KIND = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml'}

def test_the_move_changes_the_address_and_every_link(tmp_path):
    for f in ('README.md', 'CONTRIBUTING.md', 'LICENSE-DATA.txt', 'data/site.json'): (tmp_path / f).parent.mkdir(exist_ok=True); shutil.copy2(ROOT / f, tmp_path / f)
    shutil.copytree(ROOT / 'docs', tmp_path / 'docs'); old = address.SITE.removeprefix('https://')
    move_site.move(tmp_path, 'example.gr'); site = json.loads((tmp_path / 'data/site.json').read_text())
    assert site == {'address': 'https://example.gr', 'before': [*address.BEFORE, old, 'www.example.gr'], 'google': address.GOOGLE}
    for f in tmp_path.rglob('*'):
        if f.is_file() and f.name != 'site.json': assert f'https://{old}' not in f.read_text(encoding='utf8'), f
    assert 'https://example.gr/mcp' in (tmp_path / 'docs/mcp.md').read_text(encoding='utf8')
    move_site.move(tmp_path, old)      # and back
    assert json.loads((tmp_path / 'data/site.json').read_text())['address'] == address.SITE and (tmp_path / 'README.md').read_bytes() == (ROOT / 'README.md').read_bytes()

@pytest.mark.parametrize('name', ['https://example.gr', 'www.example.gr', 'example', 'παράδειγμα.gr', 'example.gr/'])
def test_a_name_that_is_no_domain_is_refused(tmp_path, name):
    with pytest.raises(AssertionError): move_site.move(tmp_path, name)

def test_only_a_moved_site_leads_on(tmp_path):
    for f in ('index.html', 'embed.html', 'el/compare.html'): (tmp_path / f).parent.mkdir(exist_ok=True); shutil.copy2(SITE / f, tmp_path / f)
    read = lambda f: (tmp_path / f).read_text(encoding='utf8'); before = {f: read(f) for f in ('index.html', 'embed.html', 'el/compare.html')}
    forward.build(tmp_path, NEW, []); assert all(read(f) == t for f, t in before.items())
    forward.build(tmp_path, NEW, [OLD]); assert read('embed.html') == before['embed.html'] and all(forward.script(NEW, [OLD]) in read(f) for f in ('index.html', 'el/compare.html'))
    assert not re.search(r'location\.replace\(|noindex', forward.script(NEW, [OLD]))      # the mark of pages that only lead on: test_sitemap.py and test_for_engines.py would leave every page out

@pytest.fixture
def moved(browser):
    """The built site at both addresses, as after a move, without a server."""
    page = browser.new_context(locale='en-US').new_page(); page.faults = []
    def serve(route):
        at = urlsplit(route.request.url); path = at.path.strip('/') or 'index'
        if at.path == '/api/fault': page.faults.append(route.request.post_data)
        f = next((f for f in (SITE / path, SITE / f'{path}.html') if f.is_file()), None)
        if not f: return route.fulfill(status=404)
        body = f.read_bytes()
        if f.suffix == '.html' and f.name != 'embed.html': body = body.replace(b'<meta charset="utf-8">', b'<meta charset="utf-8">' + forward.script(NEW, [OLD, 'www.map.example']).encode())
        route.fulfill(body=body, content_type=KIND.get(f.suffix, 'application/octet-stream'))
    page.context.route('**/*', serve)
    yield page
    page.context.close()

def test_links_to_the_old_address_open_the_same_thing_at_the_new_one(moved):
    for path in ('/compare', '/el/compare#rafina', '/streets/en/rafina'):
        moved.goto(f'https://{OLD}{path}'); moved.wait_for_url(NEW + path)
    moved.goto('https://www.map.example/stops'); moved.wait_for_url(f'{NEW}/stops')
    # a street that somebody shared: the page of the town leads on to the map, and that to the new address
    f = next(f for f in json.loads((ROOT / 'data/rafina.geojson').read_text(encoding='utf8'))['features'] if f['properties']['street_name']); (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    moved.goto(f"https://{OLD}/rafina?street={f['properties']['id']}&at={(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    moved.wait_for_url(re.compile(re.escape(NEW) + '/#rafina/')); moved.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=f['properties']['street_name'])
    assert not moved.faults, moved.faults

def test_a_map_in_an_article_stays_where_it_is(moved):
    moved.goto(f'https://{OLD}/embed?town=rafina&lang=en'); moved.locator('#figure').wait_for()
    assert moved.url.startswith(f'https://{OLD}/embed') and moved.locator('#open').get_attribute('href')
    with moved.expect_popup() if moved.locator('#open').get_attribute('target') == '_blank' else moved.expect_navigation() as page: moved.click('#open')
    if hasattr(page.value, 'wait_for_url'): page.value.wait_for_url(re.compile(re.escape(NEW) + '/.*rafina'))
    else: moved.wait_for_url(re.compile(re.escape(NEW) + '/.*rafina'))
