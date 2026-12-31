"""What a search finds of one school, hospital or bus stop, and of the worst streets of a town: a Greek page with its words in the file, only where there is enough to say, and a way to it."""
import html, json, re
from pathlib import Path
import pytest
from figures import figure
import build_school as B, town_files
from address import SITE as ADDRESS

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
KINDS = {'school': 'schools', 'hospital': 'health', 'stop': 'stops'}
read = lambda path: (SITE / path).read_text(encoding='utf8')
TOLD = {(kind, f.stem): json.loads(f.read_text(encoding='utf8')) for kind in KINDS for f in (SITE / kind).glob('*.json')}
address = lambda kind, town, s: f"{kind}/{town}/{'-'.join(map(str, s['at']))}"
OWN = {address(kind, town, s): (town, t, s) for (kind, town), t in TOLD.items() for s in B.own_pages(t['places'])}
SITEMAP = read('sitemap.xml')
plain = lambda x: html.unescape(re.sub('<[^>]*>', ' ', x))

def test_only_places_with_enough_to_say_have_a_page():
    assert {str(f.relative_to(SITE / 'el'))[:-5] for kind in KINDS for f in (SITE / 'el' / kind).rglob('*.html')} == set(OWN)
    for kind in KINDS: assert any(p.startswith(kind + '/') for p in OWN) and sum(p.startswith(kind + '/') for p in OWN) < sum(len(t['places']) for (k, _), t in TOLD.items() if k == kind)
    for path, (_, _, s) in OWN.items(): assert s['name'] and s['metres'][0] >= 100 and sum(isinstance(r[0], str) for r in s['streets']) >= 3, path
    for path in (*KINDS, *OWN): assert f'<loc>{ADDRESS}/{path}</loc>' not in SITEMAP, path      # what people send, and the pages that say nothing before a place is chosen

def test_the_words_are_in_the_file_and_are_those_of_the_data():
    for path, (town, t, s) in OWN.items():
        page = read(f'el/{path}.html'); main = plain(re.search('<main lang="el">.*</main>', page, re.S)[0]); title, about = (html.unescape(re.search(p, page)[1]) for p in ('<title>(.*?)</title>', '<meta name="description" content="([^"]*)"'))
        assert title.startswith(('Στάση ' if path.startswith('stop') else '') + s['name']) and s.get('next', t['name'])['el'] in title and 'πεζοδρόμια' in title and f"{figure(s['metres'][0], 'el')} μ. " in about and 'πεζοδρόμιο' in about and s['streets'][0][0] in about, path
        for name, m, _, w, *_ in s['streets']: assert f"{name['el'] if isinstance(name, dict) else name}" in main and f"{figure(m, 'el')} μ. χωρίς καλή πλευρά: {t['widths'][w]['el']}" in main, (path, name)
        assert s['name'] in main and all(t['sources'][i]['el'] in main for i in s['sources']) and t['credit']['el'] in main and (not t['note'] or t['note']['el'] in main), path
        assert not re.search(r'\{\w+\}|None|undefined|προσβάσιμ', main + title + about) and (path.startswith('school') or 'σχολείο' not in (main + title + about).replace(s['name'], '')) and '<main lang="en"' not in page, path
        assert f'<link rel="canonical" href="{ADDRESS}/el/{path}">' in page and f'<loc>{ADDRESS}/el/{path}</loc>' in SITEMAP and f'/pictures/{path}.png?v=' in page and 'location.replace(' not in page and len(page) < 40_000, path

def test_a_place_that_the_map_has_twice_has_one_page():
    place = lambda name, at, by=None: {'name': name, 'at': at, 'metres': [100, 0, 0, 0], 'streets': [['Α'], ['Β'], ['Γ']], **({'by': by} if by else {})}
    a, b, c, d = place('1ο', [1, 1], 'Α'), place('1ο', [1, 2], 'Α'), place('2ο', [1, 1]), place('1ο', [3, 3], 'Β'); few = {**place('3ο', [4, 4]), 'streets': [['Α'], ['Β'], [None]]}; short = {**place('4ο', [5, 5]), 'metres': [99, 0, 0, 0]}
    assert B.own_pages([a, b, c, d, few, short, place(None, [6, 6])]) == [a, d]

def test_a_list_leads_to_every_one_of_them():
    for kind, whole in KINDS.items():
        page = read(f'el/{whole}.html'); linked = {x for x in re.findall(f'href="/el/({kind}/[^"]+)"', page)}; assert linked == {p for p in OWN if p.startswith(kind + '/')}, kind
    worst = {f.stem for f in (SITE / 'worst').glob('*.html')}; assert len(worst) > 5
    for town in worst: assert f'<loc>{ADDRESS}/el/worst/{town}</loc>' in SITEMAP and set(re.findall('href="/el/worst/([a-z-]+)"', read(f'el/worst/{town}.html'))) == worst - {town}

@pytest.mark.parametrize('kind', KINDS)
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_the_page_gets_its_picture_and_letter_and_stays_greek(visit, kind, locale):
    path, (town, t, s) = next((p, x) for p, x in OWN.items() if p.startswith(f'{kind}/athens/')); page = visit(390, 844, town='', locale=locale); page.goto(f'{page.site}el/{path}'); title = html.unescape(re.search('<title>(.*?)</title>', read(f'el/{path}.html'))[1])
    page.locator('.pic img').wait_for(); main = page.locator('main:visible'); assert page.url == f'{page.site}el/{path}' and page.title() == title and main.locator('h1').inner_text() == s['name'] and figure(s['metres'][0], 'el') in main.locator('.big').inner_text() and s['name'] in page.input_value('#body')
    for summary in main.locator('summary').all(): summary.click()
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320
    page.click('#lang'); page.wait_for_function("document.documentElement.lang === 'en' && document.querySelector('main:not([hidden]) .pic img')"); assert page.url == page.site + path and not page.problems

def test_without_scripts_the_words_are_there(browser, site):
    path, (_, _, s) = next(iter(OWN.items())); context = browser.new_context(java_script_enabled=False); page = context.new_page(); page.goto(f'{site.url}el/{path}'); assert page.inner_text('h1') == s['name'] and figure(s['metres'][0], 'el') in page.inner_text('.big'); context.close()

def test_another_school_chosen_there_changes_the_link_to_english(visit):
    path, (town, t, s) = next((p, x) for p, x in OWN.items() if p.startswith('school/athens/')); other = next(x for x in t['places'] if x['streets'] and x['name'] and x['at'] != s['at'])
    page = visit(390, 844, town='', locale='el-GR'); page.goto(f'{page.site}el/{path}'); page.locator('.pic img').wait_for(); page.fill('#place-name', other['name']); page.locator('[role=option]:visible').get_by_text(other['name'], exact=True).click(); page.wait_for_url(f"{page.site}{address('school', town, other)}"); page.locator('.pic img').wait_for()
    assert page.get_attribute('#lang', 'href').endswith('/' + address('school', town, other)); page.go_back(); page.wait_for_function('n => document.querySelector("h1").textContent === n', arg=s['name']); assert page.url == f'{page.site}el/{path}' and not page.problems

def test_a_greek_address_of_a_place_that_moved_still_leads_to_it(visit):
    path, (_, _, s) = next((p, x) for p, x in OWN.items() if p.startswith('hospital/athens/')); lat, lon = s['at']; old = f'el/hospital/athens/{lat + .0001:.5f}-{lon}'
    page = visit(390, 844, town='', locale='el-GR'); page.goto(page.site + old); page.locator('.pic img').wait_for(); assert page.url == page.site + path and page.problems == [f'404 {page.site}{old}']
