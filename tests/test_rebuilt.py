"""Streets rebuilt after their widths were recorded (data/rebuilt/): the note on the card, and that no ranking, list or letter counts them. Their widths stay."""
import csv, json, os, re

import pytest

import build_stops
import build_worst
import town_files
from conftest import ROOT, painted, stretch
from test_report import report

DATA, OUT = str(ROOT / 'data'), str(ROOT / '_site')

WORKS = {t[:-5]: json.load(open(f'{DATA}/rebuilt/{t}', encoding='utf8'))['works'] for t in sorted(os.listdir(f'{DATA}/rebuilt'))}
REBUILT = town_files.rebuilt(DATA)
# the month in which the town's widths were recorded, or the last one of the year where only that is known (docs/towns/)
RECORDED = {'acharnes': '2022-12', 'athens': '2022-12', 'chalandri': '2024-01', 'chalkida': '2022-06', 'chania': '2019-12', 'elliniko-argyroupoli': '2023-11', 'lykovrysi-pefki': '2022-11', 'rafina': '2021-09', 'serres': '2023-12'}


def v1(path): return json.load(open(f'{OUT}/data/v1/{path}', encoding='utf8'))


@pytest.mark.parametrize('town', WORKS)
def test_every_work_has_a_dated_source_after_the_recording(town):
    rows = {x['properties']['id']: x['properties'] for x in json.load(open(f'{DATA}/{town}.geojson', encoding='utf8'))['features']}
    for work in WORKS[town]:
        assert re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', work['done']) and work['done'] > RECORDED[town], work['street']
        assert work['url'].startswith('https://') and work['source']['en'] and work['source']['el'] and work['ids']
        assert {rows[i]['street_name'] for i in work['ids']} == {work['street']}


@pytest.mark.parametrize('town', WORKS)
def test_the_dataset_says_so_and_keeps_the_widths(town):
    stretches = {s['id']: s for s in v1(f'towns/{town}.json')['stretches']}
    mine = {i: w for i, w in REBUILT.items() if w['town'] == town}
    assert {i for i, s in stretches.items() if 'rebuilt_by' in s} == set(mine)
    for i, work in mine.items(): assert (stretches[i]['rebuilt_by'], stretches[i]['rebuilt_source']) == (work['done'], work['url'])
    assert any(stretches[i]['widths'] for i in mine)
    with open(f'{OUT}/data/v1/towns/{town}-stretches.csv', encoding='utf-8-sig') as f: assert {r['id'] for r in csv.DictReader(f) if r['rebuilt_by']} == set(mine)


@pytest.mark.parametrize('town', WORKS)
def test_no_ranking_counts_them(town):
    stretches = v1(f'towns/{town}.json')['stretches']
    ranked = json.dumps(v1(f'narrowest/{town}.json'))
    for i in REBUILT: assert f'"{i}"' not in ranked
    for x in build_worst.streets(stretches, 1.5): assert not {i for i, _ in x['sides']} & set(REBUILT)
    for s in stretches:
        if s['id'] in REBUILT: assert build_stops.width(s, 'left') is None and build_stops.width(s, 'right') is None


def test_the_list_for_the_whole_of_athens_leaves_them_out():
    for name in ('fix', 'wide-road', 'poor-narrow', 'poor-wide'):
        rows = json.load(open(f'{OUT}/athens-city-{name}.json', encoding='utf8'))
        assert not {r[3] for r in (rows['rows'] if name == 'fix' else rows)} & set(REBUILT)


@pytest.mark.parametrize('locale, says, month', [('en-GB', 'Rebuilt since the recording', 'November 2026'), ('el-GR', 'Ανακατασκευάστηκε μετά την καταγραφή', 'Νοέμβριο 2026')])
def test_the_card_says_so_and_offers_no_letter(visit, locale, says, month):
    page = visit(town='chalandri', locale=locale); stretch(page, 'chalandri', lambda p: p['id'] == 'chal-32474197-2'); note = page.locator('#rebuilt')
    assert says in note.inner_text() and month in note.inner_text()
    assert [a.get_attribute('href') for a in note.locator('a').all()] == ['https://www.chalandri.gr/deltia_typou/124049/', 'https://www.chalandri.gr/dhmotarxh/100594/']
    assert page.locator('#visits').is_visible() and not page.locator('#fits').count() and not page.locator('#feature-street-ask-town').is_visible()
    stretch(page, 'chalandri', lambda p: p['id'] == 'chal-520687486-2')
    assert not page.locator('#rebuilt').count() and page.locator('#fits').count()
    assert not page.problems


def test_fix_first_ranks_none_of_them(visit):
    page = visit(town='chalkida'); painted(page); page.locator('#m-fix').click(); page.locator('#rank .rk').first.wait_for()
    if page.locator('#more').count(): page.locator('#more').click()
    names = page.locator('#rank .rk').evaluate_all('all => all.map(e => e.dataset.n)')
    assert names and not {'Περ. Σταύρου', 'Αρεθούσης', 'Ελευθερίου Βενιζέλου'} & set(names)
    stretch(page, 'chalkida', lambda p: p['street_name'] == 'Αρεθούσης'); page.locator('#m-fix').click()
    page.get_by_text('Not ranked: the sidewalks were rebuilt after the recording').wait_for()


def test_the_printed_report_names_none_of_them(visit):
    """Its table of short gaps goes through all streets of the town by itself, and Αρεθούσης had one before it was rebuilt."""
    page = visit(town='chalkida'); report(page); paper = page.locator('#paper').text_content()
    assert '11 streets are counted by their widths from before' in page.locator('#paper-read').text_content()
    assert page.locator('#paper-gaps tbody tr').count() and not [w['street'] for w in WORKS['chalkida'] if not w['part'] and w['street'] != 'Αντωνίου' and w['street'] in paper]
    assert not page.problems


def test_the_street_by_the_market_of_chania_is_among_them():
    """The drawing of the works has both sidewalks of Plateia Agoras from Plastira to Giannari, and only the first metres east of that."""
    assert 'cha-57' in REBUILT and not {'cha-58', 'cha-59', 'cha-194'} & set(REBUILT)


# ---- the other pages and tools, docs/rebuilt.md

def test_a_share_that_counts_them_says_so():
    counts = {t: len(w) for t, w in WORKS.items()}
    compare = open(f'{OUT}/compare.html', encoding='utf8').read(); told = 0
    for item in re.findall(r'<li data-town=.*?</details>', compare, re.S):
        town, note = re.match(r'<li data-town="([a-z-]+)"', item)[1], re.search(r'<p class="since">(.*?)</p>', item)
        assert bool(note) == (town in WORKS), town
        if note and counts[town] > 1: assert re.search(r'\d+', note[1])[0] == str(counts[town])
        told += bool(note)
    assert told
    for town, words in (('chalkida', 'Μετρούν και 11 δρόμοι'), ('rafina', 'Μετρά και ένας δρόμος')):
        assert words in json.dumps(json.load(open(f'{OUT}/{town}-question.json', encoding='utf8'))['el'], ensure_ascii=False)


def test_the_files_of_homes_and_routes_mark_them():
    for town in WORKS:
        rows = json.load(open(f'{OUT}/homes/{town}.json', encoding='utf8'))['rows']
        assert {r[0] for r in rows if len(r) > 8} == {i for i, w in REBUILT.items() if w['town'] == town}
    rows = json.load(open(f'{OUT}/athens-walk.json', encoding='utf8'))['streets']['rows']
    assert {r[0] for r in rows if len(r) > 9} == {i for i, w in REBUILT.items() if w['town'] == 'athens'}


def test_the_streets_as_text_say_so_in_the_row():
    text = open(f'{OUT}/tables/chalkida/0.txt', encoding='utf8').read(); marked = 0
    for i in re.findall(r'<tr><th scope="row"><a href="/#chalkida/([^/]+)/(?:(?!</th>).)*class="s since"', text): assert i in REBUILT; marked += 1
    assert marked and not [i for i in re.findall(r'href="/#chalkida/([^/]+)/[\d.,]+/here"', text) if i in REBUILT]


def test_nobody_is_told_that_a_rebuilt_street_fits_or_does_not(visit):
    page = visit(town='chalkida'); painted(page); stretch(page, 'chalkida', lambda p: p['street_name'] == 'Αρεθούσης')
    p = {'survey_sidewalk_left_class_m': '≥1.5', 'survey_sidewalk_right_class_m': '≥1.5'}; assert page.evaluate('p => [Fit.judge(p, .9), Fit.judge({ ...p, rebuilt: 1 }, .9)]', p) == ['fits', 'unknown']
    for name in ('proper-sidewalk', 'wider-nearby', 'dare', 'ask-town'): assert not page.locator(f'#feature-street-{name}').is_visible(), name
    assert page.locator('#g-town .since, #sum-text .since').first.text_content().startswith('11 streets are counted')
    assert not page.problems


def test_the_picture_of_the_street_gives_no_width(visit):
    page = visit(town='chalkida'); painted(page); s = next(s for s in v1('towns/chalkida.json')['stretches'] if s['street_name'] == 'Αρεθούσης' and s['widths'])
    page.add_script_tag(url='/picture.js')
    said = page.evaluate('s => { const f = Picture.facts(s); return [f.left, f.right, f.road, ...Picture.message(f)]; }', s)
    assert said == [None, None, None, 'sharing.say.rebuilt', '/'.join(reversed(s['rebuilt_by'].split('-')))]


def test_a_route_goes_there_unless_nobody_knows_of_a_sidewalk(visit):
    page = visit(town='chalkida'); painted(page); page.add_script_tag(url='/route.js')
    kinds, there = page.evaluate("""() => {
      const read = p => p.w, of = Walk.kindsOf([['w1', 'under', ['<1.5']]], read, true), way = (id, xy, w, rebuilt, rebuilt_part) => ({ id, xy, w, rebuilt, rebuilt_part });
      // a square: along the bottom a rebuilt street, around it a longer way with sidewalks
      const xy = [[23.6, 38.46], [23.601, 38.46], [23.601, 38.461], [23.6, 38.461]], w = ['<1.5', '<1.5'];
      const net = (r, part) => Walk.network([way('a', [[23.599, 38.46], xy[0]], w), way('b', [xy[0], xy[1]], [null, null], r, part), way('c', [xy[0], [23.6, 38.4603], [23.601, 38.4603], xy[1]], w), way('d', [xy[1], [23.602, 38.46]], w)], { kinds: of });
      const by = (r, part) => { const n = net(r, part), f = Walk.find(n, Walk.snap(n, [23.5995, 38.46]), Walk.snap(n, [23.6015, 38.46]), { sidewalk: true }); return f.legs.some(l => l.p.id === 'b'); };
      return [[of({ w, rebuilt: 1 }), of({ w: [null, null], rebuilt: 1 }), of({ w: ['<1.5', null], rebuilt: 1, rebuilt_part: 1 }), of({ w: ['none', null], rebuilt: 1, rebuilt_part: 1 })].map(k => k.join()), [by(1), by(0), by(1, 1)]];
    }""")
    assert kinds == ['rebuilt,rebuilt'] * 3 + ['unknown,unknown'] and there == [True, False, False]      # the source names the street and not the part, and no sidewalk was recorded there


def test_a_rebuilt_street_does_not_play(visit):
    page = visit(town=''); s = max((s for s in v1('towns/chalkida.json')['stretches'] if s['street_name'] == 'Αρεθούσης'), key=lambda s: s['length_m'])
    (a, b), (c, d) = s['line'][(len(s['line']) - 1) // 2], s['line'][(len(s['line']) - 1) // 2 + 1]
    page.goto(f'{page.site}duel#mine=chalkida,{(b + d) / 2:.5f},{(a + c) / 2:.5f}'); page.locator('.say p').first.wait_for()
    assert 'measured' in page.locator('.say').inner_text() and not page.locator('.figure').count()
