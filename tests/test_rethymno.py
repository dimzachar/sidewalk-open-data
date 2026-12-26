"""Rethymno: sidewalks from the accessibility plan and roads from the mobility plan, both read from pictures."""
import build_open_data
from picture_town import ROADS, ROOT, WALKS, Town

TOWN = Town('rethymno')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({**dict.fromkeys(WALKS, {'none', '1.0-1.65', '1.65-2.05', '>2.05'}), ROADS[0]: {'<6.0', '6.1-9.0', '9.1-12.0', '>12.0'}})
    TOWN.check_source('rethymno', 'https://www.rethymno.gr/', 412); TOWN.check_source('rethymno-roads', 'https://www.rethymno.gr/', 63)

def test_the_shares_are_near_those_the_plan_prints():
    """Mobility plan, PDF page 63, without the class over 12 m: that is mostly the national road, which is not read."""
    printed = {'<6.0': 31.06, '6.1-9.0': 47.85, '9.1-12.0': 10.41}; all_ = sum(printed.values())
    for c, v in printed.items(): assert abs(TOWN.share(ROADS, c) - 100 * v / all_) < 5, c

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    assert TOWN.main_class(WALKS, 'Κριάρη') == '1.65-2.05' and TOWN.main_class(WALKS, 'Σταμαθιουδάκη') == '>2.05' and TOWN.main_class(WALKS, 'Εμμανουήλ Κεφαλογιάννη') == 'none'
    assert TOWN.main_class(ROADS, 'Καποδιστρίου') == '9.1-12.0' and TOWN.main_class(ROADS, 'Βαρδινογιάννη') == '<6.0'

def test_each_width_has_the_date_and_source_of_its_own_study():
    """The two studies are two years apart."""
    _, towns, sources = build_open_data.load(ROOT / 'data', ROOT / 'site')
    seen = {(w['part'], w['date'], w['source']) for s in towns['rethymno']['stretches'] for w in s['widths']}
    assert seen == {('sidewalk', '2023-11', 'rethymno-survey'), ('road', '2021-11', 'rethymno-roads')}
    assert sources['rethymno-roads']['url'] != sources['rethymno-survey']['url']

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.share(WALKS, 'none', '1.0-1.65'))
    assert '1.65 m wide or less' in page.inner_text('#ttl') and '1.5' not in page.inner_text('#ttl') and '1.65–2.05 m' in page.inner_text('#keys')
    page.click('#m-road'); assert '6.1–9 m' in page.inner_text('#keys') and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit)
