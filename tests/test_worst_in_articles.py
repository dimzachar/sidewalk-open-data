"""The ten worst streets inside somebody else's article: the same list as on /worst/<town>, with its rule, its source and the way back in sight."""
import json, re
from pathlib import Path
import pytest
import build_worst as W, town_files
from test_embed import article, code, loaded, read      # article is a fixture
from figures import figure

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
LISTS = sorted(f.stem for f in (SITE / 'worst').iterdir())

def test_it_says_what_the_page_of_the_list_says():
    assert sorted(f.stem for f in (SITE / 'embed/worst').iterdir()) == LISTS
    for town in LISTS:
        page, x = (SITE / f'worst/{town}.html').read_text(encoding='utf8'), read(f'embed/worst/{town}.json')
        for lang in ('el', 'en'):
            main = W.html.unescape(re.search(rf'<main lang="{lang}".*?</main>', page, re.S)[0]); w = x[lang]
            assert re.findall(r'<h2>([^<]*)</h2><b>([\d.]+) .*?<p class="widths">(.*?)</p>', main) == [(r['name'], figure(r['bad'], lang), r['widths'][0].upper() + r['widths'][1:]) for r in w['rows']] and len(w['rows']) == W.TOP, town
            assert w['rule'] in main and TEXT['worst.unread'][lang] in w['from']
            for part in w['from'].split(TEXT['worst.unread'][lang]): assert part.strip() and part.strip() in main, (town, part)
            assert all(r['href'][1:] in main for r in w['rows'])

@pytest.mark.parametrize('town, lang', [('athens', 'el'), ('acharnes', 'en')])
def test_a_list_in_an_article(article, site, town, lang):
    page = article(code(site, f'town={town}&lang={lang}&list=worst', W.TALL)); w = read(f'embed/worst/{town}.json')[lang]; m = loaded(page)
    assert [m.locator(s).inner_text() for s in ('h1', '#say', '#more', '#from')] == [w[k] for k in ('name', 'title', 'rule', 'from')] and m.locator('#map').is_hidden()
    assert m.locator('#list .name').all_inner_texts() == [r['name'] for r in w['rows']] and m.locator('#keys li').count() == 2
    assert all(u.startswith(site.url) and '/api/' not in u for _, u in page.asked[1:]) and page.context.cookies() == []
    with page.context.expect_page() as new: m.locator('#list a').first.click()
    new.value.wait_for_function('() => document.querySelector("#card h3")?.textContent'); assert new.value.locator('#card h3').inner_text() in [read(f'embed/worst/{town}.json')[l]['rows'][0]['name'] for l in ('el', 'en')]
    with page.context.expect_page() as new: m.locator('#open').click()
    new.value.wait_for_url(f'**/worst/{town}?lang={lang}'); assert new.value.locator('main:visible').get_attribute('lang') == lang and not page.problems

def test_every_list_fits_a_phone_at_the_height_of_the_code(browser, site):
    page = browser.new_page(viewport={'width': 320, 'height': W.TALL}); wrong = []
    for town in LISTS:
        for lang in ('el', 'en'):
            page.goto(f'{site.url}embed?town={town}&lang={lang}&list=worst'); page.locator('html[data-ready]').wait_for(state='attached')
            size = page.evaluate('[document.documentElement.scrollWidth, document.documentElement.scrollHeight]')
            if size != [320, W.TALL]: wrong.append((town, lang, size))
    page.close(); assert not wrong

def test_a_town_without_a_list_shows_its_map_and_says_so(article, site):
    m = article(code(site, 'town=lamia&lang=el&list=worst')).map; m.locator('html[data-ready]').wait_for(state='attached')
    assert m.locator('#more').inner_text() == TEXT['embed.no_list']['el'] and m.locator('#map').is_visible() and m.locator('#list').is_hidden() and m.locator('h1').inner_text() == TEXT['area.lamia']['el']

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_page_of_a_list_gives_the_code(visit, article, locale):
    page = visit(390, 844, town='', locale=locale); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); page.goto(page.site + 'worst/rafina'); lang = locale[:2]
    fold = page.locator('main:visible .fold', has=page.locator('.code')); assert fold.locator('.code').is_hidden(); fold.locator('summary').click()
    given = fold.locator('.code').input_value(); fold.locator('.copy-code').click(); page.wait_for_function('t => [...document.querySelectorAll(".told")].some(e => e.textContent === t)', arg=TEXT['sharing.embed_copied'][lang])
    assert page.evaluate('navigator.clipboard.readText()') == given and page.site in given and page.evaluate('document.documentElement.scrollWidth') <= 390
    assert loaded(article(given)).locator('h1').inner_text() == read('embed/worst/rafina.json')[lang]['name'] and not page.problems
