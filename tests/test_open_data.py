"""The open dataset for other people's programs: every town in it, nothing lost, nothing made up, and no kind passed off as another."""
import csv, io, json, re, shutil, subprocess, sys, urllib.error, zipfile
import town_files
from collections import Counter
from pathlib import Path
import pytest
from test_text import same

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_open_data as B

V1 = ROOT / '_site/data/v1'
read = lambda f: json.loads(Path(f).read_text(encoding='utf8'))
INDEX, TOWNS, ABOUT, TEXT = read(V1 / 'index.json'), town_files.towns(ROOT / 'data'), town_files.open_data(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
STRETCHES = {t: read(V1 / f'towns/{t}.json')['stretches'] for t in INDEX['towns']}
ALL = [s for S in STRETCHES.values() for s in S]
table = lambda text: list(csv.DictReader(io.StringIO(text.removeprefix('\ufeff'), newline='')))

def rows_of(town):
    return {f['properties']['id']: f['properties'] for f in read(ROOT / f"data/{TOWNS[town].get('file', 'segments')}.geojson")['features'] if f['properties']['settlement'] == town}

def test_every_town_on_the_map_is_in_it_whole():
    assert set(INDEX['towns']) == set(TOWNS)
    for town, S in STRETCHES.items():
        assert {s['id'] for s in S} == set(rows_of(town)) and len(S) == INDEX['towns'][town]['stretches'] > 0
        assert {s['town'] for s in S} == {town}

def test_every_width_is_there_once_with_the_figure_of_the_town_file():
    """Read back from the town's own columns, not through the script's functions."""
    for town, S in STRETCHES.items():
        own = rows_of(town)
        for s in S:
            p, want = own[s['id']], Counter()
            for k, v in p.items():
                if v is None or not k.endswith('_m') or k in B.LEFT_OUT or k.endswith('_max_m'): continue
                high = p[k.replace('_min_m', '_max_m')]
                if isinstance(v, str):
                    n = [float(x) for x in re.findall(r'[\d.]+', v)]
                    v, high = (0, 0) if v == 'none' else (None, n[0]) if v[0] in '<≤' else (n[0], None) if v[0] in '>≥' else n
                want[v, high, 'left' if 'left' in k else 'right' if 'right' in k else None, 'planned' if 'plan' in k and not k.startswith('existing') else 'existing'] += 1
            assert Counter((w['min_m'], w['max_m'], w['side'], w['state']) for w in s['widths']) == want, s['id']

def test_unknown_none_and_planned_are_kept_apart():
    for s in ALL:
        for w in s['widths']:
            assert (w['state'] == 'planned') == (w['kind'] in ('city_plan', 'proposal')), s['id']
            assert (w['figure'] == 'none') == (w['part'] == 'sidewalk' and w['min_m'] == w['max_m'] == 0), s['id']
            assert (w['min_m'], w['max_m']) != (None, None) and (None in (w['min_m'], w['max_m']) or w['min_m'] <= w['max_m']), s['id']
            assert w['figure'] == 'class' or None not in (w['min_m'], w['max_m']), s['id']
            assert (w['as_published'] is not None) == (w['figure'] == 'class' or w['as_published'] == 'none'), s['id']
        for side in B.SIDES:
            figures = {w['figure'] for w in s['widths'] if (w['part'], w['side'], w['state']) == ('sidewalk', side, 'existing')}
            assert s[f'sidewalk_{side}'] == ('known' if figures - {'none'} else 'none' if figures else 'not applicable' if s['on_foot'] else 'unknown'), s['id']
        firm = [w for w in s['widths'] if (w['part'], w['state']) == ('road', 'existing') and w['kind'] != 'openstreetmap']
        assert s['road'] == ('known' if firm else 'unknown') and s['planned'] == ('known' if any(w['state'] == 'planned' for w in s['widths']) else 'unknown'), s['id']

def test_every_width_names_a_source_that_can_be_followed():
    assert {w['source'] for s in ALL for w in s['widths']} | {m['source'] for t in INDEX['towns'].values() for k in ('marks', 'features') for m in t.get(k, ())} == set(INDEX['sources'])
    for name, s in INDEX['sources'].items():
        assert s['url'].startswith('https://'), name
        same(s['title'], s['title_el'], name); same(s['method']['en'], s['method']['el'], name)

def test_each_town_states_its_own_terms():
    for town, t in ABOUT['towns'].items():
        for k in ('coverage', 'terms', 'credit'): same(t[k]['en'], t[k]['el'], (town, k))
        assert {t['commercial_use'], t['changes_allowed']} <= {'yes', 'no', 'not stated'}
        assert t['licence'] or 'yes' != t['commercial_use'], f'{town}: no licence is named, so nothing says that commercial use is allowed'
        # a town whose terms rule out some use must not sit in a table that looks open to every use
        assert not (t['in_combined_file'] and 'no' in (t['commercial_use'], t['changes_allowed'])), town
    assert not ABOUT['towns']['lamia']['in_combined_file'] and not any(s['street_name'] for s in STRETCHES['lamia'])

def test_the_download_has_the_same_rows_and_keeps_restricted_towns_apart():
    with zipfile.ZipFile(V1 / 'greece-street-widths.zip') as z:
        files = {n.removeprefix('greece-street-widths/'): z.read(n).decode('utf8') for n in z.namelist()}
    apart = {t for t, about in INDEX['towns'].items() if not about['in_combined_file']}
    assert 'lamia' in apart and {'README.md', 'README.el.md'} <= set(files)
    for folder, towns in [('', set(TOWNS) - apart), *((f'non-commercial-only/{t}/', {t}) for t in apart)]:
        stretches, widths = table(files[f'{folder}stretches.csv']), table(files[f'{folder}widths.csv'])
        assert Counter(r['town'] for r in stretches) == {t: len(STRETCHES[t]) for t in towns}
        assert Counter(r['town'] for r in widths) == {t: n for t in towns if (n := sum(len(s['widths']) for s in STRETCHES[t]))}
        assert {r['stretch_id'] for r in widths} <= {r['id'] for r in stretches}
    assert all('non-commercial' in files[f'non-commercial-only/{t}/TERMS.txt'].lower() for t in apart)

def test_map_squares_and_street_names_lead_to_every_stretch():
    squares = set(read(V1 / 'tiles/16/index.json')['tiles'])
    packs = {f.stem: read(f) for f in (ROOT / '_site/squares').glob('*-*.json')}; whole = {s['id']: s for s in ALL}; found = {}
    assert read(ROOT / '_site/squares/index.json') == sorted(packs)
    assert sorted(squares) == sorted(q for p in packs.values() for q in p['tiles'])      # each in one file
    for name, p in packs.items():
        z, a, b = map(int, name.split('-')); assert z == 16 or (ROOT / f'_site/squares/{name}.json').stat().st_size <= B.PACK, name
        assert len({s['id'] for s in p['stretches']}) == len(p['stretches']) and all(s == whole[s['id']] for s in p['stretches']), name
        assert len((ROOT / f'_site/squares/{name}.json').read_text(encoding='utf8').split('\n')) == len(p['stretches']) + 2, name      # the Worker reads it by its lines
        for q, inside in p['tiles'].items():
            x, y = map(int, q.split('/')); assert (x >> 16 - z, y >> 16 - z) == (a, b), (name, q)
            for i in inside: found.setdefault(p['stretches'][i]['id'], set()).add(q)
    for s in ALL:
        assert found[s['id']] == {f'{x}/{y}' for x, y in B.tiles(s['line'])} >= {f'{x}/{y}' for x, y in B.tiles([list(B.middle(s['line']))[::-1]])}, s['id']
    for town in TOWNS:
        for name, e in read(V1 / f'streets/{town}.json').items(): assert set(e['tiles']) == set().union(*(found[i] for i in e['ids'])), name

def test_a_line_is_found_in_every_square_it_crosses():
    n = 2 ** 16
    assert B.tiles([[(40000.5) / n * 360 - 180, 38], [(40003.5) / n * 360 - 180, 38]]) == {(x, B.tiles([[24, 38]]).pop()[1]) for x in range(40000, 40004)}

def test_v1_keeps_its_columns():
    """Other people's programs read these. Adding one is fine: add it here. Removing or renaming one needs /data/v2/."""
    assert B.STRETCH_TABLE == 'town id street_name road_class on_foot length_m left_faces right_faces sidewalk_left sidewalk_right road planned lat lon lies_in lies_in_el'.split()
    assert B.WIDTH_TABLE == 'town stretch_id street_name length_m part side side_faces state kind figure min_m max_m as_published date confidence source note note_el lat lon lies_in'.split()
    assert B.MARK_TABLE == INDEX['fields']['mark'] == 'town stretch_id street_name length_m side side_faces subject finding extent from_m to_m date source lat lon vehicles count_id lies_in'.split()
    assert B.FEATURE_TABLE == INDEX['fields']['feature'] == 'town feature_id feature streets stretch_ids setting ramps markings condition turning_space rating kerb step_count handrail step_ramp name date source source_id lat lon'.split()
    assert B.PLAN_TABLE == INDEX['fields']['accessibility_plan'] == 'town plan_state known known_el source_kind source_read url seen'.split()
    assert B.FINDING_TABLE == INDEX['fields']['finding'] == 'town statement statement_el counts counts_el plan plan_el page published published_from url'.split()
    some = {'marks', 'lies_in', 'lies_in_el'}      # only on the stretches that have them
    assert all(set(INDEX['fields']['stretch']) - some == set(s) - some for s in ALL) and some <= set(INDEX['fields']['stretch']) and all(set(w) - {'note', 'note_el'} == set(B.WIDTH) for s in ALL for w in s['widths'])

def test_every_column_and_word_is_explained_in_both_languages():
    assert {f'open.field.{c}' for c in B.STRETCH_TABLE + B.WIDTH_TABLE + B.MARK_TABLE + B.FEATURE_TABLE + B.FINDING_TABLE + B.PLAN_TABLE + ['marks']} == {k for k in TEXT if k.startswith('open.field.')}
    used = {(k, w[k]) for s in ALL for w in s['widths'] for k in ('part', 'kind', 'figure')} | {('known', s[k]) for s in ALL for k in ('sidewalk_left', 'sidewalk_right', 'road', 'planned')}
    assert not {f'open.value.{k}.{v}' for k, v in used} - set(TEXT)
    script = (ROOT / 'scripts/build_open_data.py').read_text(encoding='utf8')
    for k in TEXT:
        part = k.removeprefix('open.')
        if part != k and not part.startswith(('field.', 'value.', 'rule.', 'answer.', 'api.', 'subject.', 'things.', 'sheet.')): assert part in script, f'{k} is not used'

def test_files_are_small_enough_for_cloudflare():
    files = [f for f in (ROOT / '_site').rglob('*') if f.is_file()]
    assert len(files) < 15000 and max(f.stat().st_size for f in files) <= B.LARGEST

@pytest.mark.parametrize('change, says', [('town', 'lamia.json has no "open_data"'), ('column', 'does not know: new_width_m'), ('source', "its source|source, 'survey'")])
def test_a_new_town_or_column_cannot_slip_in_unexplained(tmp_path, change, says):
    shutil.copytree(ROOT / 'data', tmp_path / 'data')
    about, lamia = read(tmp_path / 'data/towns/lamia.json'), read(tmp_path / 'data/lamia.geojson')
    if change == 'town': del about['open_data']
    if change == 'source': about['open_data']['town']['sources'] = {}
    if change == 'column': lamia['features'][0]['properties']['new_width_m'] = 2
    (tmp_path / 'data/towns/lamia.json').write_text(json.dumps(about), encoding='utf8'); (tmp_path / 'data/lamia.geojson').write_text(json.dumps(lamia), encoding='utf8')
    r = subprocess.run([sys.executable, ROOT / 'scripts/build_open_data.py', tmp_path / 'data', ROOT / 'site', tmp_path / 'out'], capture_output=True, text=True)
    assert r.returncode and re.search(says, r.stderr), r.stderr

def test_other_sites_may_read_it(site):
    r = site.get('data/v1/index.json')
    assert r.headers['Access-Control-Allow-Origin'] == '*' and json.load(r)['version'] == 'v1'

def test_a_map_square_keeps_the_address_it_had(site):
    """Other people's programs ask for it. The Worker takes it out of a file with several squares, and must not start for the rest of the dataset."""
    town = STRETCHES['athens']; q = '/'.join(map(str, min(B.tiles(town[0]['line'])))); r = site.get(f'data/v1/tiles/16/{q}.json')
    assert r.headers['Access-Control-Allow-Origin'] == '*' and r.headers['Content-Type'].startswith('application/json')
    order = {s['id']: i for i, s in enumerate(ALL)}
    want = sorted((s for s in ALL if tuple(map(int, q.split('/'))) in B.tiles(s['line'])), key=lambda s: order[s['id']])
    assert r.read().decode('utf8') == B.rows('stretches', want)
    for wrong in ('data/v1/tiles/16/1/1.json', 'data/v1/tiles/16/x/y.json', 'data/v1/tiles/15/1/1.json'):
        with pytest.raises(urllib.error.HTTPError, match='404'): site.get(wrong)

@pytest.mark.parametrize('locale, title, width', [('en-GB', 'open dataset', 1280), ('el-GR', 'ανοικτά δεδομένα', 390)])
def test_the_page_describes_it_in_the_readers_language(visit, locale, title, width):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-sources > summary'); page.click('a[data-t="take.tables"]'); page.locator('#lang').wait_for()      # shown once the page has chosen the language
    assert title in page.locator('main:visible h1').inner_text() and page.locator('main:visible').count() == 1
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for url in set(page.eval_on_selector_all('main a[download]', 'a => a.map(x => x.href)')): assert page.request.head(url).ok, url
    page.click('#lang')
    assert title not in page.locator('main:visible h1').inner_text()
    page.click('main:visible a[href="./"]'); page.wait_for_selector('#ttl')
    assert page.problems == []

def test_what_only_the_map_shows_is_named_and_stays_out():
    """Somebody who asks for the condition of the sidewalks in Acharnes must not hear that nobody recorded it."""
    only = {t: {x['subject'] for x in about['only_on_the_map']} for t, about in INDEX['towns'].items() if 'only_on_the_map' in about}
    assert {'condition'} <= only['acharnes'] and {'in_the_way'} <= only['kos'] and {'visits'} <= only['chalandri'] and {'own_check'} <= only['athens'] and {'proposed_works'} <= only['irakleio'] & only['xanthi']
    assert only['dafni-ymittos'] >= {'condition', 'trees', 'illegal_parking', 'guide_path', 'beside'} and 'orestiada' not in only      # all of Orestiada's marks are in the dataset
    for town, subjects in only.items(): assert not subjects & {m['subject'] for m in INDEX['towns'][town].get('marks', [])}, town
    page = (ROOT / '_site/data.html').read_text(encoding='utf8'); assert page.count(TEXT['open.town.only_map']['en']) == len(only)
