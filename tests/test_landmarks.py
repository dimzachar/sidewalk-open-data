"""Museums, stations, harbours and other well-known places in the search box: by name and by what they are, and the map moves there."""
import csv, json
from pathlib import Path
import pytest
from test_find import look, streets
from test_map import TEXT, english, ready
from test_towns import TOWNS

ROOT = Path(__file__).parent.parent
FILE = json.loads((ROOT / '_site/landmarks.json').read_text(encoding='utf8'))
PLACES = [dict(name=n, en=en, kind=FILE['kinds'][k], town=FILE['places'][i][0], at=(lat, lon), far=(more + [0] * 4)[3]) for n, en, k, i, lon, lat, *more in FILE['named']]
shown = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li')].map(e => e.dataset.kind ? [e.dataset.landmark, e.dataset.kind, e.dataset.in] : null)")

def test_the_places_come_from_openstreetmap_and_know_their_town():
    source = {r['name'] for r in csv.DictReader((ROOT / 'data/landmarks.csv').open(encoding='utf8')) if r['osm'][0] in 'nwr' and r['osm'][1:].isdigit()}
    assert len(PLACES) > 1000 and {p['name'] for p in PLACES} <= source and {p['town'] for p in PLACES} <= set(TOWNS)
    assert len({(p['name'], p['kind'], p['at']) for p in PLACES}) == len(PLACES) and all(f'landmark.{k}' in TEXT for k in FILE['kinds'])
    assert all(250 < p['far'] <= 1100 for p in PLACES if p['far']) and not [p for p in PLACES if p['far'] and p['kind'] in ('park', 'square')]
    assert {p['town'] for p in PLACES if p['kind'] == 'harbour' and 'Λιμένας Πειραιά' in p['name']} == {'piraeus'}      # and not the next town, whose streets are nearer

def test_a_station_or_harbour_named_after_its_town_is_not_left_out():
    """Περιστέρι, Αιγάλεω, Μαρούσι and four more metro stations, and the ferry ports of Heraklion and Rhodes, were taken for another entrance of a neighbour up to 2 km away."""
    of = lambda kind: {(p['name'], p['town']) for p in PLACES if p['kind'] == kind}
    assert of('metro') >= {('Περιστέρι', 'peristeri'), ('Αιγάλεω', 'egaleo'), ('Μαρούσι', 'maroussi'), ('Χαλάνδρι', 'chalandri'), ('Ηλιούπολη', 'ilioupoli'), ('Καλαμαριά', 'kalamaria'), ('Πειραιάς', 'piraeus')}
    assert of('harbour') >= {('Ηράκλειο', 'heraklion'), ('Ρόδος', 'rhodes')} and len([p for p in PLACES if p['name'] == 'Ραφήνα']) == 0      # one of ten jetties there

def test_what_is_closed_or_never_built_is_not_offered():
    from fetch_landmarks import ENGLISH, GONE, KIND
    rows = {r['osm']: r for r in csv.DictReader((ROOT / 'data/landmarks.csv').open(encoding='utf8'))}
    assert not set(GONE) & set(rows) and all(rows[i]['kind'] == k for i, k in KIND.items()) and all(rows[i]['name_en'] == n for i, n in ENGLISH.items())
    assert {p['town'] for p in PLACES if p['kind'] == 'old_train'} == {'argos', 'tripoli', 'kalamata'}

FOUND = {('Μουσείο Ακρόπολης', 'museum', 'athens'): ['Μουσείο Ακρόπολης', 'mouseio akropolis', 'Acropolis museum'], ('Πεδίον Άρεως', 'park', 'athens'): ['Πεδίον του Άρεως', 'pedion areos'],
    ('Λευκός Πύργος', 'sight', 'thessaloniki'): ['Λευκός Πύργος', 'lefkos pirgos', 'White Tower'], ('Επιβατικός Λιμένας Πειραιά', 'harbour', 'piraeus'): ['Λιμάνι Πειραιά', 'limani peiraia'],
    ('Αριστοτέλειο Πανεπιστήμιο Θεσσαλονίκης', 'university', 'thessaloniki'): ['ΑΠΘ', 'apth', 'Aristotle University'], ('Κεραμεικός', 'metro', 'athens'): ['Μετρό Κεραμεικός', 'metro keramikos', 'Keramikos station'],
    ('ΚΤΕΛ - Σταθμός Υπεραστικών Λεωφορείων Νομού Χανίων', 'bus', 'chania'): ['ΚΤΕΛ Χανιά', 'ktel xania', 'Chania bus station'], ('Δημαρχείο Χανίων', 'town_hall', 'chania'): ['Δημαρχείο Χανιά', 'dimarxeio xania', 'Chania town hall'],
    ('Περιστέρι', 'metro', 'peristeri'): ['Μετρό Περιστέρι', 'metro peristeri', 'Peristeri station'],
    ('Δημαρχείο Αθηνών', 'town_hall', 'athens'): ['Δημαρχείο Αθήνας', 'dimarxeio athinas', 'Athens town hall']}

def test_a_place_is_first_in_greek_in_latin_letters_and_in_english(visit):
    page = ready(visit(town=''))
    for place, typed in FOUND.items():
        for t in typed: look(page, t); assert shown(page)[0] == list(place), t
    for t in ('Στάδιο Καραϊσκάκη', 'stadio karaiskaki', 'Karaiskakis stadium'): look(page, t); assert shown(page)[0][:2] == ['Γήπεδο Γεώργιος Καραϊσκάκης', 'stadium'], t
    for t in ('Λιμάνι Ηρακλείου', 'limani irakleiou'): look(page, t); assert ['Ηράκλειο', 'harbour', 'heraklion'] in shown(page)[:2], t      # the ferries, beside the Venetian harbour
    for t in ('σταθμός Τρίπολης', 'Tripoli station'): look(page, t); assert TEXT['landmark.old_train']['en'] in page.inner_text('#town-list'), t
    for t in ('Παραλία Ραφήνα', 'paralia rafina'): look(page, t); assert shown(page)[0][1:] == ['beach', 'rafina'], t
    for t in ('Rafina beach', 'Piraeus port'): look(page, t); assert shown(page)[0] is None and shown(page)[1], t      # the town itself, and then its beach
    for t in ('Ψυρρή', 'psiri'): look(page, t); assert page.locator('#town-list li').first.get_attribute('data-area') == 'Ψυρρή', t      # a neighbourhood
    assert not page.problems

def test_streets_and_towns_keep_their_place(visit):
    page = ready(visit(town=''))
    for t in ('Ερμού', 'Αριστοτέλους', 'Κοραή', 'Πανεπιστημίου'): look(page, t); assert page.locator('#town-list li').first.get_attribute('data-street') and any(shown(page)) <= (len(streets(page)) >= 1), t
    look(page, 'Ακροπόλεως'); rows = shown(page); assert page.locator('#town-list li').first.get_attribute('data-street') and rows.index(next((r for r in rows if r), rows[-1])) >= 1
    look(page, 'Βόλος'); assert not any(shown(page)) and page.locator('#town-list li').first.get_attribute('data-town') == 'volos'      # its station and harbour only when they are asked for
    look(page, 'σταθμός Βόλος'); assert ['train', 'volos'] in [r[1:] for r in shown(page) if r] and not page.problems

@pytest.mark.parametrize('locale, size, label, kind', [('el-GR', (360, 780), 'Μουσείο Ακρόπολης', 'Μουσείο, Αθήνα'), ('en-GB', (1280, 800), 'Acropolis Museum', 'Museum, Athens')])
def test_the_map_moves_there_and_the_address_opens_it_again(visit, locale, size, label, kind):
    page = ready(visit(*size, locale=locale, town='')); look(page, 'Μουσείο Ακρόπολης'); assert kind in page.locator('#town-list li').first.inner_text() and (locale == 'en-GB' or not english(page))
    page.press('#town', 'Enter'); page.locator('.at-place').wait_for(); address = page.url
    assert page.inner_text('.at-place') == label and '#athens-1/place/37.968' in address and page.locator('#card h3').count() == 0 and page.evaluate('document.documentElement.scrollWidth') <= size[0]
    share = page.locator('#feature-area-share-area'); share.locator('summary').first.click(); page.locator('#area-link').wait_for()
    assert page.input_value('#area-link') == address and TEXT['share-area.link_place'][locale[:2]] in share.inner_text() and share.locator('img').count() == 0      # a museum has no picture of its own
    other = visit(town=address.split('#')[1]); other.locator('.at-place').wait_for()
    assert other.inner_text('.at-place') == 'Acropolis Museum' and other.url == address and not page.problems and not other.problems

def test_a_place_beside_the_mapped_streets_says_how_far_they_are(visit):
    page = ready(visit(town='')); look(page, 'Στάδιο Καραϊσκάκη'); assert 'The nearest street on this map is' in page.locator('#town-list li').first.inner_text()
    page.press('#town', 'Enter'); page.locator('.at-place').wait_for(); seen, name = page.locator('#map').bounding_box(), page.locator('.at-place').bounding_box()
    assert page.inner_text('.at-place') == 'Karaiskakis Stadium' and abs(seen['x'] + seen['width'] / 2 - name['x'] - name['width'] / 2) < 12 and not page.problems

def test_an_address_far_from_every_place_opens_the_town_and_says_so(visit):
    page = visit(town='athens-2/place/37.5,23.1'); page.wait_for_function("t => document.getElementById('msg').textContent == t", arg=TEXT['hood.gone']['en']); assert page.locator('.at-place').count() == 0 and not page.problems

def test_the_first_answer_does_not_wait_for_the_places(visit):
    """The list of places is held back. The streets are there without it, and a chosen row stays chosen when it comes."""
    page = ready(visit(town='')); held = []; page.route('**/landmarks.json*', lambda r: held.append(r))
    page.click('#town'); page.keyboard.type('Ακρόπολη'); page.locator('#town-list li[data-area]').first.wait_for(); page.wait_for_function("performance.getEntriesByType('resource').some(e => e.name.includes('landmarks.js'))")
    assert not any(shown(page)); held[0].continue_(); page.locator('#town-list li[data-kind]').first.wait_for(); assert not page.problems

def test_the_search_works_when_the_places_do_not_load(visit):
    page = ready(visit(town='', block='landmarks.json')); assert any(s == 'Ερμού' for s, _, _ in look(page, 'Ερμού'))
    look(page, 'Qwrtzp'); assert page.inner_text('#town-none') == TEXT['street.some_missing']['en'] and not any(shown(page))      # not that there is no such place

@pytest.mark.parametrize('typed', ['Μουσείο Ακρόπολης', 'metro keramikos', 'λιμάνι', 'παρκο'])
def test_a_letter_typed_does_not_go_through_every_place(visit, typed):
    """Counts how often two words are compared, as in test_speed.py. Every word of every place with each word typed would be several times over it."""
    page = ready(visit(town='')); look(page, 'μουσείο'); page.locator('#town-list li[data-kind]').first.wait_for()
    n = page.evaluate("""typed => { const own = String.prototype.startsWith, box = document.getElementById('town'); let n = 0;
        String.prototype.startsWith = function (...a) { n++; return own.apply(this, a); };
        box.value = typed; box.dispatchEvent(new Event('input')); String.prototype.startsWith = own; return n; }""", typed)
    assert any(shown(page)) and n <= 120_000, n
