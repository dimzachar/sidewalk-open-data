"""The game between two streets: its figures worked out again from the dataset, who may meet whom, and what its links and their previews say."""
import collections, functools, json, math, re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import pytest, shapely
import build_duel, build_town_pictures as B, town_files
from conftest import find
from test_access import check
from test_map import ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TEXT = {**json.loads((ROOT / 'site/text/duel.json').read_text(encoding='utf8')), **json.loads((ROOT / 'site/text/homes.json').read_text(encoding='utf8'))}
KNOWN = lambda: json.loads(re.search(r'id="known">(.*?)</script>', (SITE / 'duel.html').read_text(encoding='utf8'), re.S)[1])

@functools.cache
def rows(town): return json.loads((SITE / f'data/v1/towns/{town}.json').read_text(encoding='utf8'))['stretches']

@functools.cache
def names(town):
    """The stretches of each street name, from the open dataset and not from the files of the page."""
    out = collections.defaultdict(list)
    for s in rows(town):
        if s['street_name']: out[s['street_name']].append(s)
    return dict(out)

def weigh(street, limit):
    """Metres of sides: all, read, narrow or missing, missing."""
    every = read = bad = none = 0
    for s in street:
        for w in [] if s['on_foot'] else B.sidewalks(s):
            m = s['length_m']; every += m
            if w and 'rebuilt_by' not in s: read += m; bad += m * B.narrow(w, limit); none += m * (w['figure'] == 'none')
    return every, read, bad, none

def code(town, s):
    line = s['line']; i = (len(line) - 1) // 2; a, b = line[i], line[i + 1]
    return f'{town},{(a[1] + b[1]) / 2:.5f},{(a[0] + b[0]) / 2:.5f}'

def middle(line):
    """(lat, lon) halfway along the line, as the card on the map gives it to the game."""
    k = math.cos(math.radians(line[0][1])); long = [math.hypot((b[0] - a[0]) * k, b[1] - a[1]) for a, b in zip(line, line[1:])]; left, i = sum(long) / 2, 0
    while i < len(long) - 1 and left > long[i]: left -= long[i]; i += 1
    f = left / long[i] if long[i] else 0; return [line[i][j] + f * (line[i + 1][j] - line[i][j]) for j in (1, 0)]

def joined(street):
    """Whether the stretches form one line, so that the name has one street and none of its sides is the middle of a divided road."""
    ends = collections.Counter(tuple(round(v, 5) for v in c) for s in street for c in (s['line'][0], s['line'][-1])); left = list(street[1:]); have = {tuple(round(v, 5) for v in c) for c in (street[0]['line'][0], street[0]['line'][-1])}
    while more := [s for s in left if {tuple(round(v, 5) for v in c) for c in (s['line'][0], s['line'][-1])} & have]:
        for s in more: left.remove(s); have |= {tuple(round(v, 5) for v in c) for c in (s['line'][0], s['line'][-1])}
    return not left and max(ends.values()) <= 2 and sum(n == 1 for n in ends.values()) == 2

def all_that(town, limit, fits):
    """(metres of sides, name, code) of the streets with everything read for which fits(share of bad, share of missing) holds, the shortest first."""
    found = []
    for name, street in names(town).items():
        every, read, bad, none = weigh(street, limit)
        if every >= 200 and abs(read - every) < .01 and fits(100 * bad / read, 100 * none / read) and joined(street): found.append((read, name, code(town, street[0])))
    assert found, f'no such street in {town}'; return sorted(found)

some = lambda *what: all_that(*what)[0][2]

def play(visit, a, b=None, path='duel', key='a', **kw):
    page = visit(390, 844, **kw); page.goto('about:blank'); page.goto(f'{page.site}{path}#{key}={a}' + (f'&b={b}' if b else ''))
    page.wait_for_function("document.querySelector('.say')?.textContent && !/^(Loading|Φόρτωση)/.test(document.querySelector('.say').textContent)"); return page

said = lambda page: page.locator('.say').inner_text()

@pytest.mark.parametrize('town, limit', [('athens', 1.0), ('rafina', 1.5), ('chania', 1.5), ('thessaloniki', 1.5)])
def test_the_figures_are_those_of_the_dataset(visit, town, limit):
    # streets in one piece, whose sides are all sidewalks: test_whole_street.py looks after the others
    wanted = {name: (code(town, s[0]), weigh(s, limit), len(s)) for name, s in names(town).items() if len(s) < 12}; wanted = dict(list(wanted.items())[::max(1, len(wanted) // 150)])
    page = visit(town=''); page.goto(page.site + 'duel'); page.wait_for_function('window.Duel')
    got = page.evaluate("""async ([list, limit]) => Object.fromEntries(await Promise.all(Object.entries(list).map(async ([n, at]) => { const o = await Duel.read(at), s = Duel.weigh(o, limit);
        return [n, { name: o.name, rows: o.rows.length, mid: o.parts.some(p => p.sides?.some(x => x[2])), sums: [s.all, s.read, s.bad, s.none], barred: Duel.barred(o) }]; })))""", [{n: w[0] for n, w in wanted.items()}, limit])
    compared = 0
    for n, (_, sums, k) in wanted.items():
        g = got[n]
        if g['name'] != n or g['rows'] != k or g['mid']: continue
        compared += 1; assert all(abs(a - b) < 1 for a, b in zip(g['sums'], sums)), (n, g, sums)
        assert g['barred'] == ('foot' if not sums[0] else 'few' if sums[1] < 100 or sums[1] < sums[0] / 2 else None) or abs(sums[1] - 100) < 1, n
    assert compared >= 40 and not page.problems

@pytest.mark.parametrize('town', ['agios-nikolaos', 'athens', 'chania', 'larissa'])
def test_a_link_opens_the_street_it_was_made_for(visit, town):
    """Also where another street crosses at the point that the link holds, whether the game or the card on the map made the link."""
    page = visit(); page.goto(page.site + 'duel'); named = [s for street in names(town).values() for s in street]
    k = math.cos(math.radians(named[0]['line'][0][1])); flat = lambda c: (c[0] * k * 111320, c[1] * 110950); lines = shapely.STRtree([shapely.LineString(map(flat, s['line'])) for s in named])
    def crossed(s): return any(named[i]['street_name'] != s['street_name'] for lat, lon in (middle(s['line']), map(float, code(town, s).split(',')[1:])) for i in lines.query(shapely.Point(flat((lon, lat))), 'dwithin', 2))
    named = [s for s in named if crossed(s)]; assert named
    wrong = page.evaluate("""async ([town, list]) => { const wrong = [], streets = new Map();
        for (const [id, at] of list) { const o = await Duel.read(`${town},${at}`); if (!o.rows.some(r => r.id === id)) wrong.push(id); streets.set(o.rows[0].id, o); }
        for (const o of streets.values()) { const back = await Duel.read(new URL(Duel.dare(o).url).searchParams.get('a')); if (!back.rows.includes(o.rows[0])) wrong.push(o.name); }
        return wrong; }""", [town, [[s['id'], '{:.5f},{:.5f}'.format(*middle(s['line']))] for s in named]])
    assert not wrong and not page.problems, wrong

def test_the_worse_street_wins_whoever_asks(visit):
    bad, good = some('dafni-ymittos', 1.5, lambda b, n: b > 99.99), some('dafni-ymittos', 1.5, lambda b, n: b == 0)
    for a, b, i in ((bad, good, 0), (good, bad, 1)):
        page = play(visit, a, b); assert 'The crown goes to' in said(page) and page.locator('.crown').evaluate_all('v => v.map(e => !e.classList.contains("no"))') == [i == 0, i == 1]
        assert page.locator('.figure').all_inner_texts() == ['100%', '0%'][::1 if i == 0 else -1] and page.locator('.rounds').count() == 0 and not page.problems

def test_a_tie_goes_on_to_missing_and_then_to_metres(visit):
    gone = some('rafina', 1.5, lambda b, n: n > 99.99); thin = some('rafina', 1.5, lambda b, n: b > 99.99 and n == 0)
    page = play(visit, thin, gone); assert page.locator('.rounds tbody tr').count() == 2 and page.locator('.rounds .won').inner_text() == '100%' and page.locator('.crown').nth(1).get_attribute('class') == 'crown'
    lengths = all_that('rafina', 1.5, lambda b, n: n > 99.99)
    page = play(visit, lengths[0][2], lengths[-1][2]); assert page.locator('.rounds tbody tr').count() == 3 and page.locator('.rounds .won').inner_text() == f'{round(lengths[-1][0])} m'
    page = play(visit, *next((x[2], y[2]) for x, y in zip(lengths, lengths[1:]) if y[0] - x[0] < 5)); assert 'draw' in said(page) and page.locator('.rounds .won').count() == 0

def test_two_good_streets_win_nothing(visit):
    a = some('irakleio', 1.5, lambda b, n: b == 0); b = some('dafni-ymittos', 1.5, lambda b, n: b == 0)
    page = play(visit, a, b); assert 'No crown' in said(page) and page.locator('.act').count() == page.locator('#result').count() == 0 and not page.problems

@pytest.mark.parametrize('one, other, why', [('thessaloniki', 'rafina', 'measured on a drawing'), ('kos', 'rafina', 'does not say where a sidewalk is missing'), ('elefsina', 'rafina', 'usable width')])
def test_widths_that_mean_something_else_do_not_meet(visit, one, other, why):
    any_ = lambda b, n: True; here = all_that(one, 1.5, any_); page = play(visit, some(other, 1.5, any_), here[0][2])
    assert 'cannot be compared' in said(page) and why in said(page) and page.locator('.crown, .rounds').count() == 0 and page.locator('#next').is_visible() and not page.problems
    page = play(visit, here[0][2], here[-1][2]); assert 'cannot' not in said(page)      # within the town they do

def test_where_no_limit_fits_only_missing_sidewalks_count(visit):
    """Athens has a class from 1 to 2 m and Rafina one that ends at 1.5 m."""
    wide = lambda town, test: next(code(town, s[0]) for s in names(town).values() if weigh(s, 1.5)[0] >= 200 and joined(s) and all(w and test(w) for x in s if not x['on_foot'] for w in B.sidewalks(x)))
    a = wide('athens', lambda w: (w['min_m'], w['max_m']) == (1, 2)); b = wide('rafina', lambda w: w['figure'] == 'class' and w['max_m'] == 1.5); mixed = some('rafina', 1.5, lambda b, n: b > 99.99 and 10 < n < 90)
    page = play(visit, a, mixed); assert 'only missing sidewalks count' in page.inner_text('.out') and page.locator('.figure').count() == 0 and page.locator('.crown').nth(1).get_attribute('class') == 'crown'
    assert 'No crown' in said(play(visit, a, b))      # narrow in Rafina, and Athens cannot say

def test_a_whole_game_on_a_phone(visit):
    """Pick a street, send it, open the link as a friend, pick another, send the winner on. No name and no letter that is typed is sent."""
    page = visit(390, 844, town=''); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); page.goto(page.site + 'duel'); page.asked = []; page.on('request', lambda r: page.asked.append(r.url))
    def pick(name):
        page.fill('#street', name); page.locator('#street-list li').first.wait_for(); page.press('#street', 'Enter')
    def sent(button):
        page.click(button); page.wait_for_function("document.querySelector('.sent').textContent"); return page.evaluate('navigator.clipboard.readText()').rsplit('\n', 1)
    pick('Σόλωνος Αθήνα'); page.locator('#send').wait_for(); assert '#mine=athens,' in page.url; words, link = sent('#send')
    assert 'Solonos (Athens)' in words and re.fullmatch(re.escape(page.site) + r'duel/athens-\w+\?a=athens,[\d.]+,[\d.]+', link)
    page.goto('about:blank'); page.goto(link); page.locator('.card').wait_for(); assert urlsplit(page.url).path == '/duel' and 'worse than this one' in said(page) and page.locator('#street').bounding_box()['y'] < 500
    pick('Αχαρνών Αθήνα'); page.locator('#next').wait_for(); assert 'crown goes to Solonos' in said(page) and page.locator('.card').count() == 2
    words, link = sent('#next'); assert 'Solonos' in words and '/duel/athens-' in link and '&b=' not in link
    words, link = sent('#result'); q = parse_qs(urlsplit(link).query); assert set(q) == {'a', 'b'} and '/duel/result?' in link and 'Solonos' in words
    told = lambda: (said(page), page.locator('.card').all_inner_texts()); shown = told(); page.goto('about:blank'); page.goto(link); page.locator('.card').nth(1).wait_for(); assert told() == shown
    assert not any(re.search('olonos|charnon|%CE', u) for u in page.asked) and page.evaluate('Object.keys(localStorage)') == [] and not page.problems
    page.locator('.act a').click(); page.wait_for_function("document.querySelector('#card h3')"); page.locator('#feature-street-ask-town').wait_for(state='attached')      # where the text for the municipality waits
    assert page.get_attribute('#feature-street-ask-town', 'hidden') is None

def test_streets_that_cannot_play_get_a_reason(visit):
    planned = next(t for t, x in KNOWN()['towns'].items() if not x.get('how'))
    page = play(visit, code(planned, rows(planned)[0])); assert 'have not been measured' in said(page) and page.locator('.card').count() == 0 and page.locator('#street').is_visible()
    foot = next(code('athens', s[0]) for s in names('athens').values() if len(s) == 1 and s[0]['on_foot']); assert 'pedestrian street' in said(play(visit, foot))
    few = next(code('athens', s[0]) for s in names('athens').values() if len(s) == 1 and not s[0]['on_foot'] and not any(B.sidewalks(s[0]))); assert 'Too little is measured' in said(play(visit, few))
    one = some('rafina', 1.5, lambda b, n: True); assert 'same street' in said(play(visit, one, one))
    page = visit(390, 844, town=''); page.goto(page.site + 'duel#a=nowhere,1,2&b=<b>'); page.locator('#street').wait_for(); assert page.locator('.card').count() == 0 and not page.problems      # a damaged link starts a new game

def test_another_street_with_the_same_name_can_be_chosen(visit):
    page = play(visit, code('athens', names('athens')['Τρίτωνος'][0]), key='mine'); first = page.url; line = page.inner_text('.twins'); n = int(re.search(r'(\d+) streets', line)[1]); assert n > 1
    seen = {first}
    for _ in range(n - 1): page.click('.again'); seen.add(page.url)
    assert len(seen) == n; page.click('.again'); assert page.url in seen and not page.problems

def test_a_preview_is_true_of_every_street_that_gets_it(visit):
    known = KNOWN(); page = visit(town=''); page.goto(page.site + 'duel'); page.wait_for_function('window.Duel'); assert known['levels'] == {'none': build_duel.NONE, 'shares': list(build_duel.SHARES)}
    for town in ('athens', 'rafina', 'kos'):
        limit = json.loads((SITE / f'homes/{town}.json').read_text(encoding='utf8'))['limit']; streets = [(code(town, s[0]), *weigh(s, limit)[1:]) for s in names(town).values() if len(s) == 1 and weigh(s, limit)[1] >= 110 and weigh(s, limit)[1] == weigh(s, limit)[0]][:150]
        levels = page.evaluate('list => Promise.all(list.map(async c => { const o = await Duel.read(c); return [o.rows.length, Duel.level(o)]; }))', [s[0] for s in streets])
        for (_, read, bad, none), (n, level) in zip(streets, levels):
            if n > 1: continue
            share = 100 * bad / read; assert (none / read >= .95) if level == 'none' else share < 50 if level == 'any' else int(level) <= share + 1e-6 and share < int(level) + 10

def test_every_link_has_a_page_with_a_preview_in_greek():
    known = KNOWN(); index = {n: t for n, t in known['towns'].items() if t.get('how')}; assert len(index) >= 20
    for town in index:
        marks = json.loads((SITE / f'homes/{town}.json').read_text(encoding='utf8'))['marks']
        for level in ([*(['none'] if marks else []), *known['levels']['shares'], 'any']):
            page = (SITE / f'duel/{town}-{level}.html').read_text(encoding='utf8'); picture = re.search(r'og:image" content="[^"]*?/(pictures/duel/[\w-]+\.png)\?v=', page)[1]; assert (SITE / picture).stat().st_size < 120000
            assert TEXT['duel.title']['el'] in page and 'name="robots" content="noindex"' in page and 'og:url' not in page and '{' not in re.sub('(?s)<script.*?</script>', '', page)
            assert not re.search('μ,', page)      # the unit keeps its full stop
            if str(level).isdigit(): assert f'{level}%' in re.search('og:description" content="([^"]*)"', page)[1]
    assert not [p for p in (SITE / 'duel').glob('*.html') if p.stem != 'result' and p.stem.rpartition('-')[0] not in index]
    assert '"!/duel/*"' in (ROOT / 'cloudflare.config.ts').read_text() and '/duel/' not in (SITE / 'sitemap.xml').read_text() and '/el/duel' in (SITE / 'sitemap.xml').read_text()

@pytest.mark.parametrize('path, locale, scheme', [('el/duel', 'en-GB', 'light'), ('duel', 'el-GR', 'dark')])
def test_in_greek_on_a_small_phone_and_for_the_checker(visit, path, locale, scheme):
    a, b = some('rafina', 1.5, lambda b, n: b > 99.99), some('athens', 1.0, lambda b, n: b == 0); page = play(visit, a, b, path, locale=locale); page.emulate_media(color_scheme=scheme); page.set_viewport_size({'width': 320, 'height': 640})
    text = page.locator('main:visible .tool').inner_text(); assert 'Το στέμμα πάει' in text and not re.search(r'sidewalk|street|under|\{', text) and page.evaluate('document.documentElement.scrollWidth') <= 320
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)"); check(page, ['#lang'] if path != 'duel' else ()); there = page.url.split('#')[1]
    page.click('#lang'); page.locator('main[lang=en]:visible .card').nth(1).wait_for(); assert page.url.split('#')[1] == there and 'The crown goes to' in said(page) and not page.problems

def test_the_card_of_a_street_leads_to_it(visit):
    page = visit(); ready(page); find(page, '28ης Οκτωβρίου'); fold = page.locator('#feature-street-dare'); fold.locator('summary').click(); fold.locator('.un').wait_for()      # most of it is unread
    find(page, all_that('agios-nikolaos', 1.5, lambda b, n: b > 50)[-1][1]); fold.locator('a').click()
    page.locator('#send').wait_for(); assert '/duel#mine=agios-nikolaos,' in page.url and page.locator('.card').count() == 1 and not page.problems

def test_every_text_is_used():
    code_ = ''.join((ROOT / f).read_text(encoding='utf8') for f in ('site/duel.js', 'scripts/build_duel.py', 'scripts/build_duel_areas.py', 'site/index.html', 'scripts/build_site.py'))
    for k in TEXT:
        if not k.startswith('duel.'): continue
        k = k.removeprefix('duel.').removeprefix('area.'); start, _, end = k.rpartition('.'); assert k == 'link' or f"'{k}'" in code_ or f"'{end}'" in code_ or f"'duel.{k}'" in code_ or f"'area.{k}'" in code_ or f"'duel.area.{k}'" in code_ or f'T("{k}")' in code_, k
    assert set(re.findall(r"\bW\('([^']+)'[,)]", (ROOT / 'site/duel.js').read_text(encoding='utf8'))) <= set(KNOWN()['text'])

def test_the_focus_goes_to_what_a_choice_brought(visit):
    """The box is made anew after a choice. The focus fell back to the start of the page with it."""
    page = visit(390, 844, town='', locale='en-GB'); page.goto(page.site + 'duel'); at = "document.activeElement.matches('.out h2')"
    for street in ('Ακαδημίας', 'Πατησίων'):
        page.focus('#street'); page.keyboard.type(street); page.locator('#street-list li').first.wait_for(); page.keyboard.press('Enter'); page.wait_for_function(at)
        assert page.locator('.out .big, .say .big').count() == 1 and page.evaluate("getComputedStyle(document.activeElement).outlineStyle") == 'none'
    page.keyboard.press('Tab'); assert page.evaluate('document.activeElement.id') == 'send'      # and goes on from there
    url = page.url.replace('#mine=', '#a='); page.goto('about:blank'); page.goto(url); page.fill('#street', 'Κυψέλης Αθήνα'); page.locator('#street-list li').first.wait_for(); page.press('#street', 'Enter'); page.wait_for_function(at)      # and in a game
    assert 'crown goes to' in page.inner_text('.say'); page.keyboard.press('Tab'); assert page.evaluate('document.activeElement.id') == 'next'
    page.goto('about:blank'); page.goto(page.site + 'duel');      # a street that cannot play
    page.fill('#street', 'Κορίνθου'); page.locator('#street-list li[data-town=patras]').first.wait_for(); page.locator('#street-list li[data-town=patras]').first.click()
    page.wait_for_function("document.activeElement.matches('.say') && document.activeElement.textContent"); assert not page.problems
