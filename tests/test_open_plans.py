"""How far each municipality's accessibility plan is, in the open dataset: every town, each with a source that a reader can open or with words that say that nothing was found, never that there is nothing."""
import csv, html, io, json, re, zipfile
from pathlib import Path
import pytest
import town_files

ROOT = Path(__file__).parent.parent
V1 = ROOT / '_site/data/v1'
INDEX = json.loads((V1 / 'index.json').read_text(encoding='utf8'))
RAW, TOWNS = (V1 / 'accessibility-plans.csv').read_bytes(), town_files.files(ROOT / 'data')
ROWS = {r['town']: r for r in csv.DictReader(io.StringIO(RAW.decode('utf-8-sig'), newline=''))}
NO_SOURCE = {'nothing_found', 'unconfirmed'}
# what the sentence must say for each state, so that a corrected sentence cannot leave its old state behind
SAYS = {'approved': r'approved the accessibility plan', 'drafted': r'complete|presented|published|is dated|approval of the accessibility plan was on the agenda|took delivery of its accessibility plan', 'consultation': r'public consultation|asked residents',
        'preparation': r'tender|offers|drawing up|start of|receives|extended the contract', 'funding': r'Green Fund'}

def test_every_town_has_one_row_and_the_index_says_the_same():
    assert set(ROWS) == set(TOWNS) == set(INDEX['towns']) and all(list(r) == INDEX['fields']['accessibility_plan'] for r in ROWS.values())
    for town, r in ROWS.items():
        x = INDEX['towns'][town]['accessibility_plan']
        assert r == {'town': town, 'plan_state': x['state'], 'known': x['known']['en'], 'known_el': x['known']['el'], **{k: x[k] or '' for k in ('source_kind', 'source_read', 'url', 'seen')}}
    with zipfile.ZipFile(V1 / 'greece-street-widths.zip') as z: assert z.read('greece-street-widths/accessibility-plans.csv') == RAW

def test_the_state_fits_the_sentence_and_its_source():
    for town, r in ROWS.items():
        assert re.fullmatch(r'20\d\d-\d\d-\d\d', r['seen']) and bool(r['url']) == bool(r['source_kind']) == bool(r['source_read']) == (r['plan_state'] not in NO_SOURCE), town
        if r['plan_state'] in NO_SOURCE: continue
        assert re.search(SAYS[r['plan_state']], r['known']) and r['url'].startswith('http'), town
        own = TOWNS[town].get('access_plan')
        if own: assert (r['known'], r['known_el'], r['url'], r['seen']) == tuple(own[k] for k in ('en', 'el', 'url', 'seen')) and own['approved'] == (r['plan_state'] == 'approved') and bool(own.get('report')) == (r['source_kind'] == 'news_report'), town
        assert ('According to a news report' in r['known']) == (r['source_kind'] == 'news_report'), town

def test_nothing_found_never_reads_as_no_plan():
    found = [r for r in ROWS.values() if r['plan_state'] == 'nothing_found']; assert found
    for r in found: assert 'does not mean that there is none' in r['known'] and 'δεν σημαίνει ότι δεν υπάρχει' in r['known_el']
    assert all('unknown' in r['known'] and 'άγνωστο' in r['known_el'] for r in ROWS.values() if r['plan_state'] == 'unconfirmed')
    for r in ROWS.values(): assert not re.search(r'no accessibility plan|not approved|\blate\b|delay', r['known'])

def test_a_page_of_a_municipality_and_a_news_report_are_told_apart():
    kinds = {}
    for r in ROWS.values():
        if r['url']: kinds.setdefault(r['url'].split('/')[2].removeprefix('www.'), set()).add(r['source_kind'])
    assert all(len(k) == 1 for k in kinds.values()) and kinds['kede.gr'] == {'municipalities_union'} and kinds['cityofathens.gr'] == {'municipality'} and kinds['anagnostis.org'] == {'news_report'}
    # the address to which letters to a municipality go is from its own website
    for town, t in TOWNS.items():
        if t.get('letter', {}).get('page') and ROWS[town]['url'] and t['letter']['page'].split('/')[2].removeprefix('www.') == ROWS[town]['url'].split('/')[2].removeprefix('www.'): assert ROWS[town]['source_kind'] == 'municipality', town

def test_the_page_shows_it_under_each_town():
    page = html.unescape((ROOT / '_site/data.html').read_text(encoding='utf8'))
    for r in ROWS.values(): assert r['known'] in page and r['known_el'] in page, r['town']

@pytest.mark.parametrize('about', [None, {'state': 'approved', 'source': 'municipality', 'read': 'page'}, {'state': 'nothing_found', 'seen': '2026-12-29'}])
def test_the_build_stops_when_state_and_entry_differ(monkeypatch, about):
    t = {k: v for k, v in TOWNS['chania'].items() if k != 'access_plan_about'}
    monkeypatch.setattr(town_files, 'files', lambda data: {'chania': {**t, **({'access_plan_about': about} if about else {})}})
    with pytest.raises(SystemExit, match='access_plan_about'): town_files.plan_states('data')
