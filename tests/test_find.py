"""Finding a street by its name, or the one nearest to the visitor."""
import json, re
from pathlib import Path
import pytest
from conftest import find, details, tap
from test_map import TEXT, english, ready
from test_towns import TOWNS

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
streets = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li[data-street]')].map(e => [e.dataset.street, e.dataset.in, e.dataset.part])")
load = lambda name: json.loads((SITE / name).read_text(encoding='utf8'))

def look(page, typed):
    page.fill('#town', typed)
    page.wait_for_function("text => document.getElementById('town-none').textContent !== text", arg=TEXT['street.loading'][page.get_attribute('html', 'lang')])
    return streets(page)

def rows(town):
    t = TOWNS[town]; names = json.loads((ROOT / f"data/{t['names']}.json").read_text(encoding='utf8')) if 'names' in t else {}
    for f in json.loads((ROOT / f"data/{t.get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']:
        p = f['properties']
        if p['settlement'] == town: yield {**p, 'street_name': names.get(p['id']) or p.get('street_name'), 'line': f['geometry']['coordinates']}

def middle(p):
    a, b = p['line'][:2]; return (a[1] + b[1]) / 2, (a[0] + b[0]) / 2

def stand(page, at, accuracy=8):
    page.context.grant_permissions(['geolocation'])
    page.context.set_geolocation({'latitude': at[0], 'longitude': at[1], 'accuracy': accuracy})

def test_every_street_name_of_every_town_can_be_found():
    index = load('street-names.json'); listed = {(name, index['places'][i][0]) for name, at in index['names'].items() for i in at[::2]}
    assert listed == {(p['street_name'], town) for town in TOWNS for p in rows(town) if p['street_name']}
    assert {p[0] for p in index['places']} == set(TOWNS)

@pytest.mark.parametrize('typed, street, town', [
    ('Ερμού', 'Ερμού', 'athens'), ('ερμου', 'Ερμού', 'athens'), ('ERMOU', 'Ερμού', 'athens'), ('ermo', 'Ερμού', 'athens'), ('οδός Ερμού', 'Ερμού', 'athens'),
    ('ermou athina', 'Ερμού', 'athens'), ('Ερμού Αθηνών', 'Ερμού', 'athens'), ('Τσιμισκή Θεσσαλονίκης', 'Ιωάννη Τσιμισκή', 'thessaloniki'), ('Κοραή Βόλου', 'Κοραή', 'volos'), ('ermou patron', 'Ερμού', 'patras'), ('Ermou Street, Athens', 'Ερμού', 'athens'), ('fokionos negri', 'Φωκίωνος Νέγρη', 'athens'),
    ('plastira agios nikolaos', 'Νικολάου Πλαστήρα', 'agios-nikolaos'),
    # another first letter that sounds the same: the words are looked up by their first letter as it is heard
    ('Ιπείρου Αθήνα', 'Ηπείρου', 'athens'), ('Οιπείρου Αθήνα', 'Ηπείρου', 'athens'), ('ipirou athina', 'Ηπείρου', 'athens'), ('Ιψηλάντη Ηράκλειο', 'Υψηλάντη', 'heraklion'), ('xatzi', 'Χατζή', 'athens')])
def test_a_street_is_found_however_it_is_typed(visit, typed, street, town):
    page = ready(visit()); got = look(page, typed)
    assert any(s == street and t == town for s, t, _ in got), got[:5]
    assert not page.problems

@pytest.mark.parametrize('typed, street, town', [
    ('Τσιμισκή', 'Ιωάννη Τσιμισκή', 'thessaloniki'), ('tsimiski', 'Ιωάννη Τσιμισκή', 'thessaloniki'), ('Τσιμ', 'Ιωάννη Τσιμισκή', 'thessaloniki'), ('Τσιμισκή 43', 'Ιωάννη Τσιμισκή', 'thessaloniki'),
    ('Ερμού', 'Ερμού', 'athens'), ('Αθηνάς', 'Αθηνάς', 'athens'), ('Εγνατία', 'Εγνατία', 'thessaloniki'), ('Κηφισίας', 'Κηφισίας', 'athens'), ('Μαιζώνος', 'Μαιζώνος', 'patras')])
def test_the_street_most_people_mean_comes_first(visit, typed, street, town):
    page = ready(visit(town='')); assert look(page, typed)[0][:2] == [street, town] and not page.problems

def test_the_open_town_and_a_town_that_is_typed_go_before_a_longer_street(visit):
    page = ready(visit()); find(page, 'Ερμού Πάτρα')
    assert look(page, 'Τσιμισκή')[0][:2] == ['Τσιμισκή', 'patras']      # 74 m, and the one in Thessaloniki has 1.8 km
    look(page, 'Χαν'); assert page.locator('#town-list li').first.get_attribute('data-town') == 'chania'      # and not the street Αμεδαίου Χαν

def test_the_same_name_shows_each_town_and_the_town_can_be_added(visit):
    page = ready(visit()); got = look(page, 'Ερμού')
    exact = {t for s, t, _ in got if s == 'Ερμού'}
    assert len(exact) > 3 and {'athens', 'patras'} <= exact
    assert page.locator('#town-list li').first.get_attribute('data-street') == 'Ερμού'      # the whole name goes before Ermoupoli
    patras = page.locator('#town-list li[data-street="Ερμού"][data-in=patras]')
    assert 'Patras' in patras.inner_text()
    assert {t for _, t, _ in look(page, 'Ερμού Πάτρα')} == {'patras'}
    page.keyboard.press('Enter'); page.wait_for_function("document.getElementById('town').dataset.town == 'patras' && document.querySelector('#card h3')?.textContent == 'Ερμού'")
    assert page.input_value('#town') == 'Patras' and page.locator('#town-list').is_hidden() and not page.problems

def test_enter_waits_for_the_street_names(visit):
    page = ready(visit()); asked = []
    page.route('**/street-names.json', lambda r: (asked.append(1), page.wait_for_timeout(600), r.continue_()))
    assert asked == []
    page.focus('#town'); page.keyboard.type('Ερμού Πάτρα'); page.keyboard.press('Enter')
    page.wait_for_function("document.getElementById('town').dataset.town == 'patras' && document.querySelector('#card h3')?.textContent == 'Ερμού'")
    assert len(asked) == 1 and not page.problems

def test_the_page_does_not_load_street_names_before_they_are_needed(visit):
    page = visit(); seen = []; page.on('request', lambda r: seen.append(r.url)); page.reload(); ready(page)
    page.click('#town'); page.fill('#town', 'x')
    assert not [u for u in seen if 'street-' in u]
    look(page, 'xan'); assert len([u for u in seen if 'street-names' in u]) == 1

def test_towns_are_found_when_the_street_names_do_not_load(visit):
    page = ready(visit(block='street-names.json')); page.fill('#town', 'lam')
    page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['street.not_loaded']['en'])
    page.keyboard.press('Enter'); page.wait_for_function("document.getElementById('town').dataset.town == 'lamia'")

def about_the_whole_town(asked, town):
    """Whether a request says no more than which town a visitor is in, or which district of Athens. Told from its form, so that a new feature needs no line here:
    the site's own scripts and texts (/v/...) are the same for everybody, and a file of data has the name of the whole town and of nothing smaller."""
    if asked in ('street-squares.json', f'cant-pass/{town}.json', f'api/cant-pass?town={town}', f'about-{town}.json') or re.fullmatch(r'v/[0-9a-f]{8}/(features/)?[a-z-]+\.(js|json)', asked): return True
    own = re.fullmatch(rf"{TOWNS[town].get('file', town)}(-[1-7])?(?:-([a-z-]+))?\.json", asked)
    return bool(own) and (not own[1] or own[1][1:] in TOWNS[town].get('parts', ())) and not (own[2] and (SITE / town / f'{own[2]}.html').exists())      # a neighbourhood has a page of that name

def test_a_request_that_tells_the_place_is_noticed():
    area = next((SITE / 'athens').glob('*.html')).stem
    for told in ('squares/16-37340-25885.json', 'school/athens/37.98-23.72.json', 'athens-37.json', 'athens-9.json', f'athens/{area}.html', f'athens-{area}.json', 'athens-1.json?at=37.98,23.72', 'athens-1.json{"lat":37.98}', 'api/cant-pass?town=athens&at=37.98', 'lamia.json', 'v/0a1b2c3d/near-37.98.js'):
        assert not about_the_whole_town(told, 'athens'), told

@pytest.mark.parametrize('town', ['agios-nikolaos', 'athens', 'lamia', 'chania'])
def test_the_nearest_street_opens_and_the_location_is_not_sent(visit, town):
    p = next(p for p in rows(town) if p['street_name'] and p['best_evidence'] == 'survey'); at = middle(p)
    page = ready(visit()); page.wait_for_load_state('networkidle'); before = page.evaluate('JSON.stringify(localStorage)'); sent = []; page.on('request', lambda r: sent.append(r.url + (r.post_data or '')))
    stand(page, at); page.click('#near-go'); page.locator('#near-note').wait_for()
    assert page.get_attribute('#town', 'data-town') == town
    assert 'nearest street on the map' in page.inner_text('#near-note') and TEXT['near.unknown_width']['en'] not in page.inner_text('#near-note')
    assert int(re.search(r'about (\d+) m', page.inner_text('#near-note'))[1]) <= 1
    assert page.locator('.you').count() == 1 and page.is_enabled('#near-go')
    page.wait_for_load_state('networkidle'); assert sent and not [u for u in sent if not about_the_whole_town(u.removeprefix(page.site), town)]
    assert page.evaluate('JSON.stringify(localStorage)') == before and not page.problems

@pytest.mark.parametrize('town, wanted, text', [
    ('thessaloniki', lambda p: p['best_evidence'] == 'unknown', 'near.unknown_width'),
    ('heraklion', lambda p: p['city_plan_street_width_m'], 'near.planned')])
def test_a_street_without_a_width_says_so(visit, town, wanted, text):
    page = ready(visit())
    stand(page, middle(next(p for p in rows(town) if wanted(p)))); page.click('#near-go'); page.locator('#near-note').wait_for()
    assert TEXT[text]['en'] in page.inner_text('#near-note') and not page.problems

def test_far_vague_and_refused_locations_are_told_apart(visit):
    page = ready(visit(locale='el-GR')); tap(page); before = page.inner_text('#card h3')
    page.click('#near-go'); page.wait_for_function("t => document.getElementById('near-msg').textContent === t", arg=TEXT['near.refused']['el'])
    stand(page, (40.301, 21.789)); page.click('#near-go')       # Kozani is not on the map
    page.wait_for_function("document.getElementById('near-msg').textContent.includes('150')")
    assert not english(page)
    page.click('#lang'); assert 'no street within 150 m of you' in page.inner_text('#near-msg')
    at = middle(next(rows('lamia')))
    stand(page, at, 5000); page.click('#near-go'); page.wait_for_function("document.getElementById('near-msg').textContent.includes('within 5 km')")
    assert page.inner_text('#card h3') == before
    stand(page, at, 90); page.click('#near-go'); page.locator('#near-note').wait_for()
    assert 'within 90 m' in page.inner_text('#near-note') and page.inner_text('#near-msg') == '' and not page.problems
    # the note stays, in the language of the page, while the same street is open
    page.click('#m-fix'); ready(page); assert 'within 90 m' in page.inner_text('#near-note')
    page.click('#lang'); page.wait_for_function("document.documentElement.lang === 'el'"); assert '90 μ.' in page.inner_text('#near-note') and page.locator('#near-note').count() == 1 and not page.problems

@pytest.mark.parametrize('size', [(360, 780), (1280, 800)])
def test_the_list_fits_in_greek(visit, size):
    page = ready(visit(*size, locale='el-GR')); assert len(look(page, 'αγιου')) == 30
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= size[0] and 'δεν εμφανίζονται' in page.inner_text('#town-none')
    find(page, 'Φωκίωνος Νέγρη'); assert page.input_value('#part') == '6'
    assert not page.problems

GONE = load('missing-towns.json'); MISSING = GONE['names']

@pytest.mark.parametrize('typed, town', [('Karpathos', 'karpathos'), ('Κάρπαθος', 'karpathos'), ('megara', 'megara'), ('Χίος', 'chios'), ('Kozani', 'kozani'),
    ('Ermou Karpathos', 'karpathos'), ('Ερμού 10, Κάρπαθος', 'karpathos'), ('Karpathos 5', 'karpathos'), ('Ermou Palaio Faliro', 'palaio-faliro')])
def test_a_town_that_is_not_on_the_map_is_said_before_the_streets(visit, typed, town):
    if town not in MISSING: pytest.skip(f'{town} is on the map now')
    for locale, n in (('en-GB', 0), ('el-GR', 1)):
        page = ready(visit(360, 780, locale=locale)); page.route('**/api/miss', lambda r: r.fulfill(status=204))      # ten a minute are counted, and test_misses.py tests that
        look(page, typed); first = page.locator('#town-list li').first
        assert first.get_attribute('data-missing') == town and first.get_attribute('aria-selected') == 'true' and MISSING[town][n] in first.inner_text()
        assert GONE['why'][GONE['reason'][town]][n] in first.inner_text()      # the reason, without another page
        assert page.evaluate('document.documentElement.scrollWidth') <= 360 and (n == 0 or not english(page))
    page.press('#town', 'Enter'); page.wait_for_url(f'**/coverage#{town}')      # and not a street in another town
    shown = page.locator('main:visible [data-find]:visible'); assert shown.count() == 1 and shown.inner_text() == MISSING[town][1]
    assert page.locator('main:visible section:visible').get_attribute('data-group') == GONE['reason'][town]
    assert not page.problems

def test_a_missing_town_does_not_hide_streets_or_towns_that_are_here(visit):
    page = ready(visit()); missing = page.locator('#town-list [data-missing]')
    assert any('Γλυφάδας' in s for s, _, _ in look(page, 'Γλυφάδα')) or 'glyfada' not in MISSING
    for typed in ('Κηφισίας', 'kifisias', 'Χανιά', 'Pikermi', 'Ερμού', 'Ερμού Πάτρα', 'Qwrtzp'):      # Pikermi is a part of a municipality that is on the map
        look(page, typed); assert missing.count() == 0, typed

def test_the_list_of_missing_towns_holds_no_town_of_the_map():
    names = {n for t in TOWNS for n in TEXT[f'area.{t}'].values()}
    assert MISSING and not {n for v in MISSING.values() for n in v} & names

@pytest.mark.parametrize('typed, street, town, number', [
    ('Akadimias 5', 'Ακαδημίας', 'athens', '5'), ('Ακαδημίας 5', 'Ακαδημίας', 'athens', '5'), ('Ακαδημίας 52Α, Αθήνα', 'Ακαδημίας', 'athens', '52Α'),
    ('Ermou 10 Athina 10563', 'Ερμού', 'athens', '10 10563'), ('28 Οκτωβρίου 7', '28ης Οκτωβρίου', 'agios-nikolaos', '7')])
def test_a_house_number_is_left_out_and_the_list_says_so(visit, typed, street, town, number):
    page = ready(visit()); got = look(page, typed)
    assert any(s == street and t == town for s, t, _ in got), got[:5]
    first = page.locator('#town-list li[data-street]').first
    assert TEXT['street.number']['en'].replace('{number}', number) in first.inner_text() and page.inner_text('#town-list').count('house numbers') == 1
    assert not page.problems

def test_a_number_that_is_part_of_a_name_stays(visit):
    page = ready(visit())
    for typed in ('28 Οκτωβρίου', '28 Οκτ', '3ης Σεπτεμβρίου', 'Πέλοπος 45'):
        assert look(page, typed) and 'house numbers' not in page.inner_text('#town-list'), typed
    assert look(page, 'Qwrtzp 12') == [] and page.inner_text('#town-none') == TEXT['town.none']['en']

def test_a_street_opened_by_its_name_is_shown_whole_and_marked(visit):
    """Solonos in Athens is over a kilometre long, and one stretch of it cannot be seen on a phone when the whole street is on the map."""
    page = ready(visit(390, 760, town='athens'))
    page.evaluate("() => { const s = Draw.Streets.prototype.style; Draw.Streets.prototype.style = function (...a) { self.drawn = this; s.apply(this, a); }; }")
    # the line that lies under both sidewalks of a stretch: its width in pixels, how dark it is, and whether the stretch is on the screen
    under = lambda: {i: (width, dark, seen) for i, width, dark, seen in page.evaluate("""() => { const z = drawn._map.getZoom(), box = drawn._map.getBounds();
        return drawn._stretches.flatMap(({p}, i) => { const k = drawn._looks[3 * i]; return k && (drawn.has(i, 1) || drawn.has(i, 2)) ? [[p.id, k[1] * drawn._thickness(z), k[2], p.xy.every(c => box.contains([c[1], c[0]]))]] : []; }); }""")}
    want = {p['id'] for p in rows('athens') if p['street_name'] == 'Σόλωνος' and p['district'] == '1'}
    find(page, 'Σόλωνος'); page.wait_for_function('!drawn._map._animatingZoom'); page.wait_for_timeout(600); lines = under()
    assert len(want) > 10 and set(lines) == want and all(width >= 10 and seen for width, _, seen in lines.values())
    assert sorted(dark for _, dark, _ in lines.values())[-2:] == [.35, .7]      # the stretch in the card is the darker one
    find(page, 'Ακαδημίας'); assert not want & set(under()) and not page.problems

def test_a_long_street_can_be_made_out_where_streets_are_one_line(visit):
    """Korinthou in Patras is 3.5 km long. Its planned widths have one line for each street, which was lost among the others when all of it is on a phone."""
    page = ready(visit(390, 760, town='patras')); page.evaluate("() => { const s = Draw.Streets.prototype.style; Draw.Streets.prototype.style = function (...a) { self.drawn = this; s.apply(this, a); }; }")
    thick = lambda: {i: (w, colour) for i, w, colour in page.evaluate("() => { const z = drawn._map.getZoom(); return drawn._stretches.flatMap(({p}, i) => { const k = drawn._looks[3 * i]; return k ? [[p.id, k[1] * drawn._thickness(z), k[0]]] : []; }); }")}
    find(page, 'Κορίνθου'); page.wait_for_function('!drawn._map._animatingZoom'); page.wait_for_timeout(600); lines = thick(); street = {p['id'] for p in rows('patras') if p['street_name'] == 'Κορίνθου'}
    assert len(street) > 10 and all(lines[i][0] >= 4.99 for i in street) and len({lines[i][1] for i in street}) == 1 and max(w for i, (w, _) in lines.items() if i not in street) < 4
    assert not {lines[i][1] for i in street} & {colour for i, (_, colour) in lines.items() if i not in street} and not page.problems

def test_the_address_names_a_street_that_was_looked_up_and_never_one_found_by_location(visit):
    page = ready(visit(locale='el-GR', town='athens')); page.fill('#town', 'Καποδιστρίου Λαμία'); page.locator('#town-list li[data-in=lamia]').first.click()
    page.wait_for_function("location.hash.startsWith('#lamia/')"); page.locator('#cant').wait_for(state='attached')      # this button comes by itself, a moment after the card
    address, card, whole = page.url, details(page), page.inner_text('#named')
    page.goto('about:blank'); page.goto(address); page.wait_for_function("document.querySelector('#card h3')?.textContent === 'Καποδιστρίου'"); page.locator('#cant').wait_for(state='attached')
    assert details(page).replace(page.inner_text('#card .top + p'), '', 1).split() == card.replace(whole, '').split() and page.url == address      # a link is about one stretch, and leaves out what holds for the whole street
    stand(page, middle(next(p for p in rows('chania') if p['street_name'] and p['best_evidence'] == 'survey'))); page.click('#near-go'); page.locator('#near-note').wait_for()
    assert page.get_attribute('#town', 'data-town') == 'chania' and page.url == page.site and not page.problems

@pytest.mark.parametrize('typed, street, town', [
    ('Γρηγορίου Λαμπράκη', 'Λαμπράκη Γρηγ.', 'heraklion'), ('grigoriou lampraki', 'Λαμπράκη Γρηγ.', 'heraklion'),      # the data has the short form
    ('Σπύρου Λούη', 'ΛΟΥΗ ΣΠ.', 'larissa'), ('Αλεξάνδρου Παπαναστασίου', 'ΠΑΠΑΝΑΣΤΑΣΙΟΥ ΑΛ.', 'larissa'),      # and Alexandroupoli is not meant
    ('Λ. Αλεξάνδρας', 'Αλεξάνδρας', 'athens'), ('Λ. Κατσώνη', 'Λάμπρου Κατσώνη', 'athens')])
def test_a_short_name_and_the_whole_one_find_each_other(visit, typed, street, town):
    page = ready(visit(town=town)); assert look(page, typed)[0][:2] == [street, town] and not page.problems

@pytest.mark.parametrize('typed, street, town', [('αγ δημητριου', 'Αγίου Δημητρίου', 'thessaloniki'), ('Ag. Dimitriou', 'Αγίου Δημητρίου', 'thessaloniki'),
    ('Εθν. Αντιστάσεως', 'Εθνικής Αντιστάσεως', 'heraklion')])
def test_a_short_name_puts_the_street_most_people_mean_first(visit, typed, street, town):
    page = ready(visit(town='')); assert look(page, typed)[0][:2] == [street, town] and not page.problems

def test_a_letter_with_a_full_stop_is_not_every_street(visit):
    page = ready(visit(town=''))
    assert {t for _, t, _ in look(page, 'Παπαναστασίου Πάτρα')} == {'patras'}      # Patras is not the Π. of a street in another town
    got = look(page, 'Πάροδος Γούναρη'); assert got and all('Γούναρη' in s for s, _, _ in got), got

def test_a_letter_typed_does_not_write_a_list_for_every_school(visit):
    """Counts the lists that are put together for one letter. One for each school and health service would be over 3,000, and made typing on a slow phone 20 to 45% slower."""
    LISTS = 1000
    page = ready(visit()); page.fill('#town', 'ερ'); page.locator('#town-list li[data-street]').first.wait_for()
    made = page.evaluate("""all => { const own = Array.prototype.flatMap, box = document.getElementById('town'); let n = 0;
        try { Array.prototype.flatMap = function (...a) { n++; return own.apply(this, a); }; return all.map(typed => { n = 0; box.value = typed; box.dispatchEvent(new Event('input')); return n; }); }
        finally { Array.prototype.flatMap = own; } }""", ['ermou athens', 'καλαμάτα', 'σχολείο'])
    assert page.locator('#town-list li').count() and max(made) <= LISTS, made

def test_the_keyboard_stays_on_the_button_when_no_street_is_found(visit):
    page = ready(visit()); page.focus('#near-go'); page.keyboard.press('Enter'); said = "t => document.getElementById('near-msg').textContent.includes(t) && document.getElementById('near-go').ariaDisabled === 'false'"
    page.wait_for_function(said, arg=TEXT['near.refused']['en']); assert page.evaluate('document.activeElement.id') == 'near-go'
    stand(page, (40.301, 21.789)); page.keyboard.press('Enter'); page.wait_for_function(said, arg='150'); assert page.evaluate('document.activeElement.id') == 'near-go' and not page.problems

def test_a_letter_of_a_name_that_was_not_found_can_be_corrected(visit):
    """A press on it marked the whole name, and the next key deleted it."""
    page = ready(visit(town='lamia'), False); page.click('#town'); page.keyboard.type('qqqqqqqqqq'); page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['town.none']['en'])
    at = page.locator('#town').bounding_box(); page.mouse.click(at['x'] + 50, at['y'] + at['height'] / 2); a, b = page.evaluate("[document.getElementById('town').selectionStart, document.getElementById('town').selectionEnd]"); assert 0 < a == b < 10
    page.keyboard.press('Backspace'); assert page.input_value('#town') == 'q' * 9 and page.locator('#town-list').is_hidden()
    page.evaluate('document.activeElement.blur()'); page.click('#town'); page.locator('#town-list li').first.wait_for(); page.keyboard.type('Ermou'); assert page.input_value('#town') == 'Ermou' and not page.problems      # the name of the town is still replaced

def test_the_list_of_streets_is_made_in_slices(visit):
    """Making it takes 0.7 s on a slow phone. In one piece it held up whoever typed meanwhile, in the search box or in the walking routes. A clock that goes on 1 ms each time it is read stands for the slow phone."""
    page = ready(visit()); page.add_script_tag(url=page.site + 'find.js')
    got = page.evaluate("""async () => {
      let ms = 0; const clock = performance.now, tick = setTimeout, seen = [], get = f => fetch('/' + f).then(r => r.json());
      const all = Find.names({ get, plain: Towns.plain, sound: Towns.sound, words: Towns.words });
      performance.now = () => ++ms; window.setTimeout = (f, ...a) => (seen.push(all.ready()), tick(f, ...a));
      if (self.scheduler) scheduler.yield = undefined;
      try { await all.load(); } finally { performance.now = clock; window.setTimeout = tick; }
      return { pauses: seen.length, early: seen.some(Boolean), ready: all.ready(), first: all.search('Τσιμισκή', '', a => [a]).streets[0].town, spots: all.spots('lamia').length };
    }""")
    assert got['pauses'] > 100 and not got['early'] and got['ready'] and got['first'] == 'thessaloniki' and got['spots'] > 0 and not page.problems
