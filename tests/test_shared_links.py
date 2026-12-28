"""Whoever opens a link that people share finds a way to a street of their own and to the letter for the municipality."""
import pytest
from test_choice import HEAR, TEXT
from test_duel import all_that, play

LETTER = '#feature-street-ask-town'

def street(town, low, high):
    """(name, code) of the shortest street of 200 m or more whose sides are up to 1.5 m or missing on low to high % of their length."""
    return all_that(town, 1.5, lambda bad, none: low <= bad <= high)[0][1:]

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_grade_leads_to_the_letter_about_the_visitors_street(visit, locale):
    name, _ = street('rafina', 60, 100); lang = locale[:2]
    page = visit(390, 844, town='', locale=locale); asked = []; page.on('request', lambda r: asked.append(r.url)); page.goto(page.site + 'grade/rafina'); box = page.locator(f'#mine-rafina-{lang}'); box.wait_for()
    assert box.bounding_box()['y'] < 500 and not any('homes/' in u for u in asked)       # in sight without scrolling, and nothing large is fetched before it is used
    assert page.locator(f'label[for=mine-rafina-{lang}]').inner_text().startswith({'en': 'Type your street', 'el': 'Γράψτε τον δρόμο'}[lang])
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390
    box.fill(name); page.locator(f'#mine-rafina-{lang}-list li').first.wait_for(); box.press('Enter')
    page.wait_for_selector('#ask-body'); assert name in page.input_value('#ask-body') and page.inner_text('#card h3') == name and not page.problems

def test_a_list_without_an_opened_town_fetches_nothing_more(visit):
    page = visit(town=''); asked = []; page.on('request', lambda r: asked.append(r.url)); page.goto(page.site + 'compare'); page.wait_for_load_state('networkidle')
    assert not any('my-street' in u or 'pick.js' in u for u in asked) and page.locator('.mine input').count() == 0

def test_a_street_without_a_narrow_sidewalk_opens_its_card(visit):
    name, _ = street('chania', 0, 0)
    page = visit(town=''); page.goto(page.site + 'compare#rafina'); box = page.locator('#mine-rafina-en'); box.fill(name + ' Χανιά'); page.locator('#mine-rafina-en-list li').first.wait_for(); box.press('Enter')
    page.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=name); assert page.locator(LETTER).get_attribute('open') is None and not page.problems

def test_who_loses_a_challenge_is_led_to_their_own_street(visit):
    worse, better = street('rafina', 100, 100), street('chalkida', 20, 60)
    page = play(visit, worse[1]); page.fill('#street', better[0] + ' Χαλκίδα'); page.locator('#street-list li').first.wait_for(); page.press('#street', 'Enter'); page.locator('.act a').wait_for()
    assert 'crown goes to' in page.inner_text('.say') and 'your own street' in page.inner_text('.act'); link = page.get_attribute('.act a', 'href'); assert '#chalkida/' in link and link.endswith('/write')
    page.evaluate("location.reload()"); page.locator('.act a').wait_for(); assert '#rafina/' in page.get_attribute('.act a', 'href')       # for anybody else it is the worse one
    page.locator('.act a').click(); page.wait_for_selector('#ask-body'); assert worse[0] in page.input_value('#ask-body') and not page.problems

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('town, name, typed', [('patras', 'Κορίνθου', 'Κορίνθου Πάτρα'), ('volos', 'Δημητριάδος', 'Δημητριάδος Βόλος')])
def test_a_street_of_a_town_without_a_place_leads_to_the_letter(visit, locale, town, name, typed):
    """Both towns have planned widths only, so they are in no list: their visitors look for their street in the fold with the towns that have no grade. The street in Volos is partly pedestrian."""
    lang = locale[:2]; page = visit(390, 844, town='', locale=locale); page.goto(page.site + 'compare'); box = page.locator(f'#mine-out-{lang}'); assert box.count() == 0
    page.locator(f'main[lang={lang}] details', has=page.locator(f'#planned-{lang}')).locator('summary').click(); box.wait_for()
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390
    box.fill(typed); page.locator(f'#mine-out-{lang}-list li').first.wait_for(); box.press('Enter')
    page.wait_for_selector('#ask-body'); assert f'#{town}/' in page.url and name in page.input_value('#ask-body') and not page.problems

@pytest.mark.parametrize('then', ['', '/here', '/write'])
def test_a_link_to_a_street_puts_the_keyboard_there(visit, then):
    """A link from a list, a letter or a message leads to one street. The keyboard and a screen reader started at the top of the page, before the map and the search."""
    page = visit(390, 844, town='', locale='en-GB'); page.goto(page.site + 'worst/rafina'); link = page.locator('main:visible ol a[href$="/here"]').first.get_attribute('href').removesuffix('/here')
    page.goto(page.site.rstrip('/') + link + then); at = '#feature-street-ask-town > summary' if then == '/write' else '#card h3'
    page.wait_for_function('q => document.activeElement.matches(q)', arg=at); assert page.evaluate("document.activeElement.getBoundingClientRect().y < innerHeight")
    if then == '/here': page.locator('#cant.asked #cant-press').wait_for(); page.keyboard.press('Tab'); page.keyboard.press('Tab'); assert page.evaluate('document.activeElement.id') == 'cant-press'      # the name, the button that closes the card, and then what the link is for
    assert not page.problems

def test_a_visitor_who_types_while_a_street_loads_keeps_the_search_box(visit):
    page = visit(town='', locale='en-GB'); page.goto(page.site + 'worst/rafina'); link = page.locator('main:visible ol a[href$="/here"]').first.get_attribute('href').removesuffix('/here'); held = []
    page.route('**/rafina.json', lambda r: held.append(r) if r.request.url == page.site + 'rafina.json' else r.continue_()); page.goto(page.site.rstrip('/') + link, wait_until='commit')
    while not held: page.wait_for_timeout(50)
    page.focus('#town'); held[0].continue_(); page.locator('#card h3').wait_for(); page.wait_for_timeout(300); assert page.evaluate('document.activeElement.id') == 'town' and not page.problems

def test_the_box_on_the_page_of_grades_speaks_and_has_a_name_of_its_own(visit):
    page = visit(390, 844, town='', locale='en-GB'); page.add_init_script(HEAR); page.goto(page.site + 'compare'); twice = page.locator('main:visible li[data-town=agios-nikolaos] summary'); assert twice.count() == 2      # in the list for 1.5 m and in the one for 1 m
    for n in (0, 1): twice.nth(n).click(); page.locator('.mine input').nth(n).wait_for()
    assert page.evaluate("[...document.querySelectorAll('.mine input')].map(e => e.labels.length)") == [1, 1] and len(set(page.locator('.mine input').evaluate_all('v => v.map(e => e.id)'))) == 2
    page.locator('.mine input').first.focus(); page.wait_for_timeout(100); page.keyboard.type('qqqqqq'); page.wait_for_function('t => heard.includes(t)', arg=TEXT['homes.none']['en'])
    assert page.evaluate('heard').count(TEXT['homes.loading']['en']) == 1 and not page.problems      # not once for every letter
