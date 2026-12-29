"""Sidewalks in poor condition by width: counted only where the survey says both, on the same side, and never called accessible."""
from conftest import details, painted, street_of
import json, re
from collections import defaultdict
from pathlib import Path
import pytest
import town_files
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
ROWS = [f['properties'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']]
STREETS = [p for p in ROWS if not p['survey_pedestrian_street'] and not p['survey_steps']]
sides = lambda p: [(p[f'survey_sidewalk_{d}_class_m'], p[f'survey_sidewalk_{d}_condition']) for d in ('left', 'right')]
km = lambda rows: sum(p['length_m'] for p in rows) / 1000
KINDS = {'narrow': lambda p: ('<1.0', 'poor') in sides(p), 'wide': lambda p: all(w == '>2.0' for w, _ in sides(p)) and any(c == 'poor' for _, c in sides(p))}

PAINTED = """() => {let n=0;for(const c of document.querySelectorAll('.leaflet-roads-pane canvas')){const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=3;i<d.length;i+=4)if(d[i]>250)n++}return n}"""

def opened(visit, part='4', kind='narrow', **how):
    page = visit(**how); page.goto('about:blank'); page.goto(page.site + f'#athens-{part}')
    page.wait_for_function("document.getElementById('town').dataset.town === 'athens'"); ready(page)
    page.click(f'#broken-{kind} summary'); page.wait_for_selector(f'#broken-{kind} .rk')
    return page

@pytest.mark.parametrize('kind', KINDS)
def test_the_figure_for_the_whole_of_athens_is_the_datasets(kind):
    for lang in ('en', 'el'):
        said = re.findall(r'\d+', TEXT[f'broken.town.{kind}.athens'][lang])
        assert said == [str(round(km(filter(KINDS[kind], STREETS)))), str(round(km(STREETS)))]

def test_every_town_with_the_view_has_its_figures():
    towns = [n for n, t in town_files.towns(ROOT / 'data').items() if 'cond' in t['views']]
    assert towns and not {f'broken.town.{kind}.{n}' for n in towns for kind in KINDS} - set(TEXT)

def test_no_text_promises_a_passable_street_or_a_limit_the_survey_does_not_have():
    for k, v in TEXT.items():
        if k.startswith('broken.'): assert not re.search(r'1[.,]5|safe|ασφαλ|wheelchair|αμαξίδι', v['en'] + v['el']), k
    assert 'not necessarily good or accessible' in TEXT['broken.limits']['en']

@pytest.mark.parametrize('kind', KINDS)
def test_the_list_and_its_length_are_those_of_the_dataset(visit, kind):
    page = opened(visit, kind=kind); box = page.locator(f'#broken-{kind}'); here = [p for p in STREETS if p['district'] == '4']; found = [p for p in here if KINDS[kind](p)]
    assert f'at least {km(found):.1f} km of the {km(here):.1f} km' in box.locator('.lead').inner_text()
    length = defaultdict(float)
    for p in found:
        if p['street_name']: length[p['street_name']] += p['length_m']
    first = box.locator('.rk').first
    street, most = max(length.items(), key=lambda x: x[1])
    assert street_of(first) == street and first.inner_text().endswith(f'{round(most)} m')
    assert box.locator('.rk').count() == 12
    box.locator('.more').click(); assert box.locator('.rk').count() == min(60, len(length))
    first.click(); assert page.inner_text('#card h3') == street and 'poor condition' in details(page)
    assert page.problems == []

def test_only_those_sides_stay_on_the_map(visit):
    page = opened(visit); before = colours(page); only = lambda k: page.locator(f'#broken-{k} .only')
    only('narrow').click(); page.wait_for_timeout(300)
    assert only('narrow').get_attribute('aria-pressed') == 'true' and colours(page) < before
    painted(page); narrow = page.evaluate(PAINTED); page.click('#broken-wide summary'); page.wait_for_selector('#broken-wide .rk'); only('wide').click(); page.wait_for_timeout(300); painted(page)
    assert 0 < page.evaluate(PAINTED) < narrow and only('narrow').get_attribute('aria-pressed') == 'false'       # far fewer streets, and one list at a time
    page.click('#broken-wide summary'); page.wait_for_timeout(300); assert colours(page) == before        # closing the list brings the other streets back
    only('narrow').click(); page.click('#m-walk'); page.wait_for_timeout(300)
    assert page.locator('#broken-narrow .rk').count() == 0 or not page.locator('#broken-narrow .rk').first.is_visible()
    page.click('#m-cond'); page.wait_for_timeout(300); assert colours(page) == before
    assert page.problems == []

def test_a_list_that_does_not_load_says_so_and_can_be_tried_again(visit):
    page = visit(block='broken.js'); page.goto('about:blank'); page.goto(page.site + '#athens-4'); ready(page)
    page.click('#broken-narrow summary'); page.wait_for_function("document.getElementById('broken-narrow').innerText.includes('did not load')")
    assert page.get_attribute('#m-cond', 'aria-pressed') == 'true' and colours(page) > 4       # the view does not need the list
    page.unroute('**/*'); page.click('#broken-narrow summary'); page.click('#broken-narrow summary'); page.wait_for_selector('#broken-narrow .rk')

def test_a_side_counts_only_when_the_survey_says_both_of_that_side(visit):
    row = lambda *s: {'length_m': 10, 'street_name': 'A', **{f'survey_sidewalk_{d}_{k}': v for d, x in zip(('left', 'right'), s) for k, v in zip(('class_m', 'condition'), x)}}
    count = lambda kind, *s: ready(page).evaluate('([r, k]) => Broken.find([r], k).found.length', [row(*s), kind])
    page = opened(visit)
    assert count('narrow', ('<1.0', 'poor'), (None, None)) == 1
    for s in ((('<1.0', 'good'), ('>2.0', 'poor')), (('1.0-2.0', 'poor'),) * 2, (('<1.0', None), (None, 'poor')), (('none', None),) * 2): assert count('narrow', *s) == 0, s
    assert count('wide', ('>2.0', 'good'), ('>2.0', 'poor')) == 1
    for s in ((('>2.0', 'poor'), (None, None)), (('>2.0', 'poor'), ('1.0-2.0', 'poor')), (('>2.0', 'good'),) * 2, (('>2.0', None),) * 2): assert count('wide', *s) == 0, s

@pytest.mark.parametrize('width', [360, 1280])
def test_it_is_all_greek_and_fits(visit, width):
    page = opened(visit, width=width, height=780, locale='el-GR')
    assert not english(page) - {'Walkable', 'Athens'} and page.evaluate('document.documentElement.scrollWidth') <= width
    page.click('#lang'); assert 'Narrow and broken' in page.inner_text('#broken-narrow')
