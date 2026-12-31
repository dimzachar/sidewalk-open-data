"""The lists of narrowest streets: worked out again from the stretches, and never one kind of width in the place of another."""
import json, sys
from math import fsum
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_narrowest as N

V1 = ROOT / '_site/data/v1'
read = lambda f: json.loads((V1 / f).read_text(encoding='utf8'))
INDEX = read('index.json')
LISTS = {t: read(about['files']['narrowest'])['lists'] for t, about in INDEX['towns'].items()}
order = lambda w: (w['min_m'] or 0, 1e9 if w['max_m'] is None else w['max_m'])

@pytest.mark.parametrize('town', LISTS)
def test_every_row_follows_from_the_stretches_of_its_street(town):
    stretches = {s['id']: s for s in read(f'towns/{town}.json')['stretches']}
    streets = read(f'streets/{town}.json')
    street_of = {i: ids['ids'] for ids in streets.values() for i in ids['ids']}
    for l in LISTS[town]:
        sides = 2 if l['part'] == 'sidewalk' else 1
        for r in l['streets']:
            here = [stretches[i] for i in street_of[r['id']] if not stretches[i]['on_foot'] and 'lies_in' not in stretches[i] and 'rebuilt_by' not in stretches[i]]      # those in the next municipality are not the town's, and of those rebuilt since the recording nobody knows today's width
            assert r['street_name'] == stretches[r['id']]['street_name']       # null where the terms keep the names apart
            read_m, missing, narrower, as_narrow, unread = [], [], [], [], []
            for s in here:
                own = [w for w in s['widths'] if (w['part'], w['state'], w['kind']) == (l['part'], l['state'], l['kind']) and w['confidence'] != 'low']
                unread.append(s['length_m'] * max(0, sides - len(own)))
                for w in own:
                    assert w['source'] in l['sources']
                    if w['figure'] == 'none': missing.append(s['length_m']); continue
                    read_m.append(s['length_m'])
                    if order(w) < order(r['typical']): narrower.append(s['length_m'])
                    if order(w) <= order(r['typical']): as_narrow.append(s['length_m'])
            read_m, missing, narrower, as_narrow, unread = map(fsum, (read_m, missing, narrower, as_narrow, unread))
            assert narrower - 1e-6 < read_m / 2 <= as_narrow + 1e-6 and read_m >= N.LEAST, r
            assert (r['read_m'], r['as_narrow_m'], r['missing_m'], r['unread_m']) == tuple(map(round, (read_m, as_narrow, missing, unread))), r

def test_the_narrowest_come_first_and_equal_widths_share_a_place():
    for town, lists in LISTS.items():
        for l in lists:
            keys = [order(r['typical']) for r in l['streets']]
            assert keys == sorted(keys), town
            assert [r['place'] for r in l['streets']] == [keys.index(k) + 1 for k in keys], town
            assert len(keys) == min(N.LONGEST, l['streets_ranked']), town

def test_kinds_are_apart_and_estimates_are_not_ranked():
    for town, lists in LISTS.items():
        kinds = [(l['part'], l['state'], l['kind']) for l in lists]
        assert len(kinds) == len(set(kinds)), town
        for part, state, kind in kinds:
            assert kind in N.KINDS and part in N.PARTS and (state == 'planned') == (kind in ('city_plan', 'proposal')), town

def test_missing_and_unknown_sidewalks_never_make_a_street_narrow():
    width = lambda side, figure, low, high, confidence='medium': dict(part='sidewalk', side=side, state='existing', kind='surveyed', figure=figure, min_m=low, max_m=high, confidence=confidence, source='x')
    stretch = lambda i, name, *widths, on_foot=None: dict(id=i, street_name=name, on_foot=on_foot, length_m=200, line=[[23, 38], [23.001, 38]], widths=list(widths))
    [found] = N.rank([
        stretch('a', 'Wide', width('left', 'class', 2, None), width('right', 'none', 0, 0)),
        stretch('b', 'Narrow', width('left', 'class', None, 1)),
        stretch('c', 'Bare', width('left', 'none', 0, 0), width('right', 'none', 0, 0)),
        stretch('d', 'Unread'), stretch('e', None, width('left', 'class', None, 1)),
        stretch('f', 'Doubtful', width('left', 'class', None, 1, 'low')), stretch('g', 'Steps', width('left', 'class', None, 1), on_foot='steps'),
    ], None, lambda line: (38, 23))['lists']
    assert [(r['place'], r['street_name'], r['missing_m'], r['unread_m']) for r in found['streets']] == [(1, 'Narrow', 0, 200), (2, 'Wide', 200, 0)]
    assert (found['streets_ranked'], found['streets_only_missing']) == (2, 1)
