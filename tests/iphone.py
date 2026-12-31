"""The most used parts in WebKit, the engine of iPhones, at the size of an iPhone. GitHub runs them for every pull request, beside the other tests, which use Chromium:
    ENGINE=webkit python -m pytest tests/iphone.py
WebKit on Linux is no iPhone: the share sheet, the print window, the keyboard and the address bar are not here. Its engine is the same, and it differs from Chromium in what these tests ask for.
No request is led through Playwright (page.route), because WebKit then loads no picture that the page made itself."""
import pytest
from conftest import find
from test_map import colours, ready

@pytest.fixture
def phone(browser, site):
    contexts = []
    def go(path, locale='el-GR'):
        c = browser.new_context(**{k: v for k, v in browser.phone.items() if k != 'default_browser_type'}, locale=locale); contexts.append(c); page = c.new_page()
        page.problems = []; page.site = site.url; page.on('pageerror', lambda e: page.problems.append(str(e))); page.goto(site.url + path); return page
    yield go
    for c in contexts: c.close()

def drawn(page, picture):
    page.wait_for_function('q => document.querySelector(q)?.naturalWidth > 1000', arg=picture)

def test_a_town_a_street_and_its_letter(phone):
    page = ready(phone(''), False); find(page, 'Ακαδημίας'); assert page.evaluate("location.hash.startsWith('#athens-1/')") and colours(page) > 3
    assert page.evaluate('document.documentElement.scrollWidth') == page.viewport_size['width']
    page.click('#feature-street-ask-town summary'); page.locator('#ask-body').wait_for(); page.click('#ask-copy'); page.wait_for_function("document.getElementById('ask-msg').textContent")
    assert page.locator('#ask-more').is_visible() and not page.problems

def test_a_street_is_shared_with_its_picture_and_poster(phone):
    page = ready(phone('#athens-3', 'en-GB'), False); page.evaluate("() => { window.sent = []; navigator.canShare = () => true; navigator.share = async d => { sent.push([d.text, d.files[0].size]) }; window.print = () => { window.printed = 1 } }")
    find(page, 'Σόλωνος'); page.click('#street-share'); drawn(page, '#share-pic img'); page.click('#share-send'); (text, size), = page.evaluate('sent'); assert 'Solonos, Athens' in text and size > 50000
    page.click('#poster-make'); drawn(page, '#send img[data-link]'); page.click('#poster-print'); page.wait_for_function('window.printed'); assert not page.problems

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_enter_takes_a_name_that_is_in_the_list(phone, locale):
    """WebKit keeps Enter for itself while it offers names, and then reports no change."""
    page = ready(phone('#agios-nikolaos', locale), False); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    for box, name in (('#wk-from', 'Εργατικής Εστίας'), ('#wk-to', 'Πλαστήρα')):
        page.click(box); page.keyboard.type(name if locale == 'el-GR' else page.evaluate('n => latin(n)', name)); page.keyboard.press('Enter')
    page.locator('#wk-tab tr').first.wait_for(); assert not page.problems

def test_a_route_leads_to_a_hospital(phone):
    page = ready(phone('#athens-1'), False); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    page.click('#wk-from'); page.keyboard.type('Σόλωνος'); page.keyboard.press('Enter'); page.wait_for_function("!document.getElementById('wk-clear').hidden")
    page.click('#wk-to'); page.keyboard.type('Ευαγγελισμός'); page.keyboard.press('Enter'); page.locator('#wk-ask-to button', has_text='Νοσοκομείο').first.click()
    page.locator('#wk-tab tr').first.wait_for(); assert 'είσοδος' in page.inner_text('#wk-note') and not page.problems

@pytest.mark.parametrize('path, box', [('#lamia', '#town'), ('homes', '#home-a')])
def test_what_is_typed_replaces_the_name_in_the_search_box(phone, path, box):
    """At the end of a press WebKit takes the mark off the text again, and a street typed with a town open was added to its name."""
    page = phone(path, 'en-GB')
    if path == 'homes': page.fill(box, 'Ακαδημίας'); page.locator('[role=option][aria-selected=true]').wait_for(); page.press(box, 'Enter'); page.wait_for_function("document.getElementById('home-a').value.startsWith('Akadimias')")
    else: ready(page, False)
    for press in (page.tap, page.click):
        page.evaluate('document.activeElement.blur()'); before = page.input_value(box); assert before; press(box); page.wait_for_function('n => document.activeElement.selectionEnd - document.activeElement.selectionStart === n', arg=len(before))
        page.keyboard.type('Ερμού'); assert page.input_value(box) == 'Ερμού'; page.locator('[role=option]', has_text='Ermou').first.wait_for()
    assert not page.problems

def test_a_town_is_kept_removed_and_kept_again(phone):
    page = ready(phone('#rafina'), False); page.evaluate("document.getElementById('g-town').open = document.getElementById('feature-town-offline').open = true")
    for _ in range(2): page.click('#offline-keep'); page.click('#offline-drop', timeout=60000)
    page.click('#offline-keep'); page.locator('#offline-drop').wait_for(timeout=60000); page.context.set_offline(True)
    page.goto(page.site); ready(page, False); page.locator('#kept-line').wait_for(); find(page, 'Αραφηνίδων Αλών'); assert not page.problems

def test_the_report_of_a_town_is_ready_to_print(phone):
    page = ready(phone('#lamia'), False); page.evaluate("() => { window.print = () => { window.printed = 1 } }"); page.click('#g-town > summary'); page.click('#sum > summary')  # as a visitor does. With all groups open at once, the lists above came late and moved the button away from the press
    page.wait_for_function("document.getElementById('sum-ask').childElementCount"); page.click('#sum-print'); page.wait_for_function('window.printed', timeout=60000)
    assert page.locator('#paper figure img').evaluate('e => e.naturalWidth') > 500 and not page.problems

def test_the_pages_beside_the_map(phone):
    page = phone('school'); page.select_option('#town-el', 'rafina'); page.wait_for_function("!document.querySelector('#place-el').disabled"); page.select_option('#place-el', index=1); drawn(page, '.pic img')
    page.goto(page.site + 'duel'); page.fill('#street', 'Σόλωνος'); page.locator('#street-list li').first.wait_for(); page.press('#street', 'Enter'); page.locator('.card').first.wait_for()
    page.goto(page.site + 'embed?town=athens&lang=el'); page.locator('html[data-ready]').wait_for(state='attached'); assert not page.problems
