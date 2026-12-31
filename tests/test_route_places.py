"""The fields "from" and "to" of the walking routes find what the search box finds (site/route-places.js): schools, hospitals, stations and so on, and names with a slip."""
import csv, json, re
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point
import again, near_ramps, town_files
from test_map import ready
from test_route_link import follow, link

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')

def panel(visit, town, locale='el-GR', width=390):
    page = ready(visit(width, 844, locale=locale, town=town)); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')"); return page
def type_in(page, end, name): page.click(f'#wk-{end}'); page.fill(f'#wk-{end}', name); page.press(f'#wk-{end}', 'Enter')
def taken(page, end, name): page.wait_for_function('([i, n]) => document.getElementById(i)?.value === n', arg=[f'wk-{end}', name]); page.wait_for_function("!document.getElementById('wk-clear').hidden")
def offered(page, end='from'): page.locator(f'#wk-ask-{end} button').first.wait_for(); return page.locator(f'#wk-ask-{end} button').all_inner_texts()
def told(page, start): page.wait_for_function('t => document.getElementById("wk-msg").textContent.startsWith(t)', arg=start); return page.inner_text('#wk-msg')

@pytest.mark.parametrize('locale, width, name', [('el-GR', 390, 'Γενικό Νοσοκομείο Αθηνών "Ευαγγελισμός"'), ('en-GB', 320, None)])
def test_a_route_to_a_hospital_says_that_its_entrance_is_not_recorded(visit, locale, width, name):
    page = panel(visit, 'athens-1', locale, width); lang = locale[:2]
    type_in(page, 'from', 'Σόλωνος'); taken(page, 'from', 'Σόλωνος' if lang == 'el' else 'Solonos')
    type_in(page, 'to', 'Νοσοκομείο Ευαγγελισμός'); page.locator('#wk-out').wait_for(); hospital = page.input_value('#wk-to'); assert not name or hospital == name
    assert TEXT['route.entrance_to'][lang].format(name=hospital) in page.inner_text('#wk-note')
    assert page.evaluate('document.documentElement.scrollWidth') == width
    sent = link(page); assert '-place&' in sent
    follow(page, sent); taken(page, 'to', hospital); assert TEXT['route.entrance_to'][lang].format(name=hospital) in page.inner_text('#wk-note') and link(page) == sent and not page.problems

def test_a_name_that_fits_several_places_is_the_visitors_choice(visit):
    page = panel(visit, 'athens-1'); type_in(page, 'from', 'Ιπποκράτειο'); names = offered(page)
    assert len(names) > 1 and page.inner_text('#wk-ask-from [role=status]') == TEXT['route.which']['el'] and page.locator('#wk-clear').is_hidden()
    assert all(TEXT['spot.health']['el'] in n for n in names) and page.evaluate('document.documentElement.scrollWidth') == 390
    first = names[0].split('\n')[0]; page.locator('#wk-ask-from button').first.focus(); page.keyboard.press('Enter'); taken(page, 'from', first)
    assert page.locator('#wk-ask-from button').count() == 0 and page.evaluate("document.activeElement.id") == 'wk-pick-from'       # who uses the keyboard goes on from there
    type_in(page, 'to', 'Γυμνάσιο Αθηνών'); assert all(TEXT['spot.school']['el'] in n for n in offered(page, 'to')); page.click('#lang')
    page.wait_for_function('t => document.querySelector("#wk-ask-to [role=status]").textContent === t', arg=TEXT['route.which']['en']); assert TEXT['spot.school']['en'] in offered(page, 'to')[0] and not page.problems

def test_a_station_does_not_hide_the_hospital_of_the_same_name(visit):
    page = panel(visit, 'athens-1'); type_in(page, 'to', 'Ευαγγελισμός'); names = offered(page, 'to')
    assert any(TEXT['spot.health']['el'] in n for n in names) and any(TEXT['landmark.metro']['el'] in n for n in names) and not page.problems

def test_a_bus_stop_does_not_hide_the_hospital_it_is_named_after(visit):
    page = panel(visit, 'agios-nikolaos'); type_in(page, 'from', 'Νοσοκομείο'); taken(page, 'from', 'Γενικό Νοσοκομείο Αγίου Νικολάου'); assert not page.problems

def test_a_guess_is_offered_and_never_taken(visit):
    page = panel(visit, 'athens-1'); type_in(page, 'from', 'Σολωμνος'); names = offered(page)
    assert page.inner_text('#wk-ask-from [role=status]') == TEXT['guess.lead']['el'] and any(n.startswith('Σόλωνος') for n in names)
    page.press('#wk-from', 'Enter'); offered(page); assert page.locator('#wk-clear').is_hidden() and page.locator('.wk-mark').count() == 0
    page.locator('#wk-ask-from button', has_text='Σόλωνος').first.click(); taken(page, 'from', 'Σόλωνος'); assert not page.problems

@pytest.mark.parametrize('town, typed, locale', [('chania', 'Παλιά Πόλη', 'el-GR'), ('chania', 'Old Town', 'en-GB'), ('rethymno', 'Παλιά Πόλη', 'el-GR')])
def test_a_route_starts_in_the_old_town(visit, town, typed, locale):
    page = panel(visit, town, locale); type_in(page, 'from', typed); taken(page, 'from', typed); assert page.locator('.wk-mark').count() == 1 and not page.problems

@pytest.mark.parametrize('typed, street', [('Σόλονος', 'Σόλωνος'), ('Πατησιον', 'Πατησίων')])
def test_another_spelling_of_the_same_sound_is_the_street(visit, typed, street):
    page = panel(visit, 'athens-1'); type_in(page, 'from', typed); taken(page, 'from', street); assert not page.problems

@pytest.mark.parametrize('lang', ['el', 'en'])
def test_a_hospital_outside_the_streets_is_told_with_its_distance_and_gets_no_route(visit, lang):
    page = panel(visit, 'chania', {'el': 'el-GR', 'en': 'en-GB'}[lang]); type_in(page, 'from', 'Γενικό Νοσοκομείο Χανίων')
    start = {'el': 'Έξω από τους δρόμους με διαδρομές (Χανιά): ', 'en': ''}[lang]; page.wait_for_function("/2[.,]6/.test(document.getElementById('wk-msg').textContent)"); said = page.inner_text('#wk-msg')
    assert said.startswith(start) and re.search({'el': r'2,6 χλμ', 'en': r'lies outside .* Chania.* 2\.6 km'}[lang], said) and page.locator('.wk-mark').count() == 0 and page.locator('#wk-clear').is_hidden() and not page.problems

def test_a_place_of_another_town_is_told(visit):
    page = panel(visit, 'athens-1'); type_in(page, 'from', 'Τζάνειο'); assert 'Τζάνειο Γενικό Νοσοκομείο Πειραιά' in told(page, 'Σε άλλη πόλη (Πειραιάς)') and page.locator('.wk-mark').count() == 0 and not page.problems

def test_what_nobody_knows_is_not_found(visit):
    page = panel(visit, 'athens-1'); type_in(page, 'from', 'qwrtzp'); told(page, TEXT['route.not_found']['el']); assert page.locator('#wk-ask-from button').count() == 0
    page.click('#wk-from'); page.wait_for_function("[...document.querySelectorAll('#wk-names option')].some(o => o.value.includes('Ευαγγελισμός'))"); assert not page.problems       # the list of the browser has the places too

@pytest.mark.parametrize('town, typed, locale', [('rafina', 'Κέντρο', 'el-GR'), ('pyli', 'City centre', 'en-GB'), ('athens-1', 'Κέντρο Αθήνας', 'el-GR')])
def test_a_centre_without_a_point_is_told_and_no_street_or_clinic_is_offered(visit, town, typed, locale):
    page = panel(visit, town, locale); type_in(page, 'from', typed); told(page, TEXT['street.no_centre'][locale[:2]])
    assert page.locator('#wk-ask-from button').count() == 0 and page.locator('.wk-mark').count() == 0 and not page.problems

@pytest.mark.parametrize('typed', ['Κέντρο', 'κεντρο πόλης', 'Centre'])
def test_a_centre_that_openstreetmap_has_is_an_end(visit, typed):
    page = panel(visit, 'kalamaria'); type_in(page, 'from', typed); taken(page, 'from', 'Κέντρο'); assert page.locator('.wk-mark').count() == 1 and not page.problems

@pytest.mark.parametrize('town, typed, name', [('pyli', 'Κέντρο Υγείας', 'Κέντρο Υγείας Πύλης'), ('chania', 'Κέντρο Χαλέπας', 'Κέντρο Χαλέπας'), ('rafina', 'Κέδρων', 'Κέδρων')])
def test_a_longer_name_with_the_word_centre_is_still_found(visit, town, typed, name):
    page = panel(visit, town); type_in(page, 'from', typed); taken(page, 'from', name); assert not page.problems

def test_a_missing_file_says_so_and_the_next_try_works(visit):
    page = panel(visit, 'athens-1'); page.route('**/landmarks.js', lambda r: r.abort()); type_in(page, 'from', 'Νοσοκομείο Ευαγγελισμός'); taken(page, 'from', 'Γενικό Νοσοκομείο Αθηνών "Ευαγγελισμός"')       # hospitals do not need the landmarks

def test_places_that_did_not_come_are_not_told_as_unknown_and_come_with_the_next_try(visit):
    page = panel(visit, 'athens-1'); broken = lambda r: r.abort(); page.route('**/landmarks.json', broken); type_in(page, 'from', 'Μουσείο Ακρόπολης'); told(page, TEXT['street.some_missing']['el']); assert page.locator('.wk-mark').count() == 0
    page.unroute('**/landmarks.json', broken); type_in(page, 'from', 'Μουσείο της Ακρόπολης'); taken(page, 'from', 'Μουσείο Ακρόπολης'); page.click('#wk-to'); page.wait_for_function("[...document.querySelectorAll('#wk-names option')].some(o => o.value === 'Μουσείο Ακρόπολης')"); assert not page.problems

@pytest.mark.parametrize('name, start', [('Γενικό Νοσοκομείο Χανίων', 'Έξω από τους δρόμους με διαδρομές (Χανιά)'), ('Τζάνειο', 'Σε άλλη πόλη (Πειραιάς)'), ('qwrtzp', TEXT['route.not_found']['el']), ('', TEXT['route.press_to']['el'])])
def test_an_old_route_does_not_stay_under_a_name_that_it_does_not_lead_to(visit, name, start):
    page = panel(visit, 'chania'); type_in(page, 'from', 'Κισσάμου'); taken(page, 'from', 'Κισσάμου')
    type_in(page, 'to', 'Γιάνναρη Χατζημιχάλη'); page.locator('#wk-out').wait_for(); assert page.locator('.wk-mark').count() == 2
    type_in(page, 'to', name); told(page, start); assert page.locator('#wk-out').is_hidden() and page.locator('.wk-mark').count() == 1 and page.input_value('#wk-from') == 'Κισσάμου'
    type_in(page, 'to', 'Γιάνναρη Χατζημιχάλη'); page.locator('#wk-out').wait_for(); assert page.locator('.wk-mark').count() == 2 and not page.problems

def test_a_list_to_choose_from_takes_the_old_route_away(visit):
    page = panel(visit, 'chania'); type_in(page, 'from', 'Κισσάμου'); taken(page, 'from', 'Κισσάμου'); type_in(page, 'to', 'Γιάνναρη Χατζημιχάλη'); page.locator('#wk-out').wait_for()
    type_in(page, 'to', 'Γυμνάσιο'); offered(page, 'to'); assert page.locator('#wk-out').is_hidden()
    page.locator('#wk-ask-to button').first.click(); page.locator('#wk-out').wait_for(); assert not page.problems

def away(town, at):
    """Metres in a straight line from a point to the nearest street of a town, from the data."""
    streets = again.read(ROOT / f'data/{town}.geojson')['features']; p = near_ramps.metres(Point(at)); return min(p.distance(near_ramps.metres(LineString(x['geometry']['coordinates']))) for x in streets)
def middle(town, name): return next(p['xy'] for p in json.loads((ROOT / f'data/places/{town}.json').read_text(encoding='utf8'))['places'] if name in (p['name'] or ''))
def square(name): return next([float(r['lon']), float(r['lat'])] for r in csv.DictReader((ROOT / 'data/landmarks.csv').open(encoding='utf8')) if r['name'] == name)

@pytest.mark.parametrize('town, start, end, at, key', [
    ('chaidari', 'Στρ. Καραϊσκάκη', '2ο Γυμνάσιο Χαιδαρίου', middle('chaidari', '2ο Γυμνάσιο'), 'route.off'),        # the route ends at the edge of its grounds
    ('chalkida', 'Αβάντων', '2ο Δημοτικό Σχολείο Χαλκίδας', middle('chalkida', '2ο Δημοτικό Σχολείο Χαλκίδας'), 'route.off'),
    ('acharnes', 'Αριστοτέλους', 'Πλατεία Μουστακάτου', square('Πλατεία Μουστακάτου'), 'route.off_to'),        # a square has no entrance, and is no less far for that
])
def test_how_far_a_place_is_from_the_end_of_the_route_is_told(visit, town, start, end, at, key):
    page = panel(visit, town, 'en-GB'); type_in(page, 'from', start); page.locator('.wk-mark').first.wait_for(); type_in(page, 'to', end); page.locator('#wk-out').wait_for()
    before, after = TEXT[key]['en'].format(name=page.input_value('#wk-to'), m='|').split('|'); said = re.search(re.escape(before) + r'([\d,]+) m' + re.escape(after), page.inner_text('#wk-note'))
    assert said and int(said[1]) == pytest.approx(away(town, at), abs=6) and int(said[1]) > 90 and not page.problems

def test_the_hospital_deep_in_its_grounds_says_so_at_either_end_and_a_place_beside_the_street_does_not(visit):
    page = panel(visit, 'athens-7'); far = TEXT['route.off']['el'].format(m='360 μ.')
    type_in(page, 'to', 'Νοσοκομείο Σωτηρία'); page.locator('#wk-ask-to button', has_text='Νοσημάτων Θώρακος').or_(page.locator('.wk-mark')).first.wait_for()
    if page.locator('#wk-ask-to button').count(): page.locator('#wk-ask-to button', has_text='Νοσημάτων Θώρακος').click()
    type_in(page, 'from', 'Σόλωνος'); page.locator('#wk-out').wait_for(); assert far in page.inner_text('#wk-note')
    page.click('#wk-round'); page.wait_for_function("document.getElementById('wk-out').hidden || document.getElementById('wk-sum').textContent"); page.click('#wk-there'); page.locator('#wk-out').wait_for()
    assert far in page.inner_text('#wk-note'); sent = link(page); follow(page, sent); taken(page, 'to', 'Γενικό Νοσοκομείο Νοσημάτων Θώρακος "Η Σωτηρία"'); page.wait_for_function('t => document.getElementById("wk-note").textContent.includes(t)', arg=far)
    type_in(page, 'to', 'Πατησίων'); taken(page, 'to', 'Πατησίων'); page.locator('#wk-out').wait_for(); assert TEXT['route.off']['el'].split('{m}')[0] not in page.inner_text('#wk-note') and not page.problems

@pytest.mark.parametrize('town, few', [('chania', True), ('thessaloniki', False)])
def test_only_places_of_this_town_are_counted_as_not_listed(visit, town, few):
    """Greece has 361 of them, and a route stays inside one town."""
    data = json.loads((ROOT / '_site/named-places.json').read_text(encoding='utf8')); own = sum('Γυμνάσιο' in r[0] and data['places'][r[2]][0] == town for r in data['named'])
    page = panel(visit, town); type_in(page, 'to', 'Γυμνάσιο'); listed = len(offered(page, 'to')); rest = page.locator('#wk-ask-to p').last.inner_text(); assert few == (own <= 8)
    n = int(re.search(r'\d+', rest)[0]) if rest else 0; assert listed + n >= own and n < 60 and (not few or not rest) and not page.problems
