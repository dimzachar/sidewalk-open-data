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
RECORDED = {'athens': '2022-12', 'chalandri': '2024-01', 'chalkida': '2022-06', 'elliniko-argyroupoli': '2023-11', 'lykovrysi-pefki': '2022-11', 'rafina': '2021-09', 'serres': '2023-12'}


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
    assert page.locator('#paper-gaps tbody tr').count() and not [w['street'] for w in WORKS['chalkida'] if not w['part'] and w['street'] != 'Αντωνίου' and w['street'] in paper]
    assert not page.problems
