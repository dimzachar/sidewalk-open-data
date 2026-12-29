"""What the municipalities' own plans say, as the open dataset passes it on: only where the terms allow it, and never without its plan, page, date and what it counts."""
import csv, io, json, re, zipfile
from pathlib import Path
import town_files

ROOT = Path(__file__).parent.parent
V1 = ROOT / '_site/data/v1'
INDEX = json.loads((V1 / 'index.json').read_text(encoding='utf8'))
TEXT, FINDINGS = (V1 / 'findings.csv').read_bytes(), town_files.findings(ROOT / 'data')
ROWS = {r['town']: r for r in csv.DictReader(io.StringIO(TEXT.decode('utf-8-sig'), newline=''))}
OPEN = {t for t, x in INDEX['towns'].items() if x['in_combined_file']}

def test_it_has_every_finding_of_the_towns_in_the_common_tables_and_no_other():
    apart = {t for t, x in town_files.files(ROOT / 'data').items() if 'kept_apart' in x.get('finding_about', {})}; assert apart == {'agia-paraskevi'}      # share-alike terms of another kind
    assert set(ROWS) == set(FINDINGS) & OPEN - apart == {t for t, x in INDEX['towns'].items() if 'own_finding' in x} and 'chania' in ROWS
    assert 'lamia' in FINDINGS and 'lamia' not in ROWS      # non-commercial use only
    with zipfile.ZipFile(V1 / 'greece-street-widths.zip') as z: assert z.read('greece-street-widths/findings.csv') == TEXT

def test_each_can_be_cited():
    for town, r in ROWS.items():
        assert all(r[c] for c in INDEX['fields']['finding']) and set(r) == set(INDEX['fields']['finding']), town
        assert (r['statement'], r['statement_el'], r['url']) == tuple(FINDINGS[town][k] for k in ('en', 'el', 'url'))
        said = [re.sub(' (and|και) ', '-', r[c]) for c in ('statement', 'statement_el')]; page = re.match(r'[\d-]+', r['page'])[0]
        assert re.search(rf'pages? {page}\b', said[0]) and re.search(rf'σελίδ(α|ες) {page}\b', said[1]) and ('of the file' in r['page']) == ('of the file' in said[0]), town
        # a date that the sentence gives is printed in the plan. Where it gives none, the reader is told that it is the date of the file
        assert re.fullmatch(r'20\d\d(-(0[1-9]|1[0-2]))?', r['published']) and r['published_from'] == ('plan' if r['published'][:4] in said[0] else 'file'), town

def test_the_index_says_the_same_as_the_table():
    for town, r in ROWS.items():
        x = INDEX['towns'][town]['own_finding']
        assert {**{k: x[k] for k in ('page', 'published', 'published_from', 'url')}, **{k + end: x[k][lang] for k in ('statement', 'counts', 'plan') for lang, end in (('en', ''), ('el', '_el'))}, 'town': town} == r

def test_what_it_counts_has_the_same_figures_in_both_languages():
    figures = lambda text: sorted(re.findall(r'\d+', text))
    for town, r in ROWS.items(): assert figures(r['counts']) == figures(r['counts_el']) and r['counts'][-1] == r['counts_el'][-1] == '.', town

def test_the_page_shows_each_under_its_town_and_says_who_is_left_out():
    page = (ROOT / '_site/data.html').read_text(encoding='utf8'); import html; page = html.unescape(page)
    for r in ROWS.values(): assert all(r[c] in page for c in ('statement', 'statement_el', 'counts', 'counts_el'))
    assert 'The plan of Lamia has such a finding too' in page and 'That of Agia Paraskevi' in page and not any(FINDINGS[t]['en'] in page for t in ('lamia', 'agia-paraskevi'))
