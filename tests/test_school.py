"""The page of one school: only surely narrow or missing sidewalks count, the figures are those of the data, and a parent gets from the school to the picture and the letter."""
import html, json, re
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
import again
import pytest
from PIL import Image
from pyproj import Transformer
from shapely.geometry import LineString, Point, Polygon
import build_school as B, build_schools, town_files
from near_ramps import NO_SCHOOLS
from test_map import ready
from test_schools import GROUNDS
from test_stops import at, street
from figures import figure

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
FILES, TEXT = town_files.files(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
KNOWN = {f.stem: json.loads(f.read_text(encoding='utf8')) for f in (SITE / 'school').glob('*.json')}
metres = Transformer.from_crs(4326, 2100, always_xy=True).transform

def one(streets, school=GROUNDS):
    found = B.town_schools(streets, [school])['places']; assert len(found) <= 1
    return found[0] if found else None

@pytest.mark.parametrize('left, right, on_foot, says', [('none', 'none', None, [60, 60, 0, 0]), ('<1.5', 'none', None, [60, 0, 0, 0]), ('<1.5', '>1.5', None, [0, 0, 60, 0]), ('none', None, None, [0, 0, 0, 60]), (None, None, None, [0, 0, 0, 60])])
def test_a_street_counts_only_when_both_its_sides_are_surely_bad(left, right, on_foot, says):
    x = one([street('a', (0, 0), (60, 0), left, right, 'A', on_foot)]); assert [round(m) for m in x['metres']] == pytest.approx(says, abs=1) and [r['name'] for r in x['streets']] == (['A'] if says[0] else [])

def test_only_the_metres_near_the_school_count_and_pedestrian_streets_never_do():
    long, foot = street('a', (30, 0), (30, -900), 'none', 'none', 'A'), street('b', (0, 0), (60, 0), None, None, 'B', 'pedestrian street')
    assert one([long, foot])['metres'][0] == pytest.approx(B.NEAR - 6, abs=3) and one([foot]) is None and one([street('a', (0, -400), (60, -400), 'none', 'none')]) is None

def test_the_page_never_says_more_than_the_towns_own_columns():
    """Counted again from the dataset with other code. A divided road is left out here, because it counts half on each carriageway, and so is a street rebuilt after the recording."""
    rebuilt = town_files.rebuilt(ROOT / 'data')
    for town in ('rafina', 'acharnes', 'chalkida'):
        rows = again.read(ROOT / f"data/{FILES[town]['map']['file']}.geojson")['features']; lines = [(x['properties'], LineString([metres(*c) for c in x['geometry']['coordinates']])) for x in rows]
        places = {tuple(round(v, 5) for v in reversed(p['xy'])): p for p in json.loads((ROOT / f"data/places/{FILES[town]['map']['file']}.json").read_text(encoding='utf8'))['places'] if p['kind'] == 'school'}
        bad = lambda c: c == 'none' or c and c[0] not in '>≥' and float(re.findall(r'[\d.]+', c)[-1]) <= 1.5
        for x in KNOWN[town]['places']:
            p = places[tuple(x['at'])]; ground = Polygon([metres(*c) for c in p['outline']]) if 'outline' in p else Point(metres(*p['xy'])); area = ground.buffer(B.NEAR); summed = 0
            for q, line in lines:
                if q['id'] not in rebuilt and all(bad(q.get(f'survey_sidewalk_{side}_class_m')) for side in ('left', 'right')) and not q.get('survey_steps') and q.get('road_class') not in ('pedestrian', 'steps') and not q.get('survey_pedestrian_street'): summed += line.intersection(area).length
            assert x['metres'][0] <= summed + 2 and x['metres'][0] >= summed * .85 - 12, (town, x['name'], summed)

def test_every_school_of_the_list_is_there_and_no_town_whose_terms_forbid_it():
    towns, closed, _, _ = build_schools.load(ROOT / 'data', SITE); assert not set(closed) & set(KNOWN) and set(KNOWN) <= set(towns)
    for town, t in towns.items():
        have = {tuple(x['at']): x for x in KNOWN.get(town, {'places': []})['places']}
        for x in t['listed']: assert have[tuple(round(v, 5) for v in reversed(x['xy']))]['streets'], (town, x['name'])
    for town, t in KNOWN.items():
        ids = {s['id'] for s in json.loads((SITE / f'data/v1/towns/{town}.json').read_text(encoding='utf8'))['stretches']}
        for x in t['places']:
            assert x['metres'][0] >= x['metres'][1] and abs(sum(r[1] for r in x['streets']) - x['metres'][0]) <= len(x['streets']) and all(unquote(r[4].split('/')[1]) in ids for r in x['streets'])

def open_school(visit, town, x, **more):
    page = visit(390, 844, town='', **more); page.goto(f"{page.site}school#{town}/{x['at'][0]},{x['at'][1]}"); return page

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('town', ['athens', 'agios-nikolaos', 'elefsina'])
def test_a_school_has_its_picture_and_a_letter_with_the_same_figures(visit, locale, town):
    t = KNOWN[town]; x = max((s for s in t['places'] if s['name']), key=lambda s: s['metres'][0]); page = open_school(visit, town, x, locale=locale); page.locator('.pic img').wait_for(); main = page.locator('main:visible')
    n = x['metres'][0]; letter = page.input_value('#body'); assert main.locator('.big').inner_text().startswith(figure(n, locale[:2])) and f' {figure(n, "el")} μ.' in letter and x['name'] in letter and '{' not in letter and 'undefined' not in letter + main.inner_text()
    for name, m, _, w, *_ in x['streets'][:3]: assert f"- {name['el'] if isinstance(name, dict) else name} ({m} μ.): {t['widths'][w]['el']}" in letter
    assert all(t['sources'][i]['url'] in letter for i in x['sources']) and f"/school/{town}/{x['at'][0]}-{x['at'][1]}" in letter and TEXT['ask-town.private'][locale[:2]] in main.inner_text()
    assert (TEXT['school.total']['el'] in letter) == (town != 'elefsina') and page.locator('.pic img').evaluate('e => [e.naturalWidth, e.naturalHeight]') == [1080, 1350]
    if town == 'athens': assert main.locator('.mail').count() == 0      # it takes messages on a page only
    if 'email' in t['letter']: page.fill('#body', 'mine'); main.locator('.mail').evaluate("e => { e.addEventListener('click', v => v.preventDefault()); e.click(); }"); url = urlparse(main.locator('.mail').get_attribute('href')); assert url.path == t['letter']['email'] and parse_qs(url.query)['body'] == ['mine']
    for summary in main.locator('summary').all(): summary.click()
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not re.search('accessible|safe|προσβάσιμ|ασφαλ', main.inner_text()) and not page.problems
    page.click('#lang'); page.wait_for_function("l => document.documentElement.lang !== l && document.querySelector('main:not([hidden]) .pic img')", arg=locale[:2]); assert page.input_value('main:visible textarea') and not page.problems

@pytest.mark.parametrize('kind', ['school', 'hospital', 'stop'])
@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_who_gets_no_answer_finds_the_same_reminder_as_for_a_street(visit, kind, locale):
    places = json.loads((SITE / kind / 'elefsina.json').read_text(encoding='utf8')); x = next(p for p in places['places'] if p['streets'] and p['name'])
    page = visit(390, 844, town='', locale=locale); page.goto(f"{page.site}{kind}#elefsina/{x['at'][0]},{x['at'][1]}"); page.locator('#again').wait_for(); assert page.locator('#again-body').is_hidden()
    first = page.input_value('#body'); page.click('#again summary'); text = page.input_value('#again-body'); law = TEXT['ask-town.again_law']
    names = page.locator('main :is(button, .mail, #again-mail)').evaluate_all('v => v.filter(e => e.checkVisibility()).map(e => e.innerText.trim())'); assert len(names) == len(set(names)) >= 4, names      # the same names twice before
    assert law['el'] in text and TEXT['ask-town.again_ask']['el'] in text and x['name'] in text and '[ημερομηνία του πρώτου κειμένου]' in text and '{' not in text and f'/{kind}/elefsina/' in text and text.endswith(TEXT[f'{kind}.bye']['el'])
    said = page.inner_text('#again'); assert 'undefined' not in said and page.locator('#again a[href$="/kefalaio-st/arthro-152"]').count() == 1 and page.locator('#again a[href$="/kefalaio-e/arthro-150"]').count() == 1 and {'en-GB': 'Nobody obliges the ombudsman', 'el-GR': 'Κανείς δεν τον υποχρεώνει'}[locale] in said and (law['en'] in said) == (locale == 'en-GB')
    page.fill('#again-body', 'mine'); page.locator('#again-mail').evaluate("e => { e.addEventListener('click', v => v.preventDefault()); e.click(); }"); q = parse_qs(urlparse(page.get_attribute('#again-mail', 'href')).query)
    assert q['body'] == ['mine'] and q['subject'][0].startswith('Υπενθύμιση: Αίτημα ') and page.input_value('#body') == first and page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_a_parent_chooses_the_school_and_sends_the_picture(visit):
    page = visit(390, 844, town='', locale='el-GR'); page.context.grant_permissions(['clipboard-read', 'clipboard-write'])
    page.add_init_script("window.sent = []; navigator.canShare = d => d.files[0].size > 10000; navigator.share = async d => { sent.push([d.files[0].name, d.text]) }")
    page.goto(page.site + 'schools'); page.select_option('main:visible #town-el', 'rafina')
    x = next(s for s in KNOWN['rafina']['places'] if s['streets']); value = f"{x['at'][0]},{x['at'][1]}"; path = value.replace(',', '-'); page.locator(f'main:visible #place-el option[value="{value}"]').wait_for(state='attached'); page.select_option('main:visible #place-el', value)
    page.locator('.pic img').wait_for(); page.click('.send'); (name, text), = page.evaluate('sent'); assert name.endswith('.png') and figure(x['metres'][0], 'el') in text and text.endswith(f'/school/rafina/{path}')
    page.click('.link'); page.wait_for_function("document.querySelector('.said').textContent"); assert page.evaluate('navigator.clipboard.readText()').endswith(f'/school/rafina/{path}')
    page.go_back(); page.wait_for_url('**/schools'); assert not page.problems

@pytest.mark.parametrize('whole, one', [('schools', 'school'), ('health', 'hospital'), ('stops', 'stop')])
def test_who_comes_from_the_greek_list_stays_in_greek(visit, whole, one):
    page = visit(390, 844, town='', locale='en-GB'); page.goto(f'{page.site}el/{whole}'); page.select_option('#town-el', 'rafina'); page.wait_for_function("!document.querySelector('#place-el').disabled"); page.select_option('#place-el', index=1); page.wait_for_url(f'**/{one}*/**'); page.locator('main:visible .found p').first.wait_for()
    assert page.locator('main:visible').get_attribute('lang') == 'el'
    page.click('#lang'); page.reload(); assert page.locator('main:visible').get_attribute('lang') == 'en'      # what the visitor chose wins
    assert not page.problems

def test_a_school_without_such_a_street_offers_nothing_to_send(visit):
    x = next(s for s in KNOWN['athens']['places'] if not s['streets']); page = open_school(visit, 'athens', x); main = page.locator('main:visible'); main.locator('.found p').first.wait_for()
    assert 'nothing to send' in main.inner_text() and page.locator('#body, .pic').count() == 0 and not page.problems

def test_nothing_is_said_about_zero_metres_and_all_is_not_called_a_part(visit):
    found = [(town, x) for town, t in KNOWN.items() for x in t['places'] if x['name'] and x['streets']]
    whole = next((town, x) for town, x in found if x['metres'][1] == x['metres'][0]); none_unknown = next((town, x) for town, x in found if x['metres'][2] and not x['metres'][3]); page = None
    for town, x in (whole, none_unknown):
        page = open_school(visit, town, x); page.locator('.pic img').wait_for(); said = page.locator('main:visible').inner_text() + page.input_value('#body'); assert not re.search(r'(?<![\d.,])0 (m|μ\.)', said), (town, x['name'])
        if x is whole[1]: assert TEXT['school.counted_none']['el'].split('μ. από')[1].split('{')[0] in page.input_value('#body') and 'πεζοδρόμιο πάνω από' not in page.input_value('#body') and TEXT['school.all_none']['en'] in said and 'στενό πεζοδρόμιο ή' not in said

def test_a_link_to_nowhere_asks_for_the_school(visit):
    page = visit(town=''); page.goto(page.site + 'school#athens/37.0,23.0'); page.wait_for_function("t => document.querySelector('main:not([hidden]) [role=status]')?.textContent === t", arg=TEXT['school.missing']['en'])
    page.goto('about:blank'); page.goto(page.site + 'school#nowhere/1,2'); page.wait_for_url('**/schools'); assert not page.problems

def test_the_list_and_a_school_found_on_the_map_lead_there(visit):
    page = visit(390, 844, locale='el-GR', town=''); page.goto(page.site + 'schools'); fold = page.locator('main:visible details[data-town="athens"]'); fold.locator('summary').click(); fold.locator('a', has_text=TEXT['schools.ask']['el']).first.click(); page.locator('.pic img').wait_for()
    page.goto('about:blank'); page.goto(page.site); ready(page); page.fill('#town', '60ο Νηπιαγωγείο Αθηνών'); page.locator('#town-list li[data-place]').first.wait_for(); page.press('#town', 'Enter')
    page.locator('#near-note a').click(); page.locator('.pic img').wait_for(); assert page.locator('main:visible h1').inner_text() == '60ο Νηπιαγωγείο Αθηνών' and not page.problems

def test_the_link_of_every_school_shows_its_own_name_and_picture():
    for town, t in KNOWN.items():
        there = {'-'.join(map(str, x['at'])): x for x in t['places'] if x['streets']}; assert {f.stem for f in (SITE / 'school' / town).glob('*.html')} == set(there) | {'-'.join(map(str, p)) for x in there.values() for p in x.get('was', [])}
        for path, x in there.items():
            page = html.unescape((SITE / f'school/{town}/{path}.html').read_text(encoding='utf8')); title = re.search('og:title" content="([^"]*(?:"[^>]*)?)">', page)[1]
            assert (x['name'] or TEXT['schools.unnamed']['el']) in page.split('og:title')[1].split('og:description')[0] and x.get('next', t['name'])['el'] in title and f"{figure(x['metres'][0], 'el')} μ." in page.split('og:description')[1].split('og:type')[0], (town, path)
            assert f'/pictures/school/{town}/{path}.png?v=' in page and f"location.replace('/school#{town}/{path.replace('-', ',')}')" in page and not re.search(r'\{\w+\}|None|nan', page), (town, path)
            picture = SITE / f'pictures/school/{town}/{path}.png'; assert picture.stat().st_size < 200_000 and Image.open(picture).size == (1200, 630)

def test_links_to_a_piece_of_a_school_open_the_whole_school(visit):
    """The 10th primary school of Chania stood in the list three times, and each of the three had links of its own."""
    [x] = [s for s in KNOWN['chania']['places'] if s['name'] == '10ο Δημοτικό Σχολείο Χανίων']; assert len(x['was']) == 2; page = visit(390, 844, town='', locale='el-GR')
    for lat, lon in x['was']:
        for address in (f'school/chania/{lat}-{lon}', f'school#chania/{lat},{lon}'):
            page.goto('about:blank'); page.goto(page.site + address); page.locator('.pic img').wait_for()
            assert page.inner_text('main:visible h1') == x['name'] and page.url == page.site + f"school/chania/{x['at'][0]}-{x['at'][1]}"
        page.goto('about:blank'); page.goto(page.site + f'#chania/to-school/{lat},{lon}'); page.wait_for_function("[...document.querySelectorAll('#walk input')].some(i => i.value.includes('10ο Δημοτικό'))")
    assert not page.problems

def test_a_link_opens_the_school_and_the_address_bar_keeps_it(visit):
    t = KNOWN['athens']; x = next(s for s in t['places'] if s['name'] == '66ο Γυμνάσιο Αθηνών'); (lat, lon) = x['at']; own = f'school/athens/{lat}-{lon}'; page = visit(390, 844, town='', locale='el-GR')
    for address in (own, f'school#athens/{lat},{lon}'):
        page.goto('about:blank'); page.goto(page.site + address); page.locator('.pic img').wait_for(); assert page.inner_text('main:visible h1') == x['name'] and page.url == page.site + own
    page.reload(); page.locator('.pic img').wait_for(); page.click('#lang'); page.wait_for_function("document.documentElement.lang === 'en' && document.querySelector('main:not([hidden]) .pic img')"); assert page.url == page.site + own and not page.problems

def test_the_address_of_a_school_that_moved_a_little_still_leads_to_it(visit):
    x = next(s for s in KNOWN['athens']['places'] if s['name'] == '66ο Γυμνάσιο Αθηνών'); (lat, lon) = x['at']; old = f'school/athens/{lat + .0001:.5f}-{lon}'
    page = visit(390, 844, town=''); page.goto(page.site + old); page.locator('.pic img').wait_for(); assert page.url == f'{page.site}school/athens/{lat}-{lon}' and page.problems == [f'404 {page.site}{old}']

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_a_school_over_the_boundary_is_not_said_to_be_in_the_town(visit, lang):
    t = KNOWN['athens']; x = next(s for s in t['places'] if s['name'] == '5ο Γυμνάσιο Γαλατσίου'); page = open_school(visit, 'athens', x, locale={'en': 'en-GB', 'el': 'el-GR'}[lang]); page.locator('.pic img').wait_for()
    first = page.locator('main:visible .found p').first.inner_text(); letter = page.input_value('#body'); says = lambda l: TEXT['school.next'][l].replace('{town}', t['name'][l])
    assert first == f"{x['next'][lang]}. {says(lang)}" and '(Δήμος Γαλατσίου)' in letter and '(Αθήνα)' not in letter and TEXT['school.next_letter']['el'].replace('{town}', t['name']['el']) in letter.split('\n\n')[1] and TEXT['school.picture_next'][lang].split('m,' if lang == 'en' else 'μ.,')[1].replace('{town}', t['name'][lang]) in page.locator('.pic img').get_attribute('alt') and not page.problems
    assert 'next' not in next(s for s in t['places'] if s['name'] == '38ο & 120ο Δημοτικά Σχολεία Αθηνών')      # it has the town's name, and is the town's
    assert sum('next' in s for told in KNOWN.values() for s in told['places']) > 30

def test_a_conservatory_or_a_driving_school_is_no_school():
    raw = {p['osm']: p for f in (ROOT / 'data/places').glob('*.json') for p in json.loads(f.read_text(encoding='utf8'))['places']}; assert set(NO_SCHOOLS) <= set(raw) and all(raw[i]['kind'] == 'school' for i in NO_SCHOOLS)
    at = {tuple(round(v, 5) for v in reversed(raw[i]['xy'])) for i in NO_SCHOOLS}; assert not at & {tuple(s['at']) for t in KNOWN.values() for s in t['places']}
    found = json.loads((SITE / 'named-places.json').read_text(encoding='utf8'))['named']; assert not {raw[i]['name'] for i in NO_SCHOOLS} & {r[0] for r in found}

def test_only_schools_with_something_to_send_are_linked_from_the_map():
    x = json.loads((SITE / 'named-places.json').read_text(encoding='utf8')); linked = {(x['places'][r[2]][0], r[4], r[3]) for r in x['named'] if len(r) > 7 and x['kinds'][r[1]] == 'school'}
    assert len(linked) > 300 and linked <= {(town, *s['at']) for town, t in KNOWN.items() for s in t['places'] if s['streets']}

def test_every_text_of_the_page_is_used():
    code = ''.join((ROOT / f'site/{n}.js').read_text(encoding='utf8') for n in ('school', 'place-names', 'place-field', 'pick')) + (ROOT / 'scripts/build_school.py').read_text(encoding='utf8')
    for k in TEXT:
        if k.startswith('school.'): assert any(f'{q}{v}{q}' in code for q in '\'"' for v in (k, k[7:], k.split('.')[-1])) or k.split('.')[-1] in B.STATES, k

@pytest.mark.parametrize('kind, locale', [('school', 'el-GR'), ('school', 'en-GB'), ('hospital', 'en-GB'), ('stop', 'el-GR')])
def test_the_letter_names_the_committees_that_the_law_asks_for_and_a_parent_reads_of_them(visit, kind, locale):
    """docs/committees.md. A hospital and a stop have no school committee, and so only the sentence in the letter."""
    lang = locale[:2]; at = next(p for p in json.loads((SITE / kind / 'elefsina.json').read_text(encoding='utf8'))['places'] if p['streets'])['at']
    page = visit(390, 844, town='', locale=locale); page.goto(f'{page.site}{kind}#elefsina/{at[0]},{at[1]}'); page.locator('#again').wait_for(); letter = page.input_value('#body')
    assert letter.count(TEXT['committee.ask_both' if kind == 'school' else 'committee.ask_rights']['el']) == 1 and len(letter.split()) <= 430
    fold = page.locator('#who-else'); assert fold.count() == (kind == 'school')
    if kind == 'school':
        assert fold.locator('p').first.is_hidden(); fold.locator('summary').click(); said = fold.inner_text(); assert TEXT['committee.title'][lang] in said and TEXT['committee.rights'][lang] in said and re.sub('<.*?>', '', TEXT['committee.schools'][lang]) in said and 'undefined' not in said
        assert fold.locator('a').get_attribute('href').endswith('/kefalaio-st/arthro-153') and page.evaluate('document.documentElement.scrollWidth') <= 390
    assert not page.problems
