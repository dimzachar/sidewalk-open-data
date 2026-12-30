"""Names that the municipality writes, for streets that OpenStreetMap has without one (scripts/add_town_names.py)."""
import json, sys
from pathlib import Path
import pytest
from shapely.geometry import LineString
from shapely.strtree import STRtree

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import add_town_names as names, build_cant_pass

TOWNS = [*names.LAYERS, 'eleousa']
FEATURES = {t: json.loads((ROOT / f'data/{t}.geojson').read_text(encoding='utf8'))['features'] for t in TOWNS}
towns = pytest.mark.parametrize('town', TOWNS)

@towns
def test_a_name_says_that_it_is_the_municipalitys(town):
    rows = [f['properties'] for f in FEATURES[town]]; added = [p for p in rows if p['street_name_source']]
    assert added and {p['street_name_source'] for p in added} == {'municipality'}
    assert not [p['id'] for p in added if not p['street_name'] or names.NOT_A_NAME.search(names.plain(p['street_name']))]

@towns
def test_no_press_is_lost(town):
    """"I can't pass here" is stored under the name of a street and its place. A name that was added moves none of those that were there."""
    rows = lambda more: [(f['properties']['id'], f['properties']['street_name'] if more or not f['properties']['street_name_source'] else None, f['geometry']['coordinates']) for f in FEATURES[town]]
    before, after = build_cant_pass.streets(rows(False)), build_cant_pass.streets(rows(True))
    assert not [n for n, spots in before.items() if not set(spots) <= set(after[n])]

def test_nearly_all_of_eleousa_has_a_name():
    rows = [f['properties'] for f in FEATURES['eleousa']]
    assert sum(p['length_m'] for p in rows if not p['street_name']) < .15 * sum(p['length_m'] for p in rows)

def test_a_name_counts_only_where_one_line_runs_along_the_stretch():
    street = LineString([(0, 0), (50, 0)]); near, cross = LineString([(0, 2), (50, 2)]), LineString([(25, -30), (25, 30)])
    beside = lambda *lines: names.beside(street, [l for l, _ in lines], [n for _, n in lines], STRtree([l for l, _ in lines]))
    assert beside((near, 'Α'), (cross, 'Β')) == 'Α'
    assert beside((near, 'Α'), (LineString([(0, -7), (50, -7)]), 'Β')) is None      # two streets side by side
    assert beside((LineString([(0, 2), (30, 2)]), 'Α')) is None                    # only a part of it
    assert beside((LineString([(0, 8), (50, 8)]), 'Α')) is None and beside((near, None)) is None

def test_two_spellings_of_one_street():
    assert names.same('ΤΡΙΚΟΥΠΗ ΧΑΡΙΛΑΟΥ', 'Χαρ. Τρικούπη') and names.same('Δυρρού', 'ΔΥΡΟΥ') and not names.same('Αποστόλου Θωμά', 'ΒΥΡΩΝΟΣ')
    assert names.spelled('ΤΡΙΚΟΥΠΗ Χ.', [(50, 'Χαρ. Τρικούπη')], []) == 'Χαρ. Τρικούπη' and names.spelled('ΣΟΛΩΜΟΥ', [], ['Σολωμού']) == 'Σολωμού' and names.spelled('ΑΒΥΔΟΥ', [], ['Σολωμού']) == 'ΑΒΥΔΟΥ'

def test_a_written_name_goes_on_until_a_bend_or_another_name():
    rows = [{'id': f'ele-1-{k}', 'osm_way': '1', 'street_name': None} for k in range(5)]
    lines = [LineString(c) for c in ([(0, 0), (50, 0)], [(50, 0), (100, 0)], [(100, 0), (150, 0)], [(150, 0), (150, 50)], [(150, 50), (150, 99)])]
    assert names.along(rows, lines, [('ΣΟΥΡΗ', (25, 1), (1, 0))]) == {f'ele-1-{k}': 'ΣΟΥΡΗ' for k in range(3)}
    assert names.along(rows, lines, [('ΣΟΥΡΗ', (25, 1), (1, 0)), ('ΚΑΛΒΟΥ', (125, 1), (1, 0))]) == {'ele-1-0': 'ΣΟΥΡΗ', 'ele-1-2': 'ΚΑΛΒΟΥ'}
    assert not names.along(rows, lines, [('ΣΟΥΡΗ', (25, 9), (1, 0))]) and not names.along(rows, lines, [('ΣΟΥΡΗ', (25, 1), (0, 1))])

def test_a_street_has_one_name_where_the_municipality_writes_two():
    for town, of in names.ONE_STREET.items():
        rows = [f['properties'] for f in FEATURES[town]]; there = {p['street_name'] for p in rows if p['street_name_source']}
        assert not there & set(of) and set(of.values()) <= there, town
