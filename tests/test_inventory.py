"""The list of width sources for Greek municipalities: what was checked, and how sure that is."""
import json
from pathlib import Path

import pytest

FILES = sorted((Path(__file__).parent.parent / 'data' / 'inventory').glob('*.json'))
TOWNS = [(f.stem, t) for f in FILES for t in json.loads(f.read_text(encoding='utf8'))]
FIELDS = {'municipality', 'municipality_el', 'regional_unit', 'population_2021', 'status', 'sources', 'looked_at', 'needs_host', 'checked_on'}
SOURCE_FIELDS = {'title', 'url', 'page', 'kind', 'covers', 'form', 'date', 'terms', 'checked', 'note'}
STATUSES = {'ready', 'official data found, reuse not allowed', 'picture', 'planned only', 'summary only', 'to open', 'to be decided', 'unreachable', 'nothing found'}


def test_each_municipality_is_listed_once():
    names = [t['municipality'] for _, t in TOWNS]
    assert not {n for n in names if names.count(n) > 1}


@pytest.mark.parametrize('town', [t for _, t in TOWNS], ids=[f"{f}-{t['municipality']}" for f, t in TOWNS])
def test_an_entry_says_what_was_checked(town):
    assert set(town) == FIELDS
    assert town['status'] in STATUSES
    assert town['sources'] or town['looked_at'], 'say where you looked'
    for s in town['sources']:
        assert SOURCE_FIELDS <= set(s)
        assert s['url'].startswith('http') and s['terms']
        assert s['form'] in {'vector', 'picture', 'data', 'text', 'unknown'}
        assert s['checked'] in {'opened', 'page read', 'search result only'}
        assert set(s['covers']) <= {'carriageway', 'sidewalk', 'street', 'planned street'}
    opened = {s['form'] for s in town['sources'] if s['checked'] == 'opened' and s['kind'] != 'city plan'}
    if town['status'] == 'ready':
        assert opened & {'vector', 'data'}, 'ready needs a file that was opened and holds widths as lines or figures'
    if town['status'] == 'picture':
        assert 'picture' in opened


def test_nothing_found_is_said_only_after_two_searches():
    """Also that only the city plan was found. The first may be the opening of the plans themselves. The second says so."""
    for file, town in TOWNS:
        other = file == 'other-municipalities'
        if town['status'] != 'nothing found' and not (other and town['status'] == 'planned only'): continue
        again = [x for x in town['looked_at'] if x.lower().startswith(('second search', "search by the municipality's name"))]
        assert again and len(town['looked_at']) > len(again), town['municipality']
        if other: assert any(x.startswith('first search') for x in town['looked_at']), town['municipality']
