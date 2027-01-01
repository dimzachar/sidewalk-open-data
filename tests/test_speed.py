"""What a phone has to download before it can use the map, and the packed files that keep it small."""
from conftest import choose, press
import again
import gzip, json, re
from pathlib import Path
import pytest
import town_files
from test_map import ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', SITE.parent / 'site')
# Kilobytes after compression. On a slow mobile connection 200 KB take about a second.
PAGE = 140      # the page itself: its texts, scripts and styles, which every visitor needs
LETTERS = 55    # the typeface, beside the page: the text is there before it. It used to come from Google, where this test did not see it
START = 60      # the map of Greece, where a first visit starts
HOME = 180      # the streets of Agios Nikolaos and Elounda
TOWN = 330      # the streets of a town, or of one part of it, with everything that comes with them
REST = 75       # the buildings, which come once the map can be used

letters = lambda names: [n for n in names if n.startswith('vendor/commissioner/')]
def size(name): return len(gzip.compress((SITE / name).read_bytes(), 6)) / 1000

def asked(page, link=''):
    """The site's files that a first visit to this address fetches."""
    ready(page, False); page.wait_for_load_state('networkidle')      # the visit before this one is over
    names = []; page.on('request', lambda r: names.append(r.url.split('#')[0][len(page.site):] or 'index.html') if r.url.startswith(page.site) else None)
    page.goto('about:blank'); page.goto(page.site + link); ready(page, False); page.wait_for_timeout(300)
    assert len(names) == len(set(names)), 'a file is fetched twice'
    return [n for n in names if (SITE / n).is_file()]

def test_the_first_visit_stays_small(visit):
    names = asked(visit(town='')); data = [n for n in names if n.endswith('json')]; page = [n for n in names if n not in data + letters(names)]
    assert sorted(data) == ['all-towns.json', 'greece.json'], 'no town is fetched before one is chosen'
    assert sum(size(n) for n in page) <= PAGE and sum(size(n) for n in data) <= START and sum(map(size, letters(names))) <= LETTERS, {n: round(size(n), 1) for n in names}

def test_there_is_room_for_every_municipality_of_greece():
    """Each new town makes the first download longer. With all 332 municipalities on the map it still has to fit, so what grows with the towns belongs in the files of a town."""
    ALL, KEPT = 332, 2.5      # KEPT: kilobytes that all the towns still to come may add to the page itself
    real = town_files.municipalities(ROOT / 'data'); more = {f'{n}-{i}' if i else n: names for i in range(4) for n, names in real.items()}
    more = {n: more[n] for n in [n for n in more if n not in TOWNS][:ALL - len(TOWNS)]}; assert len(more) + len(TOWNS) == ALL
    html, known = (SITE / 'index.html').read_text(encoding='utf8'), ' '.join(n + '*' * ('walk' not in t['views']) for n, t in TOWNS.items()); assert html.count(f'"{known}"') == 1
    packed = lambda s: len(gzip.compress(s.encode(), 6)) / 1000
    assert packed(html.replace(known, known + ' ' + '* '.join(more) + '*')) - packed(html) <= KEPT
    every = json.loads((SITE / 'all-towns.json').read_text(encoding='utf8')); assert set(every['towns']) == set(TOWNS)
    for i, (n, (en, el)) in enumerate(more.items()):
        every['towns'][n] = {'at': [35 + i * 7919 % 60000 / 10000, 20 + i * 6101 % 80000 / 10000], 'widths': 'planned'}; every['text'][f'area.{n}'] = {'en': en, 'el': el}
    assert packed(json.dumps(every, ensure_ascii=False, separators=(',', ':'))) + size('greece.json') <= START

def test_the_page_itself_says_of_a_town_only_which_files_to_fetch(visit):
    page = visit(town=''); names = asked(page); here = page.evaluate('TOWNS')
    assert list(here) == list(TOWNS) and {k for t in here.values() for k in t} <= {'file', 'download', 'about', 'names', 'parts', 'walk'} and not [n for n in names if n.startswith('about-')]
    for n, t in TOWNS.items(): assert {k: here[n].get(k) for k in ('file', 'download', 'names', 'parts')} == {k: json.loads(json.dumps(t.get(k))) for k in ('file', 'download', 'names', 'parts')}, n
    assert {n: t['walk'] for n, t in here.items()} == {n: 'walk' in t['views'] for n, t in TOWNS.items()}, 'or the scripts of a town come late or in vain'
    choose(page, 'lamia'); page.wait_for_function("document.getElementById('town').dataset.town === 'lamia'"); ready(page, False)
    assert page.evaluate('TOWNS.lamia.views') == TOWNS['lamia']['views'] and page.evaluate('TOWNS.athens.views') is None and not page.problems

def test_the_names_of_the_towns_can_fail_and_come_the_next_time(visit):
    page = ready(visit(block='all-towns.json'), False); page.click('#town')
    page.wait_for_function("document.getElementById('town-none').textContent.includes('did not load')"); assert page.locator('#town-list').is_hidden()
    page.unroute_all(); page.click('#ttl'); page.click('#town'); page.locator('#a-lamia').wait_for(); page.click('#a-lamia')
    page.wait_for_function("document.getElementById('town').dataset.town === 'lamia'"); ready(page, False)

def test_a_search_before_the_names_of_the_towns_are_there_waits_for_them(visit):
    held = []; page = visit(town=''); page.goto('about:blank'); page.route('**/all-towns.json', held.append); page.goto(page.site + '#agios-nikolaos'); ready(page, False)
    page.fill('#town', 'λαμ'); page.wait_for_function("document.getElementById('town-none').textContent"); assert page.locator('#town-list').is_hidden()
    page.press('#town', 'Enter'); page.wait_for_timeout(300); assert page.get_attribute('#town', 'data-town') == 'agios-nikolaos'
    for r in held: r.continue_()
    page.wait_for_function("document.getElementById('town').dataset.town === 'lamia'"); ready(page, False); assert not page.problems

def test_texts_of_scripts_that_come_later_are_not_in_the_first_download(visit):
    page = visit(town=''); names = asked(page); here = set(page.evaluate('Object.keys(TEXT)'))
    for script, key in (('broken.js', 'broken.lead.narrow'), ('cant-pass.js', 'cant-pass.line'), ('city.js', 'city.all'), ('keep.js', 'keep.says'), ('near.js', 'near.refused'), ('paper.js', 'paper.sources'), ('priority.js', 'fix.rules')):
        brings = json.loads(re.match(r'Object\.assign\(TEXT,(.*)\);\n', (SITE / script).read_text(encoding='utf8'))[1])
        assert script not in names and key in brings and not here & set(brings), script

def test_the_search_comes_when_somebody_goes_to_the_box(visit):
    page = visit(town=''); assert not {'find.js', 'near.js'} & {n.split('/')[-1] for n in asked(page)}
    with page.expect_request('**/find.js'): page.focus('#town')
    page.keyboard.type('Ερμού Πάτρα'); page.locator('#town-list [role=option]', has_text='Ερμού').first.wait_for(); assert not page.problems

def test_a_search_that_cannot_load_says_so_and_works_the_next_time(visit):
    page = ready(visit()); broken = lambda r: r.abort(); page.route('**/find.js', broken); page.click('#town'); page.keyboard.type('Ερμού')
    page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['street.not_loaded']['en'])
    page.unroute('**/find.js', broken); page.keyboard.type(' Πάτρα'); page.locator('#town-list [role=option]', has_text='Ερμού').first.wait_for()

def test_letters_typed_while_the_search_fails_to_load_ask_again(visit):
    page = ready(visit()); held = []; seen = []
    def answer(r):      # the first request stays open until everything is typed, then it fails and so does the look at the connection
        seen.append(r.request.method)
        if len(seen) == 1: held.append(r)
        elif len(seen) == 2: r.abort()
        else: r.continue_()
    page.route('**/find.js', answer); page.click('#town'); page.keyboard.type('Ερμού Πάτρα'); page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['street.loading']['en'])
    held[0].abort(); page.locator('#town-list [role=option]', has_text='Ερμού').first.wait_for(); assert seen[:2] == ['GET', 'HEAD']

def test_streets_near_me_that_cannot_load_says_so_and_works_the_next_time(visit):
    page = ready(visit()); page.evaluate("() => { window.places = 0; navigator.geolocation.getCurrentPosition = () => { places++ } }")
    broken = lambda r: r.abort(); page.route('**/near.js', broken); page.click('#near-go')
    page.wait_for_function("t => document.getElementById('near-msg').textContent === t", arg=TEXT['not_loaded']['en']); assert page.is_enabled('#near-go') and page.evaluate('places') == 0
    page.unroute('**/near.js', broken); page.click('#near-go'); page.wait_for_function('places === 1')

def test_a_print_button_that_cannot_load_says_so_and_works_the_next_time(visit):
    page = ready(visit()); broken = lambda r: r.abort(); page.route('**/report.js', broken); page.evaluate('() => { window.asked = 0; window.print = () => { window.asked++ } }')
    page.click('#sum summary'); page.click('#sum-print'); page.wait_for_function("document.getElementById('sum-msg').textContent.includes('did not load')")
    page.unroute('**/report.js', broken); page.click('#sum-print'); page.wait_for_function('window.asked === 1')

@pytest.mark.parametrize('late', [False, True])
def test_a_visit_to_one_town_stays_small(visit, late):
    """late: the style sheet of the letters comes after everything else. The page does not wait for it, so on a slow machine the letters are the last files."""
    LATE = ['base.json', 'all-towns.json']; page, held = visit(), []
    if late:
        page.route('**/commissioner.css', held.append); page.on('request', lambda r: held and r.url.endswith('/all-towns.json') and held.pop().continue_())
    names = asked(page, '#agios-nikolaos'); in_order = [n for n in names if n not in letters(names)]; assert not late or names[-1] in letters(names); town = [n for n in names if n.endswith('json') and n not in LATE]; page = [n for n in names if n not in town + letters(names) + LATE]
    assert 'segments.json' in town and 'vendor/leaflet/leaflet.js' in page and sorted(in_order[-2:]) == sorted(LATE)        # the streets go before the buildings and the names of all towns
    sizes = {n: round(size(n), 1) for n in names}
    assert sum(size(n) for n in page) <= PAGE, f'load something later, when the visitor asks for it: {sizes}'
    assert sum(size(n) for n in town) <= HOME, sizes
    assert sum(map(size, LATE)) <= REST, sizes

@pytest.mark.parametrize('town', [t for t in TOWNS if 'file' in TOWNS[t]])
def test_no_town_is_too_big_for_a_phone(town):
    t = TOWNS[town]
    for part in t.get('parts') or ['']:
        names = [t['file'] + (f'-{part}' if part else '') + '.json', f'about-{town}.json']
        assert sum(map(size, names)) <= TOWN, f'{town} {part}: split the town into "parts", as in data/towns/athens.json'

def test_a_link_to_a_town_fetches_only_that_town(visit):
    page = visit(); names = asked(page, '#athens-3')
    assert 'athens-3.json' in names and 'about-athens.json' in names and not {'segments.json', 'base.json', 'athens-1.json', 'athens-3-access.json'} & set(names)
    ready(page); assert page.locator('#about-athens').is_visible() and page.inner_text('#about-athens h2')
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('surveyed streets')")
    assert page.locator('#about-athens').is_hidden() and page.locator('#walk').is_visible() and not page.problems

def test_the_walking_routes_come_when_they_are_opened(visit):
    page = visit(); names = asked(page); assert not {'route.js', 'later-walk.json', 'picture.js', 'later-picture.json'} & set(names)
    broken = lambda r: r.abort(); page.route('**/route.js', broken); page.click('#walk summary')
    page.wait_for_function("document.getElementById('walk').innerText.includes('did not load')")
    page.unroute('**/route.js', broken); page.click('#walk summary'); page.click('#walk summary')        # opening it again tries again
    page.wait_for_function("document.getElementById('wk-names')?.children.length > 100")
    assert page.get_attribute('#wk-pick-from', 'aria-label') and 'did not load' not in page.inner_text('#walk')
    page.click('#lang'); assert page.inner_text('#wk-clear') == TEXT['route.clear']['el']

def test_a_link_to_a_town_that_does_not_load_offers_the_others(visit):
    page = visit(block='lamia.json', town=''); page.goto('about:blank'); page.goto(page.site + '#lamia')
    page.wait_for_function("document.getElementById('msg').textContent.includes('did not load') && document.querySelector('.spot')")
    assert page.get_attribute('#town', 'data-town') == '' and page.locator('#ttl').is_visible()

@pytest.mark.parametrize('name, rows', [('segments', 'segments'), ('athens-3', 'athens')])
def test_packing_changes_no_value(visit, name, rows):
    page = ready(visit())
    got = page.evaluate("async n => Data.unpack(await (await fetch(n + '.json')).json()).map(p => ({...p, xy: p.xy, sides: [p.xl, p.xr].map(x => x ? x.length : 0)}))", name)
    want = [f for f in again.read(ROOT / f'data/{rows}.geojson')['features'] if rows != 'athens' or f['properties']['district'] == name[-1]]
    assert len(got) == len(want) and any(all(g['sides']) for g in got)
    across, changed = town_files.across(ROOT / 'data')[0], town_files.changed(ROOT / 'data')
    for g, f in zip(got, want):
        beside = across.get(f['properties']['id']); assert {k: g.pop(k) for k in ('next_town', 'edge_town') if k in g} == (dict([beside]) if beside else {})       # the build adds the municipality next door
        assert g.pop('changed', None) == changed.get(f['properties']['id'], (None, None))[1]       # and what changed there since the recording
        g.pop('sides'); g.pop('road_middle', None); assert g.pop('xy') == f['geometry']['coordinates']
        p = {k: v for k, v in f['properties'].items() if v not in (None, '')}
        assert g == {k: p[k] for k in g} and not {k for k in p.keys() - g.keys() if k not in ('overture_id', 'left_side_is_', 'survey_date') and not k.endswith('_readings')}

def test_a_street_is_named_and_opened_on_the_map(visit):
    """The streets are drawn without a layer each, so pointing at one has to find it."""
    page = ready(visit()); page.wait_for_timeout(300)
    box = page.locator('#map').bounding_box(); x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2; name = None
    for dx in range(0, 200, 6):
        page.mouse.move(x + dx, y); page.wait_for_timeout(45)
        if page.locator('.leaflet-tooltip').count(): name = page.inner_text('.leaflet-tooltip'); break
    assert name
    page.mouse.click(x + dx, y); assert page.inner_text('#card h3') == name.split('\n')[0] and not page.problems      # the English page adds the name in Latin letters

def test_the_streets_do_not_wait_for_their_names(visit):
    """On a slow phone the canvas of the names would hold them up by a tenth of a second, so it goes on the map after they are drawn."""
    page = visit(); page.add_init_script("""self.lines = self.names = 0; const write = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (...a) { self.names++; return write.apply(this, a); };
        const stroke = CanvasRenderingContext2D.prototype.stroke; CanvasRenderingContext2D.prototype.stroke = function (...a) { self.lines++; return stroke.apply(this, a); };
        new MutationObserver((_, o) => { if (document.querySelector('.leaflet-names-pane canvas')) self.before = self.lines, o.disconnect(); }).observe(document, { childList: true, subtree: true });""")
    page.goto('about:blank'); page.goto(page.site + '#athens-1'); ready(page); page.wait_for_function('self.before !== undefined')
    page.wait_for_function('self.names > 5')      # and then they come by themselves, without a move of the map
    assert page.evaluate('self.before') > 0 and not page.problems

def test_the_names_are_written_again_only_when_they_change(visit):
    page = ready(visit()); page.wait_for_selector('.leaflet-names-pane canvas', state='attached'); page.evaluate('document.fonts.ready.then(() => 1)'); page.wait_for_load_state('networkidle'); page.wait_for_timeout(500)
    page.evaluate("() => { self.wrote = 0; const under = Names.prototype._under; Names.prototype._under = function (...a) { self.wrote++; return under.apply(this, a); }; }")
    press(page); page.wait_for_timeout(300); assert page.evaluate('self.wrote') == 0
    page.click('#lang'); page.wait_for_function('self.wrote > 0')

@pytest.mark.parametrize('typed', ['Ερμού', 'ermou', 'Γεωργίου Παπανδρέου', 'σχολείο'])
def test_a_letter_typed_does_not_go_through_every_street(visit, typed):
    """Counts how often two words are compared, because the time depends on the machine. Going through every street takes COMPARED several times over, and 0.3 s a letter on a phone."""
    COMPARED = 120_000
    page = ready(visit()); page.fill('#town', 'ερ'); page.locator('#town-list li[data-street]').first.wait_for()
    n = page.evaluate("""typed => { const own = String.prototype.startsWith, box = document.getElementById('town'); let n = 0;
        String.prototype.startsWith = function (...a) { n++; return own.apply(this, a); };
        box.value = typed; box.dispatchEvent(new Event('input')); String.prototype.startsWith = own; return n; }""", typed)
    assert page.locator('#town-list li').count() and n <= COMPARED

@pytest.mark.parametrize('typed', ['ermou str. athens', 'Φωκίωνος Νέγρη Κυψέλη'])
def test_a_letter_typed_does_not_read_every_name_again(visit, typed):
    """Counts the replacements in texts, which reading a name takes: about 20 for each. The names of the towns are read once and not with every letter."""
    page = ready(visit()); page.fill('#town', typed[:-1]); page.locator('#town-list li[data-street]').first.wait_for()
    n = page.evaluate("""typed => { const own = String.prototype.replace, box = document.getElementById('town'); let n = 0;
        String.prototype.replace = function (...a) { n++; return own.apply(this, a); };
        box.value = typed; box.dispatchEvent(new Event('input')); String.prototype.replace = own; return n; }""", typed)
    assert page.locator('#town-list li[data-street]').count() and n <= 10_000

def test_every_town_brings_its_texts(visit):
    page = ready(visit())
    for town in TOWNS:
        choose(page, town); page.wait_for_function('t => document.getElementById("town").dataset.town === t', arg=town); ready(page)
        for b in page.locator('.views button:visible').all(): b.click(); ready(page)
    assert page.evaluate('[...told]') == []
