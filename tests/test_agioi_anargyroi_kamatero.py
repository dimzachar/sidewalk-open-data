"""Agioi Anargyroi-Kamatero: road and sidewalk classes read from two maps that are pictures."""
from picture_town import ROADS, WALKS, Town

TOWN = Town('agioi-anargyroi-kamatero')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({**dict.fromkeys(WALKS, {'none', '<1.0', '1.0-1.5', '1.6-2.0', '>2.0'}), ROADS[0]: {'<5.5', '5.5-7.5', '7.5-11', '>11'}})
    TOWN.check_source('agioi-anargyroi-kamatero', 'https://agan.gov.gr/', 31)

def test_the_shares_are_near_those_the_plan_prints():
    """Table 9, for roads. The plan does not say how it counted avenues with a line for each direction."""
    for c, printed in (('<5.5', 12.24), ('5.5-7.5', 51.51), ('7.5-11', 30.99), ('>11', 5.25)): assert abs(TOWN.share(ROADS, c) - printed) < 7, c

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    assert TOWN.main_class(WALKS, 'Αλεξάνδρου Παπάγου') == '1.0-1.5' and TOWN.main_class(WALKS, 'Γεωργίου Παπανδρέου') == '>2.0' and TOWN.main_class(WALKS, 'Αισώπου') == 'none'
    assert TOWN.main_class(ROADS, 'Δημητρίου Γούναρη') == '7.5-11'

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.share(WALKS, 'none', '<1.0', '1.0-1.5'))
    assert '1.6–2.0 m' in page.inner_text('#keys') and 'not clear passage' in page.inner_text('#about-agioi-anargyroi-kamatero')
    page.click('#m-road'); assert '7.5–11 m' in page.inner_text('#keys') and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit, {'all', 'rights', 'reserved'})
