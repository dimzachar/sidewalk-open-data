"""The page of one bus stop. It shares its rules and its code with the page of one school, so test_school.py tests those, and this file what is its own."""
import html, json, re
from pathlib import Path
import pytest
from PIL import Image
import build_school as B, build_stop as S, build_stops, town_files
from test_stops import at, street
from figures import figure

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site'); WORDS = B.words(TEXT, S.STOP)
KNOWN = {f.stem: json.loads(f.read_text(encoding='utf8')) for f in (SITE / 'stop').glob('*.json')}
TOWNS, CLOSED, _, _ = build_stops.load(ROOT / 'data', SITE)

def stop(name, x, y): return {'kind': 'bus_stop', 'name': name, 'osm': None, 'xy': at(x, y)}
def pages(streets, *stops): return B.town_schools(streets, list(stops), S.STOP)['places']

def test_a_stop_with_a_wide_side_has_no_page_whatever_is_around_it():
    bad = street('b', (0, 60), (60, 60), 'none', 'none', 'B')
    assert pages([street('a', (0, 0), (60, 0), '<1.5', '>1.5'), bad], stop('x', 30, 3)) == [] and pages([street('a', (0, 0), (60, 0), '<1.5', None), bad], stop('x', 30, 3)) == []
    (x,) = pages([street('a', (0, 0), (60, 0), '<1.5', 'none'), bad], stop('x', 30, 3)); assert x['stop']['name'] == 'A' and [round(m) for m in x['metres']] == pytest.approx([120, 60, 0, 0], abs=1)

def test_the_two_directions_share_a_page():
    row = [street('a', (0, 0), (300, 0), '<1.5', '<1.5')]
    assert len(pages(row, stop('x', 30, 3), stop('x', 60, -3))) == 1 and len(pages(row, stop('x', 30, 3), stop('y', 60, -3))) == 2 and len(pages(row, stop('x', 30, 3), stop('x', 200, -3))) == 2

def test_every_stop_of_the_list_leads_to_its_page_and_no_other_stop_has_one():
    text = (SITE / 'stops.html').read_text(encoding='utf8'); assert not set(CLOSED) & set(KNOWN)
    for town, t in TOWNS.items():
        there = {tuple(x['at']) for x in KNOWN.get(town, {'places': []})['places']}; linked = {(float(a), float(b)) for a, b in re.findall(rf'href="\./stop#{town}/([\d.]+),([\d.]+)"', text)}
        assert there == linked and there <= {tuple(round(v, 5) for v in reversed(x['xy'])) for x in t['listed']} and bool(there) == bool(t['listed']), town
        assert text.count(f'href="./stop#{town}/') == 2 * len(t['listed'])
    assert all(x['streets'] and x['stop'] for t in KNOWN.values() for x in t['places']) and sum(len(t['places']) for t in KNOWN.values()) > 50

def test_the_link_of_every_stop_shows_its_own_name_and_picture():
    for town, t in KNOWN.items():
        there = {'-'.join(map(str, x['at'])): x for x in t['places']}; assert {f.stem for f in (SITE / 'stop' / town).glob('*.html')} == set(there)
        for path, x in there.items():
            page = html.unescape((SITE / f'stop/{town}/{path}.html').read_text(encoding='utf8')); picture = SITE / f'pictures/stop/{town}/{path}.png'
            assert (x['name'] or TEXT['stops.unnamed']['el']) in page and f"{figure(x['metres'][0], 'el')} μ. δρόμων" in page and t['widths'][x['stop'][1]]['el'] in page and f"location.replace('/stop#{town}/{path.replace('-', ',')}')" in page, (town, path)
            assert f'/pictures/stop/{town}/{path}.png?v=' in page and 'σχολείο' not in page.replace(str(x['name']), '') and not re.search(r'\{\w+\}|None|nan', page) and picture.stat().st_size < 200_000 and Image.open(picture).size == (1200, 630), (town, path)

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('town, name', [('athens', 'ΑΝΤΙΓΟΝΗΣ'), ('agios-nikolaos', None), ('elefsina', 'ΦΟΥΡΝΟΣ')])
def test_a_stop_has_its_picture_and_a_letter_that_says_what_is_there(visit, locale, town, name):
    lang = locale[:2]; t = KNOWN[town]; x = next(s for s in t['places'] if s['name'] == name); lat, lon = x['at']; own = f'stop/{town}/{lat}-{lon}'
    page = visit(390, 844, town='', locale=locale); page.goto(page.site + own); page.locator('.pic img').wait_for(); main = page.locator('main:visible'); letter = page.input_value('#body')
    assert page.url == page.site + own and main.locator('.big').inner_text().startswith(str(x['metres'][0])) and f" {x['metres'][0]} μ." in letter and (name or WORDS['name_here']['el']) in letter and own in letter
    there = lambda l: WORDS['at_stop'][l].split('(')[0]; widths = lambda l: t['widths'][x['stop'][1]][l]
    assert there('el') in letter and widths('el') in letter and there(lang) in main.locator('.found p').first.inner_text() and widths(lang) in main.locator('.found p').first.inner_text() and there(lang) in page.locator('.pic img').get_attribute('alt')
    for summary in main.locator('summary').all(): summary.click()
    said = main.inner_text() + letter + page.title() + page.locator('.pic img').get_attribute('alt'); assert not re.search(r'school|parent|child|σχολε|γονε|παιδι[άώ]|\{|undefined|null|accessible|προσβάσιμ', said), said
    page.set_viewport_size({'width': 320, 'height': 640}); assert page.evaluate('document.documentElement.scrollWidth') <= 320
    page.click('#lang'); page.wait_for_function("l => document.documentElement.lang !== l && document.querySelector('main:not([hidden]) .pic img')", arg=lang); assert page.url == page.site + own and not page.problems

def test_the_list_and_the_choice_lead_there(visit):
    page = visit(390, 844, locale='el-GR', town=''); page.goto(page.site + 'stops'); fold = page.locator('main:visible details[data-town="athens"]'); fold.locator('summary').click(); fold.locator('a', has_text=TEXT['stops.ask']['el']).first.click(); page.locator('.pic img').wait_for()
    page.goto(page.site + 'stops'); page.select_option('main:visible .choose select[id^=town]', 'rafina'); value = ','.join(map(str, KNOWN['rafina']['places'][0]['at']))
    page.locator(f'main:visible .choose option[value="{value}"]').wait_for(state='attached'); page.select_option('main:visible .choose select[id^=place]', value); page.locator('.pic img').wait_for(); assert '/stop/rafina/' in page.url and not page.problems

def test_the_link_of_a_stop_that_left_the_list_says_so(visit):
    old = 'stop/athens/37.90000-23.70000'; page = visit(390, 844, town=''); page.goto(page.site + old)
    page.wait_for_function("t => document.querySelector('main:not([hidden]) [role=status]')?.textContent === t", arg=WORDS['missing']['en']); assert page.problems == [f'404 {page.site}{old}']

def test_its_texts_stand_in_for_those_of_the_school():
    own, school = ({k.split('.', 1)[1]: v for k, v in TEXT.items() if k.startswith(f'{n}.')} for n in ('stop', 'school')); assert set(own) - set(school) == {'at_stop', 'no_name'}
    slots = lambda v: {l: sorted(set(re.findall(r'\{\w+\}', v[l])) - {'{near}'}) for l in ('en', 'el')}
    for k, v in WORDS.items():
        if k in school: assert slots(v) == slots(school[k]), k
        if k != 'around': assert not re.search('school|parent|child|σχολ|γονε|παιδι', re.sub(r'\{\w+\}', '', v['en'] + v['el'])), k      # a stop has "at_stop" instead of "around"
