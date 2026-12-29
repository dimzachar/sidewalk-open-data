"""What the open dataset says of the sidewalks beside their widths: what is in the way, the guide path and the condition. Read back from the towns' own columns, not through the script's functions."""
import csv, io, json, re, shutil, subprocess, sys, zipfile
from collections import Counter
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point

ROOT = Path(__file__).parent.parent
V1 = ROOT / '_site/data/v1'
read = lambda f: json.loads(Path(f).read_text(encoding='utf8'))
table = lambda text: list(csv.DictReader(io.StringIO(text.removeprefix('\ufeff'), newline='')))
INDEX, TEXT = read(V1 / 'index.json'), read(ROOT / 'site/text/open.json')
WITH = {t: x for t, x in INDEX['towns'].items() if 'marks' in x}
ROWS = {t: table((V1 / x['files']['marks_csv']).read_text(encoding='utf8')) for t, x in WITH.items()}
OWN = {t: {f['properties']['id']: f['properties'] for f in read(ROOT / f'data/{t}.geojson')['features']} for t in WITH}

def test_only_towns_that_may_be_passed_on_have_them():
    """Dafni-Ymittos's terms bar copying."""
    assert {'athens', 'chania', 'irakleio'} <= set(WITH) and 'dafni-ymittos' not in WITH
    for town, about in INDEX['towns'].items():
        if town in WITH: continue
        assert 'marks_csv' not in about['files'] and not (V1 / f'towns/{town}-marks.csv').exists()
        assert not any('marks' in s for s in read(V1 / f'towns/{town}.json')['stretches']), town

def test_athens_has_every_mark_of_the_survey_once():
    got = Counter((r['stretch_id'], r['side'], r['subject']) for r in ROWS['athens']); want = Counter()
    for i, p in OWN['athens'].items():
        for side in ('left', 'right'):
            for subject, column in (('in_the_way', f'survey_obstacles_{side}'), ('guide_path', f'survey_guide_path_{side}'), ('condition', f'survey_sidewalk_{side}_condition')):
                if p.get(column): want[i, side, subject] = len(p[column].split(';'))
    assert got == want
    for r in ROWS['athens']:      # nobody recorded where along the side, so nothing here may look as if somebody had
        assert (r['extent'], r['from_m'], r['to_m'], r['date'], r['source']) == ('side', '', '', '2022', 'athens-marks')
    clear = {(r['stretch_id'], r['side']) for r in ROWS['athens'] if (r['subject'], r['finding']) == ('in_the_way', 'none')}
    assert clear == {(i, side) for i, p in OWN['athens'].items() for side in ('left', 'right') if p.get(f'survey_obstacles_{side}') == 'none'}
    for word, column in (('poles', 'poles'), ('level_differences', 'levels'), ('cafe_tables', 'tables')):
        assert sum(r['finding'] == word for r in ROWS['athens']) == sum(column in (p.get(f'survey_obstacles_{side}') or '').split(';') for p in OWN['athens'].values() for side in ('left', 'right')) > 0
    assert Counter(r['finding'] for r in ROWS['athens'] if r['subject'] == 'guide_path') == Counter(v for p in OWN['athens'].values() for side in ('left', 'right') if (v := p.get(f'survey_guide_path_{side}')))

def test_chania_has_every_place_where_the_plan_marks_it():
    got = Counter((r['stretch_id'], r['side'], int(r['from_m']), int(r['to_m'])) for r in ROWS['chania']); want = Counter()
    for i, p in OWN['chania'].items():
        for side in ('left', 'right'):
            for at in re.findall(r'[\d-]+', p.get(f'survey_marks_{side}') or ''): a, _, b = at.partition('-'); want[i, side, int(a), int(b or a)] += 1
    assert got == want and sum(r['extent'] == 'place' for r in ROWS['chania']) == 3596
    lines = {s['id']: LineString(s['line']) for s in read(V1 / 'towns/chania.json')['stretches']}
    for r in ROWS['chania']:
        assert r['date'] == '2019' and r['subject'] == 'in_the_way' and (r['extent'] == 'place') == (r['from_m'] == r['to_m']) and r['finding'] != 'none', r
        assert lines[r['stretch_id']].distance(Point(float(r['lon']), float(r['lat']))) < 2e-6 and int(r['to_m']) <= float(r['length_m']) + 1, r

def test_irakleio_has_every_rating_and_names_no_side_that_the_plan_does_not():
    word = {'good': 'good', 'worn': 'worn', 'good_obstacles': 'good_with_obstacles'}
    want = {(i, side): word[v] for i, p in OWN['irakleio'].items() for side in ('left', 'right', 'narrower', 'wider') if (v := p.get(f'survey_sidewalk_{side}_condition'))}
    assert {(r['stretch_id'], r['side']): r['finding'] for r in ROWS['irakleio']} == want and len(ROWS['irakleio']) == len(want) == 584
    for r in ROWS['irakleio']:
        assert (r['subject'], r['extent'], r['date'], r['source']) == ('condition', 'side', '2019-12', 'irakleio-marks')
        assert bool(r['side_faces']) == (r['side'] in ('left', 'right')), r

def test_the_json_the_tables_and_the_index_say_the_same():
    for town, rows in ROWS.items():
        found = Counter()
        for s in read(V1 / f'towns/{town}.json')['stretches']:
            for side, on in s.get('marks', {}).items():
                assert on and set(on) <= {'in_the_way', 'places', 'guide_path', 'condition'}, s['id']
                for x in on.get('places', [[k] for k in on.get('in_the_way', ())]): found[s['id'], side, 'in_the_way', x[0], *map(str, x[1:])] += 1
                if 'places' in on: assert set(on['in_the_way']) == {x[0] for x in on['places']}, s['id']
                for k in ('guide_path', 'condition'): found.update([(s['id'], side, k, on[k])] if k in on else [])
        assert found == Counter((r['stretch_id'], r['side'], r['subject'], r['finding'], *([r['from_m']] if r['from_m'] else []), *([r['to_m']] if r['extent'] == 'length' else [])) for r in rows)
        for m in WITH[town]['marks']:
            own = [r for r in rows if r['subject'] == m['subject']]; sides = lambda rs: len({(r['stretch_id'], r['side']) for r in rs})
            assert (m['sides'], m['found_on_sides'], m['stretches']) == (sides(own), sides(r for r in own if r['finding'] != 'none'), len({r['stretch_id'] for r in own}))
            assert {r['date'] or None for r in own} == {m['date']} and {r['source'] for r in own} == {m['source']} and {r['extent'] for r in own} == set(m['extents'])
    with zipfile.ZipFile(V1 / 'greece-street-widths.zip') as z: assert table(z.read('greece-street-widths/marks.csv').decode('utf8')) == [r for t, rows in ROWS.items() if WITH[t]['in_combined_file'] for r in rows]

def test_every_word_is_explained():
    for column in ('subject', 'finding', 'extent'):
        assert {f'open.value.{column}.{r[column]}' for rows in ROWS.values() for r in rows} == {k for k in TEXT if k.startswith(f'open.value.{column}.')}
        assert INDEX['fields']['values'][column]

@pytest.mark.parametrize('town, column', [('lamia', 'survey_sidewalk_left_condition'), ('irakleio', 'survey_obstacles_left')])
def test_new_marks_cannot_slip_in_without_a_word_on_their_terms(tmp_path, town, column):
    shutil.copytree(ROOT / 'data', tmp_path / 'data'); file = tmp_path / f'data/{town}.geojson'
    rows = read(file); rows['features'][0]['properties'][column] = 'good'; file.write_text(json.dumps(rows), encoding='utf8')
    r = subprocess.run([sys.executable, ROOT / 'scripts/build_open_data.py', tmp_path / 'data', ROOT / 'site', tmp_path / 'out'], capture_output=True, text=True)
    assert r.returncode and re.search(f'{town} has marks on .*marks_left_out', r.stderr), r.stderr
