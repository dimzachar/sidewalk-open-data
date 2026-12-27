"""The page about what is new: a file for each item, both languages, links that lead somewhere, and a feed that says the same."""
import json, re, shutil
import xml.etree.ElementTree as ET
from pathlib import Path
import pytest
import build_news, town_files
from test_text import same

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
ITEMS = build_news.load(ROOT / 'data')
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')

@pytest.mark.parametrize('item', ITEMS, ids=lambda x: x['id'])
def test_an_item_says_the_same_in_both_languages_and_leads_somewhere(item):
    same(item['en'], item['el'], item['id'])
    assert re.search('[α-ωά-ώ]', item['el'])
    assert item.get('page', '.') == '.' or (SITE / f"{item['page']}.html").exists()

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_page_and_the_feed_hold_every_item_with_the_newest_first(lang):
    main = re.search(rf'<main lang="{lang}".*?</main>', (SITE / 'news.html').read_text(encoding='utf8'), re.S)[0]
    assert sorted(re.findall('data-item="([^"]+)"', main)) == sorted(x['id'] for x in ITEMS) and '{' not in main
    days = re.findall('datetime="([^"]+)"', main); assert days == sorted(set(days), reverse=True)
    feed = ET.parse(SITE / f'news-{lang}.xml').getroot().findall('channel/item')
    assert [(i.findtext('guid'), i.findtext('title')) for i in feed] == [(x['id'], x[lang]) for x in ITEMS]
    assert all(i.findtext('link').startswith(build_news.SITE + '/') for i in feed)

GOOD = {'kind': 'town', 'towns': ['athens'], 'en': 'New.', 'el': 'Νέο.'}

@pytest.mark.parametrize('name, change, says', [
    ('2027-01-02-a', {}, None), ('new-town', {}, 'is not named'), ('2027-02-30-a', {}, 'does not exist'), ('2027-01-02-a', {'kind': 'idea'}, 'no "kind"'), ('2027-01-02-a', {'el': ''}, 'both languages'),
    ('2027-01-02-a', {'towns': ['atlantis']}, 'not on the map: atlantis'), ('2027-01-02-a', {'page': 'compare'}, 'either "towns" or a "page"')])
def test_a_mistake_in_an_item_stops_the_build(tmp_path, name, change, says):
    shutil.copytree(ROOT / 'data/towns', tmp_path / 'towns'); (tmp_path / 'news').mkdir()
    (tmp_path / 'news/2026-12-26-old.json').write_text(json.dumps(GOOD), encoding='utf8')
    (tmp_path / f'news/{name}.json').write_text(json.dumps({**GOOD, **change}), encoding='utf8')
    if not says:
        assert [x['id'] for x in build_news.load(tmp_path)] == [name, '2026-12-26-old']; return
    with pytest.raises(SystemExit, match=says): build_news.load(tmp_path)

@pytest.mark.parametrize('locale, lang, width', [('en-GB', 'en', 1280), ('el-GR', 'el', 360)])
def test_visitors_reach_it_from_the_map_and_go_on_to_a_town(visit, locale, lang, width):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[href="news"]'); page.wait_for_url('**/news')
    assert page.inner_text('main:visible h1') == TEXT['news.title'][lang] == page.title()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('#lang'); other = {'en': 'el', 'el': 'en'}[lang]
    assert page.inner_text('main:visible h1') == TEXT['news.title'][other]
    town = page.locator('main:visible a[href="./#lamia"]').first
    if not town.is_visible(): page.locator('main:visible details', has=page.locator('a[href="./#lamia"]')).first.locator('summary').click()      # only the newest items are open
    town.click(); page.wait_for_function("document.getElementById('town').dataset.town === 'lamia'")
    assert not page.problems
