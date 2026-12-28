"""The pages that are easily taken for each other are joined: tabs between them, one link for each group on the map, and the choice of a school, hospital or stop on top of its list."""
import re
from pathlib import Path
import pytest
import page_folds, town_files

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
ONE = {'schools': 'school', 'health': 'hospital', 'stops': 'stop'}

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('group', page_folds.TABS, ids=lambda g: g[0])
def test_the_tabs_lead_from_each_page_to_the_others(visit, group, locale):
    page = visit(320, 640, town='', locale=locale); el = locale[:2] == 'el'; page.goto(f"{page.site}{'el/' if el else ''}{group[0]}")
    for name in (*group[1:], group[0]):
        page.locator('main:visible .tabs').get_by_role('link', name=TEXT[f'tabs.{name}'][locale[:2]], exact=True).click(); page.wait_for_url(f"**/{'el/' if el else ''}{name}")
        assert page.locator('main:visible .tabs [aria-current=page]').inner_text() == TEXT[f'tabs.{name}'][locale[:2]] and page.evaluate('document.documentElement.scrollWidth') <= 320
    assert not page.problems

def test_the_map_links_each_group_once():
    links = re.search(r'id="g-pages".*?</details>', (ROOT / 'site/index.html').read_text(encoding='utf8'), re.S)[0]; to = re.findall('href="([^"]+)"', links)
    for group in page_folds.TABS: assert [t for t in to if t in group] == [group[0]]
    assert not set(to) & set(ONE.values())

@pytest.mark.parametrize('whole', ONE)
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_the_old_address_of_a_choice_leads_to_the_list(visit, whole, locale):
    page = visit(390, 844, town='', locale=locale); page.goto(page.site + ONE[whole]); page.wait_for_url(re.compile(f'/{whole}$')); lang = locale[:2]
    page.wait_for_function('l => !document.getElementById(`town-${l}`).disabled', arg=lang); assert page.inner_text('main:visible h1') == TEXT[f'{whole}.heading'][lang] and page.locator(f'#place-{lang}').is_disabled() and not page.problems

def test_a_choice_that_did_not_load_says_so_and_can_be_made_again(visit):
    page = visit(390, 844, town=''); page.goto(page.site + 'schools'); page.wait_for_function("!document.querySelector('#town-en').disabled"); page.route('**/school/rafina.json', lambda r: r.abort())
    page.select_option('#town-en', 'rafina'); page.wait_for_function("t => document.querySelector('main:not([hidden]) .choose [role=status]').textContent === t", arg=TEXT['school.not_loaded']['en']); page.unroute('**/school/rafina.json')
    page.select_option('#town-en', 'rafina'); page.wait_for_function("!document.querySelector('#place-en').disabled"); assert page.locator('#place-en option').count() > 1 and page.inner_text('main:visible .choose [role=status]') == ''

def test_every_text_of_the_tabs_is_used():
    assert {k for k in TEXT if k.startswith('tabs.')} == {f'tabs.{p}' for group in page_folds.TABS for p in (*group, f'{group[0]}.group')}
