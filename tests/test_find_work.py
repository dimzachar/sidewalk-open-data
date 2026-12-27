"""scripts/find_work.py: a gap is only listed while it is there, and planned widths never count as read."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))
import find_work
from test_unread import TOWNS, unread

# name, class, metres, left, right, a planned width on the right, and the line: west to east at this many metres north
ROWS = [('Long', 'residential', 200, '<1.5', None, 2.0, 0), ('Long', 'residential', 150, None, '1.5-2.0', None, 500), ('Short', 'residential', 40, '<1.5', None, None, 0),
        ('Read', 'residential', 900, '<1.5', 'none', None, 0), ('Blank', 'residential', 900, None, None, None, 0), ('Walk', 'pedestrian', 900, '<1.5', None, None, 0),
        # two carriageways 20 m apart: the unread side of each is the middle of the road
        ('Avenue', 'primary', 900, None, '<1.5', None, 0), ('Avenue', 'primary', 900, '<1.5', None, None, 20)]


def feature(name, kind, m, left, right, planned, north):
    p = {'street_name': name, 'road_class': kind, 'length_m': m, 'survey_sidewalk_left_class_m': left, 'survey_sidewalk_right_class_m': right, 'planned_sidewalk_right_min_m': planned}
    return {'type': 'Feature', 'properties': p, 'geometry': {'type': 'LineString', 'coordinates': [[25, 35 + north / 110950], [25.001, 35 + north / 110950]]}}


@pytest.fixture
def data(tmp_path):
    for folder in ('towns', 'inventory', 'places', 'features'):
        (tmp_path / folder).mkdir()

    def town(name, views, tools, rows=()):
        (tmp_path / 'towns' / f'{name}.json').write_text(json.dumps({'map': {'file': name, 'views': views, 'tools': tools}}), encoding='utf8')
        (tmp_path / f'{name}.geojson').write_text(json.dumps({'features': [feature(*r) for r in rows]}), encoding='utf8')
    town('alpha', ['walk'], ['routes', 'summary'], ROWS)
    town('beta', ['walk'], [])
    town('gamma', ['plan'], [])
    (tmp_path / 'places' / 'beta.json').write_text('[]')
    (tmp_path / 'inventory' / 'north.json').write_text(json.dumps([
        {'municipality': 'Delta Town', 'status': 'picture'}, {'municipality': 'Beta-Upper', 'status': 'picture'}, {'municipality': 'Epsilon', 'status': 'nothing found'}]))
    (tmp_path / 'features' / 'some.js').write_text('// {"on": ["town"], "view": "walk", "towns": ["alpha"]}\nexport default {};')
    (tmp_path / 'features' / 'every.js').write_text('// {"on": ["street"]}\nexport default {};')
    return tmp_path


def gaps(data):
    return list(find_work.gaps(str(data), str(data / 'features')))


def test_each_gap_is_named_with_its_size(data):
    found = {(kind, where): what for kind, where, what in gaps(data)}
    assert set(found) == {('feature', 'routes'), ('feature', 'some'), ('places', 'alpha'), ('places', 'gamma'), ('unread side', 'alpha'), ('source', 'picture')}
    assert found['feature', 'routes'].startswith('1 of 2 towns') and found['feature', 'routes'].endswith('Not yet: beta')
    assert found['feature', 'some'].startswith('written for alpha only') and found['feature', 'some'].endswith(': beta')  # gamma has no such view
    assert '1 street(s)' in found['unread side', 'alpha'] and 'Long, 350 m' in found['unread side', 'alpha']  # the planned width does not count as read
    assert found['source', 'picture'].endswith(': Delta Town')  # Beta is on the map already


def test_a_closed_gap_is_gone(data):
    town = data / 'towns' / 'beta.json'
    town.write_text(town.read_text().replace('"tools": []', '"tools": ["routes"]'))
    (data / 'features' / 'some.js').unlink()
    for town in ('alpha', 'gamma'): (data / 'places' / f'{town}.json').write_text('[]')
    assert {kind for kind, _, _ in gaps(data)} == {'unread side', 'source'}


def test_a_tool_that_a_town_cannot_have_is_no_gap(data):
    town = data / 'towns' / 'beta.json'; x = json.loads(town.read_text())
    town.write_text(json.dumps({**x, 'lacks': {'routes': 'Its lines do not join.'}}))
    assert ('feature', 'routes') not in {(kind, where) for kind, where, _ in gaps(data)}


def test_it_reads_the_real_data():
    assert all(kind and where and what for kind, where, what in find_work.gaps())


def test_what_visitors_looked_for_in_vain_comes_first_and_their_reports_stay_out(tmp_path):
    rows = [{'results': [{'id': 1, 'note': 'a visitor wrote this'}]}, {'results': [{'name': 'backup', 'value': 'ok'}]},
            {'results': [{'kind': 'route', 'place': 'athens', 'count': 2, 'days': 1}, {'kind': 'town', 'place': 'kavala', 'count': 9, 'days': 3}]}]
    (tmp_path / 'signals.json').write_text(json.dumps(rows))
    found = list(find_work.wanted(str(tmp_path / 'signals.json')))
    assert [where for _, where, _ in found] == ['kavala', 'athens'] and found[0][2].startswith('9 time(s) on 3 day(s)')
    assert 'visitor wrote' not in str(found)


@pytest.mark.parametrize('town', [t for t, m in TOWNS.items() if 'walk' in m['views']])
def test_the_unread_streets_are_those_of_the_page(town):
    """tests/test_unread.py compares the same figures with the list "Not measured yet"."""
    want = {(part, name): m for part in TOWNS[town].get('parts') or [None] for name, m in unread(town, part).items()}
    assert find_work.half_read(find_work.rows(find_work.DATA, town, TOWNS[town])) == pytest.approx(want)
