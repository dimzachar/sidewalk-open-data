"""Pyli: a class for each sidewalk, read from the lines of the town's own drawing."""
import sys
import numpy as np
from shapely.geometry import LineString
from shapely.strtree import STRtree
from picture_town import ROOT, WALKS, Town
sys.path.insert(0, str(ROOT / 'scripts'))
import build_pyli as build

TOWN = Town('pyli'); CLASSES = list(build.CLASSES.values())

def test_every_width_is_a_class_of_the_drawing_and_unknown_stays_blank():
    TOWN.check_data(dict.fromkeys(WALKS, CLASSES))
    source = TOWN.file['sources'][TOWN.file['map']['source']]
    assert source['url'] == build.MAP and build.MAP.startswith('https://dimospylis.gr/') and 'map Χ.6' in source['title']
    assert {p['survey_date'] for p in TOWN.rows} == {'2025', None} and TOWN.file['map']['surveyed'] == '2025'

def test_the_classes_have_the_shares_that_the_study_prints():
    """Page 38 of the report: 27% none, 14% over 2.0 m, and the other three about 20% each."""
    for name in CLASSES: assert abs(TOWN.share(WALKS, name) - build.SAID.get(name, 20)) < 2.5, name
    assert 25000 < sum(v for k, v in TOWN.metres(WALKS).items() if k)

def test_a_side_is_the_side_of_the_drawing():
    """Looked at on the drawing: Καποδίστρια south of 25ης Μαρτίου, and the road at the eastern edge of the town, which has fields on its far side."""
    rows = {p['id']: {p['left_side_is']: p[WALKS[0]], p['right_side_is']: p[WALKS[1]]} for p in TOWN.rows}
    assert rows['pyl-238629972-2'] == {'west': '>2.0', 'east': '1.0-1.5'}      # an older line lies under the eastern one
    edge = [{p['left_side_is']: p[WALKS[0]], p['right_side_is']: p[WALKS[1]]} for p in TOWN.rows if set((p[WALKS[0]], p[WALKS[1]])) == {'none', '1.0-1.5'} and 'east' in (p['left_side_is'], p['right_side_is'])]
    assert len(edge) >= 5 and all(e['east'] == 'none' for e in edge)

# --- the reading, on made-up streets

def read(line, drawn, streets=None):
    streets = streets or [line]
    return {s: build.read_sides.settle([r or None for r in v]) for s, v in build.sides(line, 0, STRtree([l for l, _ in drawn]), STRtree(streets), drawn).items()}

STREET = LineString([(0, 0), (60, 0)]); beside = lambda y, name=None, x=(0, 60): (LineString([(x[0], y), (x[1], y)]), name)

def test_the_first_line_beside_the_street_counts():
    assert read(STREET, [beside(5, '<1.0'), beside(30, '>2.0'), beside(-4, 'none')]) == {1: '<1.0', -1: 'none'}
    assert read(STREET, [beside(5), beside(12, '>2.0')]) == {1: None, -1: None}                                      # a block without a colour, and nothing at all
    assert read(STREET, [beside(5), beside(5.2, '>2.0')])[1] == '>2.0'                                               # drawn on the outline of its block
    assert read(STREET, [beside(5, '1.6-2.0'), beside(5, '1.0-1.5')])[1] == '1.0-1.5'                                # the last one drawn is the one to be seen

def test_what_is_not_clear_stays_blank():
    assert read(STREET, [beside(5, '<1.0', (0, 30)), beside(5, '>2.0', (30, 60))])[1] is None                        # the width changes halfway
    assert read(STREET, [beside(5, '<1.0', (0, 20))])[1] is None                                                     # drawn on a third of it
    assert read(STREET, [beside(15, '<1.0')], [STREET, LineString([(0, 8), (60, 8)])])[1] is None                    # beyond another street
    assert read(STREET, [(LineString([(x, 2), (x, 20)]), '<1.0') for x in range(5, 60, 5)])[1] is None               # lines across the street

def test_the_middle_of_a_street_lies_between_two_sidewalks_that_face_each_other():
    found = build.middles([beside(5, '<1.0'), beside(-5, '>2.0'), beside(60, 'none')], [])
    assert len(found) > 20 and np.allclose([m[1] for m, _ in found], 0)
    assert not build.middles([beside(5, '<1.0'), beside(-5, '>2.0')], [beside(0)])                                   # an outline between them

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.narrow('none', '<1.0', '1.0-1.5'))
    assert '1.6–2.0 m' in page.inner_text('#keys') and 'not paved' in page.inner_text('#about-pyli')

def test_the_town_is_all_greek_on_a_phone(visit): TOWN.check_greek(visit)
