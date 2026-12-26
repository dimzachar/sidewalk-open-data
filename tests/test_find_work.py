"""scripts/find_work.py: a gap is only listed while it is there, and planned widths never count as read."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))
import find_work

HEAD = 'street_name,road_class,length_m,survey_sidewalk_left_class_m,survey_sidewalk_right_class_m,planned_sidewalk_right_min_m\n'
ROWS = '''Long,residential,200,<1.5,,2.0
Long,residential,150,,1.5-2.0,
Short,residential,40,<1.5,,
Read,residential,900,<1.5,none,
Blank,residential,900,,,
Walk,pedestrian,900,<1.5,,
'''


@pytest.fixture
def data(tmp_path):
    for folder in ('towns', 'inventory', 'places'):
        (tmp_path / folder).mkdir()

    def town(name, views, tools, rows=''):
        (tmp_path / 'towns' / f'{name}.json').write_text(json.dumps({'map': {'file': name, 'views': views, 'tools': tools}}), encoding='utf8')
        (tmp_path / f'{name}.csv').write_text(HEAD + rows, encoding='utf8')
    town('alpha', ['walk'], ['summary'], ROWS)
    town('beta', ['walk'], [])
    town('gamma', ['plan'], [])
    (tmp_path / 'places' / 'beta.json').write_text('[]')
    (tmp_path / 'inventory' / 'north.json').write_text(json.dumps([
        {'municipality': 'Delta Town', 'status': 'picture'}, {'municipality': 'Beta-Upper', 'status': 'picture'}, {'municipality': 'Epsilon', 'status': 'nothing found'}]))
    return tmp_path


def test_each_gap_is_named_with_its_size(data):
    found = {(kind, where): what for kind, where, what in find_work.gaps(str(data))}
    assert set(found) == {('feature', 'summary'), ('places', 'alpha'), ('unread side', 'alpha'), ('source', 'picture')}
    assert found['feature', 'summary'].startswith('1 of 2 towns') and found['feature', 'summary'].endswith('Not yet: beta')
    assert '1 street(s)' in found['unread side', 'alpha'] and 'Long, 350 m' in found['unread side', 'alpha']  # the planned width does not count as read
    assert found['source', 'picture'].endswith(': Delta Town')  # Beta is on the map already


def test_a_closed_gap_is_gone(data):
    town = data / 'towns' / 'beta.json'
    town.write_text(town.read_text().replace('"tools": []', '"tools": ["summary"]'))
    (data / 'places' / 'alpha.json').write_text('[]')
    assert {kind for kind, _, _ in find_work.gaps(str(data))} == {'unread side', 'source'}


def test_it_reads_the_real_data():
    assert all(kind and where and what for kind, where, what in find_work.gaps())


def test_what_visitors_looked_for_in_vain_comes_first_and_their_reports_stay_out(tmp_path):
    rows = [{'results': [{'id': 1, 'note': 'a visitor wrote this'}]}, {'results': [{'name': 'backup', 'value': 'ok'}]},
            {'results': [{'kind': 'route', 'place': 'athens', 'count': 2, 'days': 1}, {'kind': 'town', 'place': 'kavala', 'count': 9, 'days': 3}]}]
    (tmp_path / 'signals.json').write_text(json.dumps(rows))
    found = list(find_work.wanted(str(tmp_path / 'signals.json')))
    assert [where for _, where, _ in found] == ['kavala', 'athens'] and found[0][2].startswith('9 time(s) on 3 day(s)')
    assert 'visitor wrote' not in str(found)
