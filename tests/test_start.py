"""Where a visit starts: the first on the map of Greece, a later one in the town that was opened last, and a link where it points."""
from pathlib import Path
import pytest
import town_files
from conftest import choose
from test_map import TEXT, english, ready
from test_towns import opened

TOWNS = town_files.towns(Path(__file__).parent.parent / 'data')
SIZES = [(390, 844), (360, 640), (1280, 800)]

def at_start(page):
    ready(page); page.locator('.spot').first.wait_for()
    assert page.locator('#greece').is_visible() and page.get_attribute('#town', 'data-town') == '' and page.input_value('#town') == '' and page.title() in TEXT['search.title'].values()
    return page

def again(page, link=''):
    """A later visit with the same browser."""
    page.goto('about:blank'); page.goto(page.site + link); return page

@pytest.mark.parametrize('size', SIZES)
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_first_visit_says_what_the_site_shows_and_asks_for_a_town(visit, size, locale):
    page = at_start(visit(*size, locale=locale, town='')); lang = locale[:2]
    assert page.inner_text('#ttl') == TEXT['start.title'][lang] and page.inner_text('#lead') == TEXT['start.lead'][lang] and str(len(TOWNS)) in page.inner_text('#lead')
    box = page.locator('#town').bounding_box(); assert box['y'] + box['height'] < size[1] * .6 and page.get_attribute('#town', 'placeholder') == TEXT['start.example'][lang]
    assert page.locator('#maps').bounding_box()['y'] < size[1] * .75, 'the map of Greece starts below the screen'
    for hidden in ('#card', '#keys', '#csv', '#greece-close', '#town-map', '.views'): assert not page.locator(hidden).is_visible(), hidden
    assert page.locator('#near-go').is_visible() and page.evaluate('document.documentElement.scrollWidth') <= size[0]
    assert (lang == 'en' or not english(page)) and not page.problems

def test_the_start_page_never_asks_where_the_visitor_is(visit):
    page = visit(town=''); page.add_init_script("window.asked = 0; for (const f of ['getCurrentPosition', 'watchPosition']) navigator.geolocation[f] = () => asked++")
    page.reload(); at_start(page); assert page.evaluate('asked') == 0
    page.click('#near-go'); page.wait_for_function('asked === 1')      # once near.js is there

@pytest.mark.parametrize('size', SIZES[1:])
def test_a_town_opens_from_the_map_and_the_next_visit_starts_there(visit, size):
    page = at_start(visit(*size, town='')); sent = []; page.on('request', lambda r: sent.append(r.url + (r.post_data or '')))
    mark = page.locator('.spot[data-town]').first; town = mark.get_attribute('data-town'); mark.click(); opened(page, town)      # a mark that stands alone at this size
    assert '#' + town in page.url and page.locator('#greece').is_hidden() and page.locator('#card').is_hidden() and page.locator('#keys').is_visible() and not page.evaluate("document.getElementById('map').inert")
    assert page.evaluate("(() => {const m = document.getElementById('map').getBoundingClientRect(), c = document.querySelector('.leaflet-roads-pane canvas').getBoundingClientRect(); return c.width >= m.width && c.height >= m.height})()")
    opened(ready(again(page)), town); assert '#' + town in page.url and page.locator('#greece').is_hidden()
    choose(page, 'lamia'); opened(page, 'lamia'); opened(ready(again(page)), 'lamia')
    page.click('#town-map'); page.locator('.spot').first.wait_for(); assert page.locator('#greece-close').is_visible()      # another town stays one press away
    assert not [s for s in sent if 'api/' in s] and not page.problems

def test_a_part_of_a_town_is_remembered_and_fetched_at_once(visit):
    page = ready(visit(town='athens-3')); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    opened(ready(again(page)), 'athens'); assert page.input_value('#part') == '3' and not {'segments.json', 'greece.json', 'athens-1.json'} & set(asked)

def test_a_link_wins_over_the_last_town(visit):
    page = ready(visit(town='lamia')); opened(ready(again(page, '#chania')), 'chania')
    assert page.input_value('#town') == 'Chania'

def test_a_link_to_a_town_that_is_not_there_starts_on_the_map_of_greece(visit):
    for link in ('nowhere', 'constructor'): at_start(visit(town=link))

def test_it_works_when_the_browser_stores_nothing(visit):
    page = visit(town=''); page.add_init_script("Object.defineProperty(window, 'localStorage', {get() {throw new DOMException('blocked', 'SecurityError')}})")
    page.reload(); at_start(page); page.fill('#town', 'lamia'); page.press('#town', 'Enter'); opened(page, 'lamia')
    at_start(again(page)); assert not page.problems

def test_a_street_opens_from_the_start_page(visit):
    page = at_start(visit(390, 844, town='')); page.fill('#town', 'Βιτσίου'); page.locator('#town-list li[data-in=agios-nikolaos]').first.click()
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Βιτσίου')")
    assert page.input_value('#town') == 'Agios Nikolaos' and page.locator('#greece').is_hidden() and not page.problems

def test_the_language_can_change_before_a_town_is_open(visit):
    page = at_start(visit(town='')); page.click('#lang')
    assert page.inner_text('#ttl') == TEXT['start.title']['el'] and page.input_value('#town') == '' and not english(page)

def test_a_town_that_does_not_load_leaves_the_start_page(visit):
    page = at_start(visit(block='lamia.json', town='')); page.fill('#town', 'lamia'); page.press('#town', 'Enter')
    page.get_by_text(TEXT['not_loaded']['en']).first.wait_for(); assert page.locator('#greece').is_visible() and page.input_value('#town') == ''
    choose(page, 'chania'); opened(page, 'chania')

def test_without_the_map_of_greece_the_search_still_works(visit):
    page = visit(block='greece.json', town=''); page.get_by_text(TEXT['not_loaded']['en']).first.wait_for()
    assert page.locator('#town-map').is_visible(); choose(page, 'lamia'); opened(page, 'lamia')

def test_the_start_page_is_left_only_by_choosing(visit):
    page = at_start(visit(town='')); page.locator('.spot').first.focus(); page.keyboard.press('Escape')
    assert page.locator('#greece').is_visible()

def test_a_town_that_is_not_on_the_map_is_named_on_the_start_page(visit):
    page = at_start(visit(town='')); page.fill('#town', 'Karpathos')
    page.wait_for_function("document.querySelector('#town-list').innerText.includes('Karpathos')"); assert not page.problems
