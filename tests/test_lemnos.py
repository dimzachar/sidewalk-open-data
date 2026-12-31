"""Myrina on Lemnos: road classes read from a map that is a picture. No sidewalks."""
from conftest import details
from picture_town import ROADS, Town

TOWN = Town('lemnos')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({ROADS[0]: {'<5.5', '5.5-7.5', '7.5-11'}})
    TOWN.check_source('lemnos', 'https://limnos.gov.gr/', 78)

def test_the_shares_are_near_those_the_plan_prints():
    for c, printed, near in (('<5.5', 69.29, 6), ('5.5-7.5', 12.53, 6), ('7.5-11', 18.18, 7)): assert abs(TOWN.share(ROADS, c) - printed) < near, c

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    assert TOWN.main_class(ROADS, 'Δημοκρατίας') == TOWN.main_class(ROADS, 'Μητροπόλεως') == '7.5-11' and TOWN.main_class(ROADS, 'Νέας Μαδύτου') == '5.5-7.5'

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.share(ROADS, '<5.5'))
    assert 'No sidewalk widths' in page.inner_text('#share') and '7.5–11 m' in page.inner_text('#keys')
    assert page.locator('.views button:visible').count() == 0 and page.locator('#plan').is_hidden()
    card = details(page, 'Real widths, recorded by October 2021'); assert 'They may have changed since.' in card and 'idewalk' not in card.split('Real widths')[1].split('Source')[0]

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit, {'all', 'rights', 'reserved', 'Google', 'Maps', 'Street', 'View'})
