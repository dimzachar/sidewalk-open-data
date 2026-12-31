"""Places looked for by the names that visitors from abroad know."""
import pytest
from test_find import look
from test_map import ready

first = lambda page: page.locator('#town-list li').first
AREAS = [('Acropolis', 'Ακρόπολη'), ('Kotzia Square', 'Πλατεία Κοτζιά'), ('Kolonaki Square', 'Κολωνάκι'), ('Syntagma Square', 'Πλατεία Συντάγματος')]

@pytest.mark.parametrize('typed, town', [('Kos old town', 'kos'), ('Kos harbour', 'kos'), ('Kos town', 'kos'), ('Port of Chania', 'chania'), ('Χανιά λιμάνι', 'chania')])
def test_a_town_is_found_beside_words_that_say_which_part(visit, typed, town):
    page = ready(visit(town='')); look(page, typed); assert first(page).get_attribute('data-town') == town and not page.problems

@pytest.mark.parametrize('typed, town', [('Rethymno old town', 'rethymno'), ('Chania old town', 'chania'), ('Παλιά Πόλη Χανίων', 'chania')])
def test_a_neighbourhood_of_that_name_goes_before_the_town(visit, typed, town):
    page = ready(visit(town='')); look(page, typed); assert 'Παλιά Πόλη' in first(page).inner_text() and first(page).get_attribute('data-in') == town and not page.problems

@pytest.mark.parametrize('typed, name', AREAS)
def test_a_square_or_a_sight_is_found(visit, typed, name):
    page = ready(visit(town='')); look(page, typed); assert name in first(page).inner_text() and not page.problems

@pytest.mark.parametrize('typed, name', [('28 October street', 'Οκτωβρίου'), ('28th October Athens', '28ης Οκτωβρίου'), ('3 September', '3ης Σεπτεμβρίου')])
def test_a_street_named_after_a_date_is_found(visit, typed, name):
    page = ready(visit(town='')); look(page, typed)      # the page also names the streets that have it as a second name: Πατησίων (28ης Οκτωβρίου)
    assert all(name in t for t in page.locator('#town-list li[data-street]').all_inner_texts()[:4]) and first(page).get_attribute('data-street')

def test_words_that_only_look_english_stay_as_they_were(visit):
    page = ready(visit(town='')); look(page, 'Old Town'); assert page.locator('#town-list li[data-town]').count() == 0      # no town is left once these words are taken away
    look(page, 'Kifisias'); assert 'Κηφισίας' in first(page).inner_text()      # the avenue, not the suburb
