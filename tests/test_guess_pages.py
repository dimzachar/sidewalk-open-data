"""The search boxes of /homes, /duel and /compare offer the nearest names when nothing was found, with the same code as the map (site/guess.js)."""
import re
import pytest
from test_choice import HEAR
from test_guess import LEAD
from test_map import TEXT

def box(visit, path, lang='en', size=(390, 844)):
    """The first box of the page. guesses holds how often guess.js was asked for."""
    page = visit(*size, town='', locale={'en': 'en-GB', 'el': 'el-GR'}[lang]); page.guesses = []; page.on('request', lambda r: page.guesses.append(r.url) if 'guess.js' in r.url else None)
    page.goto(page.site + ('el/' if lang == 'el' else '') + path)
    if path == 'compare': page.evaluate("() => { const d = [...document.querySelectorAll('main:not([hidden]) details')].find(e => e.querySelector('.mine')); for (let e = d; e; e = e.parentElement) if (e.localName === 'details') e.open = true; }")
    field = page.locator('main:not([hidden]) .mine input' if path == 'compare' else '.tool input[role=combobox]').first; field.wait_for(); page.field = field; return page

def guess(page, typed, lang='en'):
    page.field.fill(typed); page.locator('[role=listbox][data-lead]').wait_for(); names = page.locator('[role=listbox][data-lead] li')
    said = page.locator('.msg', has_text=LEAD(lang)); assert page.locator('[role=listbox][data-lead]').get_attribute('data-lead') == LEAD(lang) and said.count() == 1      # seen in the list, and read out from the line below the box
    assert 0 < names.count() <= 5 and not page.locator('[role=listbox][data-lead] [aria-selected=true]').count(); return names

@pytest.mark.parametrize('path', ['homes', 'duel', 'compare'])
def test_a_slip_brings_the_nearest_names_and_only_then(visit, path):
    page = box(visit, path); page.field.fill('Ακαδημίας'); page.locator('[role=option]').first.wait_for(); page.wait_for_function("document.querySelector('[role=option][aria-selected=true]')"); assert not page.guesses
    names = guess(page, 'Ακαδμίας'); assert names.first.get_attribute('data-name') == 'Ακαδημίας' and len(page.guesses) == 1
    here = page.url; page.field.press('Enter'); assert names.first.is_visible() and page.url == here and page.field.input_value() == 'Ακαδμίας'      # Enter takes no guess
    page.field.press('ArrowUp'); assert names.last.get_attribute('aria-selected') == 'true'; page.field.press('ArrowDown'); assert names.first.get_attribute('aria-selected') == 'true'
    page.field.press('Enter'); page.wait_for_function("([from, typed]) => location.href !== from || [...document.querySelectorAll('.tool input[role=combobox]')].every(e => e.value !== typed)", arg=[here, 'Ακαδμίας']); assert not page.problems

def test_what_is_found_again_and_what_nothing_is_near(visit):
    page = box(visit, 'homes'); guess(page, 'Ακαδμίας'); page.field.fill('Ερμού'); page.locator('[role=listbox]:not([data-lead]) li').first.wait_for()
    page.evaluate("() => { self.looked = 0; const near = Guess.near; Guess.near = (...a) => { const found = near(...a); self.looked++; return found; }; }")
    page.field.fill('Qwrtzp'); page.wait_for_function('self.looked'); assert page.locator('[role=listbox]:visible').count() == 0 and page.locator('.msg', has_text=TEXT['homes.none']['en']).count() == 1
    page.field.fill('Κυψλη'); page.locator('[role=listbox][data-lead] li[data-name="Κυψέλη"]').first.wait_for(); assert len(page.guesses) == 1 and not page.problems

def test_each_box_offers_only_what_it_takes(visit):
    """A street is looked for on /compare, so a neighbourhood or a town by itself is no help there."""
    page = box(visit, 'compare'); guess(page, 'Ακαδμίας'); found = page.evaluate("() => { const near = Guess.near; self.given = []; Guess.near = (...a) => { const f = near(...a); given.push([a[0].areas.length, f.some(o => o.area || (!o.street && !o.missing))]); return f; }; }"); assert found is None
    for typed in ('Θεσσαλονκη', 'Κυψλη'): n = page.evaluate('given.length'); page.field.fill(typed); page.wait_for_function('n => given.length > n', arg=n)
    assert page.evaluate('given') == [[0, False]] * 2 and not page.problems

def test_without_the_file_the_line_says_that_nothing_was_found(visit):
    page = box(visit, 'homes'); page.route('**/guess.js', lambda r: r.abort())
    with page.expect_event('requestfailed', lambda r: 'guess.js' in r.url): page.field.fill('Ακαδμίας')
    page.locator('.msg', has_text=TEXT['homes.none']['en']).wait_for(); assert not page.problems

@pytest.mark.parametrize('path', ['homes', 'duel', 'compare'])
def test_a_guess_fits_in_greek_on_a_small_phone(visit, path):
    page = box(visit, path, 'el', (360, 780)); names = guess(page, 'Ακαδμίας', 'el'); assert not re.search('[A-Za-z]', ' '.join(names.all_inner_texts())) and page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems

def test_the_keyboard_goes_on_from_the_field_after_a_choice(visit):
    page = box(visit, 'homes'); page.add_init_script(HEAR); page.reload(); page.field.wait_for(); page.wait_for_function("[...document.querySelectorAll('.tool .msg')].length && window.heard"); page.field.press_sequentially('Ακαδμίας'); page.locator('[role=listbox][data-lead]').wait_for()
    none = page.evaluate("t => heard.filter(x => x === t).length", TEXT['homes.none']['en']); assert none <= 1      # it was read out with every letter
    page.field.press('ArrowDown'); page.field.press('Enter'); page.wait_for_function("document.querySelector('.tool input[role=combobox]').value.includes('Athens')")
    assert page.evaluate("document.activeElement === document.querySelector('.tool input[role=combobox]')") and page.locator('[role=listbox]:visible').count() == 0      # the focus was lost before
    page.keyboard.press('Tab'); page.wait_for_function("document.activeElement.matches('.tool input')"); assert not page.problems
