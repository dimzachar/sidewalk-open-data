"""What the open dataset says of the sidewalks beside their widths: what is in the way, the guide path and the condition. Read back from the towns' own columns, not through the script's functions."""
import csv, io, json, re, shutil, subprocess, sys, zipfile
from collections import Counter
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point
import build_open_data as B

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
    PLACES = [r for r in ROWS['chania'] if r['subject'] == 'in_the_way']; got = Counter((r['stretch_id'], r['side'], int(r['from_m']), int(r['to_m'])) for r in PLACES); want = Counter()
    for i, p in OWN['chania'].items():
        for side in ('left', 'right'):
            for at in re.findall(r'[\d-]+', p.get(f'survey_marks_{side}') or ''): a, _, b = at.partition('-'); want[i, side, int(a), int(b or a)] += 1
    assert got == want and sum(r['extent'] == 'place' for r in PLACES) == 3596
    lines = {s['id']: LineString(s['line']) for s in read(V1 / 'towns/chania.json')['stretches']}
    for r in PLACES:
        assert r['date'] == '2019' and r['subject'] == 'in_the_way' and (r['extent'] == 'place') == (r['from_m'] == r['to_m']) and r['finding'] != 'none', r
        assert lines[r['stretch_id']].distance(Point(float(r['lon']), float(r['lat']))) < 2e-6 and int(r['to_m']) <= float(r['length_m']) + 1, r

def test_chania_has_every_vehicle_on_a_sidewalk_and_each_count_once():
    rows = [r for r in ROWS['chania'] if r['subject'] == 'parked_on_sidewalk']; assert len(rows) + sum(r['subject'] == 'in_the_way' for r in ROWS['chania']) == len(ROWS['chania'])
    own = {(i, side): (str(n), p[f'survey_parked_block_{side}']) for i, p in OWN['chania'].items() for side in ('left', 'right') if (n := p[f'survey_parked_on_sidewalk_{side}'])}
    assert {(r['stretch_id'], r['side']): (r['vehicles'], int(r['count_id'].rsplit('-', 1)[1])) for r in rows} == own and len(rows) == len(own)
    once = {r['count_id']: int(r['vehicles']) for r in rows}; about = next(m for m in WITH['chania']['marks'] if m['subject'] == 'parked_on_sidewalk')
    assert (sum(once.values()), len(once)) == (about['vehicles'], about['counts']) == (150, 57) and sum(int(r['vehicles']) for r in rows) > 150      # why each count_id counts once
    for r in rows: assert (r['finding'], r['extent'], r['from_m'], r['to_m'], r['date'], r['source']) == ('vehicles', 'side', '', '', '2019', 'chania-parked'), r
    assert not any(r['vehicles'] or r['count_id'] for t, rs in ROWS.items() for r in rs if r['subject'] != 'parked_on_sidewalk')

def test_irakleio_has_every_rating_and_names_no_side_that_the_plan_does_not():
    word = {'good': 'good', 'worn': 'worn', 'good_obstacles': 'good_with_obstacles'}
    want = {(i, side): word[v] for i, p in OWN['irakleio'].items() for side in ('left', 'right', 'narrower', 'wider') if (v := p.get(f'survey_sidewalk_{side}_condition'))}
    assert {(r['stretch_id'], r['side']): r['finding'] for r in ROWS['irakleio']} == want and len(ROWS['irakleio']) == len(want) == 584
    for r in ROWS['irakleio']:
        assert (r['subject'], r['extent'], r['date'], r['source']) == ('condition', 'side', '2019-12', 'irakleio-marks')
        assert bool(r['side_faces']) == (r['side'] in ('left', 'right')), r

def test_orestiada_has_every_word_of_the_survey_that_is_on_a_side():
    want = {(i, side, k): v for i, p in OWN['orestiada'].items() for side in ('left', 'right') for k in ('condition', 'ramps', 'guide_path') if (v := p[f'survey_sidewalk_{side}_{k}'])}
    want |= {(i, side, 'in_the_way'): 'street_furniture' for i, p in OWN['orestiada'].items() for side in ('left', 'right') if p[f'survey_sidewalk_{side}_obstacles']}
    assert {(r['stretch_id'], r['side'], r['subject']): r['finding'] for r in ROWS['orestiada']} == want and len(ROWS['orestiada']) == len(want) > 800
    for r in ROWS['orestiada']: assert (r['extent'], r['date'], r['source']) == ('side', '', 'orestiada-marks'), r      # the plan does not state the day
    assert not any(r['subject'] == 'ramps' for t, rows in ROWS.items() if t != 'orestiada' for r in rows)

PLANS = {t: WITH[t]['marks'][0]['subject'] for t in ('acharnes', 'elefsina', 'chalkida', 'agioi-anargyroi-kamatero', 'elliniko-argyroupoli', 'chaidari', 'pyli', 'rafina', 'florina', 'kos') if t in WITH}

@pytest.mark.parametrize('town', PLANS)
def test_a_plan_s_second_map_is_there_in_the_plan_s_own_steps(town):
    """Each word stands for one step of one kind of plan, so that nobody adds up what the plans rate differently."""
    subject = PLANS[town]; column = {'condition': 'quality', 'in_the_way': 'obstacles'}[subject]
    want = {(i, side): v for i, p in OWN[town].items() for side in ('left', 'right') if (v := p.get(f'survey_sidewalk_{side}_{column}'))}; got = {(r['stretch_id'], r['side']): r['finding'] for r in ROWS[town]}
    assert set(got) == set(want) and len(got) == len(ROWS[town]) > 0 and {r['subject'] for r in ROWS[town]} == {subject} and {(r['extent'], r['source']) for r in ROWS[town]} == {('side', f'{town}-marks')}
    pairs = {(want[k], got[k]) for k in want}; assert len(pairs) == len({a for a, _ in pairs}) == len({b for _, b in pairs})
    kind = lambda w: 'both' if w.startswith('both_') else 'paving' if w.startswith('paving_') else 'plain'; ends = {'both': '_by_damage_and_obstacles', 'plain': '_quality'}
    for own, word in pairs if subject == 'condition' else (): assert word == own if kind(own) == 'paving' else word.endswith(ends[kind(own)]), (own, word)
    for own, word in pairs if subject == 'in_the_way' else (): assert (word in B.NOTHING) == (own in ('0', 'few')), (own, word)

def test_the_json_the_tables_and_the_index_say_the_same():
    for town, rows in ROWS.items():
        found, counted = Counter(), {}
        for s in read(V1 / f'towns/{town}.json')['stretches']:
            for side, on in s.get('marks', {}).items():
                assert on and set(on) <= {'in_the_way', 'places', 'guide_path', 'condition', 'ramps', 'parked_on_sidewalk'}, s['id']
                for x in on.get('places', [[k] for k in on.get('in_the_way', ())]): found[s['id'], side, 'in_the_way', x[0], *map(str, x[1:])] += 1
                if 'places' in on: assert set(on['in_the_way']) == {x[0] for x in on['places']}, s['id']
                if 'parked_on_sidewalk' in on: found[s['id'], side, 'parked_on_sidewalk', 'vehicles'] += 1; counted[s['id'], side] = on['parked_on_sidewalk']
                for k in ('guide_path', 'condition', 'ramps'): found.update([(s['id'], side, k, on[k])] if k in on else [])
        assert found == Counter((r['stretch_id'], r['side'], r['subject'], r['finding'], *([r['from_m']] if r['from_m'] else []), *([r['to_m']] if r['extent'] == 'length' else [])) for r in rows)
        assert counted == {(r['stretch_id'], r['side']): {'vehicles': int(r['vehicles']), 'count_id': r['count_id']} for r in rows if r['count_id']}
        for m in WITH[town]['marks']:
            own = [r for r in rows if r['subject'] == m['subject']]; sides = lambda rs: len({(r['stretch_id'], r['side']) for r in rs})
            assert (m['sides'], m['found_on_sides'], m['stretches']) == (sides(own), sides(r for r in own if r['finding'] not in B.NOTHING), len({r['stretch_id'] for r in own}))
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

def test_the_credit_of_a_plan_names_what_was_taken_from_its_second_map():
    """Nine credits said "Widths" alone beside a rating of the condition or the obstacles. Whoever copies the data copies this line."""
    word = {'quality': ('condition', 'κατάσταση'), 'obstacles': ('obstacles', 'εμπόδια')}; seen = 0
    for town in WITH:
        if not (words := word.get(read(ROOT / f'data/towns/{town}.json')['map'].get('state'))): continue
        seen += 1; about = INDEX['towns'][town]; assert all(w in about['credit'][lang].split(':')[0] and w in about['terms'][lang] for lang, w in zip(('en', 'el'), words)), town
    assert seen == 10
