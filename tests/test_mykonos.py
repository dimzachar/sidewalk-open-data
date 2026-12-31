"""Mykonos: classes of the main roads, read from a map whose pixels are larger than a road. And two routes without a sidewalk, from its text."""
from conftest import details
from picture_town import ROADS, WALKS, Town

TOWN = Town('mykonos')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({**dict.fromkeys(WALKS, {'none'}), ROADS[0]: {'<5.5', '5.5-7.5', '7.5-11', '>11'}})
    TOWN.check_source('mykonos', 'https://mykonos.gr/', 78)

def test_the_shares_are_near_those_the_plan_prints():
    for c, printed in (('<5.5', 28.91), ('5.5-7.5', 23.42), ('7.5-11', 31.13), ('>11', 16.54)): assert abs(TOWN.share(ROADS, c) - printed) < 6, c

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    assert TOWN.main_class(ROADS, 'Μύκονος - Άνω Μεριά') == '7.5-11' and TOWN.main_class(ROADS, 'Όρμου Αγίου Ιωάννου - Μυκόνου') == '<5.5'
    assert {p['road_class'] for p in TOWN.rows} <= {'primary', 'secondary', 'tertiary'}

def test_only_the_two_routes_without_any_sidewalk_say_so():
    """PDF pages 108 and 111: MYK-01 is 1,165 m long and MYK-05 1,341 m. A piece at each corner or end is not on the map."""
    bare = [p for p in TOWN.rows if p[WALKS[0]]]; assert all(p[WALKS[1]] == 'none' and p['survey_date'] == '2023-12' for p in bare)
    town = lambda p: 'Αγίου Στεφάνου' in (p['street_name'] or '') or 'Όρμου' in (p['street_name'] or '')
    assert 1000 < sum(p['length_m'] for p in bare if not town(p)) < 1200 and 1150 < sum(p['length_m'] for p in bare if town(p)) < 1341
    assert {p['survey_road_date'] for p in TOWN.rows if p[ROADS[0]]} == {'2020'} and 'PDF pages 108 and 111' in TOWN.file['sources']['mykonos']['title']

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.share(ROADS, '<5.5'))
    assert 'No sidewalk widths' in page.inner_text('#share') and '7.5–11 m' in page.inner_text('#keys')
    assert page.locator('.views button:visible').count() == 0 and page.locator('#plan').is_hidden()
    card = details(page, 'Real widths, recorded by 2020'); assert 'They may have changed since.' in card and 'idewalk' not in card.split('changed since.')[1].split('Source')[0]

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit)
