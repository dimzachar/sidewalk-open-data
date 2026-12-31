"""Finding a school or a health service by typing its name in the search box."""
import json, re
from pathlib import Path
import pytest
import build_health, town_files
from conftest import find
from test_find import look
from test_map import TEXT, english, ready

ROOT = Path(__file__).parent.parent
DATA = json.loads((ROOT / '_site/named-places.json').read_text(encoding='utf8'))
TOWNS = town_files.towns(ROOT / 'data')
places = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li[data-place]')].map(e => [e.dataset.place, e.dataset.in])")

def typed(page, text): look(page, text); return places(page)

def test_every_place_is_in_the_source_and_beside_a_street_of_its_town():
    streets = {f['properties']['id']: f['properties'] for file in {t.get('file', 'segments') for t in TOWNS.values()} for f in json.loads((ROOT / f'data/{file}.geojson').read_text(encoding='utf8'))['features']}
    source = [p for f in (ROOT / 'data/places').glob('*.json') for p in json.loads(f.read_text(encoding='utf8'))['places']] + json.loads((ROOT / 'data/places.json').read_text(encoding='utf8'))
    names = {(p['kind'], p['name']) for p in source}; doctors = {p['name'] for p in source if p.get('osm') in build_health.PRACTICES}
    assert len(DATA['named']) > 800
    for name, kind, at, lon, lat, street, far, *_ in DATA['named']:
        town, *part = DATA['places'][at]; p = streets[street]
        assert all((DATA['kinds'][kind], n) in names for n in [name]) or ', ' in name, name
        assert p['settlement'] == town and 0 <= far <= 100 and (not part or p['district'] == part[0]), name
    assert set(TOWNS) - {t for t, *_ in DATA['places']} <= {'rafina'}, 'OpenStreetMap names a school in every other town'
    assert not doctors & {p[0] for p in DATA['named']} and len({(p[0], p[3], p[4]) for p in DATA['named']}) == len(DATA['named'])

@pytest.mark.parametrize('town', [t for t, m in TOWNS.items() if 'file' in m and 'walk' not in m['views']])
def test_the_places_of_a_town_without_sidewalk_widths_are_for_the_search_alone(town):
    d = json.loads((ROOT / f'data/places/{town}.json').read_text(encoding='utf8')); (s, w), (n, e) = TOWNS[town]['bounds']
    assert re.fullmatch(r'\d{4}-\d\d-\d\d', d['read_on']) and len({o['osm'] for o in d['places']}) == len(d['places']) > 0
    for o in d['places']:
        assert o['kind'] in ('school', 'health') and re.fullmatch(r'(node|way|relation)/\d+', o['osm']) and w - .02 < o['xy'][0] < e + .02 and s - .02 < o['xy'][1] < n + .02, o
    assert 'places' not in TOWNS[town] and not (ROOT / f'_site/{town}-places.json').exists()

@pytest.mark.parametrize('text, place, town', [
    ('Ευαγγελισμός', 'Γενικό Νοσοκομείο Αθηνών "Ευαγγελισμός"', 'athens'), ('evangelismos hospital', 'Γενικό Νοσοκομείο Αθηνών "Ευαγγελισμός"', 'athens'),
    ('74 δημοτικό Αθήνα', '74ο Δημοτικό Σχολείο Αθηνών', 'athens'), ('74th primary school athens', '74ο Δημοτικό Σχολείο Αθηνών', 'athens'),
    ('2ο Δημοτικό Σχολείο Καρδίτσας', '2ο Δημοτικό Σχολείο', 'karditsa'), ('2o dimotiko karditsas', '2ο Δημοτικό Σχολείο', 'karditsa'),      # "of Karditsa", where the name does not say so
    ('5ο νηπιαγωγείο Άγιος Νικόλαος', '5ο ΝΗΠΙΑΓΩΓΕΙΟ', 'agios-nikolaos'),
    ('venizeleio hospital', 'Βενιζέλειο Νοσοκομείο', 'heraklion'), ('νοσοκομείο ΚΑΤ', 'Γενικό Νοσοκομείο Αττικής "ΚΑΤ"', 'kifisia')])
def test_a_place_is_found_however_it_is_typed(visit, text, place, town):
    page = ready(visit(town='')); assert typed(page, text)[0] == [place, town] and not page.problems

@pytest.mark.parametrize('text, place, town', [
    ('2ο ΓΕΛ Χανίων', '2 γενικό λύκειο Χανίων', 'chania'), ('2ο Γ.Ε.Λ. Χανιά', '2 γενικό λύκειο Χανίων', 'chania'), ('2o gel xanion', '2 γενικό λύκειο Χανίων', 'chania'), ('1ο ΓΕΛ Λάρισα', '1ο Λύκειο Λάρισας', 'larissa'),
    ('5ο ΔΣ Χανίων', '5ο Δημοτικό Σχολείο', 'chania'), ('25ο δημ. σχ. Λάρισας', '25ο Δημοτικό', 'larissa'), ('17ο δημοτικό Λαμίας', '1ο & 17ο Δημοτικά Σχολεία', 'lamia'), ('πέμπτο δημοτικό Χανίων', '5ο Δημοτικό Σχολείο', 'chania'),
    ('1ο Επαγγελματικό Λύκειο Βόλου', '1o ΕΠΑΛ Βόλου', 'volos'), ('1ο ΕΠΑ.Λ. Πάτρας', '1o Επαγγελματικό Λύκειο Πάτρας', 'patras'), ('6th high school Chania', '6ο Γυμνάσιο Χανίων', 'chania'), ('ΓΝ Λάρισας', 'Γενικό Νοσοκομείο Λάρισας', 'larissa'),
    ('Ερυθρός Σταυρός Αθήνα', 'Γενικό Νομαρχιακό Νοσοκομείο Αθηνών Κοργιαλένιο Μπενάκειο Ελληνικού Ερυθρού Σταυρού, Επείγοντα Ερρίκου Ντυνάν', 'athens')])
def test_short_and_other_words_for_a_place_find_it(visit, text, place, town):
    page = ready(visit(town='')); assert [place, town] in typed(page, text) and not page.problems

@pytest.mark.parametrize('text, place, town, said', [('20ο νηπιαγωγείο Καλαμαριάς', '20ο Νηπιαγωγείο Καλαμαριάς', 'kalamaria', 'There is no width data for it.'), ('16ο Δημοτικό Σταυρούπολης', '16ο Δημοτικό Σχολείο Σταυρούπολης', 'stavroupoli', 'Not clear on the base map'),
    ('6ο Δημοτικό Καματερού', '6ο Δημοτικό Καματερού', 'agioi-anargyroi-kamatero', 'Not surveyed or unclear')])
def test_a_school_beside_streets_without_a_known_width_is_found_and_the_card_says_so(visit, text, place, town, said):
    page = ready(visit(town='')); assert typed(page, text)[0] == [place, town]; page.press('#town', 'Enter'); page.locator('#near-note').wait_for()
    assert said in page.inner_text('#card') and not page.problems

@pytest.mark.parametrize('text, place, town, where', [('5ο Δημοτικό Βριλησσίων', '5ο Δημοτικό Σχολείο Βριλησσίων', 'chalandri', 'Vrilissia'), ('4ο ΓΕΛ Σταυρούπολης', '4ο Γενικό Λύκειο Σταυρούπολης', 'kordelio-evosmos', 'Pavlos Melas')])
def test_a_place_of_the_next_municipality_is_shown_as_its_own(visit, text, place, town, where):
    page = ready(visit(town='')); assert typed(page, text)[0] == [place, town]      # the town whose street is nearest
    said = page.locator('#town-list li[data-place]').first.inner_text(); assert where in said and TEXT[f'area.{town}']['en'] not in said and not page.problems

def test_every_place_across_a_boundary_has_its_municipality():
    border = json.loads((ROOT / 'data/places_next_town.json').read_text(encoding='utf8'))['towns']; told = {tuple(DATA['named'][int(i)][3:5]): DATA['towns'][k] for i, k in DATA['next'].items()}
    assert len(told) > 60 and len(border['chalandri']) > 20
    for town, found in border.items():
        at = {p['osm']: tuple(round(v, 5) for v in p['xy']) for p in json.loads((ROOT / f'data/places/{town}.json').read_text(encoding='utf8'))['places']}
        assert set(found) <= set(at), town
        for name, _, i, lon, lat, *_ in DATA['named']:
            here = [found[o] for o, xy in at.items() if o in found and xy == (lon, lat)]
            if here and DATA['places'][i][0] == town: assert told[lon, lat] == [here[0]['en'], here[0]['el']], name

def test_a_general_lyceum_is_not_a_vocational_one(visit):
    page = ready(visit(town='')); got = typed(page, '1ο ΓΕΛ Βόλου'); assert got and ['1o ΕΠΑΛ Βόλου', 'volos'] not in got
    assert look(page, 'Κυ') and typed(page, 'constructor') == [] and not page.problems      # a word that every object of JavaScript has

def test_a_number_must_be_the_same(visit):
    page = ready(visit(town='')); got = typed(page, '7 δημοτικό')
    assert got and all('7' in ''.join(c if c.isdigit() else ' ' for c in name).split() for name, _ in got)

def test_a_street_still_comes_first(visit):
    page = ready(visit(town='')); kinds = lambda: page.evaluate("[...document.querySelectorAll('#town-list li')].map(e => 'place' in e.dataset)")
    look(page, 'Αλεξάνδρα'); first = kinds(); assert not any(first[:4]) and 1 <= sum(first) <= 3
    look(page, 'σχολείο'); assert kinds()[0] and sum(kinds()) == 10 and TEXT['spot.more']['en'].split('{')[0] in page.inner_text('#town-none')
    assert typed(page, 'Τσιμισκή') == []; look(page, 'Ερμού'); assert not any(kinds()[:4]) and not page.problems      # the schools of Ερμούπολη come after the streets

@pytest.mark.parametrize('size', [(360, 780), (1280, 800)])
def test_choosing_a_place_marks_it_and_opens_the_nearest_street(visit, size):
    page = ready(visit(*size, locale='el-GR', town='')); look(page, 'Ευαγγελισμός')
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= size[0]
    page.press('#town', 'Enter'); page.locator('#near-note').wait_for()
    row = next(p for p in DATA['named'] if 'Ευαγγελισμός' in p[0])
    assert 'Ευαγγελισμός' in page.inner_text('#near-note') and 'Ευαγγελισμός' in page.inner_text('.at-place') and page.locator('.you').count() == 1
    assert page.get_attribute('#town', 'data-town') == 'athens' and page.input_value('#part') == DATA['places'][row[2]][1]
    street = next(f['properties']['street_name'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features'] if f['properties']['id'] == row[5])
    assert page.inner_text('#card h3') == street and '#athens-' in page.url
    page.click('#lang'); page.wait_for_function("document.documentElement.lang === 'en'"); assert 'Evangelismos' in page.inner_text('#near-note') and 'Evangelismos' in page.inner_text('.at-place') and page.locator('#near-note').count() == 1
    find(page, 'Ερμού'); assert page.locator('.you').count() == 0 and page.locator('#near-note').count() == 0      # it does not stay beside another street
    assert not page.problems

def test_a_hospital_in_a_town_with_planned_widths_only_says_that_the_width_is_planned(visit):
    page = ready(visit(town='')); look(page, 'Ασκληπιείον Κρήτης'); page.press('#town', 'Enter'); page.locator('#near-note').wait_for()
    assert page.get_attribute('#town', 'data-town') == 'heraklion' and page.locator('.you').count() == 1
    assert 'planned' in page.inner_text('#card').lower() and not page.problems

def test_streets_are_found_when_the_places_do_not_load(visit):
    page = ready(visit(block='named-places.json')); assert look(page, 'Ερμού') and typed(page, 'Ευαγγελισμός') == []

def test_a_place_that_was_found_is_not_counted_as_looked_for_in_vain(visit):
    page = ready(visit(town='')); sent = []; page.on('request', lambda r: sent.append(r.url) if 'api/miss' in r.url else None)
    assert typed(page, 'Ευαγγελισμός'); page.wait_for_timeout(2500); page.locator('#ttl').click(); assert sent == []

SIDES = [('named-places.json', 'Ευαγγελισμός', '[data-place*="Ευαγγελισμός"]'), ('neighbourhoods.json', 'Κυψέλη', '[data-area="Κυψέλη"]'), ('missing-towns.json', 'Σκιάθος', '[data-missing]')]

@pytest.mark.parametrize('file, typed, row', SIDES)
def test_names_that_did_not_come_are_asked_for_again(visit, file, typed, row):
    """A connection that broke once left the search without them, and it said that no such school is on the map until the page was opened again."""
    page = ready(visit(town='')); broken = lambda r: r.abort(); page.route(f'**/{file}', broken); look(page, 'Ερμού'); page.fill('#town', 'Qwrtzp')
    page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['street.some_missing']['en']); assert page.locator(f'#town-list {row}').count() == 0
    page.unroute(f'**/{file}', broken); page.fill('#town', typed); page.locator(f'#town-list {row}').first.wait_for()
    page.fill('#town', 'Qwrtzp'); page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['town.none']['en']); assert not page.problems

def test_what_did_not_come_is_not_counted_as_looked_for_in_vain(visit):
    page = ready(visit(town='', block='named-places.json')); page.clock.install(); sent = []; page.on('request', lambda r: sent.append(r.url) if 'api/miss' in r.url else None)
    look(page, 'Ερμού'); page.fill('#town', 'Qwrtzp'); page.wait_for_function("t => document.getElementById('town-none').textContent === t", arg=TEXT['street.some_missing']['en']); page.clock.run_for(5000); page.evaluate("document.getElementById('town').blur()")
    page.evaluate('() => fetch("greece.json")'); assert not sent and not page.problems

def test_the_box_of_two_homes_asks_again_too(visit):
    page = visit(town=''); broken = lambda r: r.abort(); page.route('**/neighbourhoods.json', broken); page.goto(page.site + 'homes'); box = page.locator('.tool input[role=combobox]').first; box.fill('Qwrtzp'); said = page.locator('.msg', has_text=TEXT['homes.not_loaded']['en']); said.wait_for()
    page.unroute('**/neighbourhoods.json', broken); box.fill('Κυψέλη'); page.locator('[role=option]', has_text=TEXT['homes.hood']['en']).first.wait_for(); assert not page.problems
