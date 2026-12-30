"""Ilioupoli: sidewalk and road classes of the whole town, read from two small maps on an aerial photo."""
from conftest import details
from picture_town import ROADS, ROOT, WALKS, Town

TOWN = Town('ilioupoli')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({**dict.fromkeys(WALKS, {'≤0.8', '0.85-1.5', '1.55-2.0', '2.05-3.7', '≥3.7'}), ROADS[0]: {'3.25-6.5', '≥6.5', '3.5-7.0', '≥7.0'}})
    assert '(PDF pages 4 and 5)' in TOWN.file['sources']['ilioupoli']['title'] and TOWN.file['sources']['ilioupoli']['url'].startswith('https://drive.google.com/file/d/')

def test_most_sidewalks_are_as_wide_as_the_plan_says():
    """Page 5: most are 2.05 m or more."""
    assert 60 < TOWN.share(WALKS, '2.05-3.7', '≥3.7') < 80

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    for street in ('Κυπρίων Ηρώων', 'Σοφοκλή Βενιζέλου', 'Νυμφών'): assert TOWN.main_class(WALKS, street) == '≥3.7', street

def test_a_class_with_an_upper_end_has_no_lower_one():
    """Up to 0.8 m can be anything from 0.8 m down, so the open dataset leaves the lower end empty."""
    import build_open_data
    assert build_open_data.ends('≤0.8') == (None, .8) and build_open_data.ends('≥3.7') == (3.7, None)

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.narrow('≤0.8', '0.85-1.5'))
    assert 'Up to 0.8 m' in page.inner_text('#keys') and 'usually block people' in page.inner_text('#about-ilioupoli')
    assert 'NaN' not in details(page, 'obility plan') and 'obility plan' in details(page)

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit)

def test_the_town_is_not_ranked_because_its_map_has_no_class_for_a_missing_sidewalk():
    import build_compare
    towns, _ = build_compare.load(ROOT / 'data', ROOT / '_site'); assert build_compare.rank(towns)[1]['ilioupoli'] == 'own'

def test_known_roads_have_their_class():
    """Read by eye on the map of page 4. Thin red lines there look brown, so red and brown streets are both here."""
    for street, c in {'Κυπρίων Ηρώων': '3.5-7.0', 'Κοτζιά': '3.5-7.0', 'Μαρίνου Αντύπα': '≥7.0', 'Ηρακλέους': '≥7.0', 'Ποσειδώνος': '≥7.0', 'Νυμφών': '3.25-6.5', 'Παγγαίου': '3.25-6.5'}.items():
        assert TOWN.main_class(ROADS, street) == c, street

def test_steps_have_no_road_width_and_the_black_border_is_no_road():
    assert not [p['id'] for p in TOWN.rows if p['road_class'] in ('steps', 'pedestrian') and p[ROADS[0]]]
    assert not TOWN.metres(ROADS, 'Βουλιαγμένης')['3.25-6.5']

def test_a_thin_line_on_a_photo_keeps_its_own_colour():
    """Streets drawn with known colours, one pixel and a half wide, on a noisy grey ground."""
    import numpy as np, read_sides
    from shapely.geometry import LineString
    paints, A = [(0, 92, 230), (255, 0, 0), (137, 90, 68), (0, 255, 255)], np.array([[5., 0], [0, 5.], [0, 500.]])
    lines = [LineString([(30, 60 + 45 * i), (460, 75 + 45 * i)]) for i in range(9)]; known = [0, 1, 2, 3, None, 1, 2, 0, 1]
    ground = np.repeat(np.random.default_rng(1).integers(170, 215, (100, 100, 1), np.uint8), 3, 2)
    picture = read_sides.redraw(ground, dict(enumerate(paints)), A, lines, [(k, None) for k in known], 0, 7, {'quality': 80, 'subsampling': 2})
    assert read_sides.single(picture, paints, A, lines, 7, 5, {'quality': 80, 'subsampling': 2}) == known

def test_the_map_of_road_widths_has_the_classes_of_the_plan(visit):
    page = TOWN.visit(visit, TOWN.narrow('≤0.8', '0.85-1.5')); page.click('#m-road')
    keys = page.inner_text('#keys'); assert '3.25–6.5 m' in keys and '7 m or more, main street' in keys and not page.problems

def test_streets_now_say_whether_they_have_room():
    """With the road known, room.py finds the space for sidewalks of 2.05 m."""
    import build_open_data, room
    m = room.count(build_open_data.load(ROOT / 'data', ROOT / 'site')[1]['ilioupoli']['stretches'])
    assert m['read'] > 40000 and m['already'] + m['fits'] > .5 * m['read'], m
