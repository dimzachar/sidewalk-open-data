"""What a search engine reads: every page has a title and a description of its own, a Greek and an English address, and says of the data only what is true."""
import html, json, re, subprocess
from collections import Counter
from pathlib import Path
import pytest
import address, for_engines as E, pack_tables, town_files

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
INDEX = json.loads((SITE / 'data/v1/index.json').read_text(encoding='utf8'))
PAGES = {str(f.relative_to(SITE))[:-5]: t for f in SITE.rglob('*.html') if not re.search(r'location\.replace\(|noindex', t := f.read_text(encoding='utf8'))} | pack_tables.unpack(SITE)
path = lambda name: '' if name == 'index' else name
PLACES = {p for p in PAGES if re.match('el/(school|hospital|stop)/', p)}      # one school, hospital or bus stop, in Greek only
BOTH = sorted(p[3:] for p in PAGES if p.startswith('el/') and p not in PLACES)      # the pages beside the map, without /el/

def tag(pattern, page):
    found = re.findall(pattern, page, re.S); assert len(found) == 1, (pattern, found[:3]); return html.unescape(found[0])
title = lambda page: tag('<title[^>]*>(.*?)</title>', page)
about = lambda page: tag('<meta name="description"[^>]*? content="([^"]*)"', page)
facts = lambda page: {x['@type']: x for x in map(json.loads, re.findall(r'<script type="application/ld\+json">(.*?)</script>', page))}
greek = lambda text: len(re.findall('[Ͱ-Ͽἀ-῿]', text)) > len(re.findall('[A-Za-z]', text))

def test_every_page_has_a_title_a_description_and_an_address_of_its_own():
    for what in (title, about):
        twice = [x for x, n in Counter(map(what, PAGES.values())).items() if n > 1 or not x.strip()]; assert not twice, twice[:5]
    for name, page in PAGES.items(): assert tag('<link rel="canonical" href="([^"]*)">', page) == E.address(path(name)), name

def test_the_languages_of_a_page_name_each_other():
    for name, page in PAGES.items():
        if name in PLACES: assert 'hreflang="el"' not in page and '<html lang="el">' in page, name; continue
        other = dict(re.findall('<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', page)); lang = tag('<html lang="(..)">', page)
        assert other[lang] == E.address(path(name)) and {'en', 'el'} <= set(other), name
        for url in other.values():
            twin = PAGES[url.removeprefix(address.SITE + '/') or 'index']; assert dict(re.findall('<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', twin)) == other, (name, url)

def test_every_page_with_both_languages_has_a_greek_edition():
    assert {'compare', 'stops', 'schools', 'health', 'streets', 'data', 'coverage'} <= set(BOTH)
    assert {p for p, t in PAGES.items() if '<main lang="el" hidden>' in t} == set(BOTH)
    for p in BOTH:
        page, first = PAGES[f'el/{p}'], PAGES[p]; body = lambda t: re.search('<main lang="el"[^>]*>(.*?)</main>', t, re.S)[1]; words = lambda t: re.sub('<[^>]*>', '', t)
        assert page.count('<main') == 1 and words(body(page)) == words(body(first)) and greek(title(page)) and greek(about(page)) and not greek(title(first)), p
        assert 'navigator.languages' not in page and f'<a id="lang" lang="en" hreflang="en" href="/{p}"' in page, p
        for a in ('title', 'description'): assert not (m := re.search(f'<meta property="og:{a}" content="([^"]*)"', page)) or greek(m[1]), p

def test_links_of_the_greek_pages_work_and_stay_greek():
    for name in ('el', *(f'el/{p}' for p in BOTH), *PLACES):
        for url in re.findall(' href="([^"]*)"', re.sub('<script.*?</script>', '', PAGES[name], flags=re.S)):
            where = re.split('[?#]', html.unescape(url))[0]
            if not where or re.match('[a-z]+:', where): continue
            assert where.startswith('/') and (where == '/' or (SITE / where[1:]).is_file() or (SITE / f'{where[1:]}.html').is_file()), (name, url)
            assert where[1:] not in BOTH or 'id="lang"' in PAGES[name].split(f'href="{url}"')[0][-60:], (name, url)

def test_a_town_is_called_what_it_has():
    """Planned widths are called planned, and nothing promises sidewalks that no source gives."""
    for town, t in INDEX['towns'].items():
        parts = {w['part'] for w in t['widths'] if w['state'] == 'existing' and w['kind'] != 'estimated'}
        for lang, sidewalk, planned in (('en', 'sidewalk', 'planned'), ('el', 'πεζοδρομίων', 'προβλεπόμενα')):
            page = PAGES[f'streets/{lang}/{town}']; said = title(page)
            assert t['name'][lang] in said and (sidewalk in said) == ('sidewalk' in parts) and (planned in said) == (not parts), said
            assert facts(page)['Dataset']['name'] == said == html.unescape(tag('<h1[^>]*>(.*?)</h1>', page))
            if not parts: assert TEXT['preview.picture.band'][lang] in about(page) and TEXT['preview.picture.band'][lang] in facts(page)['Dataset']['description'], town
            for name, x in PAGES.items():
                if name.startswith(f'streets/{lang}/{town}/'): assert (planned in title(x)) == (planned in about(x)) == (not parts) and (sidewalk in title(x)) == ('sidewalk' in parts), name

def test_a_dataset_gives_its_terms_and_files_and_names_no_licence_that_the_source_does_not():
    for name, page in PAGES.items():
        if 'Dataset' not in facts(page): continue
        d = facts(page)['Dataset']; assert 50 <= len(d['description']) <= 5000 and d['url'] == E.address(name)
        for f in d['distribution']: assert (SITE / f['contentUrl'].removeprefix(address.SITE + '/')).is_file(), f
        if name.startswith('streets/'):
            _, lang, town = name.split('/'); t = INDEX['towns'][town]
            assert d.get('license') == ([E.LICENCES[t['licence']], *([E.ODBL] if t['openstreetmap'] else [])] if t['licence'] else None) and d['conditionsOfAccess'] == t['terms'][lang] and d['creditText'] == t['credit'][lang]
        else: assert name in ('data', 'el/data') and 'license' not in d
    assert all('Dataset' in facts(PAGES[f'streets/{l}/{t}']) for l in ('en', 'el') for t in TOWNS) and 'Dataset' in facts(PAGES['data'])

def test_a_page_of_streets_names_streets_that_are_on_it():
    page = PAGES['streets/el/athens/1-1']; names = about(page).split(': ')[1].removesuffix(' κ.ά.').split(', ')
    assert len(names) > 3 and all(re.search(f'<h2 id="s\\d+">{re.escape(html.escape(n))}</h2>', page) for n in names) and len(about(page)) <= 162
    lamia = set(json.loads((ROOT / 'data/lamia-names.json').read_text(encoding='utf8')).values())      # these names have terms of their own
    assert not [n for p, t in PAGES.items() if '/lamia' in p for n in lamia if n in about(t) + title(t)]

def test_every_text_for_search_engines_is_used():
    code = ''.join((ROOT / f).read_text(encoding='utf8') for f in ('scripts/build_streets.py', 'scripts/for_engines.py', 'site/index.html', 'site/towns.js'))
    kinds = {f'search.what.{k}' for k in re.findall("'(both|sidewalk|road|property|planned)'", code)}
    assert not [k for k in TEXT if k.startswith('search.') and k not in kinds and not re.search(f'[\'"]{re.escape(k)}[\'"]', code)]

def test_the_address_is_written_in_one_place():
    hosts = [address.SITE.split('://')[1], *address.BEFORE]
    for f in subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split('\n'):
        if f and (ROOT / f).suffix in ('.py', '.js', '.ts', '.html', '.json', '.yml', '.sh') and f != 'data/site.json' and (ROOT / f).is_file(): assert not [h for h in hosts if h in (ROOT / f).read_text(encoding='utf8')], f

@pytest.mark.parametrize('locale', ['en-US', 'el-GR'])
def test_the_greek_map_is_greek_for_everybody_until_they_choose_english(visit, locale):
    page = visit(locale=locale, town=''); page.goto(page.site + 'el'); page.locator('.spot').first.wait_for()
    assert page.title() == TEXT['search.title']['el'] and page.inner_text('#ttl') == TEXT['start.title']['el'] and page.get_attribute('html', 'lang') == 'el'
    page.click('#lang'); page.wait_for_url(page.site); page.locator('.spot').first.wait_for()
    assert page.inner_text('#ttl') == TEXT['start.title']['en'] and page.title() == TEXT['search.title']['en'] and not page.problems

def test_a_town_opens_on_the_greek_map(visit):
    page = visit(locale='en-US', town=''); page.goto(page.site + 'el#lamia'); page.wait_for_function("document.getElementById('town').dataset.town === 'lamia' && document.title.includes('Λαμία')")
    page.click('#lang'); page.wait_for_url(page.site + '#lamia'); page.wait_for_function("document.title.startsWith('Lamia')"); assert not page.problems

@pytest.mark.parametrize('name', BOTH)
def test_a_greek_edition_works_on_a_phone_and_leads_to_the_english_page(visit, name):
    page = visit(390, 844, locale='en-US'); page.goto(f'{page.site}el/{name}'); h1 = page.locator('main h1')
    assert page.title() == h1.inner_text() and greek(h1.inner_text()) and page.evaluate('document.documentElement.scrollWidth') <= 390
    page.click('#lang'); page.wait_for_url(page.site + name); page.wait_for_function("document.querySelector('main:not([hidden])').lang === 'en'"); assert not page.problems

EITHER = sorted(str(f.relative_to(SITE))[:-5] for f in [*SITE.glob('*.html'), *SITE.glob('worst/*.html')] if f.read_text(encoding='utf8').count('<main lang=') == 2)

def test_no_page_with_both_languages_is_left_out(): assert {*BOTH, '404', 'school', 'hospital', 'stop'} <= set(EITHER)

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_page_is_in_the_language_of_the_visitor_before_its_end_has_come(visit, locale):
    """With a slow connection the end of a page, where its script stands, comes long after the start. Here it never comes."""
    page = visit(390, 844, locale=locale, town=''); lang = locale[:2]; halves = []
    page.route('**/half/**', lambda r: r.fulfill(body=halves[-1], content_type='text/html; charset=utf-8'))
    for name in EITHER:
        whole = (SITE / f'{name}.html').read_text(encoding='utf8'); halves.append(whole[:whole.index('</main>', whole.rindex('<main lang='))]); assert "getElementById('lang')" not in halves[-1], name
        page.goto(f'{page.site}half/{name}'); seen = page.evaluate("[...document.querySelectorAll('main')].filter(m => m.checkVisibility()).map(m => m.lang)")
        assert seen == [lang] and page.get_attribute('html', 'lang') == lang and page.title() == page.locator('main:visible h1').inner_text(), (name, seen)
    page.evaluate("l => localStorage.setItem('lang', l)", 'en' if lang == 'el' else 'el'); page.reload(); assert page.locator('main:visible').get_attribute('lang') != lang and not page.problems      # what the visitor chose goes first
