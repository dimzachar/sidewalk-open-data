"""The ten worst streets of a town: counted from surveyed widths only, the same on the page and the picture, and a way from each to the letter."""
import json, re
from pathlib import Path
import pytest
from PIL import Image
import build_town_pictures as B, build_worst as W, town_files
from test_map import ready
from figures import figure

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
FILES, TEXT = town_files.files(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
LISTS = {f.stem for f in (SITE / 'worst').iterdir()}
stretches = lambda town: json.loads((SITE / f'data/v1/towns/{town}.json').read_text(encoding='utf8'))['stretches']
page_of = lambda town: (SITE / f'worst/{town}.html').read_text(encoding='utf8')

def stretch(name, left, right, long=60, at=0, **more):
    side = lambda which, w: {'part': 'sidewalk', 'state': 'existing', 'kind': 'surveyed', 'side': which, 'source': 's', **({'figure': 'none', 'min_m': 0, 'max_m': 0} if w == 0 else {'figure': 'single', 'min_m': w, 'max_m': w})}
    return {'id': f'{name}-{at}', 'street_name': name, 'on_foot': None, 'length_m': long, 'line': [[24, 38 + at / 1000], [24, 38.0005 + at / 1000]], 'widths': [side(n, w) for n, w in (('left', left), ('right', right)) if w is not None], **more}

def test_only_metres_without_a_good_side_count():
    found = W.streets([stretch('a', 1, 0), stretch('a', 0, 0, at=1), stretch('a', 1, 2, at=2), stretch('a', 0, None, at=3), stretch('b', 1.5, .5), stretch('c', 0, 0, on_foot='steps'), stretch(None, 0, 0)], 1.5)
    assert [(x['name'], x['bad'], x['none'], x['read'], x['all'], x['worst']['id']) for x in found] == [('a', 120, 60, 180, 240, 'a-1')]

def test_two_streets_with_one_name_stay_apart(): assert [x['bad'] for x in W.streets([stretch('a', 0, 0), stretch('a', 0, 0, at=9)], 1.5)] == [60, 60]

def test_the_middle_of_a_divided_road_is_no_missing_sidewalk():
    a, b = stretch('a', 1, 0), stretch('a', 0, 1, at=1); b['line'] = [[24.0001, y] for _, y in a['line']]; assert W.streets([a, b], 1.5) == []
    b['line'] = [[24.002, y] for _, y in a['line']]; assert W.streets([a, b], 1.5)[0]['bad'] == 120

def test_only_surveyed_towns_with_ten_streets_have_a_list():
    assert {'athens', 'rafina', 'chania'} <= LISTS and not LISTS & {'lamia', 'elefsina', 'ilioupoli', 'thessaloniki', 'heraklion', 'kos'}
    for town, t in FILES.items():
        found = W.listed(t, stretches(town)); assert bool(found) == (town in LISTS), town
        for lang, x in json.loads((SITE / f'pictures/{town}.json').read_text(encoding='utf8')).items(): assert x.get('worst') == (f'worst/{town}' if found else None), (town, lang)

def test_a_list_of_the_centre_says_so():
    for town in LISTS:
        centre = FILES[town].get('compare', {}).get('area') == 'centre'
        for lang in ('en', 'el'): assert (TEXT['worst.page.centre'][lang] in page_of(town)) == centre, town

def test_athens_counts_under_one_metre_because_its_classes_split_there():
    assert W.limit(FILES['athens']) == 1 and '1 m on either side' in page_of('athens') and '1.5 m' not in page_of('athens').split('<main lang="en"')[1]

@pytest.mark.parametrize('town', sorted(LISTS))
def test_the_page_says_what_the_data_says(town):
    page, found = page_of(town), W.listed(FILES[town], stretches(town)); by = {s['id']: s for s in stretches(town)}
    assert 'noindex' not in page and f'pictures/worst/{town}.png?v=' in page and not re.search(r'\{\w+\}|__[A-Z]+__|\bNone\b|\bnan\b', page.split('<script>')[0])
    for lang in ('el', 'en'):
        main = re.search(rf'<main lang="{lang}".*?</main>', page, re.S)[0]; names = [W.html.unescape(n) for n in re.findall(r'<h2>([^<]*)</h2><b>', main)]
        assert names == [x['name'] if lang == 'el' else W.latin(x['name']) for x in found] and re.findall(r'</h2><b>([\d.]+) ', main) == [figure(round(x['bad']), lang) for x in found]
        ids = re.findall(rf'#{town}(?:-\d)?/([^/]+)/[-\d.,]+/here', main); assert ids == [x['worst']['id'] for x in found]
        for i, x in zip(ids, found): assert by[i]['street_name'] == x['name'] and all(w['figure'] == 'none' or B.narrow(w, W.limit(FILES[town])) for w in B.sidewalks(by[i]))
        tall = SITE / f'pictures/worst/{town}-{lang}.png'; assert Image.open(tall).size == (1080, 1350) and tall.stat().st_size < 400_000
    broad = SITE / f'pictures/worst/{town}.png'; assert Image.open(broad).size == (1200, 630) and broad.stat().st_size < 300_000

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('town', ['rafina', 'athens'])
def test_a_visitor_goes_from_the_town_to_the_list_and_on_to_the_letter(visit, locale, town):
    lang = locale[:2]; page = ready(visit(390, 844, locale=locale, town=town)); fold = page.locator('#feature-town-town-picture'); fold.locator('summary').click(); fold.locator('#town-worst').click(); page.wait_for_url(f'**/worst/{town}')
    main = page.locator('main:visible'); main.locator('ol summary').first.wait_for(); assert main.get_attribute('lang') == lang and main.locator('ol > li').count() == W.TOP
    page.add_style_tag(content='body{font-family:monospace!important}'); street = W.listed(FILES[town], stretches(town))[0]['name']
    for summary in main.locator('summary').all(): summary.click()
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320
    row = main.locator('ol > li').first; here, write = [row.locator('.act a').nth(n).get_attribute('href') for n in (0, 1)]
    page.goto(page.site.rstrip('/') + here); page.locator('#cant.asked #cant-press').wait_for(); assert street in page.locator('#card h3').inner_text() or page.locator('#card h3 span[title]').get_attribute('title') == street       # nothing is pressed
    page.goto('about:blank'); page.goto(page.site.rstrip('/') + write); page.wait_for_selector('#ask-body'); assert street in page.input_value('#ask-body') and not page.problems

def test_the_list_can_be_sent_with_its_picture_or_copied(visit):
    page = visit(390, 844, town='', locale='el-GR'); page.context.grant_permissions(['clipboard-read', 'clipboard-write'])
    page.add_init_script("window.sent = []; navigator.canShare = d => d.files[0].size > 10000; navigator.share = async d => { sent.push([d.files?.[0].name, d.text]) }")
    with page.expect_response('**/pictures/worst/chania-el.png*') as r: page.goto(page.site + 'worst/chania'); page.locator('main:visible .send').scroll_into_view_if_needed()
    r.value.finished(); page.wait_for_function('files.el'); url = f'{page.site}worst/chania'; page.locator('main:visible .send').click(); assert page.evaluate('sent') == [['chania-worst.png', f"Χανιά: {TEXT['worst.page']['el']}\n{url}"]]
    page.locator('main:visible .copy').click(); page.wait_for_function("document.querySelector('main:not([hidden]) .said').textContent"); assert page.evaluate('navigator.clipboard.readText()') == url
    page.click('#lang'); assert page.locator('main:visible').get_attribute('lang') == 'en' and not page.problems

def test_the_ranking_of_towns_links_the_lists():
    page = (SITE / 'compare.html').read_text(encoding='utf8'); assert set(re.findall(r'href="/worst/([a-z-]+)"', page)) == LISTS & set(re.findall(r'<li data-town="([a-z-]+)"', page)) and 'href="/worst/rafina"' in page

@pytest.mark.parametrize('address', ['worst', 'worst/'])
def test_without_a_town_the_address_leads_to_the_lists_of_all_towns(visit, address):
    page = visit(390, 844, town=''); page.goto(page.site + address); page.wait_for_url('**/compare'); assert page.locator('main:visible a[href="/worst/rafina"]').count() == 1 and not page.problems

@pytest.mark.parametrize('locale, to', [('en-GB', '/compare'), ('el-GR', '/el/compare')])
def test_a_list_leads_to_those_of_other_towns(visit, locale, to):
    page = visit(390, 844, town='', locale=locale); page.goto(page.site + 'worst/rafina'); page.locator('main:visible .fold > summary', has_text=TEXT['worst.same'][locale[:2]]).click(); page.get_by_role('link', name=TEXT['worst.others'][locale[:2]]).click(); page.wait_for_url(f'**{to}')
    assert page.locator('main:visible h1').inner_text() == TEXT['compare.title'][locale[:2]] and not page.problems

def test_metres_without_any_sidewalk_are_named_only_where_there_are_some():
    for town in LISTS:
        for lang, words in (('en', r'and on (\d+) m of them there is no'), ('el', r'και σε ([\d.]+) μ\. από αυτά δεν')):
            main = re.search(rf'<main lang="{lang}".*?</main>', page_of(town), re.S)[0]; assert '0' not in re.findall(words, main) and '{' not in main, town
            assert len(re.findall(words, main)) == main.count('<i class="none" style'), town      # the dark part of a street's bar

def test_every_text_of_the_lists_is_used():
    script = ''.join((ROOT / f'scripts/{n}.py').read_text(encoding='utf8') for n in ('build_worst', 'build_compare'))
    for k in TEXT:
        if k.startswith('worst.'): assert any(f'{q}{v}{q}' in script for q in '\'"' for v in (k, k[6:], k.split('.')[-1])), k
