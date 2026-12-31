"""A long list of schools, health services or stops is a box to type a name in (site/place-field.js), and a short one stays a drop-down."""
import json, re
from pathlib import Path
import pytest
import town_files
from test_access import RULES, focus
from test_streets import AXE

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
LIST = {'school': 'schools', 'hospital': 'health', 'stop': 'stops'}
MANY = 12
places = lambda own, town: json.loads((ROOT / f'_site/{own}/{town}.json').read_text(encoding='utf8'))['places']

def chosen(visit, own, town='athens', lang='el', **more):
    """The list with a town chosen, and the field for its places ready."""
    page = visit(390, 844, town='', locale={'en': 'en-GB', 'el': 'el-GR'}[lang], **more); page.goto(page.site + LIST[own]); page.wait_for_function('l => !document.getElementById(`town-${l}`).disabled', arg=lang)
    page.select_option(f'#town-{lang}', town); page.wait_for_function('l => document.activeElement.id.startsWith(`place-${l}`)', arg=lang); return page

def names(page): return page.locator('main:visible [role=option]:visible').all_inner_texts()

@pytest.mark.parametrize('own', LIST)
def test_a_long_list_is_typed_in_and_a_short_one_chosen_from(visit, own):
    index = {f.stem: len(places(own, f.stem)) for f in (ROOT / f'_site/{own}').glob('*.json')}; short = next(t for t in sorted(index) if 0 < index[t] <= MANY)
    page = chosen(visit, own); assert index['athens'] > MANY and focus(page) == 'place-el-name' and not page.locator('#place-el').is_visible() and page.get_by_role('combobox', name=TEXT.get(f'{own}.school', TEXT['school.school'])['el'], exact=True).count() == 1
    page.click('#place-el-name'); assert len(names(page)) == index['athens']      # nothing typed: all of them, as in the drop-down
    page.select_option('#town-el', short); page.wait_for_function("document.activeElement.id === 'place-el'"); assert page.locator('#place-el-name').count() == 0 and page.locator('#place-el option').count() == index[short] + 1 and not page.problems

@pytest.mark.parametrize('lang, typed, wanted', [('el', '5ο ΔΣ', r'^5[οo] .*Δημοτικ'), ('el', '5 δημ σχ', r'^5[οo] .*Δημοτικ'), ('el', 'ΓΕΛ', '[Λλ][ύή]κει|ΓΕΛ'), ('el', '3ο ΕΠΑΛ Αθηνών', '3ο ΕΠΑΛ'), ('el', '56', r'\b56ο'), ('en', '56 high school', r'\b56o'), ('en', 'dimotiko 50', r'\b50o .*Dimotik'), ('en', 'italian', None)])
def test_short_forms_and_latin_letters_find_a_school(visit, lang, typed, wanted):
    page = chosen(visit, 'school', lang=lang); page.keyboard.type(typed)
    if not wanted: assert names(page) == [] and page.locator('main:visible .msg').inner_text() == TEXT['school.none'][lang]
    else: found = names(page); assert 0 < len(found) < 60 and all(re.search(wanted, n) for n in found), found
    assert not page.problems

def test_every_school_is_found_by_its_whole_name(visit):
    page = chosen(visit, 'school'); page.click('#place-el-name'); assert page.evaluate("""() => {
      const box = document.getElementById('place-el-name'), all = [...document.querySelectorAll('#place-el-name-list li')].map(e => e.textContent);
      return all.filter(n => { box.value = n.replace(/,.*/, ''); box.dispatchEvent(new Event('input')); return ![...document.querySelectorAll('#place-el-name-list li')].some(e => e.textContent === n); }); }""") == []

@pytest.mark.parametrize('own, typed', [('school', '56ο ΓΕΛ'), ('hospital', 'Αρεταίειο'), ('stop', 'Αντιγόνης')])
def test_enter_opens_the_place_and_back_leads_to_an_empty_field(visit, own, typed):
    page = chosen(visit, own); page.keyboard.type(typed); first = names(page)[0]; page.keyboard.press('Enter'); page.wait_for_url(f'**/{own}*/**'); page.locator('main:visible .found p').first.wait_for()
    assert page.inner_text('main:visible h1') == first and f'{own}/athens/' in page.url.replace('#', '/') and not page.problems

def test_the_keyboard_walks_through_the_list_and_an_empty_field_opens_nothing(visit):
    page = chosen(visit, 'school'); page.keyboard.press('Enter'); assert page.url.endswith('/schools')
    page.keyboard.press('ArrowDown'); page.keyboard.press('ArrowDown'); marked = page.locator('[role=option][aria-selected=true]'); second = marked.inner_text(); assert names(page).index(second) == 1 and page.get_attribute('#place-el-name', 'aria-activedescendant') == marked.get_attribute('id')
    page.keyboard.press('Escape'); assert names(page) == []; page.keyboard.press('Shift+Tab'); assert focus(page) == 'town-el' and page.url.endswith('/schools') and not page.problems

def test_the_page_of_one_school_has_the_same_field(visit):
    page = visit(390, 844, town='', locale='el-GR'); at = next(p['at'] for p in places('school', 'athens') if p['streets']); page.goto(f'{page.site}school#athens/{at[0]},{at[1]}'); before = page.url; page.locator('.pic img').wait_for()
    page.click('#place-name'); page.keyboard.type('56ο ΓΕΛ'); first = names(page)[0]; page.locator('[role=option]:visible').first.click(); page.wait_for_function("n => document.querySelector('main:not([hidden]) h1').textContent === n", arg=first); assert page.url != before and not page.problems

def test_without_the_scripts_of_the_search_the_list_stays_a_drop_down(visit):
    page = visit(390, 844, town='', locale='el-GR'); page.route('**/find.js', lambda r: r.abort()); page.goto(page.site + 'schools'); page.wait_for_function("!document.getElementById('town-el').disabled")
    page.select_option('#town-el', 'athens'); page.wait_for_function("document.activeElement.id === 'place-el'"); assert page.locator('#place-el option').count() == len(places('school', 'athens')) + 1

@pytest.mark.parametrize('path, field', [('schools', '#place-en-name'), ('school#athens', '#place-name')])
@pytest.mark.parametrize('scheme', ['light', 'dark'])
def test_the_checker_finds_nothing_and_it_fits_a_small_phone(visit, path, field, scheme):
    page = visit(320, 640, town='', locale='en-GB'); page.emulate_media(color_scheme=scheme); page.goto(page.site + path)
    if path == 'schools': page.wait_for_function("!document.getElementById('town-en').disabled"); page.select_option('#town-en', 'athens')
    page.locator(field).wait_for(); page.click(field); page.keyboard.type('high school'); assert names(page) and page.evaluate('document.documentElement.scrollWidth') <= 320
    page.evaluate(AXE.read_text(encoding='utf8')); found = page.evaluate('r => axe.run({ runOnly: r })', RULES); assert [(v['id'], v['nodes'][0]['html'][:150]) for v in found['violations']] == [] and not page.problems

@pytest.mark.parametrize('town', ['lykovrysi-pefki', 'elliniko-argyroupoli', 'stavroupoli'])
def test_enter_after_a_whole_name_takes_that_school(visit, town):
    """Enter takes the first of the list. In Λυκόβρυση-Πεύκη the name of the town made "1ο Γυμνάσιο Πεύκης" fit that of Λυκόβρυση too, which came first. The whole line counts, also with the names of several schools on the same grounds."""
    page = chosen(visit, 'school', town); page.click('#place-el-name'); wrong = page.evaluate("""() => {
      const box = document.getElementById('place-el-name'), all = [...document.querySelectorAll('#place-el-name-list li')].map(e => e.textContent), first = n => { box.value = n; box.dispatchEvent(new Event('input')); return document.querySelector('#place-el-name-list li')?.textContent; };
      return all.map(n => [n, first(n)]).filter(([n, got]) => n !== got); }""")
    assert wrong == [] and not page.problems

def test_part_of_a_name_leaves_the_order_of_the_list(visit):
    page = chosen(visit, 'school', 'lykovrysi-pefki'); page.keyboard.type('δημοτικό'); found = names(page); order = [int(re.match(r'\d+', n)[0]) for n in found if re.match(r'\d', n)]; assert len(order) > 4 and order == sorted(order) and not page.problems
