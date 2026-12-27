"""Ilioupoli: sidewalk classes of the whole town, read from a small map on an aerial photo."""
from conftest import details
from picture_town import ROOT, WALKS, Town

TOWN = Town('ilioupoli')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data(dict.fromkeys(WALKS, {'≤0.6', '0.65-1.5', '1.55-2.0', '2.05-3.7', '≥3.7'}))
    TOWN.check_source('ilioupoli', 'https://drive.google.com/file/d/', 5)

def test_most_sidewalks_are_as_wide_as_the_plan_says():
    """Page 5: most are 2.05 m or more."""
    assert 60 < TOWN.share(WALKS, '2.05-3.7', '≥3.7') < 80

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    for street in ('Κυπρίων Ηρώων', 'Σοφοκλή Βενιζέλου', 'Νυμφών'): assert TOWN.main_class(WALKS, street) == '≥3.7', street

def test_a_class_with_an_upper_end_has_no_lower_one():
    """Up to 0.6 m can be anything from 0.6 m down, so the open dataset leaves the lower end empty."""
    import build_open_data
    assert build_open_data.ends('≤0.6') == (None, .6) and build_open_data.ends('≥3.7') == (3.7, None)

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.narrow('≤0.6', '0.65-1.5'))
    assert 'Up to 0.6 m' in page.inner_text('#keys') and 'usually block people' in page.inner_text('#about-ilioupoli')
    assert 'NaN' not in details(page, 'obility plan') and 'obility plan' in details(page)

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit)

def test_the_town_is_not_ranked_because_its_map_has_no_class_for_a_missing_sidewalk():
    import build_compare
    towns, _ = build_compare.load(ROOT / 'data', ROOT / '_site'); assert build_compare.rank(towns)[1]['ilioupoli'] == 'own'
