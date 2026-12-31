"""The ramps, crossings, steps, kerbs and guide paths in the open dataset, read back from the towns' own files."""
import csv, io, json, re, shutil, subprocess, sys, zipfile
from collections import Counter
from pathlib import Path
import pytest
from shapely.geometry import Point, shape

ROOT = Path(__file__).parent.parent
V1 = ROOT / '_site/data/v1'
read = lambda f: json.loads(Path(f).read_text(encoding='utf8'))
table = lambda text: list(csv.DictReader(io.StringIO(text.removeprefix('\ufeff'), newline='')))
INDEX, TEXT = read(V1 / 'index.json'), read(ROOT / 'site/text/open.json')
WITH = {t: x for t, x in INDEX['towns'].items() if 'features' in x}
ROWS = {t: table((V1 / x['files']['features_csv']).read_text(encoding='utf8')) for t, x in WITH.items()}
OWN = {x['properties']['id']: x for f in ('access', 'athens-access', 'chania-access', 'chania-crossings', 'corinth-marks') for x in read(ROOT / f'data/{f}.geojson')['features']}
BLANK = lambda v: '' if v is None else str(v)

def test_every_one_is_there_once_as_the_source_has_it():
    rows = [r for R in ROWS.values() for r in R]; streets = {t: {s['id']: s['street_name'] for s in read(V1 / f'towns/{t}.json')['stretches']} for t in WITH}
    assert Counter(r['feature_id'] for r in rows) == Counter(list(OWN)) and len(rows) == 24678
    for r in rows:
        p = OWN[r['feature_id']]['properties']; same = {'pedestrian_street': 'level_or_pedestrian_street', 'unmarked': 'none'}
        assert (r['town'], r['feature'], r['date'], r['source_id'], r['name']) == (p['settlement'], p['kind'], BLANK(p['date']), BLANK(p.get('source_id')), BLANK(p.get('name'))), r
        assert r['setting'] == same.get(p.get('place'), BLANK(p.get('place'))) and r['markings'] == same.get(p.get('markings'), BLANK(p.get('markings'))) and r['step_ramp'] == BLANK(p.get('ramp')), r
        for k in ('ramps', 'condition', 'turning_space', 'rating', 'kerb', 'step_count', 'handrail'): assert r[k] == BLANK(p.get(k)), r
        assert [i for i in r['stretch_ids'].split('; ') if i] == p['stretches'] and set(filter(None, r['streets'].split('; '))) == {streets[r['town']][i] for i in p['stretches']} - {None}, r
        assert shape(OWN[r['feature_id']]['geometry']).distance(Point(float(r['lon']), float(r['lat']))) < 2e-6, r

def test_each_says_which_source_and_the_index_counts_them():
    assert {t: {x['feature']: x['source'] for x in t_['features']} for t, t_ in WITH.items()} == {
        'athens': {'crossing': 'athens-access', 'ramp': 'athens-access'}, 'chania': {'crossing': 'chania-crossings', 'ramp': 'chania-ramps'}, 'elounda': {'steps': 'openstreetmap-access'}, 'corinth': {'ramp': 'corinth-marks', 'guide_path': 'corinth-marks'},
        'agios-nikolaos': {'crossing': 'openstreetmap-access', 'kerb': 'openstreetmap-access', 'steps': 'openstreetmap-access', 'guide_path': 'agios-nikolaos-guide-path'}}
    for t, x in WITH.items():
        for f in x['features']:
            own = [r for r in ROWS[t] if r['feature'] == f['feature']]; dates = sorted({r['date'] for r in own} - {''}) or [None]
            assert (f['count'], f['date_from'], f['date_to'], {f['source']}) == (len(own), dates[0], dates[-1], {r['source'] for r in own})
    assert {OWN[r['feature_id']]['properties']['source'] == 'osm' for R in ROWS.values() for r in R if r['source'] == 'openstreetmap-access'} == {True}
    assert all('ODbL' in INDEX['sources']['openstreetmap-access']['method'][l] for l in ('en', 'el')) and 'CC BY 4.0' in INDEX['sources']['chania-ramps']['method']['en']

def test_a_crossing_in_chania_has_a_ramp_where_the_same_plan_draws_one():
    to_m = lambda x: shape({**x['geometry'], 'coordinates': [[a * 90600, b * 110950] for a, b in x['geometry']['coordinates']]})
    ramps = [to_m(x) for x in OWN.values() if x['properties']['id'].startswith('cha-r')]; found = Counter()
    for r in (r for r in ROWS['chania'] if r['feature'] == 'crossing'):
        line = to_m(OWN[r['feature_id']]); ends = [min(g.distance(Point(p)) for g in ramps) for p in (line.coords[0], line.coords[-1])]
        found[r['ramps']] += 1; assert r['ramps'] == ('none', 'one_end', 'both_ends')[sum(d <= 6 for d in ends)], (r['feature_id'], ends)
    assert found == {'both_ends': 78, 'one_end': 41, 'none': 57}

def test_the_squares_the_lines_and_the_download_hold_the_same():
    in_squares = {}
    names = read(V1 / 'features/16/index.json')['tiles']; assert set(names) == {'/'.join(f.with_suffix('').parts[-2:]) for f in (V1 / 'features/16').glob('*/*.json')}
    for n in names:
        for x in read(V1 / f'features/16/{n}.json')['features']: assert x['feature_id'] not in in_squares; in_squares[x['feature_id']] = x
    for t, x in WITH.items():
        lines = read(V1 / x['files']['features'])['features']; assert [f['properties']['feature_id'] for f in lines] == [r['feature_id'] for r in ROWS[t]]
        for f in lines: assert f['properties'] == in_squares[f['properties']['feature_id']] and f['geometry'] == OWN[f['properties']['feature_id']]['geometry']
    assert len(in_squares) == len(OWN)
    with zipfile.ZipFile(V1 / 'greece-street-widths.zip') as z: assert table(z.read('greece-street-widths/features.csv').decode('utf8')) == [r for t, R in ROWS.items() if WITH[t]['in_combined_file'] for r in R]

def test_every_word_is_explained():
    for c in ('feature', 'setting', 'ramps', 'markings', 'condition', 'rating', 'kerb'):
        assert {f'open.value.{c}.{r[c]}' for R in ROWS.values() for r in R if r[c]} == {k for k in TEXT if k.startswith(f'open.value.{c}.')}

@pytest.mark.parametrize('key, value, says', [('kind', 'lift', 'Name the source of each kind'), ('rating', 'splendid', 'has no text')])
def test_a_new_kind_or_word_cannot_slip_in_unexplained(tmp_path, key, value, says):
    shutil.copytree(ROOT / 'data', tmp_path / 'data'); file = tmp_path / 'data/chania-access.geojson'
    d = read(file); d['features'][0]['properties'][key] = value; file.write_text(json.dumps(d), encoding='utf8')
    r = subprocess.run([sys.executable, ROOT / 'scripts/build_open_data.py', tmp_path / 'data', ROOT / 'site', tmp_path / 'out'], capture_output=True, text=True)
    assert r.returncode and re.search(says, r.stderr), r.stderr
