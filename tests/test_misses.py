"""What visitors look for in vain is counted by kind and place, and what they typed never leaves the page."""
import json, re
from pathlib import Path
import pytest
import town_files
from test_map import ready

ROOT = Path(__file__).parent.parent
GREECE = town_files.all_municipalities(ROOT / 'data')
APART = 'Αριάδνης', 'Ηλία Σωτήρχου'      # no mapped street joins these two

@pytest.fixture
def counting(visit):
    """The page, and everything it asks to have counted."""
    def go(**o):
        page = ready(visit(**o)); page.sent = []
        page.route('**/api/miss', lambda r: (page.sent.append(r.request.post_data), r.fulfill(status=204)))
        page.fill('#town', 'ab'); page.wait_for_function("!document.querySelector('#town-none').textContent.includes('…')")      # the street names have come
        page.fill('#town', '')
        return page
    return go

def counted(page, n=1):
    for _ in range(60):
        if len(page.sent) >= n: break
        page.wait_for_timeout(100)
    return [json.loads(s) for s in page.sent]

@pytest.mark.parametrize('typed, town', [('Καβάλα', 'kavala'), ('kavala', 'kavala'), ('ΚΑΒΑΛΑ', 'kavala'), ('Palaio Faliro', 'palaio-faliro'), ('Ermou Kavala', 'kavala')])
def test_a_town_that_is_not_on_the_map_is_counted_by_its_name_in_our_list(counting, typed, town):
    page = counting(); page.fill('#town', typed); page.press('#town', 'Tab')
    assert counted(page) == [{'kind': 'town', 'place': town}] and not page.problems

def test_a_missing_town_still_counts_when_the_visitor_goes_to_see_why(counting):
    page = counting(); page.fill('#town', 'Καβάλα'); page.press('#town', 'Enter'); page.wait_for_url('**/coverage#kavala')
    assert counted(page) == [{'kind': 'town', 'place': 'kavala'}]

def test_a_search_with_no_result_counts_once_and_without_its_text(counting):
    page = counting()
    for typed in ('Qwrtzp 12', 'Qwrtzp 13'): page.fill('#town', typed); page.press('#town', 'Tab')
    page.wait_for_timeout(500)
    assert counted(page) == [{'kind': 'search', 'place': 'agios-nikolaos'}] and 'wrtzp' not in ''.join(page.sent).lower()

def test_a_search_on_the_start_page_counts_for_no_town(counting):
    page = counting(town=''); page.fill('#town', 'Qwrtzp'); page.press('#town', 'Tab')
    assert counted(page) == [{'kind': 'search', 'place': 'greece'}]

def test_a_visitor_who_only_stops_typing_is_counted(counting):
    page = counting(); page.fill('#town', 'Qwrtzp')
    assert counted(page) == [{'kind': 'search', 'place': 'agios-nikolaos'}]

def test_a_search_that_finds_something_is_not_counted(counting):
    page = counting()
    page.fill('#town', 'Χανιά'); page.press('#town', 'Tab'); page.fill('#town', 'lamia'); page.press('#town', 'Enter')
    page.wait_for_function("document.querySelector('#town').dataset.town === 'lamia'"); page.wait_for_timeout(2500)
    assert page.sent == []

def test_a_route_that_no_street_allows_is_counted(counting):
    page = counting(); page.click('#walk summary')
    for box, name in zip(('#wk-from', '#wk-to'), APART): page.fill(box, name); page.press(box, 'Enter')
    assert counted(page) == [{'kind': 'route', 'place': 'agios-nikolaos'}], page.inner_text('#wk-msg')
    page.click('#wk-opts > summary'); page.click('#wk-steps'); page.click('#wk-steps'); page.wait_for_timeout(300)
    assert len(page.sent) == 1

def test_the_site_adds_the_totals_up(visit, site):
    page = ready(visit()); total = lambda: sum(r['count'] for r in site.sql('reports', "SELECT count FROM misses WHERE kind = 'town' AND place = 'kavala'"))
    before = total(); page.add_script_tag(url='misses.js'); page.evaluate("Misses.count('town', 'kavala')")
    for _ in range(50):
        if total() > before: break
        page.wait_for_timeout(100)
    assert total() == before + 1 and not page.problems

def test_the_page_says_so(visit):
    assert 'daily total' in ready(visit()).inner_text('[data-t="misses.note"]')

def test_a_place_the_page_can_name_is_one_the_worker_knows():
    names = json.loads((ROOT / 'worker/miss-places.json').read_text())
    assert names['municipalities'] == list(GREECE) and names['towns'] == list(town_files.towns(ROOT / 'data'))
    assert all(re.search('[a-z]', en, re.I) and re.search('[α-ω]', el, re.I) for en, el in GREECE.values())
