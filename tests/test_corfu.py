"""Corfu town: the only widths are between property lines. They are never shown as planned, or as a road or a sidewalk."""
import csv, json, re, sys
from pathlib import Path
import pytest
import town_files
from conftest import choose, details
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_city_plan, build_corfu

ROWS = [f['properties'] for f in json.loads((ROOT / 'data/corfu.geojson').read_text(encoding='utf8'))['features']]
WIDTH = 'property_line_street_width_m'

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/corfu.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]
    assert len({p['id'] for p in ROWS}) == len(ROWS)

def test_the_width_between_property_lines_is_the_only_width():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'clear_passage_m', WIDTH}
    assert all(p['clear_passage_m'] is None and p['best_evidence'] == 'unknown' and p['survey_date'] is None for p in ROWS)
    source = town_files.published(ROOT / 'data')['sources'][town_files.towns(ROOT / 'data')['corfu']['source']]
    assert source['url'].startswith('https://services.opendatacorfu.gr/') and 'BLOCKS_CORFU' in source['url'] and 'BLOCKS_CORFU' in build_corfu.BLOCKS

def test_a_width_has_enough_readings_and_the_rest_is_blank():
    for p in ROWS:
        w, n = p[WIDTH], p['property_line_readings']
        assert (w is None and n is None) or (0 < w <= 2 * build_city_plan.REACH and n >= build_city_plan.FEWEST), p['id']
    assert sum(p['length_m'] for p in ROWS if p[WIDTH]) > 60_000

def test_the_open_data_does_not_call_it_planned():
    out = json.loads((ROOT / '_site/data/v1/towns/corfu.json').read_text(encoding='utf8'))['stretches']
    found = [w for s in out for w in s['widths']]
    assert len(found) == sum(p[WIDTH] is not None for p in ROWS)
    assert {(w['part'], w['state'], w['kind']) for w in found} == {('street', 'existing', 'property_lines')}
    assert {s['road'] for s in out} | {s['planned'] for s in out} | {s['sidewalk_left'] for s in out} == {'unknown', 'not applicable'}      # no sidewalk is expected on a pedestrian street

def test_links_and_the_town_comparison_never_call_its_property_lines_a_plan():
    pages = [ROOT / '_site/corfu.html', *(ROOT / '_site/corfu').glob('*.html')]; assert len(pages) > 5
    for page in pages:
        text = page.read_text(encoding='utf8')
        assert 'ανάμεσα στα όρια των ιδιοκτησιών' in text and not re.search('σχέδιο πόλης|Προβλεπόμενα|[Pp]lanned|city plan', text), page.name
    page = (ROOT / '_site/compare.html').read_text(encoding='utf8')
    for lang, says in (('en', 'between property lines'), ('el', 'όρια των ιδιοκτησιών')):
        assert says in re.search(rf'<dd data-town="corfu">([^<]*{says[:5]}[^<]*)', page.split(f'<main lang="{lang}"')[1])[1]
        assert '#corfu' not in re.search(rf'id="planned-{lang}">(.*?)</p>', page)[1]

def open_corfu(page):
    choose(page, 'corfu'); page.wait_for_function("/Corfu|Κέρκυρας/.test(document.getElementById('ttl').textContent)")
    return ready(page)

def test_a_visitor_opens_corfu(visit):
    page = open_corfu(ready(visit())); card = details(page, 'between property lines')
    km = lambda rows: f"{sum(p['length_m'] for p in rows) / 1000:.1f}"
    assert f"{km([p for p in ROWS if p[WIDTH]])} of the {km(ROWS)} km" in page.inner_text('#share') and colours(page) > 4
    assert 'Widths between property lines, not of the road or a sidewalk' in card and 'sidewalks included' in card and 'City plan' not in card and 'lanned' not in card
    assert 'lanned' not in page.inner_text('#ttl') + page.inner_text('#share') + page.inner_text('#keys')
    assert page.locator('#about-corfu').is_visible() and page.locator('#about-planned').is_hidden() and not page.problems
    page.click('#town')
    assert 'Only widths between property lines' in page.inner_text('#a-corfu') and 'Planned widths only' in page.inner_text('#a-patras')

@pytest.mark.parametrize('width', [360, 1280])
def test_corfu_is_all_greek_and_fits(visit, width):
    page = open_corfu(ready(visit(width, 780, locale='el-GR')))
    assert not english(page) - {'PDF'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
