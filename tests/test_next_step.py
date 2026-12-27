"""From "I can't pass here" to the municipality: what follows a press, what a neighbour finds who gets the link, and the letter at the end of it."""
import re
from pathlib import Path
import pytest
import town_files
from conftest import find
from test_cant_pass import STREET, answers, numbers
from test_map import english, ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
LETTER = '#feature-street-ask-town'

def phone(visit, locale='en-GB', share=True):
    page = visit(390, 844, locale=locale); numbers(page); page.sent = answers(page, 201, {'n': None, 'since': '2026-12-27'})
    page.add_init_script('navigator.share = async x => { self.shared = x.text; };' if share else 'delete Navigator.prototype.share;'); page.reload(); return ready(page)

def follow(page, link):
    page.evaluate('delete self.shared'); page.goto('about:blank'); page.goto(link); page.wait_for_function("document.querySelector('#card h3')")

def message(page): page.wait_for_function('self.shared'); return page.evaluate('self.shared')

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_press_leads_to_the_neighbours_and_they_find_the_button_on_top(visit, locale):
    page = phone(visit, locale); find(page, STREET); assert page.locator('#cant-next').count() == 0       # nothing more to choose from before the press
    page.click('#cant-press'); page.click('#cant-ask'); text = message(page); start, link = text.split('\n')
    assert STREET in start and link.endswith('&ask') and link.startswith(f'{page.site}agios-nikolaos?street=')
    page.evaluate("localStorage.removeItem('cannot_pass')"); follow(page, link); page.locator('#cant-press').wait_for()
    assert page.inner_text('#cant p').strip() == TEXT['cant-pass.asked'][locale[:2]] and page.inner_text('#card h3') == STREET and not re.search('ask$', page.url)
    assert page.get_attribute('#street-act', 'open') is None and page.locator('#cant-press').bounding_box()['y'] + 44 < 844       # in sight, with every group closed
    page.click('#cant-press'); page.locator('#cant-write').wait_for(); assert len(page.sent) == 2
    page.click('#lang'); page.locator('#cant-write').wait_for(); assert page.locator('#cant').count() == page.locator('#cant-next').count() == 1 and page.locator('#cant.asked').count() == 1
    if locale == 'en-GB': assert not english(page)
    page.click('#cant-write'); page.wait_for_selector('#ask-body'); assert STREET in page.input_value('#ask-body')       # from there the letter is one press away
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_the_letter_opens_from_the_press_and_asks_the_neighbours_to_write_too(visit):
    page = phone(visit); find(page, STREET); page.click('#cant-press'); page.locator('#cant-ask').wait_for(); assert page.locator('#cant-write').count() == 0       # the letter already stands below
    page.click(f'{LETTER} summary'); page.wait_for_selector('#ask-body'); assert page.locator('#ask-more').is_hidden()
    page.evaluate("document.addEventListener('click', e => e.target.closest('#ask-mail') && e.preventDefault())"); page.click('#ask-mail'); page.click('#ask-neighbour'); text = message(page)
    assert STREET in text and text.endswith('&write')
    follow(page, text.split('\n')[1]); page.wait_for_selector('#ask-body'); assert STREET in page.input_value('#ask-body') and page.locator('#cant.asked').count() == 0
    page.wait_for_function(f"(y => y >= 0 && y < 600)(document.querySelector('{LETTER}').getBoundingClientRect().top)")
    other = 'Ακτή Ιωσήφ Κουνδούρου'; find(page, other); page.locator('#cant-press').wait_for(); assert page.locator('#cant.asked').count() == 0 and not page.problems

def test_the_message_is_copied_where_the_browser_cannot_send_and_the_steps_come_back(visit):
    page = phone(visit, share=False); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); find(page, STREET); page.click('#cant-press'); page.click('#cant-ask')
    page.wait_for_function('t => document.querySelector("#cant-next .s").textContent === t', arg=TEXT['cant-pass.copied']['en']); assert page.evaluate('navigator.clipboard.readText()').endswith('&ask')
    page.reload(); ready(page); find(page, STREET); page.locator('#cant-ask').wait_for(); assert page.locator('#cant-press').is_disabled()
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw Error('no'); }; }"); page.click('#cant-ask'); page.locator('#cant-next input').wait_for()
    assert page.input_value('#cant-next input').endswith('&ask') and not page.problems

def test_a_refused_press_offers_no_next_step(visit):
    page = phone(visit); page.unroute('**/api/cant-pass'); answers(page, 500, {'code': None}); find(page, STREET); page.click('#cant-press')
    page.wait_for_function('t => document.getElementById("cant-msg").textContent === t', arg=TEXT['cant-pass.failed']['en']); assert page.locator('#cant-next').count() == 0
