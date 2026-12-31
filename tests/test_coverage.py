"""The page that says which towns are here and why the others are not: every municipality once, and what it says about each is so."""
import html, json, re
from pathlib import Path
import pytest
import build_coverage as C, town_files
from test_inventory import STATUSES

ROOT = Path(__file__).parent.parent
PLACES, TOWNS, _ = C.load(ROOT / 'data', ROOT / '_site')
INVENTORY = [m for f in (ROOT / 'data/inventory').glob('*.json') for m in json.loads(f.read_text(encoding='utf8'))]
PAGE = (ROOT / '_site/coverage.html').read_text(encoding='utf8')
MAIN = {lang: re.search(rf'<main lang="{lang}".*?</main>', PAGE, re.S)[0] for lang in ('en', 'el')}

def test_every_municipality_and_every_town_is_there_once():
    assert sorted(n for m in PLACES for n in m['towns']) == sorted(TOWNS)
    assert {m['municipality'] for m in INVENTORY} <= {m['name']['en'] for m in PLACES}
    for lang, main in MAIN.items():
        assert main.count('data-find=') == len(PLACES) and '{' not in main and 'None' not in main
        for n in TOWNS: assert main.count(f'href="./#{n}"') == 1, n
        for m in PLACES:
            if m['reason']: assert main.count(f'>{html.escape(m["name"][lang])}</li>') == 1, m['name']

def test_a_municipality_is_missing_only_when_none_of_its_towns_is_on_the_map():
    where = {m['name']['en']: m for m in PLACES}
    for name, town in (('Pavlos Melas', 'stavroupoli'), ('Nikaia-Agios Ioannis Rentis', 'nikaia-rentis'), ('Rafina-Pikermi', 'rafina'), ('Argos-Mykines', 'argos'), ('Agios Nikolaos', 'elounda')):
        assert town in where[name]['towns'] and not where[name]['reason'], name
    assert where['Irakleio (Attica)']['towns'] == ['irakleio'] and where['Heraklion']['towns'] == ['heraklion']      # two municipalities with one Greek name
    assert where['Argostoli']['towns'] == ['argostoli'] and where['Argos-Mykines']['towns'] == ['argos']      # one name inside the other

def test_what_a_town_has_is_in_its_own_file():
    """Read again from the columns of the dataset, not through the open dataset."""
    columns = {'sidewalk': r'(survey|existing|outline|basemap)_(sidewalk|at_obstacles)_.*_m$', 'road': r'(survey|existing|outline|basemap|thesis_2009)_road_(class|width)(_min|_max)?_m$', 'street': r'(existing_plan_line|property_line)_.*_m$', 'planned': r'(city_plan|planned)_.*_m$'}
    for n, t in town_files.files(ROOT / 'data').items():
        rows = [f['properties'] for f in json.loads((ROOT / f"data/{t['map'].get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']]
        known = {k for p in rows if p['settlement'] == n for k, v in p.items() if v not in (None, '')}
        for kind, column in columns.items(): assert (kind in TOWNS[n]['has']) == any(re.match(column, k) for k in known), (n, kind)

def town(*has, **more): return {'name': {'en': 'X', 'el': 'Χ'}, 'coverage': {}, 'has': list(has), **more}

def test_a_new_town_leaves_the_missing_ones_by_itself():
    listed = [{'municipality': n, 'municipality_el': n, 'regional_unit': 'U', 'status': 'nothing found'} for n in ('Central Corfu and Diapontia Islands', 'Kea', 'Argostoli')]
    before = C.join(listed, {}); after = C.join(listed, {'corfu': town('planned'), 'argos': town('road'), 'korissia': town('sidewalk', municipality='Kea')})
    assert [m['reason'] for m in before] == ['nothing'] * 3
    assert [(m['towns'], m['reason']) for m in after] == [(['corfu'], None), (['korissia'], None), ([], 'nothing'), (['argos'], None)]
    with pytest.raises(AssertionError, match='not in data/inventory'): C.join(listed, {'x': town(municipality='Nowhere')})

def test_a_tag_or_an_estimate_is_not_a_width_the_map_has():
    w = lambda part, state, kind: {'part': part, 'state': state, 'kind': kind}
    assert C.has([{'widths': [w('road', 'existing', 'openstreetmap'), w('between_buildings', 'existing', 'estimated')]}]) == []
    assert C.has([{'widths': [w('street', 'planned', 'city_plan'), w('sidewalk_at_obstacles', 'existing', 'surveyed')]}]) == ['sidewalk', 'planned']
    assert C.has([{'widths': [w('sidewalk', 'planned', 'proposal')]}]) == ['planned']

def test_the_search_says_the_same_reason_as_the_page():
    file = json.loads((ROOT / '_site/missing-towns.json').read_text(encoding='utf8')); gone = {town_files.municipality_id(m['name']['en']): m for m in PLACES if m['reason']}
    assert file['reason'] == {n: m['reason'] for n, m in gone.items()} and set(file['names']) == {n for n, m in gone.items() if not m['exact']}
    for main in MAIN.values():
        on_page = {n: group for group, rows in re.findall(r'<section data-group="(\w+)">(.*?)</section>', main, re.S) for n in re.findall(r'data-id="([^"]+)"', rows)}
        assert on_page == file['reason']
    of = file['more']['of']; exact = {n for n, m in gone.items() if m['exact']}; assert exact and exact <= set(of)
    for n in set(of) & set(gone): assert of[n][1:] == [file['why'][gone[n]['reason']]], n      # the municipalities that count by their whole name, and the towns of all
    assert all(len(set(file['why'][r])) == 2 and all(file['why'][r]) for r in file['reason'].values())

def test_every_municipality_of_greece_is_on_the_page_with_the_state_of_its_row():
    """Row by row from data/inventory/, in both languages: the heading it stands under and its text."""
    TEXTS = json.loads((ROOT / 'site/text/coverage.json').read_text(encoding='utf8')); assert len(PLACES) == 332
    group = {'ready': 'found', 'to be decided': 'found', 'planned only': 'plan', 'to open': 'closed', 'unreachable': 'closed', 'picture': 'picture', 'summary only': 'totals', 'nothing found': 'nothing', 'official data found, reuse not allowed': 'terms'}
    here = {m['name']['en'] for m in PLACES if m['towns']}
    for lang, main in MAIN.items():
        for m in INVENTORY:
            if m['municipality'] in here: continue
            name = m['municipality'] if lang == 'en' else m['municipality_el']; want = group[m['status']]
            section = re.search(rf'<section data-group="{want}">.*?</section>', main, re.S)[0]
            assert f'>{html.escape(name)}</li>' in section and html.escape(TEXTS[f'coverage.{want}.text'][lang]) in section, name

def test_every_status_has_one_plain_reason_and_working_notes_stay_off_the_page():
    assert sorted(s for r in C.REASONS.values() for s in r) == sorted(STATUSES)
    for m in INVENTORY:
        for text in [s[k] for s in m['sources'] for k in ('url', 'note', 'terms')] + m['looked_at']:
            if len(text or '') > 20: assert html.escape(text) not in PAGE, text

def test_every_text_of_the_page_is_used():
    script = (ROOT / 'scripts/build_coverage.py').read_text(encoding='utf8')
    for k in json.loads((ROOT / 'site/text/coverage.json').read_text(encoding='utf8')):
        name = k.removeprefix('coverage.').removesuffix('.text').removesuffix('.short').removeprefix('has.')
        assert name == 'link' or f"'{name}'" in script or f'"{name}"' in script, k

@pytest.mark.parametrize('locale, width, asked', [('en-GB', 1280, 'kavala'), ('el-GR', 390, 'καβαλα')])
def test_a_visitor_finds_out_why_a_town_is_missing(visit, locale, width, asked):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="coverage.link"]'); page.wait_for_url('**/coverage'); main = page.locator('main:visible')
    assert main.count() == 1 and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    box = main.locator('input'); box.fill(asked)
    assert main.locator('[data-find]:visible').count() == 1 and main.locator('section:visible').get_attribute('data-group') == next(m['reason'] for m in PLACES if m['name']['en'] == 'Kavala')
    box.fill('zzz'); assert main.locator('section:visible').count() == 0 and main.locator('.none').inner_text()
    box.fill('Λαμια'); assert not main.locator('.none').inner_text()
    main.locator('a[href="./#lamia"]').click(); page.wait_for_function("document.querySelector('#town').value.match(/Lamia|Λαμία/)")
    assert page.problems == []
