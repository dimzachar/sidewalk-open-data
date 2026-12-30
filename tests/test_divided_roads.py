"""Agios Nikolaos: on a divided road the plan draws a sidewalk on the outer side of each carriageway, and a carriageway gets its own, not that of the other."""
import json, math
from pathlib import Path
from pyproj import Transformer

ROWS = {f['properties']['id']: (f['properties'], f['geometry']['coordinates']) for f in json.loads((Path(__file__).parent.parent / 'data/segments.geojson').read_text(encoding='utf8'))['features']}
AVENUES = ('Κωνσταντίνου Καραμανλή', 'Ανδρέα Παπανδρέου')
metres = Transformer.from_crs(4326, 2100, always_xy=True).transform
KEYS = {1: 'survey_sidewalk_left_class_m', -1: 'survey_sidewalk_right_class_m'}

def other_carriageway(name, line):
    """1 when the carriageway of the other direction lies on the left of the line, -1 on its right, None without one within 25 m."""
    (ax, ay), (bx, by) = (metres(*p[:2]) for p in (line[0], line[-1])); long = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / long, (by - ay) / long
    seen = []
    for p, other in ROWS.values():
        if p['street_name'] != name or not p['oneway']: continue
        (cx, cy), (dx, dy) = (metres(*q[:2]) for q in (other[0], other[-1])); mx, my = (cx + dx) / 2 - (ax + bx) / 2, (cy + dy) / 2 - (ay + by) / 2
        if ((dx - cx) * ux + (dy - cy) * uy) / math.hypot(dx - cx, dy - cy) < -.9 and abs(mx * ux + my * uy) < 40 and 3 < abs(ux * my - uy * mx) < 25: seen.append(1 if ux * my - uy * mx > 0 else -1)
    return seen[0] if seen and len(set(seen)) == 1 else None

def test_no_carriageway_has_the_sidewalk_beyond_the_other_one():
    sides = [(p['id'], p[KEYS[side]], p[KEYS[-side]]) for p, line in ROWS.values() if p['street_name'] in AVENUES and p['oneway'] and p['length_m'] >= 20
             for side in [other_carriageway(p['street_name'], line)] if side]
    assert len(sides) > 40 and sum(bool(own) for _, _, own in sides) > 30
    assert not [i for i, beyond, _ in sides if beyond]

def test_a_carriageway_read_from_the_wrong_line_has_its_own_sidewalk():
    """Karamanli, northern carriageway: the plan draws 1.5 to 2.1 m along its north side."""
    for i in ('90fc9739-3333', '90fc9739-6667', '0102ead1-0000'):
        p = ROWS[i][0]; assert {p['left_side_is']: p[KEYS[1]], p['right_side_is']: p[KEYS[-1]]} == {'north': '1.5-2.1', 'south': None}, i
