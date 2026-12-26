"""The page for an address that does not exist: it leads back to the map, and does not start the Worker."""
import json, re, urllib.error, urllib.request
from pathlib import Path
import pytest
import town_files

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')

def ask(site, path, **headers):
    """What the site answers, and how."""
    try: r = urllib.request.urlopen(urllib.request.Request(site.url + path, headers=headers))
    except urllib.error.HTTPError as e: r = e
    return r.status, r.headers.get('Content-Type') or '', r.read().decode()

@pytest.mark.parametrize('path', ['athnes', 'streets/en/nowhere/deep', 'data/v1/nothing.json'])
@pytest.mark.parametrize('locale, lang, width', [('en-GB', 'en', 1280), ('el-GR', 'el', 360)])
def test_a_mistyped_address_leads_back_to_the_map(visit, path, locale, lang, width):
    page = visit(locale=locale, width=width); page.goto('about:blank'); page.wait_for_load_state('networkidle'); asked = []       # the visit to the map is over
    page.on('request', lambda r: asked.append(r.url) if r.url.startswith(page.site) else None)
    assert page.goto(page.site + path).status == 404
    assert page.inner_text('main:visible h1') == TEXT['notfound.title'][lang] == page.title()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('#lang'); assert page.inner_text('main:visible h1') == TEXT['notfound.title'][{'en': 'el', 'el': 'en'}[lang]]
    assert [u for u in asked if not u.endswith('/favicon.ico')] == [page.site + path]      # nothing else is fetched, because another missing file could start the Worker
    page.click('main:visible a[href="/"]'); page.wait_for_url(re.compile(re.escape(page.site) + '(#.*)?$')); page.wait_for_selector('#town')
    assert page.problems == [f'404 {page.site}{path}']

def test_the_page_does_not_start_the_worker(site):
    for headers in ({}, {'Sec-Fetch-Mode': 'navigate'}):       # a program, and a browser
        status, kind, body = ask(site, 'athnes', **headers)
        assert status == 404 and kind.startswith('text/html') and body == (SITE / '404.html').read_text(encoding='utf8')
    assert 'new Response("Not found", { status: 404 })' in (ROOT / 'worker/index.ts').read_text(encoding='utf8')       # what the Worker would have said

def test_the_api_still_answers_programs_and_browsers(site):
    for headers in ({}, {'Sec-Fetch-Mode': 'navigate'}):
        status, _, body = ask(site, 'api/nothing', **headers)
        assert status == 404 and json.loads(body) == {'error': 'Not found'}

def test_every_link_works_from_a_deep_address():
    links = re.findall('(?:href|src)="([^"]+)"', (SITE / '404.html').read_text(encoding='utf8'))
    assert '/' in links and all(l.startswith(('/', 'https://')) for l in links)
    assert all((SITE / f'{l[1:] or "index"}.html').exists() for l in links if l.startswith('/'))
