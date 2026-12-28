"""A town and a school, hospital or bus stop, chosen without a mouse (site/choice.js), and what a screen reader is told there."""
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

def opened(visit, path, **more):
    page = visit(390, 844, town='', **more); page.add_init_script(HEAR); page.goto(page.site + path); page.locator('main:visible #town').wait_for()
    page.wait_for_timeout(100); return page      # HEAR knows a place for messages a moment after it came

@pytest.mark.parametrize('own, locale', [('school', 'el-GR'), ('hospital', 'en-GB'), ('stop', 'en-GB')])
def test_the_arrow_keys_reach_every_town_and_every_place(visit, own, locale):
    page = opened(visit, own, locale=locale); page.focus('#town'); lang = locale[:2]
    for _ in range(3): page.keyboard.press('ArrowDown')
    third = page.eval_on_selector('#town', 'e => e.value'); assert focus(page) == 'town' and '#' not in page.url and page.evaluate('document.getElementById("town").selectedIndex') == 3
    assert page.evaluate('heard') == [TEXT['school.enter'][lang]]      # once, and not for every line
    page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.id === 'place'"); assert page.url.endswith(f'/{own}#{third}')
    page.keyboard.press('ArrowDown'); page.keyboard.press('ArrowDown'); second = page.input_value('#place'); assert focus(page) == 'place' and page.url.endswith(f'#{third}')
    page.keyboard.press('Shift+Tab'); assert focus(page) == 'town' and page.url.endswith(f'#{third}')      # back to the town, without opening anything
    page.keyboard.press('Tab'); page.keyboard.press('Enter'); page.wait_for_function("document.activeElement.tagName === 'H1'")
    assert second.replace(',', '-') in page.url.replace(',', '-') and not page.problems

def test_a_name_that_is_typed_is_taken_with_the_tab_key(visit):
    page = opened(visit, 'school', locale='en-GB'); page.focus('#town'); page.keyboard.type('Raf'); assert focus(page) == 'town' and page.input_value('#town') == 'rafina'
    page.keyboard.press('Tab'); page.wait_for_function("document.activeElement.id === 'place'"); assert page.url.endswith('/school#rafina') and page.locator('#place option').count() > 2 and not page.problems

def test_both_fields_keep_their_names_when_the_language_changes(visit):
    page = opened(visit, 'school#rafina', locale='el-GR'); page.wait_for_function("document.querySelector('main:not([hidden]) #place:enabled')")
    for lang in ('en', 'el'):
        page.click('#lang'); page.wait_for_function("l => document.documentElement.lang === l && document.querySelector('main:not([hidden]) #place:enabled')", arg=lang)
        assert page.evaluate(NAMES) == [TEXT['school.town'][lang], TEXT['school.school'][lang]]
    page.evaluate(AXE.read_text(encoding='utf8')); found = page.evaluate('r => axe.run({ runOnly: r })', RULES); assert [v['id'] for v in found['violations']] == [] and not page.problems

def test_a_link_to_a_place_that_is_gone_says_so_aloud(visit):
    page = opened(visit, 'school#rafina/10.0,10.0', locale='en-GB'); page.wait_for_function("heard.length"); assert page.evaluate('heard') == [TEXT['school.missing']['en']] and not page.problems

def test_a_town_that_does_not_load_leaves_the_focus_in_its_field(visit):
    page = opened(visit, 'school', locale='en-GB'); page.route('**/school/rafina.json', lambda r: r.abort()); page.focus('#town'); page.keyboard.type('Raf'); page.keyboard.press('Enter')
    page.wait_for_function('t => heard.at(-1) === t', arg=TEXT['school.not_loaded']['en']); assert focus(page) == 'town'
