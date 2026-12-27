"""Elliniko-Argyroupoli: sidewalk classes on the accessible route, read from a map that is a picture."""
from conftest import details
from picture_town import WALKS, Town

TOWN = Town('elliniko-argyroupoli')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data(dict.fromkeys(WALKS, {'none', '<1.5', '1.5-2.1', '>2.1'}))
    TOWN.check_source('elliniko-argyroupoli', 'https://www.elliniko-argyroupoli.gr/', 42)

def test_the_shares_are_near_those_the_plan_prints():
    """Page 42: 67% are over 1.50 m."""
    assert abs(TOWN.share(WALKS, '1.5-2.1', '>2.1') - 67) < 2

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    # the plan names Geroulanou as the street with the widest sidewalks
    assert TOWN.main_class(WALKS, 'Μαρίνου Γερουλάνου') == TOWN.main_class(WALKS, 'Αλεξιουπόλεως') == '>2.1' and TOWN.main_class(WALKS, 'Ροδόπολης') == '<1.5'

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.narrow('none', '<1.5'))
    assert 'Over 2.1 m' in page.inner_text('#keys') and 'ccessibility plan' in details(page, 'ccessibility plan')
    assert page.locator('#card dt:text-is("Road") + dd').inner_text() == 'No width found'

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit, {'all', 'rights', 'reserved'})
