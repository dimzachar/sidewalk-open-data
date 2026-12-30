"""A town that a visitor keeps on the device: it works without a connection, never holds back a newer version of the site, and leaves nothing behind.

The site is served from here and not by the Worker, because these tests publish other versions of it and pull the plug. One test keeps a town from the real one."""
import http.server, json, re, shutil, threading
from pathlib import Path
from urllib.parse import urlsplit
import pytest
import build_kept, forward, town_files
from conftest import find
from test_map import ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT, TOWNS = town_files.texts(ROOT / 'data', ROOT / 'site'), town_files.towns(ROOT / 'data')
KIND = {'.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.geojson': 'application/json', '.png': 'image/png', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json'}
says = lambda key, lang='en', **v: re.sub(r'\{(\w+)\}', lambda m: v[m[1]], TEXT[f'offline.{key}'][lang])
LEFT = "async () => [(await caches.keys()).length, (await navigator.serviceWorker.getRegistrations()).length]"
GONE = "async () => !(await caches.keys()).length && !(await navigator.serviceWorker.getRegistrations()).length"

DRAW = next(a for a in json.loads((SITE / 'v/index.json').read_text()) if a.endswith('/draw.js'))      # as the map asks for it, see scripts/build_versions.py

class Host:
    """The built site, and what was published over it since."""
    def __init__(self):
        self.new, self.down, self.wait, self.asked = {}, False, 0, []; host = self
        class Answer(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self): host.asked.append('POST ' + self.path); self.send_response(200); self.end_headers()
            def do_HEAD(self): self.send_response(200 if host.read(urlsplit(self.path).path[1:]) else 404); self.end_headers()
            def do_GET(self):
                path = urlsplit(self.path).path[1:]; host.asked.append(path)
                if host.wait: host.up.wait(host.wait)
                if host.down: self.close_connection = True; return      # no answer at all, as without a connection
                body = host.read(path)
                self.send_response(404 if body is None else 200); self.send_header('Content-Type', KIND.get(Path(path).suffix, 'text/html; charset=utf-8')); self.send_header('Cache-Control', 'public, max-age=0, must-revalidate')
                self.end_headers(); self.wfile.write(body or b'')
        self.up = threading.Event(); self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Answer); self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start(); self.url = f'http://localhost:{self.server.server_port}/'
    def read(self, path):
        if path in self.new: return self.new[path]
        f = next((f for f in (SITE / (path or 'index.html'), SITE / f'{path}.html') if f.is_file()), None); return f and f.read_bytes()
    def publish(self, files, gone=()):
        """Another version of the site, with its lists as scripts/build_kept.py would write them."""
        self.new.update(files); index = json.loads(self.read('kept/index.json'))
        for town in list(index['towns']):
            if town in gone: del index['towns'][town]; continue
            paths = json.loads(self.read(f'kept/{town}.json')); changed = {p: build_kept.fingerprint(b) for p, b in files.items() if p in paths}
            if changed: self.new[f'kept/{town}.json'] = json.dumps({**paths, **changed}).encode(); index['towns'][town]['v'] = build_kept.fingerprint(self.new[f'kept/{town}.json'])
        self.new['kept/index.json'] = json.dumps(index).encode()

@pytest.fixture
def host():
    h = Host(); yield h; h.server.shutdown()

@pytest.fixture
def phone(browser, host):
    contexts = []
    def go(town='rafina', locale='en-GB', **more):
        c = browser.new_context(viewport={'width': 390, 'height': 844}, locale=locale, **more); contexts.append(c); page = c.new_page()
        page.problems = []; page.on('pageerror', lambda e: page.problems.append(str(e)))
        page.goto(host.url + (f'#{town}' if town else '')); ready(page, False); return page
    yield go
    for c in contexts: c.close()

def fold(page):
    page.evaluate("document.getElementById('g-town').open = document.getElementById('feature-town-offline').open = true"); page.locator('#feature-town-offline p').first.wait_for()
def unfold(page):
    """Open everything that a visitor can open, also what is in something else."""
    page.evaluate("() => { for (let n = 0; n < 4; n++) document.querySelectorAll('aside details').forEach(e => { if (e.firstElementChild.checkVisibility()) e.open = true; }); }")
def keep(page):
    fold(page); page.click('#offline-keep'); page.locator('#offline-drop').wait_for(timeout=60000)
def copied(page, path): return page.evaluate("async p => { const r = await caches.match(new URL(p, location.origin + '/')); return r && r.text(); }", path)
def until(page, code, arg=None): page.wait_for_function(code, arg=arg, timeout=30000)
def has(page, path, text): until(page, "async ([p, t]) => { const r = await caches.match(new URL(p, location.origin + '/')); return !!r && (await r.text()).includes(t); }", [path, text])
def marked(host, word): return host.read('').replace(b'</body>', f'<i id="{word}"></i></body>'.encode())

def test_nothing_is_kept_before_a_visitor_presses_keep_and_nothing_after_the_last_town_is_removed(host, phone):
    page = phone(); fold(page); assert page.evaluate(LEFT) == [0, 0] and not page.locator('#kept-line').count()
    keep(page); assert page.evaluate(LEFT) == [1, 1] and says('kept', town='Rafina') in page.inner_text('#feature-town-offline')
    page.click('#offline-drop'); page.locator('#offline-keep').wait_for(); assert page.inner_text('#offline-said') == says('dropped', town='Rafina')
    until(page, GONE)
    keep(page); page.goto('about:blank'); page.goto(host.url); ready(page, False); fold(page); assert page.locator('#offline-drop').is_visible() and not page.problems      # and once more

@pytest.mark.parametrize('town, street, locale', [('rafina', 'Αραφηνίδων Αλών', 'el-GR'), ('athens-3', 'Σόλωνος', 'en-GB'), ('agios-nikolaos', 'Πλαστήρα', 'en-GB'), ('lamia', '', 'el-GR'), ('chania', '', 'en-GB'), ('patras', '', 'en-GB')])
def test_a_kept_town_works_without_a_connection(host, phone, town, street, locale):
    name = re.sub(r'-\d$', '', town); page = phone(town, locale); keep(page); host.down = True
    # another town was opened last: the map starts in the one that is there
    page.evaluate("localStorage.setItem('town', 'larissa')"); page.goto('about:blank'); lost = []; page.on('requestfailed', lambda r: lost.append(urlsplit(r.url).path[1:]))
    page.goto(host.url); ready(page, False); assert page.evaluate("location.hash.startsWith('#' + KEPT.towns[0])") and page.evaluate('KEPT.towns') == [name]
    lang = locale[:2]; date = page.evaluate("l => new Date(KEPT.checked).toLocaleString(l, {dateStyle: 'long', timeStyle: 'short', hourCycle: 'h23'})", locale); assert says('line', lang, date=date) in page.inner_text('#kept-line')
    if street:
        page.fill('#town', street); page.locator('#town-list li[data-street]').first.wait_for(); page.press('#town', 'ArrowDown') if page.locator('#town-list li').first.get_attribute('data-street') is None else None; page.press('#town', 'Enter')
        page.locator('#card h3').wait_for(); page.locator('#card .t').first.wait_for()
    # every view, every district, and everything that can be opened
    for b in page.locator('.views button:visible').all(): b.click(); ready(page, False)
    for part in TOWNS[name].get('parts') or []: page.select_option('#part', part); page.wait_for_function('p => location.hash.startsWith(`#athens-${p}`)', arg=part); ready(page, False)
    unfold(page); page.wait_for_timeout(1500)
    if 'routes' in TOWNS[name]['tools']: page.wait_for_function("document.querySelectorAll('#wk-names option').length > 5")
    unfold(page); page.wait_for_timeout(500)
    # what is missing is what the page says is missing: pictures, the scale drawing and what is sent
    assert not {f for f in lost if not re.match(r'api/|pictures/|data/v1/|kept/index\.json|v/\w+/(later-)?picture\.js', f)}, lost
    assert not page.problems

def test_a_route_is_found_without_a_connection(host, phone):
    page = phone('agios-nikolaos'); keep(page); host.down = True; page.goto('about:blank'); page.goto(host.url + '#agios-nikolaos'); ready(page, False)
    page.click('#walk > summary'); page.wait_for_function("document.querySelectorAll('#wk-names option').length > 100")
    a, b = 'Εργατικής Εστίας', 'Πλαστήρα'
    page.fill('#wk-from', a); page.press('#wk-from', 'Enter'); page.fill('#wk-to', b); page.press('#wk-to', 'Enter')
    page.locator('#wk-tab tr').first.wait_for(); assert not page.problems

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_what_is_not_in_the_copy_says_that_it_needs_a_connection(host, phone, lang):
    """Not "reload the page", which brings the same copy again. When the site answers, that advice is right, and the other town opens."""
    page = phone('lamia', {'en': 'en-GB', 'el': 'el-GR'}[lang]); keep(page); host.down = True; page.goto('about:blank'); page.goto(host.url); ready(page, False)
    other = lambda: (page.fill('#town', TEXT['area.rafina'][lang]), page.locator('#town-list li').first.wait_for(), page.press('#town', 'Enter')); wanted = says('not_kept', lang); other(); page.wait_for_function("t => document.getElementById('msg').textContent === t", arg=wanted)
    find(page, 'Λεωσθένους-Δεδούση'); unfold(page); page.wait_for_function("t => document.querySelector('#feature-street-to-scale > div').textContent === t", arg=wanted); assert TEXT['not_loaded'][lang] not in page.inner_text('body') and not page.problems
    host.down = False; page.evaluate("dispatchEvent(new Event('online'))"); page.locator('#kept-line button').wait_for(); other(); page.wait_for_function("location.hash.startsWith('#rafina')"); assert not page.problems

# --- an old version never stays

def test_a_visit_with_a_connection_shows_the_current_site_at_once_and_renews_the_copy(host, phone):
    page = phone(); keep(page); rows = host.read('rafina.json'); host.asked.clear()
    host.publish({'': marked(host, 'second'), 'rafina.json': rows + b' '})
    page.goto('about:blank'); page.goto(host.url); assert page.locator('#second').count() == 1 and not page.locator('#kept-line').count()      # the new one, not the copy
    has(page, '', 'id="second"'); assert copied(page, 'rafina.json').endswith(' ')
    assert page.evaluate('async () => (await caches.keys()).length') == 1
    # only what changed was fetched again for the copy
    ready(page, False); assert host.asked.count('street-names.json') == 0 and not [p for p in host.asked if p.endswith('/features/who-fits.js')]
    host.down = True; page.goto('about:blank'); page.goto(host.url); assert page.locator('#second').count() == 1 and page.locator('#kept-line').count() == 1

def test_going_back_to_an_older_version_of_the_site_reaches_the_copy(host, phone):
    good = host.read(''); host.publish({'': marked(host, 'broken')}); page = phone(); keep(page); assert 'id="broken"' in copied(page, '')
    host.publish({'': good}); page.goto('about:blank'); page.goto(host.url); assert not page.locator('#broken').count()
    until(page, "async () => !(await (await caches.match(location.origin + '/')).text()).includes('id=\"broken\"')")

def test_a_download_that_does_not_fit_together_changes_nothing(host, phone):
    page = phone(); keep(page); was = copied(page, 'rafina.json')
    host.publish({'rafina.json': b'{"new": 1}', DRAW: host.read(DRAW) + b'//'}); host.new[DRAW] = b'half of it'      # the list says something else than the file
    said = page.evaluate("""() => new Promise(ok => { const {port1, port2} = new MessageChannel(); port1.onmessage = e => ok(e.data); navigator.serviceWorker.controller.postMessage({ask: 'compare'}, [port2]); })""")
    assert 'failed' in said and 'draw.js' in said['why'] and copied(page, 'rafina.json') == was and page.evaluate('async () => (await caches.keys()).length') == 1

def test_a_failed_first_download_leaves_nothing(host, phone):
    page = phone(); fold(page); host.new[DRAW] = b'other'; page.click('#offline-keep'); page.wait_for_function('t => document.getElementById("offline-said").textContent === t', arg=says('failed'))
    assert page.evaluate(LEFT) == [0, 0]
    del host.new[DRAW]; keep(page); assert not page.problems

def test_the_copies_can_be_withdrawn(host, phone, tmp_path):
    for f in ('kept.js', 'sw.js'): shutil.copy2(SITE / f, tmp_path / f)
    build_kept.build(ROOT / 'data', ROOT / 'site', tmp_path, live=False); assert not (tmp_path / 'kept').exists() and not (tmp_path / 'kept.js').exists()
    page = phone(); keep(page); host.publish({'': marked(host, 'later')}); host.new['sw.js'] = (tmp_path / 'sw.js').read_bytes()
    page.goto('about:blank'); page.goto(host.url); assert page.locator('#later').count() == 1
    until(page, GONE)

def test_a_broken_service_worker_is_replaced_at_the_next_visit(host, phone):
    good = host.read('sw.js'); page = phone(); keep(page)
    host.new['sw.js'] = b"addEventListener('install',()=>skipWaiting());addEventListener('activate',e=>e.waitUntil(clients.claim()));addEventListener('fetch',e=>e.respondWith(new Response('broken')));"
    page.evaluate('async () => { await (await navigator.serviceWorker.getRegistration()).update(); }'); page.wait_for_timeout(500)
    page.goto(host.url + '?1'); assert page.inner_text('body') == 'broken'
    host.new['sw.js'] = good      # the fix goes online, and nobody touches the phone
    for n in range(5):
        page.goto(f'{host.url}?{n}'); page.wait_for_timeout(3000)      # the browser looks for a new one a moment after the page
        if page.inner_text('body') != 'broken': break
    assert n <= 2; ready(page, False)

def test_a_town_that_leaves_the_site_leaves_the_phone(host, phone):
    page = phone(); keep(page); page.goto('about:blank'); page.goto(host.url + '#lamia'); ready(page, False); keep(page)
    assert says('others', towns='Rafina') in page.inner_text('#feature-town-offline')
    host.publish({}, gone=['rafina']); page.goto('about:blank'); page.goto(host.url); until(page, "async () => !await caches.match(location.origin + '/rafina.json')"); assert copied(page, 'lamia.json')
    host.publish({}, gone=['lamia']); page.goto('about:blank'); page.goto(host.url); until(page, GONE)

def test_removing_one_of_two_towns_without_a_connection_keeps_the_other(host, phone):
    page = phone('elounda'); keep(page); page.goto('about:blank'); page.goto(host.url + '#rafina'); ready(page, False); keep(page); host.down = True
    page.goto('about:blank'); page.goto(host.url + '#rafina'); ready(page, False); fold(page); page.click('#offline-drop'); page.wait_for_function('t => document.getElementById("offline-said")?.textContent === t || document.getElementById("feature-town-offline").innerText.includes(t)', arg=says('need_connection'))
    page.goto('about:blank'); page.goto(host.url); ready(page, False); assert page.evaluate('KEPT.towns') == ['elounda'] and page.evaluate("location.hash.startsWith('#elounda')")
    assert copied(page, 'rafina.json') is None and copied(page, 'segments.json')

def test_a_site_that_hangs_opens_the_copy_and_then_offers_the_current_map(host, phone):
    page = phone(); keep(page); host.publish({'': marked(host, 'newer')}); host.wait = 9
    page.goto('about:blank'); page.goto(host.url); page.locator('#kept-line').wait_for(); assert not page.locator('#newer').count(); ready(page, False)      # the files come from the copy too, or this would take minutes
    host.wait = 0; host.up.set(); button = page.locator('#kept-line button'); button.wait_for(timeout=60000); button.click(); page.locator('#newer').wait_for(state='attached'); assert not page.locator('#kept-line').count()

def test_an_old_copy_never_fills_in_for_a_file_of_the_current_page(host, phone):
    page = phone(); keep(page); page.goto('about:blank'); page.goto(host.url); ready(page, False)      # from the site, and it does not say that anything is old
    host.new['kept/index.json'] = b'{}'      # and the copy can not be renewed
    compared = "async days => { for (const n of await caches.keys()) await (await caches.open(n)).put(new URL('kept/checked', location.origin + '/'), new Response(JSON.stringify(new Date(Date.now() - days * 864e5).toISOString()))); }"
    ask = "() => fetch('rafina.json').then(r => r.status, () => 'no answer')"
    page.evaluate(compared, 0); host.down = True; assert page.evaluate(ask) == 200
    page.evaluate(compared, 30); assert page.evaluate(ask) == 'no answer'
    page.goto('about:blank'); page.goto(host.url + '#rafina'); ready(page, False); assert page.locator('#kept-line').is_visible() and page.evaluate(ask) == 200      # opened again, it is the copy, with its date

def test_other_pages_are_not_kept_and_say_so(host, phone):
    page = phone(); keep(page); page.goto(host.url + 'compare'); assert page.locator('main:visible h1').count() == 1
    host.down = True; page.goto(host.url + 'compare'); assert says('none') in page.inner_text('body') and says('none', 'el') in page.inner_text('body')
    page.locator('a').first.click(); ready(page, False); assert page.locator('#kept-line').is_visible()
    # a link to a street of the kept town, as somebody sent it
    f = next(f for f in json.loads((ROOT / 'data/rafina.geojson').read_text(encoding='utf8'))['features'] if f['properties']['street_name']); (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto(f"{host.url}rafina?street={f['properties']['id']}&at={(b + d) / 2:.5f},{(a + c) / 2:.5f}"); page.wait_for_function("n => document.querySelector('#card h3')?.textContent.startsWith(n)", arg=f['properties']['street_name'])

# --- the move to a new address

def test_after_a_move_the_old_address_leads_on_and_the_copy_still_opens_without_a_connection(host, phone):
    page = phone(); keep(page); new = Host()
    try:
        # the hosts of this test differ in name only as a port does not count: the old one is localhost, the new one 127.0.0.1
        there = new.url.replace('localhost', '127.0.0.1').rstrip('/'); go = forward.script(there, ['localhost']).replace(json.dumps(there.removeprefix('https://')), json.dumps(there.removeprefix('http://')))
        lead = lambda path: host.read(path).replace(b'<meta charset="utf-8">', b'<meta charset="utf-8">' + go.encode())
        kept = host.read('kept.js').decode(); kept = re.sub(r'SITE = "[^"]*", BEFORE = \[[^\]]*\]', 'SITE = "https://map.example", BEFORE = ["localhost"]', kept)
        host.publish({**{p: lead(p) for p in ('', 'el', 'rafina')}, 'kept.js': kept.encode()})
        page.goto('about:blank'); page.goto(host.url + '#rafina'); page.wait_for_url(there + '/#rafina'); ready(page, False)       # with a connection: the new address, the same town
        fold(page); assert page.locator('#offline-keep').is_visible() and page.evaluate(LEFT) == [0, 0]      # where it can be kept again
        # the copy at the old address has the new version by now, which leads on. Without a connection it must not
        page.goto(host.url + 'kept/index.json'); has(page, '', 'self.KEPT&&'); host.down = True
        page.goto('about:blank'); page.goto(host.url); ready(page, False); assert page.url.startswith(host.url) and says('moved', site='map.example') in page.inner_text('#kept-line') and not page.problems
    finally: new.server.shutdown()

# --- where it is offered

def test_a_browser_that_cannot_keep_a_page_is_not_offered_it(host, browser):
    c = browser.new_context(); page = c.new_page(); page.add_init_script("delete Navigator.prototype.serviceWorker"); page.goto(host.url + '#rafina'); ready(page, False)
    page.evaluate("document.getElementById('g-town').open = true"); assert page.locator('#feature-town-town-picture').is_visible() and page.locator('#feature-town-offline').is_hidden(); c.close()

def test_an_iphone_is_told_to_start_from_the_home_screen(host, browser):
    c = browser.new_context(); page = c.new_page(); page.add_init_script("Object.defineProperty(navigator, 'standalone', {value: false})"); page.goto(host.url + '#rafina'); ready(page, False); fold(page)
    assert says('apple_first') in page.inner_text('#feature-town-offline') and not page.locator('#offline-app *').count(); keep(page); assert says('apple_app') in page.inner_text('#offline-app'); c.close()

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_app_for_the_home_screen_has_what_a_browser_asks_for(host, phone, lang):
    page = phone(locale={'en': 'en-GB', 'el': 'el-GR'}[lang]); assert not page.locator('link[rel=manifest]').count(); fold(page)
    assert page.get_attribute('link[rel=manifest]', 'href') == f'app-{lang}.webmanifest'; m = json.loads(host.read(f'app-{lang}.webmanifest'))
    assert m['display'] == 'standalone' and m['start_url'] == m['scope'] == m['id'] == '/' and {'192x192', '512x512'} <= {i['sizes'] for i in m['icons']} and all(host.read(i['src'])[:4] == b'\x89PNG' for i in m['icons'])
    cdp = page.context.new_cdp_session(page); found = cdp.send('Page.getAppManifest'); assert not found['errors'] and found['data']
    assert not [e for e in cdp.send('Page.getInstallabilityErrors')['installabilityErrors'] if e['errorId'] not in ('in-incognito',)]

def test_the_offer_of_the_browser_becomes_a_button(host, phone):
    page = phone(); fold(page); page.locator('#offline-app p').wait_for()
    page.evaluate("() => { const e = new Event('beforeinstallprompt', {cancelable: true}); e.prompt = () => { self.asked = true; }; e.userChoice = Promise.resolve({}); dispatchEvent(e); }")
    page.click('#offline-install'); page.locator('#offline-app p').wait_for(); assert page.evaluate('self.asked')

# --- the files

def test_every_text_is_used():
    code = ''.join((ROOT / f).read_text(encoding='utf8') for f in ('site/kept.js', 'site/features/offline.js', 'scripts/build_kept.py'))
    assert not [k for k in TEXT if k.startswith('offline.') and k != 'offline.title' and f"'{k}'" not in code and f"'{k.removeprefix('offline.')}'" not in code and f'"{k.removeprefix("offline.")}"' not in code]

def test_the_lists_match_the_site():
    index = json.loads((SITE / 'kept/index.json').read_text())['towns']; assert set(index) == set(TOWNS); read = {}
    for town, x in index.items():
        text = (SITE / f'kept/{town}.json').read_bytes(); assert x['v'] == build_kept.fingerprint(text); files = json.loads(text)
        for p, f in files.items():
            if p not in read: read[p] = build_kept.fingerprint(build_kept.bytes_of(SITE, p))
            assert read[p] == f, p
        # 3 MB take about 15 seconds on a slow mobile connection
        assert x['kb'] < 3000 and not [p for p in files if p.endswith(('.csv', '.html'))]
        others = {t['file'] for n, t in TOWNS.items() if 'file' in t and t['file'] != TOWNS[town].get('file')}
        assert not [p for p in files if p.removesuffix('.json') in others], town
    assert '__' not in re.sub(r'/\*.*?\*/', '', (SITE / 'sw.js').read_text(encoding='utf8') + (SITE / 'kept.js').read_text(encoding='utf8'), flags=re.S) and not (SITE / 'sw-off.js').exists()

def test_every_shared_file_that_the_map_asks_for_is_in_a_copy():
    paths = json.loads((SITE / 'kept/rafina.json').read_text()); code = ''.join((SITE / (p or 'index.html')).read_text(encoding='utf8') for p in paths if p == '' or p.endswith('.js'))
    named = set(re.findall(r'''\b(?:get|script|import)\(['"](?:\.?/)?([\w/-]+\.(?:json|js))['"]\)''', code)); assert len(named) > 15
    # the pictures and the scale drawing need squares of the open dataset, so the page says that they need a connection
    # base.json, the buildings of Agios Nikolaos, comes with that town
    assert {re.sub(r'^v/\w+/', '', p) for p in named - set(paths)} <= {'picture.js', 'later-picture.json', 'data/v1/index.json', 'kept/index.json', 'base.json'} and any(p.endswith('/later-poster.json') for p in named)

def test_a_town_is_kept_from_the_real_site(visit):
    """The Worker's own answers carry the fingerprints of the build, so nothing between the files and the visitor changes them."""
    page = ready(visit(), False); keep(page); assert page.evaluate('async () => (await caches.keys()).length') == 1 and not page.problems
