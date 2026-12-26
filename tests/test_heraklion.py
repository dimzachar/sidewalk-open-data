"""The data rules for Heraklion, where the only official widths found are the planned ones of the city plan."""
import csv, json, sys
from pathlib import Path
from shapely.geometry import LineString, Polygon
from shapely.strtree import STRtree

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_heraklion as build

FEATURES = json.loads((ROOT / 'data/heraklion.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
WIDTHS = {'survey_road_class_m', 'survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m', 'city_plan_street_width_m'}
bad = lambda test: [p['id'] for p in ROWS if not test(p)][:10]

def test_ids_are_unique_and_places_are_inside_the_town():
    assert len(ROWS) > 9000 and len({p['id'] for p in ROWS}) == len(ROWS)
    assert not bad(lambda p: p['id'].startswith(f"her-{p['osm_way']}-") and len(p['id']) <= 20 and p['settlement'] == 'heraklion')
    x0, y0, x1, y1 = build.BOX
    assert not [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (x0 - .02 < x < x1 + .02 and y0 - .02 < y < y1 + .02)]

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/heraklion.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]

def test_the_plan_is_the_only_width_and_never_counts_as_today():
    """A new *_m column fails here until it gets a source of its own."""
    assert {k for p in ROWS for k in p if k.endswith('_m')} == WIDTHS | {'length_m', 'clear_passage_m'}
    assert not bad(lambda p: not any(p[k] for k in WIDTHS - {'city_plan_street_width_m'}) and p['survey_date'] is None and p['clear_passage_m'] is None)
    assert not bad(lambda p: p['best_evidence'] == 'unknown' and p['confidence'] is None)

def test_a_planned_width_has_enough_readings_and_the_rest_is_blank():
    def ok(p):
        w = p['city_plan_street_width_m']
        if w is None: return p['plan_readings'] is None and p['plan_state'] is None
        return 0 < w <= 2 * build.REACH and p['plan_readings'] >= build.FEWEST and p['plan_state'] == ('pedestrian' if p['road_class'] in ('pedestrian', 'steps') else 'unknown')
    assert not bad(ok)

def measure(blocks, *streets):
    edges = [LineString(c) for b in blocks for c in zip(b.exterior.coords, b.exterior.coords[1:])]; lines = [LineString(s) for s in streets]
    return build.settle(*build.readings(lines[0], 0, lines, STRtree(lines), edges, STRtree(edges), blocks, STRtree(blocks)))

SOUTH, NORTH = Polygon([(0, -30), (60, -30), (60, -4), (0, -4)]), Polygon([(0, 6), (60, 6), (60, 30), (0, 30)])
STREET = [(0, 0), (60, 0)]

def test_reads_the_distance_between_facing_blocks():
    assert measure([SOUTH, NORTH], STREET) == (10.0, 13)

def test_leaves_unclear_places_blank():
    slanted = Polygon([(0, 6), (60, 40), (60, 60), (0, 60)])
    assert measure([SOUTH], STREET) == (None, None)                                       # open on one side
    assert measure([SOUTH, slanted], STREET) == (None, None)                              # the block does not follow the street
    assert measure([SOUTH, NORTH], STREET, [(0, 3), (60, 3)]) == (None, None)             # a divided road: two lines between the blocks
    assert measure([SOUTH, NORTH, Polygon([(0, -2), (60, -2), (60, 2), (0, 2)])], STREET) == (None, None)     # the line runs over a block
