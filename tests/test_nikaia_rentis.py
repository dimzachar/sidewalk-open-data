"""The data rules for Nikaia-Rentis: planned widths of the city plan only, measured as for Heraklion."""
import csv, json, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_heraklion as build
import build_nikaia_rentis as nikaia
from test_map import colours, english, ready

FEATURES = json.loads((ROOT / 'data/nikaia-rentis.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_ids_are_unique_and_places_are_inside_the_municipality():
    assert len(ROWS) > 5000 and len({p['id'] for p in ROWS}) == len(ROWS)
    assert not bad(lambda p: p['id'].startswith(f"nik-{p['osm_way']}-") and len(p['id']) <= 20 and p['settlement'] == 'nikaia-rentis')
    x0, y0, x1, y1 = nikaia.BOX
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (x0 < x < x1 and y0 < y < y1)]

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/nikaia-rentis.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_the_plan_is_the_only_width_and_never_counts_as_today():
    """A new *_m column fails here until it gets a source of its own."""
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'clear_passage_m', 'city_plan_street_width_m',
        'survey_road_class_m', 'survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m'}
    assert not bad(lambda p: all(v is None for k, v in p.items() if k.startswith('survey_') or k == 'clear_passage_m'))
    assert not bad(lambda p: p['best_evidence'] == 'unknown' and p['confidence'] is None)

def test_a_planned_width_has_enough_readings_and_the_rest_is_blank():
    def ok(p):
        w = p['city_plan_street_width_m']
        if w is None: return p['plan_readings'] is None and p['plan_state'] is None
        return 0 < w <= 2 * build.REACH and p['plan_readings'] >= build.FEWEST and p['plan_state'] == ('pedestrian' if p['road_class'] in ('pedestrian', 'steps') else 'unknown')
    assert not bad(ok)

# --- the page

def opened(page, name='Nikaia-Rentis'):
    page.click('#a-nikaia-rentis'); page.wait_for_function(f"document.getElementById('ttl').textContent.includes('{name}')")
    return ready(page)

def test_a_visitor_sees_planned_widths_and_why_there_is_nothing_about_today(visit):
    page = opened(ready(visit()))
    km = lambda rows: f"{sum(p['length_m'] for p in rows) / 1000:.1f}"
    assert f"{km([p for p in ROWS if p['city_plan_street_width_m']])} of the {km(ROWS)} km" in page.inner_text('#share')
    assert colours(page) > 4
    for part in ('.views', '#plan', '#sum', '#walk', '#about-crete', '#about-heraklion', '#parts'):
        assert page.locator(part).is_hidden(), part
    card, about = page.inner_text('#card'), page.locator('#about-nikaia-rentis')
    assert 'City plan, planned' in card and 'sidewalks included' in card and 'This map has no current road or sidewalk width' in card and 'survey' not in card.lower()
    assert 'Not used' in about.inner_text() and about.locator('a[href="https://nikaia-rentis.sump.gr/copyright/"]').count() == 1
    assert not page.problems

def test_a_link_opens_the_town_and_offers_its_files(visit):
    page = ready(visit())
    page.goto('about:blank'); page.goto(page.site + '#nikaia-rentis')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Nikaia-Rentis')")
    with page.expect_download() as d: page.click('#csv')
    assert Path(d.value.path()).read_bytes() == (ROOT / 'data/nikaia-rentis.csv').read_bytes() and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_nikaia_rentis_is_all_greek_and_fits(visit, width):
    page = opened(ready(visit(width, 780, locale='el-GR')), 'Νίκαια')
    assert not english(page) - {'CC', 'BY'} and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
