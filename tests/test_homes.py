"""The page that compares two homes: its figures worked out again from the dataset, when it refuses to compare, and what it keeps to the browser."""
import json, re
from pathlib import Path
import pytest
import build_health, town_files
from test_access import check
from test_around_here import AREAS, area, around

ROOT = Path(__file__).parent.parent
TEXT = json.loads((ROOT / 'site/text/homes.json').read_text(encoding='utf8'))
code = lambda a: f"{a['town']},n,{a['at'][0]},{a['at'][1]}"

def compare(visit, a, b, path='homes', **kw):
    page = visit(390, 844, **kw); page.asked = []; page.on('request', lambda r: page.asked.append(r.url))
    page.goto('about:blank'); page.goto(f'{page.site}{path}#a={code(a)}&b={code(b)}'); page.locator('main:visible .row').first.wait_for(); return page

def shares(page): return [int(re.search(r'(\d+)%', t)[1]) if '%' in t else None for t in page.locator('[data-row=walks] .big').all_inner_texts()]

@pytest.mark.parametrize('a, b, limit', [(('Παγκράτι', 'athens'), ('Κυψέλη', 'athens'), 1.0), (('Πεύκη', 'lykovrysi-pefki'), ('Βούρκος', 'chalkida'), 1.5), (('Δάφνη', 'dafni-ymittos'), ('Κυψέλη', 'athens'), 1.0)])
def test_the_shares_are_those_of_the_streets_around_each_with_one_limit(visit, a, b, limit):
    a, b = area(*a), area(*b); page = compare(visit, a, b); shown = page.locator('[data-row=walks]').inner_text(); sums = [around(x, limit) for x in (a, b)]
    want = [100 * bad / read for _, read, bad, _ in sums]
    assert all(abs(w - (s or 0)) <= 1 for w, s in zip(want, shares(page))), (want, shown)
    for (every, read, *_), (r, e) in zip(sums, re.findall(r'Known: ([\d.]+) of ([\d.]+) km', shown)): assert abs(float(r) - read) <= .11 and abs(float(e) - every) <= .11
    say = page.locator('.say').inner_text(); assert ('smaller share' in say) == (abs(want[0] - want[1]) > 5) and f'{limit} m wide or missing' in say and not page.problems

def test_shares_that_nearly_agree_name_no_better_place(visit):
    near = [(a, 100 * s[2] / s[1]) for a in AREAS if a['town'] == 'chalkida' and (s := around(a, 1.5))[1] >= 1 and s[1] >= s[0] / 2]; pair = next((a, b) for a, x in near for b, y in near if a['name'] < b['name'] and abs(x - y) < 4 and a['at'] != b['at'])
    say = compare(visit, *pair).locator('.say').inner_text(); assert 'about the same' in say or 'same place' in say

@pytest.mark.parametrize('a, b, why', [(('Ατσαλένιο', 'heraklion'), ('Κυψέλη', 'athens'), 'have not been measured in Heraklion'), (('Ανάληψη', 'thessaloniki'), ('Κυψέλη', 'athens'), 'measured on a drawing'),
                                       (('Πλατεία Δημοκρατίας', 'elefsina'), ('Βούρκος', 'chalkida'), 'usable width'), (('Άνω Πόλη', 'thessaloniki'), ('Ανάληψη', 'thessaloniki'), 'Too little is measured around')])
def test_places_that_cannot_be_compared_get_a_reason_and_no_winner(visit, a, b, why):
    page = compare(visit, area(*a), area(*b)); say = page.locator('.say').inner_text()
    assert 'cannot be compared' in say and why in say and '%' not in say and None in shares(page)
    if why in ('measured on a drawing', 'usable width'): assert shares(page) == [None, None]      # two figures side by side would be compared anyway
    assert page.locator('[data-row=school] .big').count() == 2 and not page.problems

def test_the_nearest_school_is_the_nearest_of_all_along_the_streets(visit):
    """The page stops looking when no school can be nearer. Here every school of the town is tried, on all its streets."""
    a, b = area('Βούρκος', 'chalkida'), area('Πεύκη', 'lykovrysi-pefki'); page = compare(visit, a, b)
    got = page.evaluate("""async list => { const out = []; for (const said of list) { const o = await Homes.read(said), t = await Homes.load(o.town);
        const foot = p => p.kind === 'steps' ? 'steps' : 'path', net = Walk.network([...t.rows, ...t.extra], { kinds: p => [foot(p), foot(p)] }), from = Walk.snap(net, o.at);
        out.push(Math.min(...t.near.places.filter(p => p[0] === 0).map(p => { const to = Walk.snap(net, [p[2], p[3]], false, from.e.group); return to ? Walk.find(net, from, to).m : Infinity; }))); } return out; }""", [code(a), code(b)])
    shown = [int(re.search(r'(\d+) m', t)[1]) for t in page.locator('[data-row=school] .big').all_inner_texts()]; assert all(abs(g - s) <= 6 for g, s in zip(got, shown)), (got, shown)
    for cell in page.locator('[data-row=school] [data-home]').all():      # the parts of the way add up to it
        n = [int(v) for v in re.findall(r'(\d+) m ', ' '.join(cell.locator('.big, .way li').all_inner_texts()))]; assert abs(n[0] - sum(n[1:])) <= 20

def test_a_way_is_narrow_only_when_both_sides_are_known_to_be(visit):
    page = compare(visit, area('Παγκράτι', 'athens'), area('Κυψέλη', 'athens'))
    assert page.evaluate("[[null, 1.5], [['none', 0, 0], 1.5], [['class', null, 1], 1], [['class', 1, 2], 1.5], [['class', 1, 2], 1], [['span', .9, 2], 1], [['single', 1.5, 1.5], 1.5]].map(x => Homes.judge(...x))") == [None, 'none', 'narrow', 'open', 'wide', 'narrow', 'wide']

def test_typing_choosing_and_moving_along_a_street(visit):
    page = visit(390, 844, town=''); page.goto(page.site + 'homes'); page.asked = []; page.on('request', lambda r: page.asked.append(r.url)); option = page.locator('main:visible li[role=option]:visible')
    page.fill('#home-a', 'Pagkrati'); option.first.wait_for(); page.press('#home-a', 'Enter'); page.wait_for_function("document.getElementById('home-a').value.endsWith(', Athens')")
    page.fill('#home-b', 'Patision'); option.first.wait_for(); option.first.click(); page.locator('.row').first.wait_for()
    first = page.url; page.focus('#home-b-at'); page.keyboard.press('Home'); page.wait_for_function('u => location.href !== u', arg=first); page.wait_for_function("document.querySelector('.along:not([hidden]) p').textContent.startsWith('Near ')")
    assert not any('23.7' in u or 'atision' in u or 'agkrati' in u for u in page.asked), page.asked      # neither what was typed nor where it is
    link = page.url; page.wait_for_timeout(400); said = page.locator('.out').inner_text(); page.goto('about:blank'); page.goto(link); page.locator('.row').first.wait_for(); assert page.locator('.out').inner_text() == said
    assert page.evaluate('Object.keys(localStorage)') == []
    page.fill('#home-a', 'Karpathos'); page.locator('li[data-missing]').wait_for(); page.fill('#home-a', 'qqzzx'); page.wait_for_function("document.querySelector('#pick-a .msg').textContent.startsWith('Nothing found')"); assert not page.problems

def test_a_button_gets_the_press_that_leaves_a_search_without_a_result(visit):
    """As on the map, see test_towns.py. The line goes away because a place was chosen before. The page does not scroll here: a browser then keeps things in their place by itself."""
    page = compare(visit, area('Παγκράτι', 'athens'), area('Κυψέλη', 'athens')); page.set_viewport_size({'width': 390, 'height': 2600}); page.evaluate("() => { self.presses = 0; document.getElementById('copy').addEventListener('click', () => presses++, true) }")
    page.fill('#home-a', 'qqzzx'); page.wait_for_function("document.querySelector('#pick-a .msg').textContent.startsWith('Nothing found')"); page.click('#copy')
    page.wait_for_function("document.querySelector('#pick-a .msg').textContent === ''"); assert page.evaluate('presses') == 1 and not page.problems

def test_the_same_place_twice_is_not_compared(visit):
    page = visit(); a = code(area('Παγκράτι', 'athens')); page.goto(f'{page.site}homes#a={a}&b={a}'); page.wait_for_function("document.querySelector('.say')?.textContent.includes('same place')"); assert not page.locator('.row').count()

@pytest.mark.parametrize('path, locale, scheme', [('el/homes', 'en-GB', 'light'), ('homes', 'el-GR', 'dark')])
def test_in_greek_on_a_small_phone_and_for_the_checker(visit, path, locale, scheme):
    page = compare(visit, area('Παγκράτι', 'athens'), area('Ατσαλένιο', 'heraklion'), path, locale=locale); page.emulate_media(color_scheme=scheme); page.set_viewport_size({'width': 320, 'height': 640})
    text = page.locator('main:visible .tool').inner_text(); assert 'δεν συγκρίνονται' in text and not re.search(r'sidewalk|street|under|\{', text) and page.evaluate('document.documentElement.scrollWidth') <= 320
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)"); check(page, ['#lang'] if path != 'homes' else ()); there = page.url.split('#')[1]
    page.click('#lang'); page.locator('main[lang=en]:visible .row').first.wait_for(); assert page.url.split('#')[1] == there and 'cannot be compared' in page.inner_text('main:visible .say') and not page.problems

def test_the_example_and_the_link_from_the_map(visit):
    page = visit(); page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="panel.two"]'); page.locator('#example-en a').click()
    page.locator('.row').first.wait_for(); assert shares(page) == [26, 58] or None not in shares(page); assert page.locator('#example-en').is_hidden() and not page.problems

def test_widths_and_openstreetmap_stay_in_files_of_their_own():
    for town in town_files.towns(ROOT / 'data'):
        own, near = (json.loads((ROOT / f'_site/homes/{n}.json').read_text(encoding='utf8')) for n in (town, f'{town}-near')); assert 'widths' not in near and not {'places', 'paths', 'links'} & set(own) and own['credit']['el']
    assert '"!/homes/*"' in (ROOT / 'cloudflare.config.ts').read_text() and not re.search('oncologist', json.dumps(near)) and build_health.PRACTICES

def test_every_text_is_used():
    code = (ROOT / 'site/homes.js').read_text(encoding='utf8') + (ROOT / 'site/pick.js').read_text(encoding='utf8') + (ROOT / 'scripts/build_homes.py').read_text(encoding='utf8')
    assert {f'homes.{k}' for k in re.findall(r"\bW\('([^']+)'[,)]", code)} <= set(TEXT)
    for k in TEXT:
        k = k.removeprefix('homes.'); start, _, end = k.rpartition('.'); assert k == 'link' or f"'{k}'" in code or f"'{end}'" in code or f'"{k}"' in code or f'`{end}`' in code or re.search(rf"\b{end}\b", code), k

@pytest.mark.parametrize('locale, width, path, typed, shown, kind', [('en-GB', 320, 'homes', 'metro Keramikos', 'Kerameikos', 'Metro station'), ('el-GR', 390, 'el/homes', 'Μετρό Κεραμεικός', 'Κεραμεικός', 'Σταθμός μετρό')])
def test_a_home_is_named_by_the_station_beside_it(visit, locale, width, path, typed, shown, kind):
    """An ad for a flat often names only that."""
    page = visit(width, 844, town='', locale=locale); page.goto(page.site + path); option = page.locator('main:visible li[role=option]:visible')
    page.fill('#home-a', typed); option.first.wait_for(); assert kind in option.first.inner_text(); page.press('#home-a', 'Enter'); page.wait_for_function('n => document.getElementById("home-a").value.startsWith(n)', arg=shown)
    page.fill('#home-b', 'Δημαρχείο Γαλατσίου'); page.locator('main:visible li[role=option]', has_text='Δήμος Γαλατσίου' if locale == 'el-GR' else 'Galatsi').first.wait_for(); assert '()' not in option.first.inner_text()       # a place beyond the boundary has its own municipality
    page.fill('#home-b', 'Πεδίον του Άρεως'); option.first.wait_for(); option.first.click(); page.locator('.row').first.wait_for()
    assert re.search(r'#a=athens,l,[\d.]+,[\d.]+&b=athens,l,', page.url) and None not in shares(page) and page.evaluate('document.documentElement.scrollWidth') == width
    assert re.search(r'#athens-\d/place/[\d.]+,[\d.]+$', page.locator('[data-row=open] a').first.get_attribute('href'))
    link, said = page.url, page.locator('.out').inner_text(); page.goto('about:blank'); page.goto(link); page.locator('.row').first.wait_for(); assert page.locator('.out').inner_text() == said and page.input_value('#home-a').startswith(shown) and not page.problems

def test_without_the_file_of_the_stations_streets_are_found(visit):
    page = visit(390, 844, town=''); page.route('**/landmarks.json', lambda r: r.abort()); page.goto(page.site + 'homes'); page.fill('#home-a', 'Patision'); page.locator('main:visible li[role=option]:visible').first.wait_for()

def test_a_place_far_from_the_mapped_streets_gets_no_false_way(visit):
    """The stadium Karaiskakis, 970 m from the nearest mapped street, had a school at 40 m on foot. The way began on that street and nothing said so."""
    marks = json.loads((ROOT / '_site/landmarks.json').read_text(encoding='utf8')); at = lambda name, town: next(f"{town},l,{r[5]},{r[4]}" for r in marks['named'] if r[0] == name and marks['places'][r[3]][0] == town)
    page = visit(); page.goto('about:blank'); page.goto(f"{page.site}homes#a={at('Γήπεδο Γεώργιος Καραϊσκάκης', 'piraeus')}&b={at('Αρχαιολογικό Μουσείο Λαμίας', 'lamia')}"); page.locator('.row').first.wait_for()
    said = lambda row, home: page.locator(f'[data-row={row}] [data-home={home}]').inner_text(); school = said('school', 'a'); assert 'in a straight line' in school and int(re.match(r'\d+', school)[0]) > 900 and 'on foot' not in school
    assert all('no street within 400 m' in said(row, 'a') and 'Not given' in said(row, 'a') for row in ('walks', 'steps')) and 'Known' in said('walks', 'b')
    assert re.match(r'3[34]0 m in a straight line', said('school', 'b'))      # 20 m along the streets, and 230 m to them
    page.goto('about:blank'); page.goto(f"{page.site}homes#a={at('Πάρκο των χρωμάτων', 'kos')}&b={at('Αρχαιολογικό Μουσείο Λαμίας', 'lamia')}"); page.locator('.row').first.wait_for()
    assert 'on foot' in said('health', 'a') and 'nearest street on the map, about 240 m from the place' in said('health', 'a') and not page.problems
