"""A town and a school, hospital or bus stop, chosen without a mouse (site/choice.js), and what a screen reader is told there."""
import json
from pathlib import Path
import pytest
import town_files
from test_access import RULES, focus
from test_streets import AXE

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
# a message is read out only when its place was on the page, shown, before the text came
HEAR = """(() => { window.heard = []; const known = new WeakSet(), look = () => { for (const e of document.querySelectorAll('[role=status]')) if (e.checkVisibility()) known.add(e) };
new MutationObserver(ms => { for (const e of new Set(ms.map(m => (m.target.closest ? m.target : m.target.parentElement)?.closest('[role=status]')))) if (e?.textContent && known.has(e)) heard.push(e.textContent); setTimeout(look, 30) })
.observe(document, { subtree: true, childList: true, characterData: true }) })()"""
NAMES = "() => [...document.querySelectorAll('main:not([hidden]) select')].map(e => [...e.labels].map(l => l.textContent).join())"

LIST = {'school': 'schools', 'hospital': 'health', 'stop': 'stops'}

def on_the_list(visit, own, lang):
    """The choice on top of the list, ready to use."""
    page = visit(390, 844, town='', locale={'en': 'en-GB', 'el': 'el-GR'}[lang]); page.add_init_script(HEAR); page.goto(page.site + LIST[own]); page.wait_for_function('l => !document.getElementById(`town-${l}`).disabled', arg=lang)
    page.wait_for_timeout(100); page.focus(f'#town-{lang}'); return page

def opened(visit, path, **more):
    page = visit(390, 844, town='', **more); page.add_init_script(HEAR); page.goto(page.site + path); page.locator('main:visible #town').wait_for()
    page.wait_for_timeout(100); return page      # HEAR knows a place for messages a moment after it came

@pytest.mark.parametrize('own, lang, down', [('school', 'el', 4), ('hospital', 'en', 3), ('stop', 'en', 3)])      # to a town with a short list. The long ones are in test_place_field.py
def test_the_arrow_keys_reach_every_town_and_every_place(visit, own, lang, down):
    page = on_the_list(visit, own, lang); town, place = f'town-{lang}', f'place-{lang}'
    for _ in range(down): page.keyboard.press('ArrowDown')
    assert focus(page) == town and page.locator(f'#{place}').is_disabled() and page.evaluate('t => document.getElementById(t).selectedIndex', town) == down; third = page.input_value(f'#{town}')
    assert page.evaluate('heard') == [TEXT['school.enter'][lang]]      # once, and not for every line
    page.keyboard.press('Enter'); page.wait_for_function('p => document.activeElement.id === p', arg=place)
    page.keyboard.press('ArrowDown'); page.keyboard.press('ArrowDown'); second = page.input_value(f'#{place}'); assert focus(page) == place and page.url.endswith(f'/{LIST[own]}')
    page.keyboard.press('Shift+Tab'); assert focus(page) == town and page.url.endswith(f'/{LIST[own]}')      # back to the town, without opening anything
    page.keyboard.press('Tab'); page.keyboard.press('Enter'); page.wait_for_url(f'**/{own}*/**'); page.locator('main:visible .found p').first.wait_for()
    assert second.replace(',', '-') in page.url.replace(',', '-') and f'{own}/{third}/' in page.url.replace('#', '/') and not page.problems

def test_a_name_that_is_typed_is_taken_with_the_tab_key(visit):
    page = on_the_list(visit, 'school', 'en'); page.keyboard.type('Raf'); assert focus(page) == 'town-en' and page.input_value('#town-en') == 'rafina' and page.locator('#place-en').is_disabled()
    page.keyboard.press('Tab'); page.wait_for_function("document.activeElement.id === 'place-en'"); assert page.locator('#place-en option').count() > 2 and not page.problems

def test_the_page_of_one_school_waits_for_enter_too(visit):
    page = opened(visit, 'school#rafina', locale='en-GB'); page.focus('#place:enabled'); page.keyboard.press('ArrowDown'); page.keyboard.press('ArrowDown'); second = page.input_value('#place')
    assert focus(page) == 'place' and page.url.endswith('/school#rafina') and page.evaluate('heard') == [TEXT['school.enter']['en']]
    page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.tagName === 'H1'"); assert second.replace(',', '-') in page.url.replace(',', '-') and not page.problems

def test_both_fields_keep_their_names_when_the_language_changes(visit):
    page = opened(visit, 'school#rafina', locale='el-GR'); page.wait_for_function("document.querySelector('main:not([hidden]) #place:enabled')")
    for lang in ('en', 'el'):
        page.click('#lang'); page.wait_for_function("l => document.documentElement.lang === l && document.querySelector('main:not([hidden]) #place:enabled')", arg=lang)
        assert page.evaluate(NAMES) == [TEXT['school.town'][lang], TEXT['school.school'][lang]]
    page.evaluate(AXE.read_text(encoding='utf8')); found = page.evaluate('r => axe.run({ runOnly: r })', RULES); assert [v['id'] for v in found['violations']] == [] and not page.problems

def test_a_link_to_a_place_that_is_gone_says_so_aloud(visit):
    page = opened(visit, 'school#rafina/10.0,10.0', locale='en-GB'); page.wait_for_function("heard.length"); assert page.evaluate('heard') == [TEXT['school.missing']['en']] and not page.problems

def test_a_town_that_does_not_load_leaves_the_focus_in_its_field(visit):
    page = on_the_list(visit, 'school', 'en'); page.route('**/school/rafina.json', lambda r: r.abort()); page.keyboard.type('Raf'); page.keyboard.press('Enter')
    page.wait_for_function('t => heard.at(-1) === t', arg=TEXT['school.not_loaded']['en']); assert focus(page) == 'town-en'

@pytest.mark.parametrize('own', LIST)
def test_who_chose_on_the_list_starts_at_the_name_of_the_place(visit, own):
    page = on_the_list(visit, own, 'en'); page.keyboard.type('Ath'); page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.id === 'place-en-name'"); page.keyboard.press('ArrowDown'); page.keyboard.press('Enter')
    page.wait_for_url(f'**/{own}*/**'); page.wait_for_function("document.activeElement.matches('main:not([hidden]) h1')"); assert page.evaluate('scrollY') == 0 and page.locator('main:visible .found').count() == 1 and not page.problems

def test_who_went_on_with_the_keyboard_stays_there(visit):
    place = json.loads((ROOT / '_site/school/rafina.json').read_text(encoding='utf8'))['places'][0]['at']; page = visit(390, 844, town='', locale='en-GB'); held = []; page.route('**/school/rafina.json', held.append)
    page.goto(f'{page.site}school#rafina/{place[0]},{place[1]}'); page.wait_for_timeout(300); page.keyboard.press('Tab'); held[0].continue_(); page.locator('main:visible .found').wait_for(); page.wait_for_timeout(300); assert focus(page) == 'lang' and not page.problems

def test_the_same_message_is_not_read_out_with_every_letter(visit):
    page = visit(town='chania', locale='en-GB'); page.add_init_script(HEAR); page.reload(); page.locator('#town').wait_for(); held = []; page.route('**/street-names*.json*', lambda route: held.append(route))
    page.focus('#town'); page.keyboard.type('Ki'); page.locator('#town-list li[data-town=kilkis]').wait_for(); page.wait_for_function("document.getElementById('town-none').textContent.startsWith('Loading the street')"); page.evaluate('heard.length = 0')
    for letter in 'ssamou': page.keyboard.type(letter)
    page.wait_for_function("document.getElementById('town').value === 'Kissamou'"); assert page.evaluate("heard.filter(t => t.startsWith('Loading the street')).length") == 0
    for route in held: route.continue_()
    page.locator('#town-list li[data-street]').first.wait_for(); assert page.inner_text('#town-none') == '' or 'Loading' not in page.inner_text('#town-none')

@pytest.mark.parametrize('path', ['schools', 'health', 'stops'])
def test_the_other_language_keeps_the_chosen_town(visit, path):
    page = visit(390, 844, town='', locale='en-GB'); there = lambda lang: page.wait_for_function("l => { const [t, p] = ['town', 'place'].map(n => document.getElementById(`${n}-${l}`)); return t?.value === 'rafina' && !p.disabled; }", arg=lang)
    page.goto(page.site + path); page.wait_for_function("!document.getElementById('town-en').disabled"); page.select_option('#town-en', 'rafina'); there('en')
    page.click('#lang'); there('el'); assert page.locator('#town-el').is_visible() and focus(page) == 'lang'      # both languages are on one page
    page.goto(f'{page.site}el/{path}'); page.wait_for_function("!document.getElementById('town-el').disabled"); page.select_option('#town-el', 'rafina'); there('el')
    page.click('#lang'); page.wait_for_url(f'{page.site}{path}'); there('en'); assert not page.problems      # the Greek edition is a page of its own
