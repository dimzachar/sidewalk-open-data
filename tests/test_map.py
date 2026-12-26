"""Open the built site in a browser and use it."""
import json, os, re
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright

SITE = Path(__file__).parent.parent / '_site'
TEXT = json.loads((SITE.parent / 'site/text.json').read_text(encoding='utf8'))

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
        page = c.new_page(); page.problems = []
        page.on('pageerror', lambda e: page.problems.append(str(e)))
        page.on('response', lambda r: r.status >= 400 and page.problems.append(f'{r.status} {r.url}'))
        page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) and not (block and block in r.request.url) else r.abort())
        page.goto(url)
        return page
    yield go
    for c in contexts: c.close()

def ready(page):
    page.wait_for_function("!document.getElementById('msg').dataset.t", timeout=30000)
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
        for mode in ('walk', 'fix', 'road', 'plan', 'src', 'steps'):
            page.click(f'#m-{mode}')
            assert page.locator('#keys .k').count() >= 5
            assert page.locator('#rank .rk').first.is_visible() == (mode == 'fix')
            assert colours(page) > 2, (town, mode)
    assert not page.problems

def test_steps_and_crossings_never_present_a_gap_as_an_answer(visit):
    page = ready(visit())
    access = [f['properties'] for f in json.loads((SITE / 'access.geojson').read_text(encoding='utf8'))['features']]
    count = lambda town, kind: sum(p['settlement'] == town and p['kind'] == kind for p in access)
    page.click('#m-steps')
    note = page.inner_text('#steps')
    assert 'Nothing marked means unknown' in note and 'does not show which streets a wheelchair can use' in note
    assert f"{count('agios-nikolaos', 'steps')} flights of steps" in note and f"{count('agios-nikolaos', 'kerb')} kerbs" in note
    assert not any(p['ramp'] == 'yes' for p in access) and 'No flight of steps is recorded with a ramp' in note
    assert page.locator('#k-w0 b').last.inner_text() == str(count('agios-nikolaos', 'steps'))
    page.fill('#q', 'Βιτσίου'); page.press('#q', 'Enter')
    assert page.locator('#card .on a[href^="https://www.openstreetmap.org/way/"]').count() and 'no ramp' in page.inner_text('#card .on')
    page.click('#a-elounda')
    assert not count('elounda', 'crossing') and not count('elounda', 'kerb') and 'no crossing or kerb' in page.inner_text('#few')
    page.fill('#q', 'Παπανδρέου'); page.press('#q', 'Enter')
    assert 'That means unknown' in page.inner_text('#card')
    page.click('#m-walk')
    assert not page.locator('#steps').is_visible() and 'That means unknown' not in page.inner_text('#card')
    assert not page.problems

def test_the_plan_view_shows_how_much_narrower_a_street_is(visit):
    page = ready(visit())
    page.click('#m-plan')
    assert page.locator('#keys .k').count() == 7 and colours(page) > 4
    first = page.locator('#gaps .rk').first; name = first.locator('b').inner_text(); first.click()
    card = page.locator('#card')
    assert name == card.locator('h3').inner_text() and 'narrower than planned' in card.inner_text() and 'Street today' in card.inner_text()
    page.click('#a-elounda')
    assert 'cannot be compared' in page.inner_text('#pl-lead') and page.locator('#gaps .rk').count() == 0
    page.click('#m-walk')
    assert page.locator('#plan').is_hidden() and not page.problems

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

def test_a_visitor_can_report_a_wrong_width(visit, site):
    page = ready(visit(390, 844))
    page.click('.rep summary')
    form = page.locator('.rep form')
    form.locator('button').click()
    assert 'Give the right width or a note' in form.locator('[role=status]').inner_text()
    page.select_option('#rp', 'road'); page.fill('#rw', '4.35'); page.fill('#rn', 'Μέτρηση με <b>μετροταινία</b>')
    form.locator('button').click()
    page.get_by_text('The report is saved').wait_for()
    row = site.sql('reports', 'SELECT * FROM reports')[-1]
    assert (row['part'], row['width_m'], row['note'], row['status']) == ('road', 4.35, 'Μέτρηση με <b>μετροταινία</b>', 'new')
    assert row['segment_id'].startswith('0f377263') and not page.problems

def test_a_refused_report_says_why_and_keeps_the_text(visit):
    page = ready(visit(block='api/report'))
    page.click('.rep summary'); page.fill('#rn', 'Too narrow'); page.click('.rep form button')
    page.get_by_text('The report was not saved').wait_for()
    assert page.input_value('#rn') == 'Too narrow' and page.locator('.rep form button').is_enabled()

def test_a_broken_map_leaves_a_fault_to_read(visit, site):
    page = visit(block='base.json')
    with page.expect_response('**/api/fault') as sent: pass
    assert sent.value.status == 204
    assert site.sql('reports', "SELECT count(*) AS n FROM faults WHERE source = 'page' AND place = 'loading the map'")[0]['n'] == 1

def test_the_nightly_backup_runs_and_restores(site):
    assert json.load(site.post('api/nightly/backup'))['ok']
    assert site.sql('reports', "SELECT value, problem FROM checks WHERE name = 'backup'") == [{'value': 'restored and compared', 'problem': None}]

# --- Greek

LATIN = re.compile(r"[A-Za-z]{2,}")
NAMES = {'OpenStreetMap', 'Overture', 'Maps', 'Microsoft', 'GitHub', 'CSV', 'GeoJSON', 'CNA', 'poleodomia', 'drone', 'Open', 'Database', 'License', 'ODbL', 'English'}

def english(page):
    """Latin words the page shows, also in texts only read aloud, that are not a name."""
    text = page.evaluate("""() => document.title + ' ' + document.querySelector('aside').innerText + ' ' +
        [...document.querySelectorAll('[aria-label],[title],[placeholder]')].flatMap(e => ['aria-label', 'title', 'placeholder'].map(a => e.getAttribute(a) || '')).join(' ')""")
    return set(LATIN.findall(text)) - NAMES

def test_a_greek_browser_gets_everything_in_greek(visit):
    page = ready(visit(locale='el-GR'))
    assert page.get_attribute('html', 'lang') == 'el'
    page.click('.rep summary')
    assert '0,55' in page.inner_text('#card') and not english(page)
    page.click('.rep form button')
    assert page.inner_text('.rep form [role=status]') == TEXT['refused.empty']['el']
    for town in ('elounda', 'agios-nikolaos'):
        page.click(f'#a-{town}')
        for mode in ('walk', 'fix', 'road', 'plan', 'src', 'steps'):
            page.click(f'#m-{mode}')
            assert not english(page), (town, mode)
    page.click('#m-fix')
    for i in range(0, 12, 2):
        page.locator('#rank .rk').nth(i).click()
        assert not english(page), i
    page.click('#m-plan')
    for i in range(0, 12, 3):
        page.locator('#gaps .rk').nth(i).click()
        assert not english(page), i
    page.click('#m-steps')
    for name in ('Βιτσίου', 'Παπανδρέου', 'Κούνδουρου'):
        page.fill('#q', name); page.press('#q', 'Enter')
        assert not english(page), name
    for b in page.locator('#pub button:enabled').all():
        b.click()
        assert not english(page)
    assert not page.problems

def test_the_choice_of_language_is_remembered_and_keeps_your_place(visit):
    page = ready(visit(locale='el-GR'))
    page.click('#m-fix'); page.click('.rep summary'); page.fill('#rn', 'Στενό')
    street = page.inner_text('#card h3')
    page.click('#lang')
    assert 'Where to fix first' in page.inner_text('#fix') and page.title() == TEXT['title']['en']
    assert (page.inner_text('#card h3'), page.input_value('#rn')) == (street, 'Στενό')
    page.reload(); ready(page)
    assert page.get_attribute('html', 'lang') == 'en' and page.inner_text('#lang') == 'Ελληνικά'
    assert not page.problems

def test_greek_fits_on_a_phone(visit):
    page = ready(visit(360, 780, locale='el-GR'))
    for mode in ('fix', 'road', 'plan', 'src', 'steps', 'walk'):
        page.click(f'#m-{mode}')
        assert page.evaluate('document.documentElement.scrollWidth') <= 360
        assert page.evaluate("[...document.querySelectorAll('aside button, dt')].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.innerText)") == []

def test_a_refused_report_is_explained_in_greek(visit):
    page = ready(visit(locale='el-GR'))
    page.click('.rep summary'); page.fill('#rn', 'x')
    page.evaluate("document.querySelector('.rep form').dataset.id = 'nowhere'")
    page.click('.rep form button')
    page.get_by_text(TEXT['refused.street']['el']).wait_for()
