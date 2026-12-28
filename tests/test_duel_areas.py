"""The game between two neighbourhoods on /duel: its figures worked out again from the dataset, who may meet whom, and what its links, pictures and letter say."""
import html, io, itertools, json, re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from PIL import Image
import pytest
import build_area_pages as A
from test_access import check
from test_duel import KNOWN, play, rows, said, some
from test_map import ready
from test_share_area import TOLD, PLACES

SITE = Path(__file__).parent.parent / '_site'
FILE = lambda town: json.loads((SITE / f'homes/{town}.json').read_text(encoding='utf8'))
HOODS = [{**p, 'town': town, 'code': f"{town},n,{p['key']}", 'told': TOLD[town][p['key']]} for town, found in PLACES.items() for p in found.values()]
ABLE = [h for h in HOODS if 'el' in h['told']]

def hood(town, name): return next(h for h in HOODS if (h['town'], h['name']['el']) == (town, name))

def weigh(h, limit):
    """(all, read, narrow or missing, missing) in metres of street sides, from the open dataset."""
    lat, lon = h['at']; every, read, bad = A.count(rows(h['town']), limit, lon, lat)
    none = sum(s['length_m'] * A.inside(s['line'], lon, lat) * sum(bool(w) and w['figure'] == 'none' for w in A.B.sidewalks(s)) for s in rows(h['town']) if not s['on_foot'])
    return every, read, bad, none

def pair(town, fits):
    """Two neighbourhoods of a town that are far enough from each other and whose shares, of bad and of missing, fit."""
    limit = FILE(town)['limit']; able = [h for h in ABLE if h['town'] == town][:40]; known = [(h, *(lambda s: (100 * s[2] / s[1], 100 * s[3] / s[1]))(weigh(h, limit))) for h in able]
    for (a, x, n), (b, y, m) in itertools.permutations(known, 2):
        if max(abs(a['at'][0] - b['at'][0]), abs(a['at'][1] - b['at'][1])) > .006 and fits(x, y, n, m): return a, b
    raise AssertionError(f'no such pair in {town}')

def test_the_figures_are_those_of_the_dataset_and_the_same_ones_play_as_have_a_picture(visit):
    page = visit(town=''); page.goto(page.site + 'duel'); page.wait_for_function('window.Duel'); picked = [h for h in HOODS if KNOWN()['towns'][h['town']].get('how')]
    got = page.evaluate("""async list => { const out = []; for (const c of list) { const o = await Duel.read(c), s = Duel.weigh(o, o.t.limit); out.push([o.name, Duel.barred(o), s.all, s.read, s.bad, s.none]); } return out; }""", [h['code'] for h in picked])
    for h, (name, barred, *_) in zip(picked, got): assert name == h['name']['el'] and barred == (None if 'el' in h['told'] else 'few'), h
    far = [x for x in zip(picked, got) if x[0]['name']['el'] == 'πλατεία Κρονίου']; assert far      # a street 1.5 km long passes here and starts more than a kilometre away
    for h, g in list(zip(picked, got))[::9] + far: assert all(abs(x - y) < 1 + x / 5000 for x, y in zip(weigh(h, FILE(h['town'])['limit']), g[2:])), (h, g)
    assert len(ABLE) > 250 and not page.problems

def test_the_worse_neighbourhood_wins_whoever_asks(visit):
    a, b = pair('athens', lambda x, y, n, m: x > y + 6)
    for one, other, i in ((a, b, 0), (b, a, 1)):
        page = play(visit, one['code'], other['code']); assert 'The crown goes to' in said(page) and page.locator('.crown').evaluate_all('v => v.map(e => !e.classList.contains("no"))') == [i == 0, i == 1]
        assert page.locator('.figure').all_inner_texts() == [h['told']['en']['say'].split()[0] for h in (one, other)] and page.locator('main:visible h1').inner_text() == 'My neighbourhood is worse than yours' and not page.problems

def test_close_ones_go_on_to_missing_sidewalks_and_then_to_a_draw(visit):
    a, b = pair('athens', lambda x, y, n, m: abs(x - y) < 4.9 and n > m + 6); page = play(visit, a['code'], b['code'])
    assert page.locator('.rounds tbody tr').count() == 2 and page.locator('.crown').nth(0).get_attribute('class') == 'crown'
    a, b = pair('athens', lambda x, y, n, m: abs(x - y) < 4.9 and abs(n - m) < 4.9); page = play(visit, a['code'], b['code'])
    assert 'draw' in said(page) and page.locator('.rounds tbody tr').count() == 2 and page.locator('.save').count() <= 1 and not page.problems      # never by metres

def test_who_does_not_meet(visit):
    at = lambda town: next(h for h in ABLE if h['town'] == town)['code']
    for one, other, why in (('thessaloniki', 'rafina', 'measured on a drawing'), ('kos', 'rafina', 'does not say where a sidewalk is missing'), ('elefsina', 'rafina', 'usable width')):
        page = play(visit, at(other), at(one)); assert 'cannot be compared' in said(page) and why in said(page) and page.locator('.crown, .rounds, .save').count() == 0 and page.locator('#next').is_visible() and not page.problems
    page = play(visit, at('rafina'), at('athens')); assert 'only missing sidewalks count' in page.inner_text('.out') and page.locator('.figure').count() == 0
    close = next((a, b) for a, b in itertools.combinations([h for h in ABLE if h['town'] == 'athens'], 2) if abs(a['at'][0] - b['at'][0]) < .001 and abs(a['at'][1] - b['at'][1]) < .001)
    assert 'almost the same place' in said(play(visit, *(h['code'] for h in close)))
    street = some('athens', 1.0, lambda b, n: b > 99.99); page = play(visit, at('athens'), street); assert page.locator('.card').count() == 1 and '&b=' not in page.url      # a street does not meet a neighbourhood
    few = next(h for h in HOODS if h['town'] == 'larissa' and 'el' not in h['told']); assert 'Too little is measured' in said(play(visit, few['code']))
    planned = next(h for h in HOODS if not KNOWN()['towns'][h['town']].get('how')); assert 'have not been measured' in said(play(visit, planned['code']))

def test_a_whole_game_on_a_phone(visit):
    """Pick one, send it, open the link as a friend, pick another, save the picture, send the result, and go on to the letter."""
    page = visit(390, 844, town=''); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); page.goto(page.site + 'duel'); page.asked = []; page.on('request', lambda r: page.asked.append(r.url))
    def pick(name): page.fill('#street', name); page.locator('#street-list li').first.wait_for(); page.press('#street', 'Enter')
    def sent(button): page.click(button); page.wait_for_function("document.querySelector('.sent').textContent"); return page.evaluate('navigator.clipboard.readText()').rsplit('\n', 1)
    pick('Παγκράτι'); page.locator('#send').wait_for(); assert '#mine=athens,n,' in page.url; words, link = sent('#send')
    assert 'Pangrati (Athens)' in words and link == f'{page.site}duel/athens/pagkrati'
    page.goto('about:blank'); page.goto(link); page.locator('.card').wait_for(); assert urlsplit(page.url).path == '/duel' and 'worse than this one' in said(page) and page.locator('#street').bounding_box()['y'] < 500
    page.fill('#street', 'Κυψέλη'); page.locator('#street-list li').first.wait_for(); assert all('Neighbourhood' in t for t in page.locator('#street-list li').all_inner_texts()); page.press('#street', 'Enter')
    page.locator('.save').wait_for(); assert 'crown goes to' in said(page) and page.locator('.card').count() == 2
    with page.expect_download() as d: page.click('.save')
    assert d.value.suggested_filename == 'pagkrati-kypseli.png' and Image.open(io.BytesIO(Path(d.value.path()).read_bytes())).size == (1080, 1350)
    words, link = sent('#next'); assert link == f'{page.site}duel/athens/kypseli' and 'is worse than yours: 58%' in words
    words, link = sent('#result'); assert re.fullmatch(re.escape(page.site) + r'duel/result/areas\?a=athens,n,[\d.]+,[\d.]+&b=athens,n,[\d.]+,[\d.]+', link) and 'neighbourhood worse' in words
    told = lambda: (said(page), page.locator('.card').all_inner_texts()); shown = told(); page.goto('about:blank'); page.goto(link); page.locator('.card').nth(1).wait_for(); assert told() == shown
    page.locator('.act a').click(); page.wait_for_function("document.querySelector('#card h3')"); assert '/write' in page.url or page.locator('#feature-street-ask-town').count(); assert not page.problems

def test_the_result_goes_with_its_picture_where_apps_take_one(visit):
    page = visit(390, 844, town=''); page.add_init_script("window.sent = []; navigator.canShare = d => !!d.files; navigator.share = async d => { sent.push([d.files?.[0].name, d.files?.[0].size, d.text, d.url]) }")
    page.goto(f"{page.site}duel#a={hood('athens', 'Παγκράτι')['code']}&b={hood('athens', 'Κυψέλη')['code']}"); page.locator('.save').wait_for(); page.click('#result'); page.wait_for_function('sent.length')
    name, size, text, url = page.evaluate('sent')[0]; assert name == 'pagkrati-kypseli.png' and size > 20000 and '/duel/result/areas?' in text and url is None and not page.problems

def test_the_letter_is_about_the_worst_street_there(visit):
    h = hood('athens', 'Κυψέλη'); lat, lon = h['at']; sums = {}
    for s in rows('athens'):
        if s['on_foot'] or not s['street_name']: continue
        m = s['length_m'] * A.inside(s['line'], lon, lat); sums[s['street_name']] = sums.get(s['street_name'], 0) + m * sum(bool(w) and A.B.narrow(w, 1.5) for w in A.B.sidewalks(s))
    page = play(visit, hood('athens', 'Παγκράτι')['code'], h['code']); worst = page.evaluate('async c => (await Duel.read(c)).area && Duel.worst(await Duel.read(c)).name', h['code'])
    assert worst == max(sums, key=sums.get); id_ = unquote(page.locator('.act a').get_attribute('href').split('/')[2]); assert next(s for s in rows('athens') if s['id'] == id_)['street_name'] == worst

def test_every_neighbourhood_that_can_play_has_a_link_with_its_own_picture():
    pages = set()
    for h in ABLE:
        file = SITE / f"duel/{h['town']}/{h['told']['slug']}.html"; pages.add(file); text = html.unescape(file.read_text(encoding='utf8')); picture = SITE / re.search(r'og:image" content="[^"]*?/(pictures/duel/[^"?]+)', text)[1]
        assert f"location.replace('/duel#a={h['code']}')" in text and 'name="robots" content="noindex"' in text and 'og:url' not in text and h['told']['el']['say'] in text and h['name']['el'] in text
        assert Image.open(picture).size == (1200, 630) and picture.stat().st_size < 120000
        share = h['told']['el']['say'].split('%')[0]; assert ('χειρότερη από τη δική σου' in text) == (share.isdigit() and int(share) >= 50), h
    assert pages == {f for f in (SITE / 'duel').glob('*/*.html') if f.parent.name != 'result'}

@pytest.mark.parametrize('path, locale, scheme', [('el/duel', 'en-GB', 'light'), ('duel', 'el-GR', 'dark')])
def test_in_greek_on_a_small_phone_and_for_the_checker(visit, path, locale, scheme):
    page = play(visit, hood('athens', 'Παγκράτι')['code'], hood('athens', 'Κυψέλη')['code'], path, locale=locale); page.emulate_media(color_scheme=scheme); page.set_viewport_size({'width': 320, 'height': 640}); page.locator('.save').wait_for()
    text = page.locator('main:visible .tool').inner_text(); assert 'Το στέμμα πάει στη γειτονιά Κυψέλη' in text and not re.search(r'sidewalk|street|under|\{', text) and page.evaluate('document.documentElement.scrollWidth') <= 320
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)"); check(page, ['#lang'] if path != 'duel' else ()); assert not page.problems

def test_the_ways_in(visit):
    h = hood('athens', 'Παγκράτι'); page = ready(visit(town=f"athens-{h['part']}/area/{h['key']}"), False); fold = page.locator('#feature-area-share-area'); page.locator('.at-place').wait_for()
    if fold.get_attribute('open') is None: fold.locator('> summary').click()
    page.click('#area-duel'); page.locator('#send').wait_for(); assert f"/duel#mine={h['code']}" in page.url
    page.goto(page.site + 'duel'); page.locator('main:visible .intro a').click(); page.locator('.card').nth(1).wait_for(); assert page.locator('main:visible .intro:visible').count() == 0 and not page.problems
