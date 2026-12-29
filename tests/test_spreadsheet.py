"""The file of each town for Excel: the rows of its CSV files, with numbers that no language of Excel can misread, and what they mean on the first sheet."""
import csv, io, json, re, zipfile
from pathlib import Path
from xml.etree import ElementTree
import pytest
import spreadsheet, town_files
from test_map import ready

ROOT = Path(__file__).parent.parent
V1 = ROOT / '_site/data/v1'
INDEX = json.loads((V1 / 'index.json').read_text(encoding='utf8'))
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}

def sheets(body):
    """{name: rows}, read as a spreadsheet program reads them. A row is {column: value}."""
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        part = lambda name: ElementTree.fromstring(z.read(name))
        words = [''.join(t.text or '' for t in s.iterfind('m:t', NS)) for s in part('xl/sharedStrings.xml')]
        value = lambda c: words[int(c[0].text)] if c.get('t') == 's' else float(c[0].text)
        return {s.get('name'): [{re.match('[A-Z]+', c.get('r'))[0]: value(c) for c in row} for row in part(f'xl/worksheets/sheet{i}.xml').iterfind('.//m:row', NS)] for i, s in enumerate(part('xl/workbook.xml').iterfind('.//m:sheet', NS), 1)}

def test_every_town_has_one(): assert {t: f['files']['excel'] for t, f in INDEX['towns'].items()} == {t: f'towns/{t}.xlsx' for t in town_files.towns(ROOT / 'data')} and all((V1 / f['files']['excel']).is_file() for f in INDEX['towns'].values())

@pytest.mark.parametrize('town', ['chania', 'agios-nikolaos', 'lamia'])
def test_it_has_the_rows_of_the_csv_files_and_numbers_are_numbers(town):
    found = sheets((V1 / f'towns/{town}.xlsx').read_bytes()); about, *rest = found.items(); files = INDEX['towns'][town]['files']
    assert [n for n, _ in rest] == [k[:-4] for k in ('widths_csv', 'stretches_csv', 'marks_csv', 'features_csv') if k in files]
    for name, rows in rest:
        want = list(csv.reader(io.StringIO((V1 / f'towns/{town}-{name}.csv').read_text(encoding='utf-8-sig'), newline=''))); assert len(rows) == len(want)
        for got, line in zip(rows, want):
            line = {spreadsheet.letters(i): v for i, v in enumerate(line) if v}; assert got.keys() == line.keys()
            for c, v in got.items(): assert v == (float(line[c]) if isinstance(v, float) else line[c])
        numbers = [c for c, h in rows[0].items() if h.endswith('_m') or h in ('lat', 'lon')]; assert all(isinstance(r[c], float) for r in rows[1:] for c in numbers if c in r)
    text = json.dumps(about[1], ensure_ascii=False)
    for k in ('coverage', 'terms', 'credit'): assert all(json.dumps(INDEX['towns'][town][k][l], ensure_ascii=False)[1:-1] in text for l in ('en', 'el')), k
    for s in INDEX['towns'][town]['sources']: assert INDEX['sources'][s]['url'] in text
    for name, rows in rest: assert all(f'"{name}: {h}"' in text for h in rows[0].values())

@pytest.mark.parametrize('town', ['athens', 'chania', 'agios-nikolaos', 'lamia'])
def test_the_first_sheet_speaks_of_this_file(town):
    """Its explanations name no table or CSV file that is not in the workbook, and an unknown road says nothing of sidewalks."""
    found = sheets((V1 / f'towns/{town}.xlsx').read_bytes()); about = next(iter(found.values())); told = {r['A']: (r['B'], r['C']) for r in about if 'A' in r}
    for k, v in told.items():
        if re.match(r'(widths|stretches|marks|features): ', k): assert not re.search(r'\.csv|towns table|sources table|πίνακα των', ' '.join(v)), (k, v)
    assert 'πεζοδρόμιο' in told['sidewalk_left = unknown'][0] and not any('πεζοδρόμιο' in told[k][0] for k in ('road = unknown', 'planned = unknown') if k in told)

def test_its_own_explanations_are_all_used():
    text = {v for t in ('athens', 'chania') for r in next(iter(sheets((V1 / f'towns/{t}.xlsx').read_bytes()).values())) for v in r.values()}
    own = [v for k, v in town_files.texts(ROOT / 'data', ROOT / 'site').items() if k.startswith('open.sheet.')]; assert own and all(v[l] in text for v in own for l in ('en', 'el'))

def test_odd_texts_stay_what_they_are():
    rows = [['a', 'b'], ['<b>&"\' ', '=1+1'], [None, 1.5], ['x\x01y', 0]]
    body = spreadsheet.workbook([('one', rows, (9, 9), False)]); assert body == spreadsheet.workbook([('one', rows, (9, 9), False)])
    assert sheets(body)['one'] == [{'A': 'a', 'B': 'b'}, {'A': '<b>&"\' ', 'B': '=1+1'}, {'B': 1.5}, {'A': 'xy', 'B': 0}]
    assert [spreadsheet.letters(n) for n in (0, 25, 26, 701, 702)] == ['A', 'Z', 'AA', 'ZZ', 'AAA']

def test_the_map_and_the_data_page_offer_it(visit):
    page = ready(visit(town='rafina', locale='el-GR')); page.locator('#excel').scroll_into_view_if_needed()
    with page.expect_download() as d: page.click('#excel')
    assert d.value.suggested_filename == 'rafina-widths.xlsx' and Path(d.value.path()).read_bytes() == (V1 / 'towns/rafina.xlsx').read_bytes()
    page.goto(page.site + 'data?lang=el'); assert page.locator('main:not([hidden]) a[href$="towns/rafina.xlsx"]').count() == 1 and not page.problems
