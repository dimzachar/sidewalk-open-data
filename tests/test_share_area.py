"""Sharing a neighbourhood: its address, its picture, and that the picture says what the page says about it."""
import html, io, json, re
from pathlib import Path
import pytest
from PIL import Image
import build_area_pages as B
from latin import latin
from test_around_here import address, area, fold as figures
from test_map import english, ready
from test_neighbourhoods import AREAS

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
FOLD = '#feature-area-share-area'
PLACES = {town: {p['key']: p for p in found} for town, found in B.places(SITE).items()}
TOLD = {town: json.loads((SITE / f'pictures/{town}/areas.json').read_text(encoding='utf8')) for town in PLACES}
point = lambda a: ','.join(str(v).removesuffix('.0') for v in a['at'])
told = lambda a: TOLD[a['town']][point(a)]
DRAWN = [a for a in AREAS if 'el' in told(a)]

def open_fold(page):
    page.locator('.at-place').wait_for()
    for e in ('#g-town', FOLD):
        if page.locator(e).get_attribute('open') is None: page.locator(f'{e} > summary').click()
    page.locator('#area-link').wait_for(); return page.locator(FOLD)

def test_every_neighbourhood_has_an_address_of_its_own_that_leads_to_it():
    seen = set()
    for a in AREAS:
        x = told(a); file = SITE / a['town'] / f"{x['slug']}.html"; text = html.unescape(file.read_text(encoding='utf8')); seen.add(file)
        assert re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', x['slug']) and f"location.replace('../#{address(a)}')" in text, a
        picture = re.search(r'og:image" content="https://[^/]+/([^"?]+)', text)[1]; assert (SITE / picture).exists() and a['name'] in re.search('og:title" content="([^"]+)', text)[1]
        assert picture == (f"pictures/{a['town']}/{x['slug']}-el.png" if 'el' in x else f"pictures/{a['town']}-el.png"), a
    assert len(seen) == len(AREAS)

def test_the_pictures_are_small_enough_for_a_preview_and_say_the_radius():
    assert len(DRAWN) > 200
    for a in DRAWN:
        for lang in ('el', 'en'):
            x = told(a)[lang]; file = SITE / f"pictures/{a['town']}/{told(a)['slug']}-{lang}.png"; assert file.stat().st_size < 300_000 and Image.open(file).size == (1200, 630), file
            assert re.match(r'(<1|\d+)%', x['say']) and '400' in x['say'] and '400' in x['note'] and 'OpenStreetMap' in x['note'] and not re.search(r'[{}]|None|nan', x['say'] + x['note']), x

def test_the_site_stays_far_from_the_most_files_that_cloudflare_takes():
    assert sum(f.is_file() for f in SITE.rglob('*')) < 15_000      # of 20,000 on the free plan

def test_names_are_written_in_latin_letters_as_on_the_page(visit):
    names = [a['name'] for a in AREAS] + ['ΕΡΜΟΥ', 'Αϋφαντής', '25ης Μαρτίου', 'Εὐζώνων', 'Μπότσαρη ΝΒ']
    assert ready(visit()).evaluate('names => names.map(latin)', names) == [latin(n) for n in names]

def test_the_figure_is_the_one_on_the_page(visit):
    """One neighbourhood of every town that has a picture, the one nearest to the limit of what is enough, and some of Athens."""
    known = lambda a: float(re.search(r'Known: ([\d.]+)', told(a)['en']['note'])[1]); picked = [min((a for a in DRAWN if a['town'] == town), key=known) for town in sorted({a['town'] for a in DRAWN})]
    page, wrong = visit(town=''), []
    for a in picked + [area(n, 'athens') for n in ('Παγκράτι', 'Κυψέλη', 'Ομόνοια')]:
        page.goto('about:blank'); page.goto(f'{page.site}#{address(a)}'); ready(page, False); text, x = figures(page), told(a)['en']
        shown = re.search(r'Of the sidewalks here, (?:(under 1%)|(\d+%)) are (.*?)( or missing)?\.\s', text); km = re.search(r'Known: [\d.]+ of [\d.]+ km', text)[0]
        limit = lambda s: re.sub(r'(\d)\.0\b', r'\1', s)
        if (shown[2] or '<1%') != x['say'].split()[0] or limit(shown[3] + (shown[4] or '')) not in limit(x['say']) or km not in x['note']: wrong.append((a, shown[0], km, x))
    assert not [(a["town"], s, k, x["say"]) for a, s, k, x in wrong] and not page.problems

def test_no_picture_where_the_page_gives_no_share(visit):
    page = visit(town='')
    for name, town in (('Άνω Πόλη', 'thessaloniki'), next((a['name'], a['town']) for a in AREAS if a['town'] == 'heraklion')):
        a = area(name, town); assert 'el' not in told(a)
        page.goto('about:blank'); page.goto(f'{page.site}#{address(a)}'); ready(page, False); fold = open_fold(page)
        assert fold.locator('img, #area-save').count() == 0 and 'Too little is measured' in fold.inner_text() and page.input_value('#area-link') == f"{page.site}{town}/{told(a)['slug']}"
    assert not page.problems

def test_a_visitor_can_save_and_send_the_picture_and_the_link_opens_the_place(visit):
    a = area('Παγκράτι', 'athens'); page = ready(visit(360, 780, locale='el-GR', town=address(a)), False)
    page.evaluate("() => { window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png' && d.files[0].size > 10000; navigator.share = async d => { sent.push([d.files[0].name, d.text]) } }")
    fold = open_fold(page); page.locator('#area-send').wait_for(); assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= 360
    alt = fold.locator('img').get_attribute('alt'); assert alt.startswith('Παγκράτι, Αθήνα. ') and told(a)['el']['say'] in alt and fold.locator('img').evaluate('e => e.decode().then(() => e.naturalWidth)') == 1200
    with page.expect_download() as d: page.click('#area-save')
    assert d.value.suggested_filename == 'pagkrati.png' and Image.open(io.BytesIO(Path(d.value.path()).read_bytes())).size == (1200, 630)
    link = f'{page.site}athens/pagkrati'; page.click('#area-send'); assert page.evaluate('sent') == [['pagkrati.png', f"Παγκράτι, Αθήνα: {told(a)['el']['say']}\n{link}"]]
    page.click('#lang'); page.wait_for_function(f"document.querySelector('{FOLD} img')?.src.includes('pagkrati-en.png')"); assert 'Share Pangrati' in page.inner_text(FOLD)
    page.goto(link); page.locator('.at-place').wait_for(); assert page.url == f'{page.site}#{address(a)}' and not page.problems
