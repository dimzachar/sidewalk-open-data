"""The map that other sites show in an article: it works there, says what the page says, asks nobody else for anything, and is the only page that may be shown there."""
import gzip, html, http.server, json, re, threading
from pathlib import Path
import pytest
import town_files
from conftest import press
from test_map import english, ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
read = lambda name: json.loads((SITE / name).read_text(encoding='utf8'))

@pytest.fixture
def article(browser, site):
    """Somebody else's site, at another address, with this code in its article."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), None); contexts = []
    def show(code, width=700, height=900, **more):
        class Page(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.end_headers()
                self.wfile.write(f'<!DOCTYPE html><meta name="viewport" content="width=device-width"><link rel="icon" href="data:,"><body style="margin:0"><h1>Article</h1>{code}<p style="height:2000px">More</p>'.encode())
        server.RequestHandlerClass = Page
        c = browser.new_context(viewport={'width': width, 'height': height}, locale='en-GB', **more); contexts.append(c); page = c.new_page()
        page.asked, page.problems = [], []; page.on('request', lambda r: page.asked.append((r.method, r.url))); page.on('pageerror', lambda e: page.problems.append(str(e)))
        page.on('console', lambda m: page.problems.append(m.text) if m.type == 'error' else None)
        page.goto(f'http://localhost:{server.server_port}/'); page.map = page.frame_locator('iframe'); return page
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield show
    for c in contexts: c.close()
    server.shutdown()

def code(site, query, height=600): return f'<iframe src="{site.url}embed?{html.escape(query)}" title="x" width="100%" height="{height}" style="border:0" loading="lazy"></iframe>'
def loaded(page): page.map.locator('html[data-ready]').wait_for(state='attached'); return page.map
def ink(page):
    """How many different colours the map shows: a map without streets has one."""
    return page.map.locator('#map canvas').evaluate("c => new Set(new Uint32Array(c.getContext('2d').getImageData(0, 0, c.width, c.height).data.buffer)).size")
def without_street(q): return re.sub('street=[^&]*', 'street=gone', q)

def street(town, test, part=None):
    """The code's question for the first street of the town that passes the test."""
    s = next(s for s in read(f'data/v1/towns/{town}.json')['stretches'] if test(s)); a, b = s['line'][0], s['line'][-1]
    return s, f"town={town}&lang=en&street={s['id']}&at={(a[1] + b[1]) / 2:.5f},{(a[0] + b[0]) / 2:.5f}" + (f'&part={part}' if part else '')

def test_every_town_has_a_small_map_that_says_what_its_picture_says():
    for town in TOWNS:
        x, picture = read(f'embed/{town}.json'), read(f'pictures/{town}.json')
        for lang in ('el', 'en'):
            assert (x[lang]['say'], x[lang]['band']) == (picture[lang]['say'], picture[lang]['band']) and x[lang]['credit'] in picture[lang]['alt'] and x[lang]['note'] and x[lang]['figure'], town
        assert {k['c'] for k in x['keys']} >= {l['c'] for l in x['lines']} and all(sum(l['n']) * 2 == len(l['d']) for l in x['lines']), town
        size = len(gzip.compress((SITE / f'embed/{town}.json').read_bytes(), 6)) / 1000
        assert size <= (260 if TOWNS[town].get('parts') else 130), f'{town}: {size:.0f} KB is much for somebody else\'s article'

def test_a_figure_of_today_has_its_date_and_a_plan_has_none():
    """In the words of a street's card, which say whether the date is that of the survey or only of the plan."""
    note = lambda town, lang='en': read(f'embed/{town}.json')[lang]['note']
    for town, words in {'athens': 'Surveyed from street images, 2022.', 'piraeus': 'Inspected on site, 2023.', 'chaidari': 'Mobility plan, file of January 2023.', 'mykonos': 'Mobility plan of 2020.', 'kos': 'Survey for the mobility plan, date not stated.'}.items():
        assert note(town).endswith(f' Date of the widths: {words}'), town
    assert note('chania', 'el').endswith(' Χρονολογία για τα πλάτη: Αποτύπωση για το ΣΒΑΚ, καλοκαίρι έως φθινόπωρο 2019.')
    for town, t in TOWNS.items(): assert ('Date of the widths: ' in note(town)) == ('surveyed' in t and 'visits' not in t), town

@pytest.mark.parametrize('town, lang', [('athens', 'el'), ('heraklion', 'en'), ('piraeus', 'el')])
def test_a_town_in_an_article(article, site, town, lang):
    page = article(code(site, f'town={town}&lang={lang}')); x = read(f'embed/{town}.json')[lang]; m = loaded(page)
    assert (m.locator('h1').inner_text(), m.locator('#figure').inner_text(), m.locator('#say').inner_text()) == (x['name'], x['figure'], x['say'])
    assert m.locator('#band').is_visible() == bool(x['band']) == (town == 'heraklion') and x['credit'] in m.locator('#from').inner_text() and ink(page) > 3
    assert m.locator('#keys li').count() == len(read(f'embed/{town}.json')['keys'])
    with page.context.expect_page() as new: m.locator('#open').click()
    new.value.wait_for_url(re.compile('#' + town)); assert not page.problems

def test_it_asks_nobody_else_and_keeps_nothing(article, site):
    page = article(code(site, street('athens', lambda s: s['street_name'], 1)[1])); loaded(page); page.wait_for_load_state('networkidle')
    own = [u for _, u in page.asked[1:]]
    assert len(own) > 5 and all(u.startswith(site.url) for u in own) and {m for m, _ in page.asked} == {'GET'}
    assert not [u for u in own if '/api/' in u or '/mcp' in u], 'the Worker has 100,000 requests a day, and an article can have more readers'
    assert page.context.cookies() == [] and page.frames[1].evaluate('[localStorage.length, sessionStorage.length]') == [0, 0] and not page.problems

def test_a_street_in_an_article(article, site):
    s, q = street('rafina', lambda s: s['street_name'] and s['sidewalk_left'] == s['sidewalk_right'] == 'none')
    m = loaded(page := article(code(site, q)))
    assert m.locator('h1').inner_text() == s['street_name'] and m.locator('#say').inner_text() == TEXT['sharing.say.none']['en'] and m.locator('#figure').is_hidden() and m.locator('#from').inner_text()
    with page.context.expect_page() as new: m.locator('#open').click()
    new.value.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=s['street_name']); assert not page.problems

def test_a_planned_street_says_that_it_is_planned(article, site):
    _, q = street('heraklion', lambda s: s['planned'] == 'known' and s['street_name']); m = loaded(article(code(site, q)))
    assert m.locator('#band').inner_text() == TEXT['sharing.planned']['en']

def test_the_names_that_lamia_keeps_apart_are_found(article, site):
    names = read('lamia-names.json'); s, q = street('lamia', lambda s: s['id'] in names); assert loaded(article(code(site, q))).locator('h1').inner_text() == names[s['id']]

def test_old_code_keeps_working(article, site):
    """A rebuild can number the streets anew, and a street can go. The code in an old article then shows the street at that place, or its town."""
    s, q = street('rafina', lambda s: s['street_name'])
    assert loaded(article(code(site, without_street(q)))).locator('h1').inner_text() == s['street_name']
    m = loaded(article(code(site, 'town=rafina&lang=en&street=gone&at=38.30000,24.10000')))
    assert m.locator('h1').inner_text() == TEXT['area.rafina']['en'] and m.locator('#more').inner_text() == TEXT['sharing.gone']['en']

@pytest.mark.parametrize('query', ['town=atlantis', 'town=../data/v1/index', '', 'town=<b>x</b>&street=1&at=1,1'])
def test_a_wrong_address_says_so_and_leads_to_the_map(article, site, query):
    m = article(code(site, query)).map; m.get_by_text(TEXT['embed.failed']['el']).wait_for(); assert m.locator('#open').get_attribute('href') == './' and m.locator('header').is_hidden()

def test_it_fits_a_phone_and_lets_the_article_scroll(article, site):
    page = article(code(site, 'town=heraklion&lang=el'), 320, 700, has_touch=True, is_mobile=True); m = loaded(page)
    assert page.frames[1].evaluate('[document.documentElement.scrollWidth, document.documentElement.scrollHeight]') == [320, 600], 'nothing is cut off at the height that the code asks for'
    assert m.locator('#map').bounding_box()['height'] >= 170 and m.locator('#map').evaluate("e => getComputedStyle(e).touchAction") in ('pan-x pan-y', 'manipulation')
    scale = m.locator('.leaflet-control-scale-line'); before = scale.inner_text(); m.locator('.leaflet-control-zoom-in').tap(); m.locator('.leaflet-control-zoom-in').tap()
    page.wait_for_timeout(600); assert scale.inner_text() != before and not page.problems

def test_every_town_fits_a_phone(browser, site):
    page = browser.new_page(viewport={'width': 320, 'height': 600}); wrong = []
    for town in TOWNS:
        for lang in ('el', 'en'):
            page.goto(f'{site.url}embed?town={town}&lang={lang}'); page.locator('html[data-ready]').wait_for(state='attached')
            size = page.evaluate('[document.documentElement.scrollWidth, document.documentElement.scrollHeight]')
            if size != [320, 600]: wrong.append((town, lang, size))
    page.close(); assert not wrong

def test_only_this_page_may_be_shown_inside_other_sites(site, article):
    policy = lambda path: site.get(path).headers.get_all('Content-Security-Policy')
    for path in ('', 'athens', 'compare', 'news', 'streets', 'data', 'embed/athens.json'): assert policy(path) == ["frame-ancestors 'self'"], path
    for path in ('embed', 'embed?town=athens&lang=el'):
        found, = policy(path); assert "frame-ancestors *" in found and "'self'; frame" not in found and "default-src 'none'" in found
    assert site.get('data/v1/index.json').headers['Access-Control-Allow-Origin'] == '*'
    page = article(f'<iframe src="{site.url}compare"></iframe>'); page.wait_for_timeout(500); assert any('frame-ancestors' in p for p in page.problems)

def test_the_files_never_start_the_worker():
    assert '"!/embed/*"' in (ROOT / 'cloudflare.config.ts').read_text(encoding='utf8') and '"/embed' not in (ROOT / 'cloudflare.config.ts').read_text(encoding='utf8')

def test_the_page_offers_the_code_for_a_town_and_for_a_street(visit, article, site):
    page = ready(visit(locale='el-GR')); assert 'iframe' not in page.content().split('<script>')[0]
    fold = page.locator('#feature-town-town-picture'); fold.locator('summary').click(); town = page.locator('#town-embed-link'); town.wait_for(); assert not english(page)
    m = loaded(article(town.input_value())); assert m.locator('h1').inner_text() == TEXT['area.agios-nikolaos']['el']
    press(page); page.click('#street-act > summary'); name = page.inner_text('#card h3'); page.click('#street-share'); field = page.locator('#share-embed-link'); field.wait_for()
    outside = article(field.input_value()); m = loaded(outside); assert m.locator('h1').inner_text() == name and not outside.problems
    page.context.grant_permissions(['clipboard-read', 'clipboard-write']); page.click('#share-embed-copy')
    page.wait_for_function('t => document.getElementById("share-embed-msg").textContent === t', arg=TEXT['sharing.embed_copied']['el'])
    assert page.evaluate('navigator.clipboard.readText()') == field.input_value() and not page.problems
