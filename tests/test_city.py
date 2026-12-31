"""The lists of problems for the whole of Athens: the same streets as the districts' own lists, light to download, and each street opens its district."""
import csv, gzip, json
from collections import defaultdict
from pathlib import Path
import pytest
import town_files
from conftest import street_of
from test_map import ready
from test_priority import ranking

ROOT = Path(__file__).parent.parent
ROWS = {p['id']: p for p in (f['properties'] for f in town_files.inside(ROOT / 'data', json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']))}
walks = lambda p: [(p[f'survey_sidewalk_{d}_class_m'], p[f'survey_sidewalk_{d}_condition']) for d in ('left', 'right')]
LISTS = {
    'wide-road': ('#feature-problem-wide-road', lambda p: (p['survey_road_width_m'] or 0) >= 8 and all(w in ('none', '<1.0') for w, _ in walks(p))),
    'poor-narrow': ('#broken-narrow', lambda p: ('<1.0', 'poor') in walks(p)),
    'poor-wide': ('#broken-wide', lambda p: all(w == '>2.0' for w, _ in walks(p)) and 'poor' in [c for _, c in walks(p)]),
}

def wanted(kind, district=None):
    """{street: [metres, districts]} straight from the data"""
    out = defaultdict(lambda: [0, set()])
    for p in ROWS.values():
        if p['street_name'] and not p['survey_pedestrian_street'] and not p['survey_steps'] and district in (None, p['district']) and LISTS[kind][1](p): out[p['street_name']][0] += p['length_m']; out[p['street_name']][1].add(p['district'])
    return out

def opened(visit, kind, district, **how):
    page = visit(town=f'athens-{district}', **how); ready(page); box = page.locator(LISTS[kind][0]); box.locator('summary').first.click(); box.locator('.rk').first.wait_for(); return page, box

def whole(box):
    box.locator('[data-city=all]').click(); box.locator('[data-city=all][aria-pressed=true]').wait_for()

@pytest.mark.parametrize('kind', LISTS)
def test_the_file_is_what_the_data_gives_and_is_small(kind):
    raw = (ROOT / f'_site/athens-city-{kind}.json').read_bytes(); rows = json.loads(raw); want = wanted(kind)
    assert len(gzip.compress(raw)) < 90_000 and {r[0] for r in rows} == set(want) and len(rows) == len(want) and [r[1] for r in rows] == sorted((r[1] for r in rows), reverse=True)
    for name, m, district, stretch, x, y, places, *_ in rows:
        p = ROWS[stretch]; assert abs(m - want[name][0]) <= .06 and places == ', '.join(sorted(want[name][1])) and p['street_name'] == name and p['district'] == district and LISTS[kind][1](p) and 23.6 < x < 23.9 and 37.9 < y < 38.1

@pytest.mark.parametrize('kind', LISTS)
def test_the_list_of_all_athens_opens_a_street_of_another_district(visit, kind):
    page, box = opened(visit, kind, '3'); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1])); own = box.locator('.rk').first.inner_text(); assert 'District' not in own
    whole(box); assert [u for u in asked if u.startswith('athens-') and u != 'athens-near-ramps.json'] == [f'athens-city-{kind}.json'] and 'one district' in box.inner_text()       # that list alone, not the other districts
    want = wanted(kind); rows = box.locator('.rk').all(); assert len(rows) == 12
    for r, (name, (m, places)) in zip(rows, sorted(want.items(), key=lambda x: (-x[1][0], x[0]))): assert street_of(r) == name and abs(int(''.join(c for c in r.locator('> span').last.inner_text() if c.isdigit())) - m) <= .56 and f"District {', '.join(sorted(places))}" in r.inner_text()
    far = next(r for r in rows if 'District 3' not in r.inner_text()); name = street_of(far); far.click()
    page.wait_for_function("n => document.querySelector('#card h3')?.innerText === n", arg=name); part = page.input_value('#part'); assert part in want[name][1] and page.url.split('#athens-')[1][0] == part
    box.locator('[data-city=all][aria-pressed=true]').wait_for(); assert street_of(box.locator('.rk').first) == street_of(rows[0])       # the list is still that of the whole town
    box.locator('[data-city=here]').click(); assert 'District' not in box.locator('.rk').first.inner_text() and street_of(box.locator('.rk').first) == max(w := wanted(kind, part), key=lambda n: w[n][0]) and not page.problems

def test_the_whole_list_is_saved_with_each_street_in_its_own_district(visit):
    page, box = opened(visit, 'wide-road', '5', locale='el-GR', width=390, height=800); whole(box); box.locator('.more').click(); assert box.locator('.rk').count() == 60
    with page.expect_download() as d: box.locator('.keep').click()
    assert d.value.suggested_filename == 'athens-wide-road.csv'
    with open(d.value.path(), encoding='utf-8-sig', newline='') as f: rows = list(csv.reader(f, delimiter=';'))[1:]
    want = wanted('wide-road'); assert {r[0] for r in rows} == set(want) and len(rows) == len(want)
    for name, _, _, link in rows: assert link.split('&part=')[1] in want[name][1]
    link = next(l for n, _, _, l in rows if '5' not in want[n][1]); name = next(n for n, _, _, l in rows if l == link); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.goto('about:blank'); page.goto(page.site + '#athens-' + link.split('&part=')[1] + '/' + link.split('street=')[1].split('&')[0] + '/' + link.split('&at=')[1].split('&')[0]); ready(page)
    page.wait_for_function("n => document.querySelector('#card h3')?.innerText.length > 0", arg=name); assert name in page.inner_text('#card h3') and not page.problems

def test_a_list_that_does_not_load_leaves_the_district(visit):
    page = visit(town='athens-1', block='athens-city-wide-road.json'); ready(page); box = page.locator('#feature-problem-wide-road'); box.locator('summary').click(); box.locator('.rk').first.wait_for()
    box.locator('[data-city=all]').click(); page.wait_for_function("document.querySelector('#feature-problem-wide-road [data-city=all]').innerText.includes('did not load')"); assert box.locator('.rk').count() == 12 and box.locator('[data-city=here]').get_attribute('aria-pressed') == 'true'

def test_other_towns_have_no_such_choice(visit):
    page = visit(town='chania'); ready(page); page.click('#feature-problem-wide-road summary'); page.locator('#feature-problem-wide-road .rk').first.wait_for(); assert page.locator('.city').count() == 0 and not page.problems

def test_fix_first_ranks_all_athens_and_again_without_a_reason(visit):
    page = visit(town='athens-3'); ready(page); page.click('#m-fix'); page.locator('#fix-city [data-city=all]').wait_for(); asked = []; page.on('request', lambda r: asked.append(r.url.split('/')[-1]))
    page.click('#fix-how > summary'); own = page.inner_text('#rank'); assert 'District' not in own and 'district on the map' in page.inner_text('#fix-notes')
    page.click('#fix-city [data-city=all]'); page.locator('#fix-city [data-city=all][aria-pressed=true]').wait_for(); assert [u for u in asked if u.startswith('athens-') and u != 'athens-near-ramps.json'] == ['athens-city-fix.json']
    want = ranking('athens'); assert f'of {len(want)} streets' in page.inner_text('#more'); page.click('#more')
    shown = [(street_of(r), float(r.locator('> span').last.inner_text())) for r in page.locator('#rank .rk').all()]; assert len(shown) == 60
    assert all(abs(want[n] - s) <= .0501 for n, s in shown) and all(abs(a - s) <= .0501 for a, (_, s) in zip(sorted(want.values(), reverse=True), shown))
    assert 'one district' in page.inner_text('#left') and 'district on the map' not in page.inner_text('#fix-notes') and '{' not in page.inner_text('#fix')
    before = page.inner_text('#rank'); page.click('#r-school'); assert page.inner_text('#rank') != before and 'school' not in page.inner_text('#rank').lower(); page.click('#r-school'); assert page.inner_text('#rank') == before
    with page.expect_download() as d: page.click('#fix .keep')
    assert d.value.suggested_filename == 'athens-fix.csv' and len(open(d.value.path(), encoding='utf-8-sig').read().splitlines()) == len(want) + 1
    far = next(r for r in page.locator('#rank .rk').all() if 'District 3' not in r.inner_text()); name = street_of(far); far.click()
    page.wait_for_function("n => document.querySelector('#card h3')?.innerText === n", arg=name); assert page.input_value('#part') != '3'
    page.click('#fix-city [data-city=here]'); assert 'District' not in page.inner_text('#rank') and not page.problems

def test_fix_first_agrees_with_a_street_that_lies_in_one_district(visit):
    page = visit(town='athens-5'); ready(page); page.click('#m-fix'); page.locator('#fix-city [data-city=all]').wait_for(); page.click('#more')
    said = lambda: {street_of(r): [x for x in r.inner_text().split('\n') if x.strip()][1:] for r in page.locator('#rank .rk').all()}
    own = said(); page.click('#fix-city [data-city=all]'); page.locator('#fix-city [data-city=all][aria-pressed=true]').wait_for(); page.click('#more')
    both = [(own[n], [x for x in v if x != 'District 5']) for n, v in said().items() if n in own and 'District 5' in v]
    assert both and all(here == there for here, there in both) and not page.problems
