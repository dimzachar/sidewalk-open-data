"""Rethymno: sidewalks from the accessibility plan and roads from the mobility plan, both read from pictures."""
import json
import build_open_data, build_schools
from build_picture_towns import MISREAD
from picture_town import ROADS, ROOT, WALKS, Town

TOWN = Town('rethymno')

def test_the_plan_gives_its_own_classes_and_no_other_width():
    TOWN.check_data({**dict.fromkeys(WALKS, {'none', '1.0-1.65', '1.65-2.05', '>2.05'}), ROADS[0]: {'<6.0', '6.1-9.0', '9.1-12.0', '>12.0'}})
    assert 'PDF pages 412 to 428' in TOWN.file['sources']['rethymno']['title'] and TOWN.file['sources']['rethymno']['url'].startswith('https://www.rethymno.gr/'); TOWN.check_source('rethymno-roads', 'https://www.rethymno.gr/', 63)

def test_the_shares_are_near_those_the_plan_prints():
    """Mobility plan, PDF page 63, without the class over 12 m: that is mostly the national road, which is not read."""
    printed = {'<6.0': 31.06, '6.1-9.0': 47.85, '9.1-12.0': 10.41}; all_ = sum(printed.values())
    for c, v in printed.items(): assert abs(TOWN.share(ROADS, c) - 100 * v / all_) < 5, c

def test_known_streets_have_their_class():
    """Read by eye on the map."""
    assert TOWN.main_class(WALKS, 'Κριάρη') == '1.65-2.05' and TOWN.main_class(WALKS, 'Σταμαθιουδάκη') == '>2.05' and TOWN.main_class(WALKS, 'Εμμανουήλ Κεφαλογιάννη') == 'none'
    assert TOWN.main_class(ROADS, 'Καποδιστρίου') == '9.1-12.0' and TOWN.main_class(ROADS, 'Βαρδινογιάννη') == '<6.0'

def around(lon, lat, by=.006):
    return [f['properties'] for f in TOWN.features if all(abs(x - lon) < by and abs(y - lat) < by for x, y in f['geometry']['coordinates'])]

def test_the_smaller_settlements_are_as_their_maps_show_them():
    """Read by eye on PDF pages 415 to 428. Road widths stop at the town."""
    for lon, lat in ((24.3348, 35.2853), (24.3360, 35.3270), (24.4342, 35.3526), (24.4610, 35.3039), (24.6090, 35.3930)):
        rows = around(lon, lat); m = TOWN.metres(WALKS, rows=rows); del m[None]
        assert set(m) == {'none'} and m['none'] > 1000 and not any(p['survey_road_class_m'] for p in rows), (lon, lat, m)
    assert not around(24.3024, 35.2543), 'Myriokefala has one line per street, so its side is not sure'

def test_a_side_that_the_map_does_not_show_clearly_stays_blank():
    """Looked at by eye on PDF pages 412, 413, 415, 418 and 419: the colour there belongs to another street, or two colours run together."""
    rows = {p['id']: p for p in (f['properties'] for f in TOWN.features)}
    for sides in MISREAD.values():
        for name, side in sides.items():
            for s in side if isinstance(side, tuple) else (side,): assert not rows[f'ret-{name}'][WALKS[0 if s == 1 else 1]], f'{name}: blank, but still on the map as an unknown street'
    assert rows['ret-247909071-9'][WALKS[0]] == 'none', 'the other side of the same street is clear'

def test_a_school_beside_an_unread_street_is_not_listed():
    """The unread streets beside the first primary school of Atsipopoulo once fell out of the data, and the school was listed as having no sidewalk on any side."""
    assert {'ret-1581219115-0', 'ret-1581219115-1'} <= {f['properties']['id'] for f in TOWN.features}
    stretches = build_open_data.load(ROOT / 'data', ROOT / 'site')[1]['rethymno']['stretches']
    places = json.loads((ROOT / 'data/places/rethymno.json').read_text(encoding='utf8'))['places']
    assert '1ο Δημοτικό Σχολείο Ατσιποπούλου' not in {s['name'] for s in build_schools.town_schools(stretches, places)['listed']}

def test_the_coast_road_of_pigianos_kampos_has_a_sidewalk_on_the_inland_side_only():
    """Page 427: green to the south, none to the north."""
    two = [p for p in around(24.5672, 35.3785, .012) if '>2.05' in (p[WALKS[0]], p[WALKS[1]])]; assert sum(p['length_m'] for p in two) > 700
    for p in two:
        for k, side in zip(WALKS, ('left_side_is', 'right_side_is')): assert p[k] == ('>2.05' if 'south' in p[side] else 'none'), p['id']

def test_each_width_has_the_date_and_source_of_its_own_study():
    """The two studies are two years apart."""
    _, towns, sources = build_open_data.load(ROOT / 'data', ROOT / 'site')
    seen = {(w['part'], w['date'], w['source']) for s in towns['rethymno']['stretches'] for w in s['widths']}
    assert seen == {('sidewalk', '2023-11', 'rethymno-survey'), ('road', '2021-11', 'rethymno-roads')}
    assert sources['rethymno-roads']['url'] != sources['rethymno-survey']['url']

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.narrow('none', '1.0-1.65'))
    assert '1.65 m wide or less' in page.inner_text('#ttl') and '1.5' not in page.inner_text('#ttl') and '1.65–2.05 m' in page.inner_text('#keys')
    page.click('#m-road'); assert '6.1–9 m' in page.inner_text('#keys') and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit):
    TOWN.check_greek(visit)
