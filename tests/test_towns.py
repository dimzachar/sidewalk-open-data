"""Choosing a town: the search box and the map of Greece."""
import town_files
from pathlib import Path
import pytest
from conftest import choose, views
from test_map import TEXT, english, ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
PLANNED = {a for a, t in TOWNS.items() if 'plan' in t['views'] and 'walk' not in t['views']}
opened = lambda page, town: page.wait_for_function(f"document.getElementById('town').dataset.town == '{town}' && !document.getElementById('msg').dataset.t")

def shown(page):
    """The towns in the list, once the search has the names it asked for: it fetches them after the streets, or when somebody types before that."""
    page.wait_for_function("said => !said.includes(document.getElementById('town-none').textContent)", arg=list(TEXT['street.loading'].values()))
    return page.evaluate("[...document.querySelectorAll('#town-list li[data-town]')].map(e => e.dataset.town)")

def open_greece(page):
    page.click('#town-map'); page.locator('.spot').first.wait_for()

def marks(page):
    """Every town reachable on the map of Greece, zooming into the marks that hold several."""
    found, todo = {}, [[]]
    while todo:
        path = todo.pop(); page.click('#greece-all')
        for names in path: page.locator(f'.spot[title="{names}"]').click()
        for b in page.locator('.spot[data-town]').all():
            found[b.get_attribute('data-town')] = 'planned' if b.locator('.mark.planned').count() else 'today'
        inner = page.locator('.spot:not([data-town])').evaluate_all('v => v.map(e => e.title)')
        assert not set(inner) & set(path), 'zooming in did not separate the towns'
        todo += [path + [names] for names in inner]
    return found

def test_every_town_is_in_the_list_and_on_the_map_of_greece(visit):
    page = ready(visit()); page.click('#town')
    assert sorted(shown(page)) == sorted(TOWNS)
    kinds = page.evaluate("Object.fromEntries([...document.querySelectorAll('#town-list li')].map(e => [e.dataset.town, e.querySelector('.mark').classList.contains('planned')]))")
    assert {a for a, planned in kinds.items() if planned} == PLANNED
    page.keyboard.press('Escape'); open_greece(page)
    assert marks(page) == {a: 'planned' if a in PLANNED else 'today' for a in TOWNS}
    assert not page.problems

@pytest.mark.parametrize('typed, town', [
    ('Χανιά', 'chania'), ('χανια', 'chania'), ('ΧΑΝΙΆ', 'chania'), ('Chania', 'chania'), ('hania', 'chania'), ('xania', 'chania'), ('ch', 'chania'),
    ('Ηράκλειο', 'heraklion'), ('iraklio', 'heraklion'), ('Iraklion', 'heraklion'), ('heraklion', 'heraklion'),
    ('athina', 'athens'), ('Αθήνα', 'athens'), ('patra', 'patras'), ('ag nik', 'agios-nikolaos'), ('νικόλαος', 'agios-nikolaos'),
    ('mesologgi', 'messolonghi'), ('xalandri', 'chalandri'), ('Elounta', 'elounda'), ('elounda', 'elounda')])
def test_a_town_is_found_however_it_is_typed(visit, typed, town):
    for locale in ('en-GB', 'el-GR'):
        page = ready(visit(locale=locale)); page.fill('#town', typed)
        assert town in shown(page), locale

def test_the_search_works_by_keyboard(visit):
    page = ready(visit()); page.focus('#town'); page.keyboard.type('lam')
    assert shown(page) == ['lamia'] and page.get_attribute('#town', 'aria-activedescendant') == 'a-lamia'
    page.keyboard.press('Enter'); opened(page, 'lamia')
    assert page.input_value('#town') == 'Lamia' and page.url.endswith('#lamia') and page.get_attribute('#town', 'aria-expanded') == 'false'
    page.keyboard.press('ArrowDown'); page.keyboard.press('ArrowDown')
    assert page.locator('#town-list [aria-selected=true]').count() == 1
    page.keyboard.press('Escape')
    assert page.input_value('#town') == 'Lamia' and page.locator('#town-list').is_hidden()
    page.fill('#town', 'qqq')
    assert page.inner_text('#town-none') == TEXT['town.none']['en'] and page.locator('#town-list').is_hidden()
    page.keyboard.press('Enter'); page.keyboard.press('Tab')
    assert page.input_value('#town') == 'Lamia' and page.inner_text('#town-none') == '' and not page.problems

def test_the_map_of_greece_works_by_keyboard_and_gives_the_streets_back(visit):
    page = ready(visit()); fetched = []
    page.route('**/greece.json', lambda r: (fetched.append(1), page.wait_for_timeout(700), r.continue_()))      # a slow connection
    page.focus('#town-map'); page.keyboard.press('Enter'); page.locator('.spot').first.wait_for()
    page.wait_for_function("document.activeElement.matches('.spot[aria-current]')")
    page.keyboard.press('Escape')
    assert page.locator('#greece').is_hidden() and page.evaluate("document.activeElement.id") == 'town-map'
    page.keyboard.press('Enter'); page.locator('.spot[data-town=chania]').focus(); page.keyboard.press('Enter'); opened(page, 'chania')
    assert page.locator('#greece').is_hidden() and not page.evaluate("document.getElementById('map').inert")
    assert page.input_value('#town') == 'Chania' and page.url.endswith('#chania') and not page.problems
    assert len(fetched) == 1       # opening it again is immediate, so the focus stays where the visitor puts it

def test_links_to_a_town_still_open_it_with_the_views_it_has_data_for(visit):
    page = ready(visit())
    for link, town in [(a, a) for a in TOWNS if a != 'agios-nikolaos'] + [('athens-3', 'athens')]:
        page.goto('about:blank'); page.goto(f'{page.site}#{link}'); opened(page, town)
        assert page.input_value('#town') == TEXT[f'area.{town}']['en']
        assert page.title() == f"{TEXT[f'area.{town}']['en']} | {TEXT['title']['en']}"       # so that tabs and bookmarks can be told apart
        if len(TOWNS[town]['views']) > 1: assert views(page) == set(TOWNS[town]['views']), town        # no view without data
    assert page.input_value('#part') == '3' and not page.problems

def test_a_map_of_greece_that_does_not_load_leaves_the_streets(visit):
    page = ready(visit(block='greece.json')); page.click('#town-map')
    page.wait_for_function("document.getElementById('msg').textContent.includes('did not load')")
    assert page.locator('#greece').is_hidden()
    choose(page, 'lamia'); opened(page, 'lamia')

@pytest.mark.parametrize('size', [(360, 780), (1280, 800)])
def test_it_fits_in_greek(visit, size):
    page = ready(visit(*size, locale='el-GR')); page.click('#town')
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= size[0]
    page.keyboard.press('Escape'); open_greece(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= size[0]
    # marks can be pressed: none lies over another, and none is under the buttons or the key
    hidden = page.evaluate("""() => [...document.querySelectorAll('.spot')].filter(b => {const r = b.getBoundingClientRect(), e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !b.contains(e)}).map(b => b.ariaLabel)""")
    assert hidden == [] and not page.problems

@pytest.mark.parametrize('button', ['near-go', 'town-map', 'lang'])
@pytest.mark.parametrize('finger', [False, True])
def test_a_button_gets_the_press_that_leaves_a_search_without_a_result(browser, site, button, finger):
    """What the search says goes away with the press, and everything below it moves up. The button has to get the press before that."""
    c = browser.new_context(viewport={'width': 390, 'height': 844}, locale='en-GB', has_touch=finger, is_mobile=finger); page = c.new_page(); page.goto(site.url + '#agios-nikolaos'); ready(page)
    page.evaluate("b => { self.presses = 0; document.getElementById(b).addEventListener('click', () => presses++, true) }", button)
    page.fill('#town', 'qqq'); page.wait_for_function('t => document.getElementById("town-none").textContent === t', arg=TEXT['town.none']['en'])
    b = page.locator(f'#{button}').bounding_box(); (page.touchscreen.tap if finger else page.mouse.click)(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
    page.wait_for_function("document.getElementById('town-none').textContent === ''"); assert page.evaluate('presses') == 1
    c.close()
