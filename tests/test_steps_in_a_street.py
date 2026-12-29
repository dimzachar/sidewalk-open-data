"""A street often makes a small step at a junction, so that the next block starts a few metres to the side. That block is no other carriageway: its sidewalks and metres count by themselves."""
from pyproj import Transformer
from shapely.geometry import Point
import build_school, build_stops

to_deg = Transformer.from_crs(2100, 4326, always_xy=True).transform
X, Y = 476000, 4204000

def streets(*lines):
    """Blocks of one street with sidewalks of under 1 m, drawn between points in metres."""
    width = lambda side: {'part': 'sidewalk', 'side': side, 'state': 'existing', 'kind': 'surveyed', 'figure': 'class', 'min_m': None, 'max_m': 1.0, 'source': 'x', 'date': '2022'}
    return build_stops.Streets([{'id': str(n), 'street_name': 'Αιγίνης', 'on_foot': None, 'length_m': 100, 'left_faces': 'north', 'right_faces': 'south', 'widths': [width('left'), width('right')],
                                 'line': [to_deg(X + x, Y + y) for x, y in at]} for n, at in enumerate(lines)], 1.0)

def test_the_next_block_a_few_metres_to_the_side_counts_by_itself():
    s = streets([(-100, 0), (1, 0)], [(0, 5), (100, 5)])      # the ends lie beside each other for one metre
    for i in (0, 1):
        for side in ('left', 'right'): assert s.side(i, side, Point(X, Y)) == (i, side)
    near = build_school.around(s, Point(X, Y + 30)); assert len(near) == 2 and all(99 < x[3] < 102 for x in near) and len({e for x in near for e in x[4]}) == 4

def test_the_other_carriageway_is_still_found_also_at_the_end_of_a_block():
    s = streets([(-100, 0), (0, 0)], [(-100, 12), (-1, 12)], [(-1, 12), (100, 12)])
    for x in (-50, -1, 0): assert s.side(0, 'left', Point(X + x, Y))[0] != 0 and s.side(0, 'right', Point(X + x, Y)) == (0, 'right')
    assert s.side(1, 'right', Point(X - 50, Y)) == (0, 'right')
