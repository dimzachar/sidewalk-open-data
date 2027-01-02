"""What a visitor sees first: a town opens where its streets with a width are."""
import json, math
from pathlib import Path
import pytest
import town_files

DATA = Path(__file__).parent.parent / 'data'
TOWNS = {a: t for a, t in town_files.towns(DATA).items() if 'start' in t}      # a town in parts, such as Athens, opens on a part instead
PHONE, CELLS = (390, 345), 4      # the map on a phone, in pixels, and the steps in which the view is moved to look for the fullest one

WHOLE = ('city_plan_street_width_m', 'property_line_street_width_m')      # widths of a whole street, which best_evidence does not count

def first_view(town):
    """Kilometres with a width in the first view on a phone, and in the fullest view of the same size."""
    (lat, lon), zoom = TOWNS[town]['start']; flat = math.cos(math.radians(lat)); pixels = 256 * 2 ** zoom / 360
    wide, high = PHONE[0] / pixels, PHONE[1] / pixels * flat; first, cells = 0, {}
    for f in json.loads((DATA / f"{TOWNS[town].get('file', 'segments')}.geojson").read_text('utf8'))['features']:
        p = f['properties']
        if p['settlement'] != town or p['best_evidence'] == 'unknown' and all(p.get(k) is None for k in WHOLE): continue
        for (x1, y1), (x2, y2) in zip(c := f['geometry']['coordinates'], c[1:]):
            km = math.hypot((x2 - x1) * flat, y2 - y1) * 111.2; x, y = ((x1 + x2) / 2 - lon) / wide, ((y1 + y2) / 2 - lat) / high      # in views from the first one
            if abs(x) < .5 and abs(y) < .5: first += km
            cell = math.floor(x * CELLS), math.floor(y * CELLS); cells[cell] = cells.get(cell, 0) + km
    return first, max(sum(cells.get((i + a, j + b), 0) for a in range(CELLS) for b in range(CELLS)) for i, j in cells)

@pytest.mark.parametrize('town', TOWNS)
def test_a_town_does_not_open_on_an_almost_empty_map(town):
    first, fullest = first_view(town)
    assert first > fullest / 3, f'{town} opens with {first:.1f} km of streets with a width on a phone, and {fullest:.1f} km fit: move "start" in data/towns/{town}.json'
