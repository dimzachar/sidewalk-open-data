"""The page of one hospital or health centre. It shares its rules and its code with the page of one school, so test_school.py tests those, and this file what is its own."""
import html, json, re
from pathlib import Path
import pytest
from PIL import Image
import build_health, build_hospital as H, build_school as B, town_files
from test_map import ready
from test_stops import at, street
from figures import figure

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site'); WORDS = B.words(TEXT, H.HOSPITAL)
KNOWN = {f.stem: json.loads(f.read_text(encoding='utf8')) for f in (SITE / 'hospital').glob('*.json')}

def place(osm, name='x', kind='health', xy=(30, 6)): return {'kind': kind, 'name': name, 'osm': osm, 'xy': at(*xy)}

def test_only_health_services_count_each_of_them_once():
    row = [street('a', (0, 0), (60, 0), 'none', '<1.5', 'A')]; found = lambda *places: B.town_schools(row, list(places), H.HOSPITAL)['places']
    assert [x['name'] for x in found(place('node/1'), place('node/2', xy=(60, 6)), place('node/3', 'y'), place('node/5', None, xy=(0, 9)), place('node/4', 'z', 'school'), place(next(iter(build_health.PRACTICES)), 'w'))] == ['x', 'y', None]
    assert len(found(place('node/1'), place('node/2', xy=(140, 6)))) == 2      # two branches of one company
    assert [x['name'] for x in found(place(None, 'Νοσοκομείο Αγίου Νικολάου'), place('way/1', 'Γενικό Νοσοκομείο Αγίου Νικολάου'))] == ['Γενικό Νοσοκομείο Αγίου Νικολάου']
    assert [x['name'] for x in found(place(None, 'Νοσοκομείο Αγίου Νικολάου'))] == ['Νοσοκομείο Αγίου Νικολάου']

def test_every_place_of_the_list_is_there_and_no_town_whose_terms_forbid_it():
    towns, closed, _, _ = build_health.load(ROOT / 'data', SITE); assert not set(closed) & set(KNOWN) and set(KNOWN) <= set(towns)
    assert sum(len(t['listed']) for t in towns.values()) > 5 and sum(bool(x['streets']) for t in KNOWN.values() for x in t['places']) > 100
    for town, t in towns.items():
        have = {tuple(x['at']): x for x in KNOWN.get(town, {'places': []})['places']}
        for x in t['listed']: assert have[tuple(round(v, 5) for v in reversed(x['xy']))]['streets'], (town, x['name'])

def test_the_link_of_every_place_shows_its_own_name_and_picture():
    for town, t in KNOWN.items():
        there = {'-'.join(map(str, x['at'])): x for x in t['places'] if x['streets']}; assert {f.stem for f in (SITE / 'hospital' / town).glob('*.html')} == set(there) | {'-'.join(map(str, p)) for x in there.values() for p in x.get('was', [])}
        for path, x in there.items():
            page = html.unescape((SITE / f'hospital/{town}/{path}.html').read_text(encoding='utf8')); picture = SITE / f'pictures/hospital/{town}/{path}.png'
            assert (x['name'] or TEXT['health.unnamed']['el']) in page and f"{figure(x['metres'][0], 'el')} μ. {WORDS['say']['el'].split(' {')[0]}"[:20] in page and f"location.replace('/hospital#{town}/{path.replace('-', ',')}')" in page, (town, path)
            assert f'/pictures/hospital/{town}/{path}.png?v=' in page and 'σχολείο' not in page and not re.search(r'\{\w+\}|None|nan', page) and picture.stat().st_size < 200_000 and Image.open(picture).size == (1200, 630), (town, path)

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('town, name', [('athens', 'Άσυλο Ανιάτων'), ('agios-nikolaos', 'Γενικό Νοσοκομείο Αγίου Νικολάου'), ('elefsina', None)])
def test_a_place_has_its_picture_and_a_letter_that_never_speaks_of_a_school(visit, locale, town, name):
    lang = locale[:2]; t = KNOWN[town]; x = next(s for s in t['places'] if s['name'] == name and s['streets']); lat, lon = x['at']; own = f'hospital/{town}/{lat}-{lon}'
    page = visit(390, 844, town='', locale=locale); page.goto(page.site + own); page.locator('.pic img').wait_for(); main = page.locator('main:visible'); letter = page.input_value('#body')
    assert page.url == page.site + own and main.locator('.big').inner_text().startswith(figure(x['metres'][0], locale[:2])) and f" {figure(x['metres'][0], 'el')} μ." in letter and (name or WORDS['name_here']['el']) in letter and own in letter
    for street_name, m, _, w, *_ in x['streets'][:3]: assert f"- {street_name['el'] if isinstance(street_name, dict) else street_name} ({figure(m, 'el')} μ.): {t['widths'][w]['el']}" in letter
    for summary in main.locator('summary').all(): summary.click()
    said = main.inner_text() + letter + page.title() + page.locator('.pic img').get_attribute('alt'); assert not re.search(r'school|parent|child|σχολε|γονε|παιδι[άώ]|\{|undefined|accessible|προσβάσιμ', said.replace(str(name), '')), said
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320
    page.click('#lang'); page.wait_for_function("l => document.documentElement.lang !== l && document.querySelector('main:not([hidden]) .pic img')", arg=lang); assert page.url == page.site + own and not page.problems

def test_the_list_the_choice_and_the_map_lead_there(visit):
    page = visit(390, 844, locale='el-GR', town=''); page.goto(page.site + 'health'); fold = page.locator('main:visible details[data-town="athens"]'); fold.locator('summary').click(); fold.locator('a', has_text=TEXT['health.ask']['el']).first.click(); page.locator('.pic img').wait_for()
    page.goto(page.site + 'health'); page.select_option('main:visible .choose select[id^=town]', 'rafina'); x = KNOWN['rafina']['places'][0]; value = ','.join(map(str, x['at']))
    page.locator(f'main:visible .choose option[value="{value}"]').wait_for(state='attached'); page.select_option('main:visible .choose select[id^=place]', value); page.locator('.pic img').wait_for()
    page.goto('about:blank'); page.goto(page.site); ready(page); page.fill('#town', 'Άσυλο Ανιάτων'); page.locator('#town-list li[data-place]').first.wait_for(); page.press('#town', 'Enter')
    page.locator('#near-note a').click(); page.locator('.pic img').wait_for(); assert page.locator('main:visible h1').inner_text() == 'Άσυλο Ανιάτων' and '/hospital/athens/' in page.url and not page.problems

def test_an_old_address_a_little_off_still_leads_to_the_place(visit):
    lat, lon = next(s for s in KNOWN['athens']['places'] if s['name'] == 'Άσυλο Ανιάτων')['at']; old = f'hospital/athens/{lat + .0001:.5f}-{lon}'
    page = visit(390, 844, town=''); page.goto(page.site + old); page.locator('.pic img').wait_for(); assert page.url == f'{page.site}hospital/athens/{lat}-{lon}' and page.problems == [f'404 {page.site}{old}']

def test_its_texts_stand_in_for_those_of_the_school():
    own, school = ({k.split('.', 1)[1]: v for k, v in TEXT.items() if k.startswith(f'{n}.')} for n in ('hospital', 'school')); assert set(own) < set(school)
    slots = lambda v: {l: sorted(set(re.findall(r'\{\w+\}', v[l])) - {'{near}'}) for l in ('en', 'el')}
    for k, v in WORDS.items(): assert slots(v) == slots(school[k]) and not re.search('school|parent|child|σχολ|γονε|παιδι', re.sub(r'\{\w+\}', '', v['en'] + v['el'])), k
