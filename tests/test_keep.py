"""A list stops at 60 streets on the page. The button under it saves all of them as a table, which says what the list says."""
import csv, io, json, re
from collections import defaultdict
from pathlib import Path
import pytest
from test_map import ready

ROOT = Path(__file__).parent.parent
rows = lambda name: [f['properties'] for f in json.loads((ROOT / f'data/{name}.geojson').read_text(encoding='utf8'))['features']]

def saved(page, box, name):
    """The table that the button gives, after the list was opened and shown in full."""
    page.click(f'{box} summary'); page.locator(f'{box} .rk').first.wait_for(); assert page.locator(f'{box} .keep').count() == 0
    page.click(f'{box} :is(.more, #more)'); button = page.locator(f'{box} .keep'); n = int(re.search(r'\d+', button.inner_text())[0])
    shown = page.evaluate("b => [...document.querySelectorAll(b + ' .rk')].map(e => [e.querySelector('b').textContent, e.lastElementChild.textContent])", box); assert len(shown) == 60 < n
    with page.expect_download() as d: button.click()
    assert d.value.suggested_filename == name + '.csv'
    data = Path(d.value.path()).read_bytes(); assert data.startswith(b'\xef\xbb\xbf'), 'Excel would not know that the letters are Greek'
    return n, shown, data.decode('utf-8-sig')

def test_a_long_list_is_saved_whole(visit):
    page = visit(town='athens-7'); ready(page); n, shown, text = saved(page, '#broken-narrow', 'athens-7-poor-narrow'); head, *table = csv.reader(io.StringIO(text))
    want = defaultdict(float)
    for p in rows('athens'):
        if p['district'] == '7' and not p['survey_pedestrian_street'] and not p['survey_steps'] and p['street_name'] and any(p[f'survey_sidewalk_{d}_class_m'] == '<1.0' and p[f'survey_sidewalk_{d}_condition'] == 'poor' for d in ('left', 'right')): want[p['street_name']] += p['length_m']
    assert head == ['Street', 'What the list says', 'Figure in the list', 'On the map'] and len(table) == n == len(want)
    assert {r[0] for r in table} == set(want) and all(abs(int(r[2].split()[0]) - want[r[0]]) <= .51 and r[1] for r in table)
    assert [r[2] for r in table[:60]] == [v for _, v in shown]
    # the link opens the street
    page.goto('about:blank'); page.goto(re.sub(r'https?://[^/]+/athens\?street=([^&]+)&at=([^&]+)&part=7', lambda m: f'{page.site}#athens-7/{m[1]}/{m[2]}', table[-1][3])); ready(page)
    assert page.inner_text('#card h3') == table[-1][0] and not page.problems

@pytest.mark.parametrize('box, name', [('#find-ends', 'rafina-ends'), ('#fix', 'rafina-fix')])
def test_the_older_lists_have_it_too_and_greek_uses_what_a_greek_excel_expects(visit, box, name):
    page = visit(locale='el-GR', town='rafina'); ready(page); n, shown, text = saved(page, box, name); head, *table = csv.reader(io.StringIO(text), delimiter=';')
    assert head[0] == 'Δρόμος' and len(table) == n and [[r[0], r[2]] for r in table[:60]] == shown and all(len(r) == 4 and r[1] and '/rafina?street=' in r[3] for r in table) and not page.problems

@pytest.mark.parametrize('town, box, name', [('athens-7', '#feature-problem-wide-road', 'athens-7-wide-road'), ('ilioupoli', '#feature-town-wide-both', 'ilioupoli-wide-both'), ('patras', '#feature-town-narrow-plan', 'patras-narrow-plan')])
def test_the_features_have_it_too(visit, town, box, name):
    page = visit(town=town); ready(page); n, shown, text = saved(page, box, name); table = list(csv.reader(io.StringIO(text)))[1:]
    assert len(table) == n and [r[2] for r in table[:60]] == [v for _, v in shown] and not page.problems

def test_a_list_that_is_shown_whole_needs_no_button(visit):
    page = visit(town='athens-1'); ready(page); page.click('#feature-problem-wide-road summary') ; page.click('#feature-problem-wide-road .more'); assert page.locator('#feature-problem-wide-road .keep').count() == 1
    page = visit(town='rafina'); ready(page); page.click('#feature-problem-short-gaps summary'); page.click('#feature-problem-short-gaps .more'); assert page.locator('#feature-problem-short-gaps .rk').count() < 60 and page.locator('.keep').count() == 0
