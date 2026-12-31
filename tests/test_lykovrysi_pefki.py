"""Lykovrysi-Pefki: road widths and sidewalk classes from the cross-sections of its mobility plan, on the right side of the right street."""
import csv, json, sys
from collections import Counter
from pathlib import Path
import numpy as np
import pytest
from shapely.geometry import LineString
import town_files
from conftest import choose, details
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_lykovrysi_pefki as build

TOWN = 'lykovrysi-pefki'
FEATURES = json.loads((ROOT / f'data/{TOWN}.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
MAP = town_files.towns(ROOT / 'data')[TOWN]
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def share():
    """Percentage of the street sides read that have no sidewalk, or one of 1.5 m or less."""
    m = Counter()
    for p in ROWS:
        for k in WALKS: m[p[k]] += 0 if p['survey_pedestrian_street'] else p['length_m']
    del m[None]
    return round(100 * (sum(m.values()) - m['>1.5']) / sum(m.values()))

# --- the data

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / f'data/{TOWN}.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_every_width_has_a_source_and_a_new_one_needs_its_own_test():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'survey_road_width_m', *WALKS, 'clear_passage_m'}
    assert town_files.published(ROOT / 'data')['sources'][MAP['source']]['url'].startswith('https://likovrisipefki.gr/')
    assert not bad(lambda p: p['clear_passage_m'] is None)

def test_what_was_read_round_a_bend_stays_blank():
    """Compared with the drawing by eye: the nearest cross-section stands on another street."""
    rows = {p['id']: p for p in ROWS}
    for name, left_out in build.MISREAD.items():
        for k in left_out: assert rows[f'lyk-{name}'][('survey_road_width_m', *WALKS)[k]] is None, name

def test_road_widths_are_the_figures_of_the_plan():
    widths = {p['survey_road_width_m'] for p in ROWS} - {None}
    assert min(widths) == 3 and max(widths) == 14 and all(w * 2 == int(w * 2) for w in widths)      # the plan rounds to half a metre

def test_sidewalks_have_the_classes_of_the_legend():
    assert {p[k] for p in ROWS for k in WALKS} == {'none', '<0.8', '0.8-1.5', '>1.5', None}

def test_unknown_stays_blank():
    known = lambda p: p['survey_pedestrian_street'] or any(p[k] for k in ('survey_road_width_m', *WALKS))
    assert not bad(lambda p: (p['best_evidence'], p['confidence'], p['survey_date']) == (('survey', 'medium', '2022-11') if known(p) else ('unknown', None, None)))
    assert not bad(lambda p: not p['survey_pedestrian_street'] or not any(p[k] for k in ('survey_road_width_m', *WALKS)))
    assert 0 < sum(not known(p) for p in ROWS) < .25 * len(ROWS)

def test_stretches_are_inside_the_town_and_their_ids_are_unique():
    assert len({p['id'] for p in ROWS}) == len(ROWS) > 1500 and max(len(p['id']) for p in ROWS) <= 20
    (south, west), (north, east) = MAP['bounds']
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

@pytest.mark.parametrize('street, road, narrow, wide', [('Λυκοβρύσεως', 9.0, 'south-west', 'north-east'), ('Ρίμινι', 5.5, 'south-east', 'north-west')])
def test_a_side_is_the_side_of_the_drawing(street, road, narrow, wide):
    """Read by eye on sheet 1: Α on one side and Γ on the other. Sheet 1 calls the first street Δημοκρατίας."""
    found = [{p['left_side_is']: p[WALKS[0]], p['right_side_is']: p[WALKS[1]]} for p in ROWS if p['street_name'] == street and p['survey_road_width_m'] == road]
    assert {narrow: '<0.8', wide: '>1.5'} in found and {narrow: '>1.5', wide: '<0.8'} not in found

# --- the reading

def test_two_sheets_are_joined_by_what_both_show():
    pick = np.random.default_rng(1); at = pick.uniform(0, 900, (80, 2))
    first = [(p, p, float(w), 'none', '>1.5') for p, w in zip(at, pick.integers(3, 12, 80))]
    second = [(p - [300, -40], q, *s) for p, q, *s in first]
    shift, both = build.join(first, second)
    assert np.allclose(shift, [300, -40]) and both == 80
    with pytest.raises(SystemExit): build.join(first, [(pick.uniform(0, 900, 2), q, *s) for _, q, *s in first])

def test_a_block_ends_at_a_junction_and_knows_which_way_its_stretches_run():
    lines = [LineString(c) for c in ([(0, 0), (50, 0)], [(100, 0), (50, 0)], [(100, 0), (150, 0)], [(100, 0), (100, 80)])]
    where = build.blocks(lines)
    assert where[0][0] == where[1][0] and len({where[i][0] for i in (0, 2, 3)}) == 3 and abs(where[0][1] - where[1][1]) == 50
    assert build.turned(lines, [0, 1], 0, 1) and not build.turned([lines[0], LineString([(50, 0), (100, 0)])], [0, 1], 0, 1)

def test_a_drawing_that_is_off_is_eased_onto_the_streets():
    streets = [LineString([(x, 0), (x, 1000)]) for x in range(0, 1001, 100)] + [LineString([(0, y), (1000, y)]) for y in range(0, 1001, 100)]
    true = np.array([(x, y + 50) for x in range(0, 1001, 100) for y in range(0, 1000, 100)] + [(x + 50, y) for x in range(0, 1000, 100) for y in range(0, 1001, 100)], float)
    across = np.array([(1, 0)] * 110 + [(0, 1)] * 110, float); off = np.column_stack([true[:, 0] / 200, 4 - true[:, 1] / 200])
    shift = build.ease(true + off, across, streets)(true + off)
    assert np.hypot(*off.T).max() > 5 and np.median(np.hypot(*(shift + off).T)) < 1

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = ready(visit()); choose(page, TOWN); page.wait_for_function("document.getElementById('ttl').textContent.includes('Lykovrysi-Pefki')"); ready(page)
    assert f'{share()}%' in page.inner_text('#ttl') and colours(page) > 2
    assert page.locator(f'#about-{TOWN}').is_visible() and page.locator('#about-crete').is_hidden()
    assert 'not clear passage' in page.inner_text(f'#about-{TOWN}') and '0.8–1.5 m' in page.inner_text('body')
    assert 'Real widths, recorded by November 2022' in details(page, 'kerb to kerb') and 'kerb to kerb' in details(page) and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit):
    page = ready(visit(360, 780, locale='el-GR')); choose(page, TOWN)
    page.wait_for_function("document.getElementById('ttl').textContent.startsWith('Στη Λυκόβρυση-Πεύκη')"); ready(page)
    assert not english(page), english(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
