"""When a search finds nothing, the nearest names are offered, marked as a guess."""
import pytest
from test_find import look, streets
from test_map import TEXT, english, ready
from test_misses import counted, counting  # noqa: F401 (a fixture)

LEAD = lambda lang='en': TEXT['guess.lead'][lang]
lead = lambda page: page.get_attribute('#town-list', 'data-lead')

def guess(page, typed, lang='en'):
    page.fill('#town', typed); page.locator('#town-list[data-lead]').wait_for()
    assert lead(page) == LEAD(lang) == page.inner_text('#town-none')      # seen in the list, and read out from the line below the box
    return streets(page)

def nothing(page, typed):
    """The page has looked for a guess and has none."""
    page.evaluate("() => { self.looked = 0; const near = Guess.near; if (!near.own) { Guess.near = (...a) => { const found = near(...a); self.looked++; return found; }; Guess.near.own = 1; } }")
    page.fill('#town', typed); page.wait_for_function('self.looked')
    return page.locator('#town-list').is_hidden() and page.inner_text('#town-none') == TEXT['town.none']['en']

SLIPS = [('Ακαδμίας', 'Ακαδημίας', 'athens'), ('ΑΚΑΔΜΙΑΣ', 'Ακαδημίας', 'athens'), ('akadmias', 'Ακαδημίας', 'athens'), ('Akadmias street 12', 'Ακαδημίας', 'athens'),
    ('Ιπποκράτος', 'Ιπποκράτους', 'athens'), ('Ερμος', 'Ερμού', 'athens'), ('Τσιμσκή', 'Ιωάννη Τσιμισκή', 'thessaloniki'), ('Αλεξάντρας', 'Αλεξάνδρας', 'athens'),
    ('Εγνατίας Θεσσαλονίκη', 'Εγνατία', 'thessaloniki'), ('Ακδαημίας', 'Ακαδημίας', 'athens'), ('Πανεπιστμίου Αθήνα', 'Πανεπιστημίου', 'athens')]

def test_a_slip_finds_the_street_that_was_meant(visit):
    page = ready(visit(town=''))
    for typed, street, town in SLIPS:
        got = guess(page, typed); assert [street, town] in [s[:2] for s in got] and len(got) <= 5, (typed, got)
        assert len({(s, t) for s, t, _ in got}) == len(got), 'a street in several districts is offered once'
    assert not page.problems

def test_a_guess_is_no_answer(visit):
    page = ready(visit(town='')); guess(page, 'Ακαδμίας')
    assert page.locator('#town-list [aria-selected=true]').count() == 0
    page.press('#town', 'Enter'); assert page.locator('#town-list').is_visible() and page.get_attribute('#town', 'data-town') == ''
    page.press('#town', 'ArrowDown'); page.press('#town', 'Enter')
    page.wait_for_function("document.querySelector('#card h3')?.textContent === 'Ακαδημίας'"); assert lead(page) is None or page.locator('#town-list').is_hidden()
    assert [s for s, *_ in look(page, 'Ερμού')][0] == 'Ερμού' and lead(page) is None and not page.problems      # what is found again has no such words above it

def test_what_only_looks_alike_is_not_offered(visit):
    page = ready(visit(town='')); guess(page, 'Ακαδμίας')
    for typed in ('Qwrtzp', 'φαρμακείο', 'σουβλάκι', 'supermarket', 'περίπτερο', 'Γβρά', 'Ακαδμίας Qwrtzp'): assert nothing(page, typed), typed
    assert not page.problems

def test_a_town_and_a_neighbourhood_can_be_misspelled_too(visit):
    page = ready(visit(town='')); guess(page, 'Θεσσαλονκη'); assert page.locator('#town-list li').first.get_attribute('data-town') == 'thessaloniki'
    guess(page, 'Κυψλη'); assert page.locator('#town-list li[data-area="Κυψέλη"][data-in=athens]').count() == 1

def test_the_guess_is_only_fetched_when_nothing_was_found(visit):
    page = ready(visit()); seen = []; page.on('request', lambda r: seen.append(r.url) if 'guess.js' in r.url else None)
    look(page, 'Ερμού'); page.wait_for_timeout(700); assert not seen
    guess(page, 'Ακαδμίας'); guess(page, 'Αλεξάντρας'); assert len(seen) == 1

@pytest.mark.parametrize('size', [(360, 780), (1280, 800)])
def test_a_guess_fits_in_greek(visit, size):
    page = ready(visit(*size, locale='el-GR', town='')); guess(page, 'Ακαδμίας', 'el')
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= size[0] and not page.problems

def test_a_guess_that_is_chosen_is_no_miss_and_one_that_is_left_is(counting):  # noqa: F811
    page = counting(); guess(page, 'Ακαδμίας'); page.wait_for_timeout(2300); assert page.sent == []      # the visitor may still be reading it
    page.locator('#town-list li').first.click(); page.wait_for_function("document.querySelector('#card h3')?.textContent === 'Ακαδημίας'"); assert page.sent == []
    town = page.get_attribute('#town', 'data-town'); guess(page, 'Αλεξάντρας'); page.press('#town', 'Tab')
    assert counted(page) == [{'kind': 'search', 'place': town}] and not page.problems

def test_a_guessed_town_that_is_not_on_the_map_counts_as_that_town(counting):  # noqa: F811
    page = counting(); page.fill('#town', 'Καβλα'); page.locator('#town-list[data-lead] li[data-missing=kavala]').click(); page.wait_for_url('**/coverage#kavala')
    assert counted(page) == [{'kind': 'town', 'place': 'kavala'}]

def test_closing_the_page_leaves_the_guess(counting):  # noqa: F811
    page = counting(); guess(page, 'Ακαδμίας'); page.wait_for_function("typeof Misses !== 'undefined'"); page.evaluate("dispatchEvent(new Event('pagehide'))")
    assert counted(page) == [{'kind': 'search', 'place': 'agios-nikolaos'}]
