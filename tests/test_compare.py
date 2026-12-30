"""The page that ranks towns: only like with like, every town on it, and figures that anyone can recompute from the towns' own files."""
import json, re
from pathlib import Path
import pymupdf, pytest
import build_compare as C, town_files

ROOT = Path(__file__).parent.parent
TOWNS, _ = C.load(ROOT / 'data', ROOT / '_site')
LISTS, REASONS = C.rank(TOWNS)
FILES, TEXT = town_files.files(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
PAGE = (ROOT / '_site/compare.html').read_text(encoding='utf8')
RANKED = {t['town'] for l in LISTS for t in l['towns']}

def made(none=0, under=0, open_=0, wide=0, other=0, unread=0, roads=0, area='whole', own=None):
    """A town with so many km of street sides of each kind, at 1.5 m. Nothing is known at 1 m."""
    n = {k: v * 1000 for k, v in dict(none=none, under=under, open=open_, wide=wide, other=other, unread=unread, roads=roads).items()}
    read = n['none'] + n['under'] + n['open'] + n['wide']
    return {'area': area, 'own': own, 'm': {'all': read + n['other'] + n['unread'], 'read': read, 'none': n['none'], 'other': n['other'], 'roads': n['roads'], 'sources': set(),
                                           'under': {1.5: n['under'], 1.0: 0}, 'open': {1.5: n['open'], 1.0: n['under'] + n['open']}}}

def test_every_town_is_ranked_or_listed_with_a_reason():
    assert RANKED | set(REASONS) == set(FILES) and not RANKED & set(REASONS)
    for lang in ('en', 'el'):
        main = re.search(rf'<main lang="{lang}".*?</main>', PAGE, re.S)[0]
        for n in FILES: assert f'href="./#{n}"' in main, n
        assert '{' not in main and 'undated' not in main and 'None' not in main

def test_the_shares_are_those_of_the_towns_own_files():
    """Read again from the class columns, not through the open dataset."""
    for l in LISTS:
        for r in l['towns']:
            file, read, bad = FILES[r['town']]['map'].get('file', 'segments'), 0, 0
            for f in town_files.inside(ROOT / 'data', json.loads((ROOT / f'data/{file}.geojson').read_text(encoding='utf8'))['features']):
                p = f['properties']
                if p['settlement'] != r['town'] or p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps'): continue
                for side in ('left', 'right'):
                    c, high = p.get(f'survey_sidewalk_{side}_class_m'), p.get(f'survey_sidewalk_{side}_max_m')
                    if not c and high is None: continue
                    read += p['length_m']
                    if c: bad += p['length_m'] * (c == 'none' or c[0] not in '>≥' and float(re.findall(r'[\d.]+', c)[-1]) <= l['limit'])
                    else: bad += p['length_m'] * (high < l['limit'])
            assert r['share'] == pytest.approx(100 * bad / read), r['town']

def test_only_towns_measured_in_the_same_way_are_ranked_together():
    for l in LISTS:
        assert len(l['towns']) > 1
        for r in l['towns']:
            m = TOWNS[r['town']]['m']
            assert TOWNS[r['town']]['area'] == l['area'] and m['open'][l['limit']] < .01 * m['read'], r['town']
            assert m['read'] >= 20000 and m['read'] >= m['all'] / 2, r['town']
    for n in ('piraeus', 'chalandri', 'thessaloniki', 'heraklion', 'elefsina'): assert n in REASONS, n
    assert not any(r['town'] == 'athens' for l in LISTS if l['limit'] == 1.5 for r in l['towns'])     # its class of 1 to 2 m says nothing about 1.5 m

@pytest.mark.parametrize('town, reason', [
    (made(), 'planned'), (made(own={'en': 'x'}), 'own'), (made(roads=50), 'roads'), (made(other=50), 'drawing'), (made(under=50, area='part'), 'part'), (made(under=19), 'little'), (made(under=30, unread=31), 'unread'),
    (made(under=30, open_=5), 'classes'), (made(under=50, own={'en': 'x'}), 'own'), (made(under=50, area='centre'), 'alone')])
def test_a_town_that_cannot_be_compared_stays_out(town, reason):
    lists, reasons = C.rank({'a': made(under=50), 'b': made(wide=50), 'new': town})
    assert reasons == {'new': reason} and [t['town'] for t in lists[0]['towns']] == ['a', 'b'] and len(lists) == 1

def test_a_new_town_takes_its_place_by_itself_and_near_ties_share_one():
    lists, reasons = C.rank({'a': made(under=50, wide=50), 'new': made(none=10, under=80, wide=10), 'c': made(under=88, wide=12)})
    assert [(t['town'], t['place']) for t in lists[0]['towns']] == [('new', 1), ('c', 1), ('a', 3)] and not reasons

def test_a_width_counts_as_narrow_only_when_that_is_certain():
    def one(low, high, figure): return C.measure([{'on_foot': None, 'length_m': 10, 'widths': [dict(part='sidewalk', side='left', state='existing', kind='surveyed', figure=figure, min_m=low, max_m=high, source='s')]}])
    for width, under, unsure in (((1, 1.5, 'class'), 10, 0), ((None, 1.5, 'class'), 10, 0), ((1, 2, 'class'), 0, 10), ((1.5, None, 'class'), 0, 0), ((1.5, 1.5, 'single'), 0, 0), ((1.2, 1.8, 'span'), 0, 10)):
        m = one(*width); assert (m['under'][1.5], m['open'][1.5], m['read'], m['all']) == (under, unsure, 10, 20), width

def test_every_text_of_the_page_is_used():
    script = (ROOT / 'scripts/build_compare.py').read_text(encoding='utf8')
    for k in TEXT:
        if k.startswith('compare.') and k != 'compare.link': assert k.removeprefix('compare.') in script or k.split('.')[1] in ('quote', 'note', 'why') and f"'{k.split('.')[2]}'" in script, k

def test_a_quote_gives_the_year_of_each_survey_and_not_only_the_day_of_the_comparison():
    page = (ROOT / '_site/compare.html').read_text(encoding='utf8'); quotes = re.findall(r'<blockquote><p>(.*?)</p>', page); assert len(quotes) >= 6      # three lists in two languages
    for quote in quotes:
        for share in re.findall(r'\d+%[^,.]*', quote): assert re.fullmatch(r'\d+% \((20\d\d|year not stated|χωρίς αναφορά έτους)\)', share), quote
    assert f"92% ({FILES['rafina']['map']['surveyed']})" in quotes[0]
    assert 'the year of the survey or its plan' in page      # the plan of Acharnes, for one, is of January 2022 and does not say when its streets were surveyed

def test_a_town_says_which_area_it_covers_in_known_words():
    for n, t in FILES.items():
        c = t.get('compare', {})
        assert set(c) <= {'area', 'why', 'note'} and c.get('area', 'whole') in C.AREAS and all(set(c.get(k, {'en', 'el'})) == {'en', 'el'} for k in ('why', 'note')), n

@pytest.mark.parametrize('locale, title, width', [('en-GB', 'Greek towns compared', 1280), ('el-GR', 'σύγκριση', 390)])
def test_visitors_reach_it_from_the_map_and_can_quote_it(visit, locale, title, width):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="panel.towns"]'); page.wait_for_url('**/compare')      # with its script, which picks the language: before that the page is in English
    assert title in page.locator('main:visible h1').inner_text() and page.locator('main:visible').count() == 1
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.context.grant_permissions(['clipboard-read', 'clipboard-write'])
    page.locator('main:visible [data-quote] > summary').first.click(); page.locator('main:visible .copy').first.click()
    page.wait_for_function("[...document.querySelectorAll('.copy')].some(b => b.textContent == b.dataset.done)")
    copied = page.evaluate('navigator.clipboard.readText()')
    assert '1.5' in copied.replace(',', '.') and copied.endswith('/compare')
    page.click('#lang')
    assert title not in page.locator('main:visible h1').inner_text()
    page.click('main:visible li[data-town="lamia"] summary'); page.locator('main:visible a[href="./#lamia"]').first.click(); page.wait_for_function("document.querySelector('#town').value.match(/Lamia|Λαμία/)")
    assert page.problems == []

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_on_paper_the_first_list_is_not_spread_over_half_empty_sheets(visit, locale):
    """The pictures repeat the figures beside them, and once each took a sheet of its own."""
    page = visit(1280, 800, locale=locale); page.goto(page.site + 'compare'); page.evaluate("dispatchEvent(new Event('beforeprint'))"); lang = locale[:2]
    sheets = [re.sub(r'\s+', ' ', p.get_text()) for p in pymupdf.open(stream=page.pdf(format='A4'), filetype='pdf')]
    for t in LISTS[0]['towns']: assert TEXT[f"area.{t['town']}"][lang] in sheets[0] + sheets[1], t['town']
    assert TEXT[f"area.{LISTS[0]['towns'][0]['town']}"][lang] in sheets[0] and len(sheets) <= 8 and not page.problems
