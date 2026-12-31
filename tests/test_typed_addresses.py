"""Addresses the way people write them: a town with its region behind it, a street with its neighbourhood, and short words such as "Ave" and "Θεσ/νίκη"."""
import json
from pathlib import Path
import pytest
import ask_places as A, regions, town_files
from test_find import look
from test_map import TEXT, ready
from test_reach import BOX, opened
from test_route_places import panel, taken, type_in

ROOT = Path(__file__).parent.parent
TOWNS = json.loads((ROOT / '_site/all-towns.json').read_text(encoding='utf8'))['towns']
first = lambda page: page.locator('#town-list li').first
towns = lambda page: page.evaluate("[...document.querySelectorAll('#town-list li[data-town]:not([data-street])')].map(e => e.dataset.town)")

def test_every_town_has_a_region_and_the_page_gets_it():
    files = town_files.files(ROOT / 'data')
    for town, t in TOWNS.items(): assert len(t['in']) > 2 and t['in'] == regions.of(ROOT / 'data', town, files[town].get('municipality')), f'{town}: put its municipality in UNLISTED of scripts/regions.py'
    assert 'Κρήτη' in TOWNS['heraklion']['in'] and 'Αττική' in TOWNS['irakleio']['in'] and 'Κρήτη' not in TOWNS['irakleio']['in']

def test_a_town_with_its_region_comes_first(visit):
    page = ready(visit(town=''))
    for typed, town in {'Ηράκλειο Κρήτης': 'heraklion', 'Heraklion Crete': 'heraklion', 'Heraklion, Crete, Greece': 'heraklion', 'Χανιά Κρήτης': 'chania', 'Ρέθυμνο Κρήτης': 'rethymno', 'Άγιος Νικόλαος Κρήτης': 'agios-nikolaos', 'Χαλκίδα Εύβοιας': 'chalkida',
                        'Κόρινθος Κορινθίας': 'corinth', 'Πάτρα Αχαΐας': 'patras', 'Patra Achaia': 'patras', 'Ηράκλειο Αττικής': 'irakleio'}.items():
        look(page, typed); assert first(page).get_attribute('data-town') == town and not first(page).get_attribute('data-street'), typed
    look(page, 'Ηράκλειο Κρήτης'); assert towns(page) == ['heraklion'] and page.locator('#town-list li[data-street]').count()      # the streets of that name are still there
    look(page, 'Κρήτης'); assert first(page).get_attribute('data-street') and not page.problems      # a street by itself

def test_a_street_is_found_with_its_neighbourhood_or_region_behind_it(visit):
    page = ready(visit(town=''))
    for typed, street, town in (('Φωκίωνος Νέγρη Κυψέλη', 'Φωκίωνος Νέγρη', 'athens'), ('Ερμού Μοναστηράκι', 'Ερμού', 'athens'), ('Ermou Monastiraki', 'Ερμού', 'athens'), ('Ερμού 5, Μοναστηράκι', 'Ερμού', 'athens'), ('Πατησίων Κυψέλη', 'Πατησίων', 'athens'),
                                ('Ιπποκράτους Εξάρχεια', 'Ιπποκράτους', 'athens'), ('Ιπποκράτους Εξάρχ', 'Ιπποκράτους', 'athens'), ('Κορίνθου Πάτρα Αχαΐας', 'Κορίνθου', 'patras'),
                                ('Πασσαλίδη Καλαμαριά Θεσσαλονίκη', 'Πασσαλίδη', 'kalamaria'), ('Passalidi 5, Kalamaria, Thessaloniki', 'Πασσαλίδη', 'kalamaria'), ('Σωκράτη Ελεούσα Ιωάννινα', 'Σωκράτη', 'eleousa'), ('Minoos, Agios Nikolaos, Greece', 'Μίνωος', 'agios-nikolaos')):      # a town near a city, and a town before a neighbourhood of the same name
        found = look(page, typed); one = page.locator('#town-list li[data-street]').first
        assert found and street in one.inner_text() and one.get_attribute('data-in') == town, typed
    look(page, 'Εγνατίας Θεσσαλονίκη'); assert not page.locator('#town-list li[data-in=kalamaria]').count()      # the city, and not every town around it
    look(page, 'Πλατεία Κυψέλη'); assert 'Κυψέλης' in page.locator('#town-list li[data-street]').first.inner_text() and not page.problems      # and not every square of Athens

def test_short_words_are_read_as_what_they_stand_for(visit):
    page = ready(visit(town=''))
    for typed, street, town in (('Kifisias Ave', 'Κηφισίας', None), ('Alexandras Ave Athens', 'Αλεξάνδρας', 'athens'), ('Αριστοτέλους Θεσ/νίκη', 'Αριστοτέλους', 'thessaloniki'), ('Ermou St', 'Ερμού', None), ('Ermou Str.', 'Ερμού', None), ('Volani St.', 'Βολάνη Στ.', 'chania'), ('Κων/νου Καβάφη', 'Κωνσταντίνου Καβάφη', None),
                                ('Kon/nou Dimara', 'Κων/νου Δημαρά', 'patras'), ('Kon/nou Tsaldari Ilioupoli', 'Κων/νου Τσαλδάρη', 'ilioupoli'), ('Πατριάρχου Κων/πό', 'Ανθίμου Πατριάρχου Κωνσταντινουπόλεως', None), ('Str. Karaiskaki', 'Στρ. Καραϊσκάκη', 'chaidari')):
        look(page, typed); one = page.locator('#town-list li[data-street]').first
        assert one.get_attribute('data-street') == street and town in (None, one.get_attribute('data-in')), typed
    look(page, 'Θεσ/νίκη'); assert first(page).get_attribute('data-town') == 'thessaloniki'
    look(page, 'St George'); assert 'Γεωργίου' in page.locator('#town-list li[data-street]').first.inner_text() and not page.problems      # not a street called George

def test_the_page_and_the_build_read_short_words_alike(visit):
    said = ['Θεσ/νίκης', 'Θεσσ. νίκη', 'Thes/niki', 'Αλεξ/πολη', 'Κων/νου', 'Κων νου', 'ΚΩΝ/ΠΟΛΕΩΣ', 'Κων/νος', 'Εκων/νου', 'Αμθυπ/γου', 'Kon/nou', 'KON/POLEOS', 'Kon/no', 'Κων/', 'Κων/πόλ', 'Ikon/nou']
    page = ready(visit()); assert page.evaluate('all => all.map(Towns.plain)', said) == [A.plain(s) for s in said] and A.plain(said[0]) == 'θεσσαλονικησ' and A.plain(said[6]) == 'κωνσταντινουπολεωσ'

def test_older_iphones_can_read_the_scripts():
    for f in ('find.js', 'towns.js'): assert '(?<=' not in (text := (ROOT / 'site' / f).read_text(encoding='utf8')) and '(?<!' not in text.replace('No (?<!,', ''), f      # Safari before 16.4 stops at the whole file

ADDRESSES = {'Κορίνθου Πάτρα Αχαΐας': ('Κορίνθου', 'patras'), 'Αβάντων Χαλκίδα Εύβοιας': ('Αβάντων', 'chalkida'), 'Φωκίωνος Νέγρη Κυψέλη': ('Φωκίωνος Νέγρη', 'athens'), 'Ermou Monastiraki': ('Ερμού', 'athens'), 'Alexandras Ave Athens': ('Αλεξάνδρας', 'athens'), 'Αριστοτέλους Θεσ/νίκη': ('Αριστοτέλους', 'thessaloniki')}

@pytest.mark.parametrize('path, box', [('homes', '#home-a'), ('duel', '#street'), ('compare', None)])
def test_the_boxes_of_the_other_pages_understand_the_same(visit, path, box):
    page = visit(town=''); page.goto(page.site + path)
    if not box: page.locator('main:visible details > summary').first.wait_for(); page.evaluate("document.querySelectorAll('main:not([hidden]) details').forEach(d => d.open = true)"); box = 'main:visible input[id^=mine-] >> nth=0'
    field = page.locator(box); field.wait_for(); at = field.get_attribute('id'); first = page.locator(f'[id="{at}-list"] li').first
    for typed, (street, town) in ADDRESSES.items():
        field.fill(''); field.fill(typed); first.wait_for(); assert (first.get_attribute('data-name'), first.get_attribute('data-town')) == (street, town), typed
    field.fill('Χαλκίδα Εύβοιας'); page.wait_for_function('([i, t]) => document.getElementById(i).closest(".box").parentElement.querySelector(".msg").textContent === t', arg=[at, TEXT['homes.only_town']['en']]); assert not page.problems

def test_a_route_and_the_10_minutes_start_at_the_street_with_its_neighbourhood(visit):
    page = panel(visit, 'athens-1')
    for typed, street in (('Ερμού Μοναστηράκι', 'Ερμού'), ('Alexandras Ave', 'Αλεξάνδρας'), ('Ιπποκράτους Εξάρχεια', 'Ιπποκράτους')): type_in(page, 'from', typed); taken(page, 'from', street)
    page = visit(town='chalkida'); opened(page); page.locator('#reach-from').wait_for(); page.fill('#reach-from', 'Αβάντων Χαλκίδα Εύβοιας'); page.press('#reach-from', 'Enter'); page.locator(f'{BOX} .k[data-reach=sure]').wait_for(); assert not page.problems
