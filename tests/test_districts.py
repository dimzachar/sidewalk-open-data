"""The page that compares the districts of Athens: shares that anyone can work out again from the dataset, and no promise about access."""
import csv, re
from pathlib import Path
import pytest
import build_districts as D, town_files

ROOT = Path(__file__).parent.parent
PAGE = (ROOT / '_site/athens-districts.html').read_text(encoding='utf8')
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
with open(ROOT / 'data/athens.csv', encoding='utf-8-sig', newline='') as f: ROWS = [r for r in csv.DictReader(f) if not r['survey_pedestrian_street'] and not r['survey_steps']]

def again(district):
    both = [(float(r['length_m']), r['survey_sidewalk_left_class_m'], r['survey_sidewalk_right_class_m']) for r in ROWS if r['district'] == district]
    read = [x for x in both if x[1] and x[2]]
    return round(100 * sum(n for n, a, b in read if {a, b} <= {'none', '<1.0'}) / sum(n for n, _, _ in read))

def test_every_district_has_the_share_of_the_dataset_with_the_worst_first():
    for lang in ('en', 'el'):
        shown = re.findall(r'data-district="(\d)".*?<b>(\d+)%</b>', re.search(rf'<main lang="{lang}".*?</main>', PAGE, re.S)[0], re.S)
        assert sorted(d for d, _ in shown) == list('1234567') and [int(n) for _, n in shown] == sorted((int(n) for _, n in shown), reverse=True)
        assert {d: int(n) for d, n in shown} == {d: again(d) for d in '1234567'}
    assert (again('5'), again('4')) == (23, 63)

def test_a_street_counts_only_when_both_sides_were_read_and_are_narrow():
    row = lambda a, b, **k: {'length_m': 10, 'survey_pedestrian_street': None, 'survey_steps': None, 'survey_sidewalk_left_class_m': a, 'survey_sidewalk_right_class_m': b,
                             'survey_sidewalk_left_condition': None, 'survey_sidewalk_right_condition': None, **k}
    got = lambda *a, **k: tuple(D.measure([row(*a, **k)]).values())
    poor = {'survey_sidewalk_left_condition': 'poor'}
    assert got('none', '<1.0') == (10, 10, 10, 0, 0) and got('<1.0', None, **poor) == (10, 0, 0, 10, 0) and got('<1.0', '1.0-2.0') == (10, 10, 0, 0, 0)
    assert got('>2.0', '>2.0', **poor) == (10, 10, 0, 0, 10) and got('>2.0', '1.0-2.0', **poor) == (10, 10, 0, 0, 0)
    assert got('none', 'none', survey_steps=1) == (0,) * 5

def test_the_page_says_what_it_does_not_know_and_every_text_is_used():
    assert '{' not in re.sub(r'(?s)<(style|script)>.*?</\1>', '', PAGE) and 'None' not in PAGE and 'images of 2022' in PAGE
    assert 'does not mean that a district is accessible' in PAGE and 'cannot be split at 1.5 m' in PAGE and '/athens-districts"' in PAGE
    script = (ROOT / 'scripts/build_districts.py').read_text(encoding='utf8') + (ROOT / 'site/features/districts.js').read_text(encoding='utf8')
    for k in TEXT:
        if k.startswith('districts.') and k != 'districts.title': assert f'"{k[10:]}"' in script or f"'{k.split('.')[-1]}'" in script, k

@pytest.mark.parametrize('locale, title, width', [('en-GB', 'districts of Athens', 1280), ('el-GR', 'κοινοτήτων της Αθήνας', 360)])
def test_visitors_reach_it_from_the_map_and_go_back_to_a_district(visit, locale, title, width):
    page = visit(locale=locale, width=width); page.goto('about:blank'); page.goto(page.site + '#athens-1')
    page.click('#g-town > summary'); page.click('#feature-town-districts summary'); page.wait_for_selector('#feature-town-districts a')
    assert f"{again('1')}%" in page.inner_text('#feature-town-districts p')
    page.click('#feature-town-districts a'); page.wait_for_selector('main:visible h1')
    assert title in page.inner_text('main:visible h1') and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('main:visible li[data-district="4"] summary'); page.click('main:visible a[href="./#athens-4"]'); page.wait_for_function("document.getElementById('ttl').textContent.match(/district 4|4η/)")
    assert page.input_value('#part') == '4' and page.problems == []
