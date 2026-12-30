"""The stretches that lie in the municipality next door, in the open dataset: named there, and out of a town's totals, so that who adds up a town from the download gets the figures of the site."""
import csv, io, json, re, zipfile
from pathlib import Path
import pytest
import build_compare, town_files

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
read = lambda f: json.loads(f.read_text(encoding='utf8'))
NEXT = read(ROOT / 'data/streets_next_town.json')
INDEX = read(SITE / 'data/v1/index.json')['towns']
WITH = [t for t, x in NEXT['towns'].items() if x.get('in')]
table = lambda town, kind: list(csv.DictReader(io.StringIO((SITE / f'data/v1/towns/{town}-{kind}.csv').read_text(encoding='utf-8-sig'))))
km = lambda rows: sum(float(r['length_m']) for r in rows) / 1000

@pytest.mark.parametrize('town', INDEX)
def test_the_right_municipality_stands_beside_every_stretch(town):
    lies = {i: NEXT['municipalities'][n] for n, ids in NEXT['towns'].get(town, {}).get('in', {}).items() for i in ids}
    rows = table(town, 'stretches'); assert set(lies) <= {r['id'] for r in rows}
    for r in rows: assert (r['lies_in'], r['lies_in_el']) == ((lies[r['id']]['en'], lies[r['id']]['el']) if r['id'] in lies else ('', '')), r['id']      # blank along the boundary too
    for kind in ('widths', 'marks'):
        if (SITE / f'data/v1/towns/{town}-{kind}.csv').exists():
            for r in table(town, kind): assert r['lies_in'] == (lies[r['stretch_id']]['en'] if r['stretch_id'] in lies else ''), r

@pytest.mark.parametrize('town', INDEX)
def test_the_index_gives_the_totals_with_and_without_them(town):
    t, rows = INDEX[town], table(town, 'stretches'); own = [r for r in rows if not r['lies_in']]
    assert (t['stretches'], t['length_km']) == (len(rows), pytest.approx(km(rows), abs=.06))
    if town not in WITH: assert len(own) == len(rows) and 'without_next_municipality' not in t and 'next_municipality' not in t; return
    w = t['without_next_municipality']
    assert (w['stretches'], w['length_km']) == (len(own), pytest.approx(km(own), abs=.06))
    assert w['known_km']['sidewalk_on_a_side'] == pytest.approx(km(r for r in own if {r['sidewalk_left'], r['sidewalk_right']} & {'known', 'none'}), abs=.06)
    assert {x['lies_in']: x['stretches'] for x in t['next_municipality']} == {NEXT['municipalities'][n]['en']: len(ids) for n, ids in NEXT['towns'][town]['in'].items()}

def test_a_town_added_up_from_the_download_gives_the_figures_of_the_site():
    page = (SITE / 'compare.html').read_text(encoding='utf8')
    for town in WITH:
        streets = [r for r in table(town, 'stretches') if not r['lies_in'] and not r['on_foot']]; ids = {r['id'] for r in streets}
        every = 2 * km(streets); known = km({(r['stretch_id'], r['side']): r for r in table(town, 'widths') if r['stretch_id'] in ids and (r['part'], r['state'], r['kind']) == ('sidewalk', 'existing', 'surveyed')}.values())
        m = build_compare.measure(town_files.inside(ROOT / 'data', read(SITE / f'data/v1/towns/{town}.json')['stretches']))
        assert (m['read'] / 1000, m['all'] / 1000) == (pytest.approx(known, abs=.05), pytest.approx(every, abs=.05)), town
        if town in ('athens', 'lykovrysi-pefki', 'rafina'): assert f"{m['read'] / 1000:.1f} of {m['all'] / 1000:.1f} km" in page, town      # the three of them that /compare gives with their length

def test_the_combined_file_names_them_too():
    with zipfile.ZipFile(SITE / 'data/v1/greece-street-widths.zip') as z:
        name = next(n for n in z.namelist() if n.endswith('stretches.csv')); rows = list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
        lines = ''.join(z.read(n).decode('utf8') for n in z.namelist() if n.endswith('.geojson') and '/lines/' in n)
    told = [r for r in rows if r['lies_in']]; assert len(told) == sum(len(ids) for t in WITH if t in {r['town'] for r in rows} for ids in NEXT['towns'][t]['in'].values()) > 0
    assert len(re.findall(r'"lies_in": ?"', lines)) == len(told)
