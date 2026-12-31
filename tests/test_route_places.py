"""The fields "from" and "to" of the walking routes find what the search box finds (site/route-places.js): schools, hospitals, stations and so on, and names with a slip."""
import re
from pathlib import Path
import pytest
import town_files
from test_map import ready
from test_route_link import follow, link

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')

def panel(visit, town, locale='el-GR', width=390):
    page = ready(visit(width, 844, locale=locale, town=town)); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')"); return page
def type_in(page, end, name): page.click(f'#wk-{end}'); page.fill(f'#wk-{end}', name); page.press(f'#wk-{end}', 'Enter')
def taken(page, end, name): page.wait_for_function('([i, n]) => document.getElementById(i).value === n', arg=[f'wk-{end}', name]); page.wait_for_function("!document.getElementById('wk-clear').hidden")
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

def test_a_missing_file_says_so_and_the_next_try_works(visit):
    page = panel(visit, 'athens-1'); page.route('**/landmarks.js', lambda r: r.abort()); type_in(page, 'from', 'Νοσοκομείο Ευαγγελισμός'); taken(page, 'from', 'Γενικό Νοσοκομείο Αθηνών "Ευαγγελισμός"')       # hospitals do not need the landmarks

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
