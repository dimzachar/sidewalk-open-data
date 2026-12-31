"""A round walk inside the walking routes: it comes back to its start, keeps the visitor's choices, is refused where none is good, and a link opens the same one."""
import json, re
from pathlib import Path
import pytest
import town_files
from conftest import choose, find, with_routes
from test_map import ready
from test_route_link import follow, link

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
shown = lambda page: [page.text_content(i) for i in ('#wk-sum', '#wk-note', '#wk-tab', '#wk-list')] + [page.input_value('#wk-from')]
# a town of 15 by 15 streets, 100 m apart, in metres. kinds(name) gives the kind of the two sides, and a name is h3 for the fourth street from the south. Some streets can be left out
GRID = """({kinds = {}, only = null, minutes = 20, at = [700, 700], choices = {}, legend = [['w0', 'none', ['none']], ['w1', 'thin', ['<1.0']], ['w2', 'maybe', ['1.0-2.0']], ['w4', 'wide', ['>2.0']]], ramps = null}) => {
  const c = (x, y) => [23.7 + x / (111320 * Math.cos(38 * Math.PI / 180)), 38 + y / 110950], rows = [];
  for (let i = 0; i < 15; i++) for (const d of ['h', 'v']) if (!only || only.includes(d + i)) rows.push({id: d + i, xy: Array.from({length: 15}, (_, k) => d === 'h' ? c(k * 100, i * 100) : c(i * 100, k * 100))});
  const net = Walk.network(rows, {ramps, kinds: p => [kinds[p.id] || 'wide', kinds[p.id] || 'wide']}), is = Round.levels(legend), A = Walk.snap(net, c(...at), choices.noSteps);
  const o = {noSteps: false, avoidUnknown: true, avoidRamps: false, ...choices}, r = Round.suggest(net, is, A, minutes, o);
  const plain = w => ({m: w.m, by: w.levels, twice: w.twice, good: w.good, streets: [...new Set(w.legs.map(l => l.p.id))], ends: [w.legs[0].xy[0], w.legs.at(-1).xy.at(-1)], dots: w.dots,
    whole: w.legs.every((l, i) => !i || Walk.apart(l.xy[0], w.legs[i - 1].xy.at(-1), net.scale) < 1)});
  return {best: r.best, is, start: A.c, walks: r.walks.map(w => ({...plain(w), again: plain(Round.again(net, is, A, w.via, minutes, o))}))}}"""

@pytest.fixture
def grid(visit):
    page = with_routes(ready(visit())); page.add_script_tag(url=page.site + 'round.js')
    return lambda **o: page.evaluate(GRID, o)

@pytest.mark.parametrize('minutes', [20, 30, 45])
def test_a_walk_comes_back_to_its_start_on_other_streets_in_about_the_time(grid, minutes):
    got = grid(minutes=minutes); assert len(got['walks']) > 1
    for w in got['walks']:
        assert w['ends'][0] == pytest.approx(got['start'], abs=1e-6) and w['ends'][1] == pytest.approx(got['start'], abs=1e-6) and w['whole']
        assert abs(w['m'] / 72 - minutes) <= .15 * minutes and w['twice'] <= .15
        assert w['again'] == {k: v for k, v in w.items() if k != 'again'}                   # what a link opens

def test_the_walk_goes_round_streets_without_a_wide_sidewalk(grid):
    bad = {k: 'none' for k in ('h6', 'v6', 'h8')}
    best = grid(kinds=bad)['walks'][0]; assert best['by']['none'] / best['m'] < .1 and best['good'] > .85
    none = grid(kinds={f'{d}{i}': 'none' for d in 'hv' for i in range(15)}); assert none['walks'] == [] and none['best'] == 0
    dark = grid(kinds={f'{d}{i}': 'unknown' for d in 'hv' for i in range(15)}); assert dark['walks'] == [] and dark['best'] == 0        # unknown is never called good
    maybe = grid(kinds={f'{d}{i}': 'maybe' for d in 'hv' for i in range(15)}); assert maybe['walks'] == [] and maybe['best'] == 0      # 1 to 2 m may be under 1.5 m

def test_a_single_street_is_no_round_walk(grid):
    got = grid(only=['h7']); assert got['walks'] == [] and got['best'] is None

def test_steps_are_left_out_when_the_visitor_says_so(grid):
    steps = {'h7': 'steps', 'v5': 'steps', 'v9': 'steps'}
    for w in grid(kinds=steps, at=[700, 650], choices={'noSteps': True})['walks']:
        assert w['by']['steps'] == 0 and not {'h7', 'v5', 'v9'} & set(w['streets'])

def test_what_counts_as_wide_starts_at_one_and_a_half_metres(grid):
    is_ = grid(legend=[['a', 'none', ['none']], ['b', 'x', ['<1.5']], ['c', 'y', ['1.5-2.1']], ['d', 'z', ['2.1-3.0', '>3.0', '>2.1']], ['e', 'u', ['1.0-1.65']], ['f', 'v', ['≥1.5']], ['g', 'w', ['≤0.8']], ['h', 't', ['1.0-1.5']]])['is']
    assert {k: is_[k] for k in 'xyzuvwt'} == {'x': 'narrow', 'y': 'good', 'z': 'good', 'u': 'between', 'v': 'good', 'w': 'narrow', 't': 'narrow'}
    assert is_['ped'] == 'good' and is_['unknown'] == is_['path'] == 'unknown'

def walk(page, start=None, time=None):
    if page.locator('#walk').get_attribute('open') is None: page.click('#walk > summary')
    page.wait_for_function("document.querySelector('#wk-names option')"); page.click('#wk-round')
    if start: page.fill('#wk-from', start); page.press('#wk-from', 'Enter')
    if time: page.click(f'#wk-long [data-time={time}]')

def test_a_round_walk_in_athens_a_second_one_and_its_link(visit):
    page = visit(town='athens-6'); asked = []; page.on('request', lambda r: asked.append(r.url)); ready(page); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    assert page.locator('#wk-long').is_hidden() and page.locator('#wk-to').is_visible() and not any('round.js' in u for u in asked)
    walk(page, 'Πατησίων'); page.locator('#wk-out').wait_for()
    assert page.locator('#wk-to').is_hidden() and page.locator('#wk-which').is_hidden()
    said = page.inner_text('#wk-sum'); m, n, share = re.search(r'about ([\d,]+) m, some (\d+) minutes.*?\((\d+)%\)', said, re.S).groups()
    assert 25 <= int(n) <= 35 and int(share) >= 50 and abs(int(m.replace(',', '')) / 72 - int(n)) < 1, said
    page.click('#wk-opts > summary'); page.click('#wk-steps'); page.wait_for_function('t => document.getElementById("wk-sum").textContent && document.getElementById("wk-note").textContent.includes(t)', arg=TEXT['route.left_out']['en'][:20])
    first = shown(page); sent = link(page)
    assert re.fullmatch(re.escape(page.site) + r'athens\?route=(-?[\d.]+,){5}-?[\d.]+&with=unknown-steps-thirty&part=6', sent) and TEXT['round.link_field']['en'] in page.inner_text('#wk-way')
    page.click('#wk-another'); second = shown(page); assert second[3] != first[3] and link(page) != sent                   # the open link follows the walk
    for address, want in ((sent, first), (link(page), second)):
        follow(page, address); page.locator('#wk-out').wait_for(); assert shown(page) == want and link(page) == address
        assert page.get_attribute('#wk-round', 'aria-pressed') == 'true' and page.get_attribute('#wk-steps', 'aria-pressed') == 'true'
    page.click('#wk-another'); page.wait_for_function('t => document.getElementById("wk-list").textContent !== t', arg=second[3])      # a link brings one walk, the others are looked for
    page.click('#wk-there'); assert page.locator('#wk-out').is_hidden() and page.locator('#wk-to').is_visible() and page.input_value('#wk-from')
    assert not page.problems

def test_it_starts_from_the_street_or_the_neighbourhood_that_is_open(visit):
    page = ready(visit()); choose(page, 'thessaloniki'); page.wait_for_function("document.getElementById('town').dataset.town === 'thessaloniki'")
    find(page, 'Τσιμισκή'); walk(page); page.locator('#wk-out').wait_for(); assert page.input_value('#wk-from') == 'Ioanni Tsimiski'
    page.click('#wk-clear'); page.fill('#wk-from', 'Τούμπα'); page.press('#wk-from', 'Enter')
    asked = page.locator('#wk-ask-from button', has_text=TEXT['hood.area']['en']); asked.first.wait_for(); assert asked.count() == 2; asked.first.click()       # Άνω or Κάτω Τούμπα
    page.wait_for_function("document.getElementById('wk-from').value && !document.getElementById('wk-out').hidden"); assert 'Toumba' in page.input_value('#wk-from') and not page.problems

def test_where_no_walk_is_good_the_page_says_so(visit):
    page = ready(visit()); choose(page, 'elounda'); page.wait_for_function("document.getElementById('town').dataset.town === 'elounda'"); page.click('#walk > summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    street = page.evaluate("document.querySelector('#wk-names option').value"); starts = [TEXT[k]['en'].split('{')[0] for k in ('round.none', 'round.none_good')]
    walk(page, street)
    for time in ('twenty', 'thirty', 'forty-five'):
        page.click(f'#wk-long [data-time={time}]'); page.wait_for_function('s => s.some(t => document.getElementById("wk-msg").textContent.startsWith(t))', arg=starts)
        assert page.locator('#wk-out').is_hidden()
    assert not page.problems

def test_a_link_whose_streets_are_gone_says_so(visit):
    page = ready(visit()); follow(page, page.site + 'athens?route=37.9838,23.7275,37.1,23.1,37.2,23.2&with=unknown-twenty&part=1')
    page.wait_for_function('t => document.getElementById("wk-msg")?.textContent === t', arg=TEXT['round.gone']['en']); assert not page.problems

def test_it_fits_a_phone_in_greek(visit):
    page = ready(visit(360, 780, locale='el-GR', town='chania')); walk(page, 'Κισσάμου'); page.locator('#wk-out').wait_for(); page.click('#wk-share')
    assert page.evaluate('document.documentElement.scrollWidth') == 360 and page.evaluate('[...told]') == [] and TEXT['round.link_field']['el'] in page.inner_text('#wk-way')
    page.click('#lang'); assert 'A round walk of about' in page.inner_text('#wk-sum') and page.inner_text('#wk-share') == TEXT['round.share']['en'] and not page.problems
