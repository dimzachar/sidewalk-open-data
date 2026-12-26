"""Chalandri: widths read from the municipality's sidewalk outlines, for one part of the municipality only."""
from conftest import choose
import csv, json
import town_files
from pathlib import Path
import pytest
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('chalandri.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
TOWN = town_files.towns(ROOT / 'data')['chalandri']
USUAL = ('outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m')
WIDEST = ('outline_sidewalk_left_widest_m', 'outline_sidewalk_right_widest_m')
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/chalandri.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_only_the_mapped_part_is_in_the_data():
    """The layer ends at 23.7901-23.8008 E, 38.0107-38.0179 N; a street may run on for one stretch."""
    ids = [p['id'] for p in ROWS]
    assert len(set(ids)) == len(ids) == 301 and max(map(len, ids)) <= 20 and all(i.startswith('chal-') for i in ids)
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (23.789 < x < 23.802 and 38.010 < y < 38.019)]

def test_every_width_comes_from_the_outlines():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', *USUAL, *WIDEST, 'clear_passage_m'}
    for usual, widest in zip(USUAL, WIDEST):
        assert not bad(lambda p: (p[usual] is None) == (p[widest] is None))
        assert not bad(lambda p: p[usual] is None or 0 < p[usual] <= p[widest] + .02 and p[widest] <= 5.93)      # the largest the layer gives
    assert TOWN['layer'].startswith('https://services.chalandri.gr/geoserver/Dimos_Chalandriou/')

def test_unknown_stays_unknown():
    known = lambda p: any(p[k] for k in USUAL)
    assert not bad(lambda p: (p['best_evidence'], p['confidence']) == (('outline', 'medium') if known(p) else ('unknown', None)))
    assert not bad(lambda p: p['clear_passage_m'] is None and not any(k.startswith('survey') for k in p))        # nothing says when it was surveyed
    assert not bad(lambda p: not any(v in ('', 0, '?', 'none') for v in p.values()))                            # and nothing says that a sidewalk is missing
    assert not bad(lambda p: p['road_class'] not in ('pedestrian', 'steps') or not known(p))
    assert 'surveyed' not in TOWN and TOWN['views'] == ['walk'] and TOWN['tools'] == ['routes']

def opened(visit, *size, **more):
    page = ready(visit(*size, **more)); choose(page, 'chalandri')
    page.wait_for_function("document.getElementById('town').dataset.town == 'chalandri'")
    return ready(page)

def test_the_page_says_that_this_is_one_part_of_chalandri(visit):
    page = opened(visit)
    sides = [(p['length_m'], p[k]) for p in ROWS for k in USUAL if p[k]]
    share = round(100 * sum(m for m, w in sides if w < 1.5) / sum(m for m, _ in sides))
    assert page.inner_text('#ttl').startswith(f'In Kato Chalandri, {share}%') and colours(page) > 4
    assert 'the rest of the municipality are unknown' in page.inner_text('#lead')
    assert page.locator('.views button:visible').count() == 0        # one view, so there is nothing to choose
    for hidden in ('#sum', '#about-crete', '#about-athens', '#parts'): assert page.locator(hidden).is_hidden()
    assert page.locator('#walk').is_visible()
    keys = page.inner_text('#keys')
    assert '1.5–2.1 m' in keys and 'No sidewalk' not in keys
    assert not page.problems

def test_a_card_shows_the_usual_and_the_widest_width_and_no_date(visit):
    page = opened(visit); page.fill('#q', 'Μπιζανίου'); page.press('#q', 'Enter')
    page.wait_for_function("document.querySelector('#card h3').textContent.includes('Μπιζανίου')")
    card = page.inner_text('#card')
    assert 'Municipal sidewalk outlines, undated' in card and 'at the widest point' in card and 'not measured' in card
    assert page.get_attribute('#card a[href*="services.chalandri.gr"]', 'href') == TOWN['layer']
    assert '2020' not in card and 'undefined' not in card and '{' not in card

def test_a_link_opens_chalandri_and_the_downloads_are_its_data(visit):
    page = ready(visit()); page.goto('about:blank'); page.goto(page.site + '#chalandri')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Chalandri')")
    for button, name in (('#csv', 'chalandri.csv'), ('#geo', 'chalandri.geojson')):
        with page.expect_download() as d: page.click(button)
        assert Path(d.value.path()).read_bytes() == (ROOT / 'data' / name).read_bytes()

@pytest.mark.parametrize('width', [360, 1280])
def test_chalandri_is_all_greek_and_fits(visit, width):
    page = opened(visit, width, 780, locale='el-GR')
    assert 'Κάτω Χαλάνδρι' in page.inner_text('#ttl')
    assert not english(page) - {'URBACT', 'Hydro', 'Heritage', 'Cities', 'CC', 'BY'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems
