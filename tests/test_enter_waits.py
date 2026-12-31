"""Whoever types a street on /homes, /duel or /compare and presses Enter before the street names have come gets that street as soon as they are there, as on the map."""
import json
from pathlib import Path
import pytest

TEXT = json.loads((Path(__file__).parent.parent / 'site/text/homes.json').read_text(encoding='utf8'))
BOXES = {'homes': '#home-a', 'duel': '#street', 'compare': '#mine-rafina-en'}

def opened(visit, name):
    """The page with its box open and the street names held back, and the function that lets them through."""
    page = visit(390, 844, town=''); held = []; page.route('**/street-names.json', lambda r: held.append(r)); page.goto(page.site + name)
    if name == 'compare': page.locator('#rafina-en summary').click()
    page.locator(BOXES[name]).wait_for(); page.focus(BOXES[name])
    def come(how=lambda r: r.continue_()):
        while not held: page.wait_for_event('request')
        while held: how(held.pop())
    return page, come

@pytest.mark.parametrize('name', BOXES)
def test_enter_waits_for_the_street_names(visit, name):
    page, come = opened(visit, name); page.keyboard.type('Ναρκίσσου Ραφήνα'); page.keyboard.press('Enter'); come()
    if name == 'compare': page.wait_for_url('**/#rafina/**')
    elif name == 'duel': page.wait_for_url('**/duel#mine=rafina,*')
    else: page.wait_for_function("document.querySelector('#home-a').value.endsWith(', Rafina')")
    assert not page.problems

def test_letters_typed_after_enter_take_it_back(visit):
    page, come = opened(visit, 'duel'); page.keyboard.type('Ναρκίσσου'); page.keyboard.press('Enter'); page.keyboard.type(' Ραφήνα'); come()
    page.locator('#street-list li').first.wait_for(); assert '#mine' not in page.url and page.input_value('#street') == 'Ναρκίσσου Ραφήνα' and not page.problems
    page.keyboard.press('Enter'); page.wait_for_url('**/duel#mine=rafina,*')

def test_enter_before_names_that_fail_to_come_says_so_and_chooses_nothing(visit):
    page, come = opened(visit, 'homes'); page.keyboard.type('Ναρκίσσου Ραφήνα'); page.keyboard.press('Enter')
    page.route('**/street-names.json', lambda r: r.abort()); come(lambda r: r.abort())      # the page asks for a lost file once more by itself
    page.wait_for_function("t => document.querySelector('main:not([hidden]) .msg').textContent === t", arg=TEXT['homes.not_loaded']['en']); assert '#' not in page.url
    page.unroute('**/street-names.json'); page.keyboard.type(' '); page.keyboard.press('Enter'); page.wait_for_function("document.querySelector('#home-a').value.endsWith(', Rafina')")
