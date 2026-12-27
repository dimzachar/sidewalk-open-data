"""Mykonos: classes of the main roads, read from a map whose pixels are larger than a road. No sidewalks."""
from conftest import details
from picture_town import ROADS, Town

TOWN = Town('mykonos')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({ROADS[0]: {'<5.5', '5.5-7.5', '7.5-11', '>11'}})
    TOWN.check_source('mykonos', 'https://mykonos.gr/', 78)

def test_the_shares_are_near_those_the_plan_prints():
    for c, printed in (('<5.5', 28.91), ('5.5-7.5', 23.42), ('7.5-11', 31.13), ('>11', 16.54)): assert abs(TOWN.share(ROADS, c) - printed) < 6, c

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    assert TOWN.main_class(ROADS, 'Μύκονος - Άνω Μεριά') == '7.5-11' and TOWN.main_class(ROADS, 'Όρμου Αγίου Ιωάννου - Μυκόνου') == '<5.5'
    assert {p['road_class'] for p in TOWN.rows} <= {'primary', 'secondary', 'tertiary'}

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.share(ROADS, '<5.5'))
    assert 'No sidewalk widths' in page.inner_text('#share') and '7.5–11 m' in page.inner_text('#keys')
    assert page.locator('.views button:visible').count() == 0 and page.locator('#plan').is_hidden()
    card = details(page, 'Mobility plan of 2020'); assert 'Mobility plan of 2020' in card and 'idewalk' not in card.split('Mobility plan of 2020')[1].split('Source')[0]

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit)
