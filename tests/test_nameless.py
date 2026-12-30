"""A street without a name is called by the streets with a name that it meets, on the card, in the letter and in what people send, and its presses are kept under a point of the map."""
import html, json, math, re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
import pytest
import pack_tables, town_files
from conftest import unfold
from test_cant_pass import answers, built, numbers
from test_choice import HEAR
from test_map import english, ready
from test_report import report, section

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
SINCE = '2026-12-27'

def rows(town):
    t = TOWNS[town]; read = lambda n: json.loads((ROOT / f'data/{n}').read_text(encoding='utf8')); names = read(t['names'] + '.json') if 'names' in t else {}
    return {f['properties']['id']: (f['properties'].get('street_name') or names.get(f['properties']['id']), f['geometry']['coordinates'], f['properties']) for f in read(t.get('file', 'segments') + '.geojson')['features'] if f['properties']['settlement'] == town}

def away(c, line):
    """Metres from a point to a line."""
    k = math.cos(math.radians(c[1])) * 111320; q = [((x - c[0]) * k, (y - c[1]) * 110950) for x, y in line]; best = math.inf
    for (x, y), (u, v) in zip(q, q[1:]):
        dx, dy = u - x, v - y; long = dx * dx + dy * dy; t = max(0, min(1, -(x * dx + y * dy) / long)) if long else 0; best = min(best, math.hypot(x + t * dx, y + t * dy))
    return best

def test_every_stretch_without_a_name_belongs_to_one_street_that_the_worker_knows():
    for town in TOWNS:
        all_, blocks, known = rows(town), built(f'unnamed/{town}'), built(f'names/{town}')
        assert Counter(i for b in blocks.values() for i in b['ids']) == Counter(i for i, (n, *_) in all_.items() if not n), town
        assert known.get('', []) == list(blocks) and '' not in built(town), town      # a press is counted under no name and this spot
        for spot, b in blocks.items():
            lat, lon = map(float, spot.split(',')); assert min(away((lon, lat), all_[i][1]) for i in b['ids']) < 1, (town, spot)      # the spot is on the street, and not on the one beside it
            assert len(b['at']) == {'between': 2, 'off': 1, 'near': 1, None: 0}[b['how']] and len(set(b['at'])) == len(b['at'])

@pytest.mark.parametrize('town', ['eleousa', 'preveza', 'chania', 'agios-nikolaos'])
def test_the_streets_that_are_named_are_really_there(town):
    all_ = rows(town); named = {}
    for n, line, _ in all_.values():
        if n: named.setdefault(n, []).append(line)
    for spot, b in built(f'unnamed/{town}').items():
        ends = [c for i in b['ids'] for c in (all_[i][1][0], all_[i][1][-1])]; loose = [c for c in ends if ends.count(c) == 1]
        for n in b['at']:
            if b['how'] == 'near': lat, lon = map(float, spot.split(',')); assert min(away((lon, lat), q) for q in named[n]) < 165
            else: assert min(away(c, q) for c in loose or ends for q in named[n]) < 3.5, (spot, n)      # it meets the street at one of its ends
        if b['how'] is None: lat, lon = map(float, spot.split(',')); assert min(away((lon, lat), q) for on in named.values() for q in on) > 135, spot

def opened(page, town, how, also=lambda p: True, locale='en'):
    """Opens the first such street by the link of its first stretch, as somebody who got it would. Gives the spot, the street and the stretch."""
    all_ = rows(town); spot, b = next((s, b) for s, b in built(f'unnamed/{town}').items() if b['how'] == how and also([all_[i][2] for i in b['ids']])); (x, y), (u, v) = all_[b['ids'][0]][1][0], all_[b['ids'][0]][1][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#{town}/{b['ids'][0]}/{(y + v) / 2:.5f},{(x + u) / 2:.5f}"); page.locator('#nameless').wait_for(); unfold(page); return spot, b, all_[b['ids'][0]][2]

def narrow(ps):
    return all(p['road_class'] not in ('pedestrian', 'steps', 'footway') and not p.get('on_foot') for p in ps)

def said(b, l, page=None):
    names = [page.evaluate('n => latin(n)', n) if page and l == 'en' else n for n in b['at']]; return TEXT[f"nameless.{b['how']}"][l].replace('{a}', names[0]).replace('{b}', names[-1])

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_the_card_the_press_the_letter_and_the_message_say_where_it_is(visit, locale):
    l = locale[:2]; page = visit(390, 844, town='eleousa', locale=locale); numbers(page); sent = answers(page, 201, {'n': 10, 'since': SINCE})
    page.add_init_script("navigator.share = async x => { self.shared = x.text; };"); spot, b, _ = opened(page, 'eleousa', 'between', narrow)
    where = said(b, l, page); assert page.inner_text('#nameless').lower() == where.lower() and page.inner_text('#card h3') == TEXT['card.unnamed'][l]
    page.click('#cant-press'); page.locator('#cant-n').wait_for(); assert sent == [{'town': 'eleousa', 'street': '', 'spot': spot}] and page.locator('#cant-press').is_disabled()
    page.click('#cant-ask'); page.wait_for_function('self.shared'); text = page.evaluate('self.shared'); assert said(b, l) in text or where in text; assert '&ask' in text
    page.click('#feature-street-ask-town summary'); page.wait_for_selector('#ask-body'); letter = page.input_value('#ask-body')
    assert f"χωρίς όνομα, {said(b, 'el')} (" in letter and spot.replace(',', ', ') in letter and 'undefined' not in letter and 'null' not in letter and not [w for w in ('{', '}') if w in letter]
    if l == 'el': assert not english(page) - {'email', 'gov', 'gr', 'zitsa'}      # the address of the municipality
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_the_server_counts_the_street_that_is_open_and_not_the_one_beside_it(visit, site):
    page = visit(town='eleousa'); pressed = []; stored = lambda table: sorted((r['town'], r['street'], r['spot'], r['count']) for r in site.sql('reports', f"SELECT * FROM {table} WHERE street = '' AND town = 'eleousa'"))
    for how in ('off', 'near', 'between'):
        spot, _, _ = opened(page, 'eleousa', how, narrow); page.click('#cant-press'); page.wait_for_function("document.getElementById('cant-msg').textContent.startsWith('Counted')"); pressed.append(('eleousa', '', spot, 1))
    assert stored('cant_pass') == stored('cant_pass_days') == sorted(pressed) and not page.problems

def test_what_was_pressed_is_remembered_and_the_other_stretches_are_the_same_street(visit):
    page = visit(town='preveza'); numbers(page); answers(page, 201, {'n': None, 'since': SINCE}); spot, b, _ = opened(page, 'preveza', 'off', lambda ps: len(ps) > 1)
    page.click('#cant-press'); page.wait_for_function("document.getElementById('cant-msg').textContent.startsWith('Counted')")
    assert page.evaluate("localStorage.getItem('cannot_pass')") == json.dumps([f'preveza||{spot}'])
    page.click('#feature-street-whole-plan summary'); rows_ = page.locator('#feature-street-whole-plan .rk'); rows_.first.wait_for(); assert page.locator('.find-band').count() == len(b['ids'])
    page.click('#lang'); page.wait_for_function("t => document.getElementById('cant-msg')?.textContent === t", arg=TEXT['cant-pass.yours']['el']); assert page.locator('#cant-press').is_disabled() and page.locator('#nameless').count() == 1 and not page.problems

def test_a_street_that_nothing_names_is_called_by_its_point(visit):
    page = visit(town='preveza'); numbers(page); spot, _, _ = opened(page, 'preveza', None); assert page.inner_text('#nameless') == 'At ' + spot.replace(',', ', ') and page.locator('#cant-press').is_enabled() and not page.problems

def test_without_the_list_the_card_stays_as_it_was(visit):
    page = visit(town='eleousa'); numbers(page); page.route('**/cant-pass/unnamed/*', lambda r: r.abort()); all_ = rows('eleousa'); i, (_, line, _) = next((i, r) for i, r in all_.items() if not r[0])
    page.goto('about:blank'); page.goto(f"{page.site}#eleousa/{i}/{(line[0][1] + line[-1][1]) / 2:.5f},{(line[0][0] + line[-1][0]) / 2:.5f}"); page.wait_for_function("document.querySelector('#card h3')?.textContent === 'Unnamed street'"); page.wait_for_load_state('networkidle')
    assert page.locator('#cant').count() == 0 and page.locator('#nameless').count() == 0 and page.locator('#street-share').count() == 1

def test_what_such_a_card_needs_is_asked_for_together(visit):
    """On a slow phone each wait for a file counts, so the streets without a name do not wait for the two scripts that read them, and come once."""
    page = visit(town='eleousa'); numbers(page); held, asked = [], []; page.route('**/cant-pass.js', held.append); page.route('**/nameless.js', held.append)
    page.on('request', lambda r: asked.append(r.url)); i, (_, line, _) = next((i, r) for i, r in rows('eleousa').items() if not r[0]); page.goto('about:blank')
    with page.expect_request('**/cant-pass/unnamed/eleousa.json'): page.goto(f"{page.site}#eleousa/{i}/{(line[0][1] + line[-1][1]) / 2:.5f},{(line[0][0] + line[-1][0]) / 2:.5f}", wait_until='commit')
    page.wait_for_function("performance.getEntriesByType('resource').some(e => e.name.endsWith('/unnamed/eleousa.json'))"); assert page.locator('#nameless').count() == 0 and sorted(r.request.url.split('/')[-1] for r in held) == ['cant-pass.js', 'nameless.js']
    page.unroute('**/cant-pass.js'); page.unroute('**/nameless.js')
    for r in held: r.continue_()
    page.locator('#nameless').wait_for(); page.locator('#cant-press').wait_for(state='attached'); assert [sum(u.endswith(f) for u in asked) for f in ('/unnamed/eleousa.json', '/nameless.js')] == [1, 1], asked; assert not page.problems

@pytest.mark.parametrize('how', ['between', 'near'])
def test_the_picture_the_poster_and_the_message_of_a_shared_one(visit, how):
    page = visit(390, 844, town='eleousa'); numbers(page); page.add_init_script("navigator.canShare = () => true; navigator.share = async x => { self.shared = x.text; };"); _, b, _ = opened(page, 'eleousa', how, narrow); where = said(b, 'en', page)
    page.click('#street-share'); page.click('#share-send'); page.wait_for_function('self.shared'); assert page.evaluate('self.shared').startswith(f'Unnamed street {where}, ')
    assert where in page.locator('#share-pic img').get_attribute('alt'); page.click('#poster-make'); page.locator('#send img[data-link]').wait_for(); assert page.inner_text('#share-pic').count(TEXT['poster.failed']['en']) == 0 and not page.problems

def test_the_report_of_the_town_lists_it_by_where_it_is(visit):
    page = ready(visit(town='eleousa')); spot, b = next((s, b) for s, b in built('unnamed/eleousa').items() if b['how'] == 'between'); numbers(page, ['', spot, 41, SINCE], ['', '1.0000,2.0000', 99, SINCE])
    page.reload(); ready(page); report(page); got = section(page, 'cant-pass').locator('tbody tr').all_text_contents(); assert len(got) == 1 and '41' in got[0] and f"Unnamed street {said(b, 'en', page)}" in got[0] and not page.problems

def titled(b, spot):
    """What a street is called in both languages, worked out without the scripts."""
    from latin import latin
    names = lambda l: [latin(n) if l == 'en' else n for n in b['at']] or ['']
    return {l: TEXT['nameless.title'][l].replace('{where}', TEXT[f"nameless.{b['how'] or 'at'}"][l].replace('{a}', names(l)[0]).replace('{b}', names(l)[-1]).replace('{at}', spot.replace(',', ', '))) for l in ('en', 'el')}

@pytest.mark.parametrize('page', ['schools', 'health', 'stops'])
def test_the_lists_say_it_as_the_map_does(page):
    """A row that leads to a stretch without a name says where that is, and "I can't pass here" is on top there too."""
    html_ = (ROOT / f'_site/{page}.html').read_text(encoding='utf8'); of = {}; seen = 0
    for l in ('en', 'el'):
        for town, id_, end, words in re.findall(r'<a href="\./#([a-z-]+?)(?:-\d+)?/([^/"]+)/[-\d.,]+(/here)?"[^>]*>(?:<b[^>]*>[^<]*</b><span[^>]*>)?([^<]+)<', re.search(rf'<main lang="{l}".*?</main>', html_, re.S)[0]):
            if id_ == 'to-school': continue
            if town not in of: of[town] = {i: titled(b, s) for s, b in built(f'unnamed/{town}').items() for i in b['ids']}
            assert end, (town, id_); name = of[town].get(unquote(id_)); seen += bool(name)
            assert (html.unescape(words) == name[l]) if name else not words.startswith(('Unnamed', 'Δρόμος χωρίς')), (town, id_, words)
    assert seen > 0 or page == 'health'

@pytest.mark.parametrize('kind', ['school', 'hospital', 'stop'])
def test_the_letters_name_each_of_them_by_itself(kind):
    seen = 0
    for f in sorted((ROOT / f'_site/{kind}').glob('*.json')):
        t = json.loads(f.read_text(encoding='utf8')); of = {i: titled(b, s) for s, b in built(f'unnamed/{f.stem}').items() for i in b['ids']}; spots = {i: s for s, b in built(f'unnamed/{f.stem}').items() for i in b['ids']}
        for x in t['places']:
            assert None not in [r[0] for r in x['streets']]
            for r in x['streets']:
                name = of.get(unquote(r[4].split('/')[1])); assert all(r[0][l] in (name[l], f"{name[l]} ({', '.join(spots[unquote(r[4].split('/')[1])].split(','))})") for l in name) if name else isinstance(r[0], str), (f.stem, x['name'], r[0]); seen += bool(name)
            shown = [json.dumps(r[0]) for r in x['streets']]; assert len(set(shown)) == len(shown), (f.stem, x['name'], shown)
    assert seen

def test_the_text_pages_say_where_a_part_is_that_meets_no_named_street():
    found = [p for path, p in pack_tables.unpack(ROOT / '_site').items() if path.startswith('streets/en/preveza/')]; text = ' '.join(found)
    assert found and re.search(r'>At \d+\.\d+, \d+\.\d+', text) and re.search(r'>Near <span lang="el">', text)
    assert not [p for p in found if re.search(rf"<h1[^>]*>[^<]*{TEXT['list.unnamed']['en']}", p) and re.search(r'>Part \d+<', p)]

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_text_pages_call_a_street_as_the_card_does(lang):
    """Every part of it, also one that meets another street at a corner, starts with the words of the map. A piece of a street may add the end it is at."""
    seen = Counter()
    for town in ('eleousa', 'acharnes', 'chalkida', 'corinth', 'messolonghi'):
        of = {i: (s, b) for s, b in built(f'unnamed/{town}').items() for i in b['ids']}
        for path, p in pack_tables.unpack(ROOT / '_site').items():
            if not path.startswith(f'streets/{lang}/{town}/'): continue
            for id_, words in re.findall(r'<th scope="row"><a href="/#[^/"]+/([^/"]+)/[^"]*"[^>]*>(.*?)</a>', p):
                if unquote(id_) not in of: continue
                spot, b = of[unquote(id_)]; text = html.unescape(re.sub('<[^>]+>', '', words)); seen[b['how']] += 1
                where = TEXT[f"nameless.{b['how'] or 'at'}"][lang].replace('{a}', (b['at'] or [''])[0]).replace('{b}', (b['at'] or [''])[-1]).replace('{at}', spot.replace(',', ', '))
                ends = [''] + ['. ' + TEXT['list.one_end'][lang].replace('{a}', n) for n in b['at'] if len(b['ids']) > 1]
                assert re.sub(r', \d+$', '', text).lower() in [(where.rstrip('.') + e if e else where).lower() for e in ends] or text.lower() == where.lower(), (town, id_, text, where)
    assert all(seen[h] for h in ('between', 'off', 'near'))

def test_a_screen_reader_hears_where_the_street_is(visit):
    page = visit(town='kos', locale='en-GB'); page.add_init_script(HEAR); held = []; page.route('**/cant-pass/unnamed/kos.json*', lambda r: held.append(r)); spot, b = next(iter(built('unnamed/kos').items())); lat, lon = spot.split(',')
    page.goto('about:blank'); page.goto(f"{page.site}#kos/{b['ids'][0]}/{lat},{lon}"); page.wait_for_function("document.activeElement.matches('#card h3')"); page.wait_for_function("heard && document.querySelector('#card .top + p[role=status]')"); page.wait_for_timeout(100)      # HEAR knows a place for messages a moment after it came
    for r in held: r.continue_()
    page.locator('#nameless').wait_for(); page.wait_for_function("heard.some(t => t.startsWith(document.getElementById('nameless').textContent))")      # it came after the heading had the focus
    told = "() => document.querySelector('#card h3').getAttribute('aria-describedby').split(' ').map(i => document.getElementById(i)?.textContent || '').join(' ').trim()"
    assert page.evaluate(told) == page.inner_text('#nameless') and page.inner_text('#nameless').startswith(('Off ', 'Between ')) and not page.problems      # and for who comes back to the heading
