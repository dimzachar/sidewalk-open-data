"""Every text writes its numbers one way: Greek with a point for thousands and a comma for decimals, 1.187 and 1.575,0 (scripts/figures.py and site/number.js). What programs read keeps 1575.0."""
import html, json, re, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parent.parent; SITE = ROOT / '_site'; sys.path.insert(0, str(ROOT / 'scripts'))
from figures import figure, put

def amount(text): return int(text.replace('.', ''))      # the whole number that a Greek text writes, for the other tests

@pytest.mark.parametrize('v, d, el, en', [(7, None, '7', '7'), (999, None, '999', '999'), (1187, None, '1.187', '1187'), (1575.0, 1, '1.575,0', '1575.0'), (1.5, None, '1,5', '1.5'), (2.05, 2, '2,05', '2.05'),
                                          (0, 1, '0,0', '0.0'), (12345.6, None, '12.345,6', '12345.6'), (1234567, None, '1.234.567', '1234567'), (-1200, None, '-1.200', '-1200')])
def test_greek_has_a_point_for_thousands_and_a_comma_for_decimals(v, d, el, en): assert (figure(v, 'el', d), figure(v, 'en', d)) == (el, en)

def test_a_year_and_a_page_have_no_point_and_words_stay_as_they_are():
    assert put('{n} {year} {years} {page} {y} {all} {name} {km} {due}', 'el', {'n': 2022, 'year': 2022, 'years': '2022', 'page': 1200, 'y': '2019', 'all': 1500, 'name': '1821', 'km': '1.575,0', 'due': 2025}) == '2.022 2022 2022 1200 2019 1.500 1821 1.575,0 2025'

def test_the_scripts_of_the_pages_write_them_as_the_build_does(visit):
    page = visit(); script = (SITE / 'number.js').read_text(encoding='utf8'); script = re.sub(r'/\*.*?\*/', '', script, flags=re.S).replace('export ', '')
    cases = [[v, l, d] for v in (0, 7, 999, 1000, 1187, 1575, 1.5, 2.05, 12345.6, 1234567) for l in ('el', 'en') for d in (None, 0, 1, 2)]
    ran = page.evaluate('([s, cases]) => Function(s + ";return cases => cases.map(c => figure(...c))")()(cases)', [script, cases]); assert ran == [figure(v, l, d) for v, l, d in cases]
    gaps = {'n': 1187, 'all': 1500, 'year': '2022', 'page': 1200, 'y': 2019, 'w': 1.5, 'name': '1821'}; text = '{n} {all} {year} {page} {y} {w} {name}'
    assert page.evaluate('([s, text, v]) => Function(s + ";return put")()(text, "el", v)', [script, text, gaps]) == put(text, 'el', gaps) == '1.187 1.500 2022 1200 2019 1,5 1821'

LONG = re.compile(r'(?<![\d.,/\-:#=&;%A-Za-z_])\d{4,}(?:,\d+)?(?![\d/\-%A-Za-z_:"=]|\.\d)'); YEAR = re.compile(r'(1[789]|20)\d\d')      # a street can be called after a year, too
LAW = re.compile(r'(ΦΕΚ [ΑΒ]΄? ?|νόμο[ςυ] |ν\. ?)\d+(/\d+)?')

DATED = re.compile(r'(?<![\d.,/=\-])(?:1\.9|2\.0)\d\d(?![\d.,])(?!\s*(?:μ\b|χλμ|τμήμα|δρόμ|πλευρ|σημεί))')      # a year that was written as an amount

def greek(x):
    """The texts of a file with words, without the English ones."""
    if isinstance(x, str): yield x
    elif isinstance(x, dict): yield from (t for k, v in x.items() if k != 'en' for t in greek(v))
    elif isinstance(x, list): yield from (t for v in x for t in greek(v))

def bare(text):
    text = LAW.sub('', re.sub(r'https?://\S+', '', text)); return [text[max(0, m.start() - 30):m.end() + 10] for m in LONG.finditer(text) if not YEAR.fullmatch(m[0])] + [text[max(0, m.start() - 30):m.end() + 10] for m in DATED.finditer(text)] if re.search('[α-ω]', text) else []

def test_no_greek_text_that_the_build_writes_has_a_long_number_without_a_point():
    seen, wrong = 0, []
    for f in [*SITE.glob('*.json'), *SITE.glob('features/*.json'), *SITE.glob('pictures/**/*.json'), *SITE.glob('embed/**/*.json')]:
        for text in greek(json.loads(f.read_text(encoding='utf8'))): wrong += [(f.name, x) for x in bare(text)]
        seen += 1
    for f in (SITE / 'el').rglob('*.html'):
        page = f.read_text(encoding='utf8'); shown = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style).*?</\1>', '', page, flags=re.S)))
        for text in [shown, *re.findall(r'(?:content|alt)="([^"]*)"', page)]: wrong += [(f.name, x) for x in bare(text)]
        seen += 1
    assert seen > 200 and not wrong, wrong[:20]

def test_a_street_that_is_called_after_a_year_keeps_its_name():
    named = {n for f in ('heraklion', 'komotini') for x in json.loads((ROOT / f'data/{f}.geojson').read_text(encoding='utf8'))['features'] if re.fullmatch(r'1\d{3}', n := x['properties']['street_name'] or '')}; assert '1821' in named
    text = ''.join(f.read_text(encoding='utf8') for town in ('heraklion', 'komotini') for f in (SITE / 'tables' / town).glob('*.txt'))
    assert 'Από 1821 έως' in text and not [n for n in named if re.search(rf'(Από|έως|άκρο:) {n[0]}\.{n[1:]}(?!\d| μ)', text)]

POINT = re.compile(r'(?<![\d.,/\-:#=&;%A-Za-z_])\d+\.\d{1,2}(?![\d.]|\w)')      # 1.5. A point for thousands has three digits after it, and coordinates have five
NAMED = re.compile(r'διαβάζει το 1\.5 ως ημερομηνία|(\bBY(-[A-Z]+)*|Δημιουργού|παραδοτέο|\bΠ) \d\.\d')      # the number of a licence, or of a part of a study, is a name, and /data tells how a spreadsheet misreads a file

def pointed(text):
    text = NAMED.sub('', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'https?://\S+', '', text))) if '<' in text else re.sub(r'https?://\S+', '', text))
    return [text[max(0, m.start() - 40):m.end() + 10] for m in POINT.finditer(text)] if re.search('[α-ω]', text) else []

def test_a_decimal_point_is_found():
    assert pointed('κάτω από 1.0 μ. ή λείπουν') and pointed('<p>έως 1.65 μ.</p>') and not any(map(pointed, ('κάτω από 1,0 μ.', '1.447 μ.', 'under 1.5 m', 'στο σημείο 35.38391, 24.58833', 'άδεια CC BY 4.0', 'στις 3.', '1.575,0 χλμ.')))

def test_no_greek_text_or_description_of_a_picture_that_the_build_writes_has_a_decimal_point():
    """Also the small pages that only lead on, such as /duel/<town>-<share>: apps show their words and the picture beside a link."""
    seen, wrong = set(), []
    for f in SITE.rglob('*.json'):
        if 'data' in f.relative_to(SITE).parts: continue
        found = [x for text in greek(json.loads(f.read_text(encoding='utf8'))) for x in pointed(text)]; wrong += [(str(f.relative_to(SITE)), x) for x in found]
    for f in SITE.rglob('*.html'):
        page = f.read_text(encoding='utf8')
        if '<html lang="el"' not in page: continue
        seen.add(f.relative_to(SITE).parts[0]); shown = re.sub(r'<(script|style|main lang="en").*?</(script|style|main)>', '', page, flags=re.S)      # a page can hold its English text too
        for text in [shown, *map(html.unescape, re.findall(r'(?:content|alt)="([^"]*)"', page))]: wrong += [(str(f.relative_to(SITE)), x) for x in pointed(text)]
    assert {'el', 'duel', 'school', 'stop'} <= seen and not wrong, wrong[:20]

def test_no_sentence_that_the_build_writes_ends_with_two_full_stops():
    """A sentence can end with a shortened word, "1,5 μ." or a street called "Υψηλάντη Δημ.", which has its full stop already."""
    named = {n for x in json.loads((ROOT / 'data/larissa.geojson').read_text(encoding='utf8'))['features'] if '..' in (n := x['properties']['street_name'] or '')}; assert named      # written so by the municipality
    twice, wrong, seen = re.compile(r'(?<![\s./])\.\.(?![./])'), [], set()
    for f in [*SITE.rglob('*.html'), *SITE.glob('tables/**/*.txt')]:
        at = f.relative_to(SITE); page = re.sub(r'<(script|style).*?</\1>', '', f.read_text(encoding='utf8'), flags=re.S); seen.add(at.parts[0])
        for n in named if at.parts[:2] == ('tables', 'larissa') else (): page = page.replace(n, n.replace('..', '.'))
        for text in [re.sub(r'<[^>]+>', '', page), *re.findall(r'(?:content|alt)="([^"]*)"', page)]: wrong += [(str(at), text[max(0, m.start() - 40):m.end() + 20]) for m in twice.finditer(text)]
    assert {'el', 'duel', 'tables'} <= seen and not wrong, wrong[:20]

def test_what_the_scripts_beside_the_map_write_in_greek_has_no_decimal_point(visit):
    from test_duel import all_that      # the same streets and places as the tests of those pages
    from test_homes import area, code as place
    def known(kind, town): places = json.loads((SITE / f'{kind}/{town}.json').read_text(encoding='utf8'))['places']; return next(x['at'] for x in places if x['metres'][0])
    street = lambda town, limit: all_that(town, limit, lambda bad, none: bad > 50)[0][2]
    a, b, c = street('athens', 1.0), street('rafina', 1.5), street('chania', 1.5); homes = [place(area(*x)) for x in (('Παγκράτι', 'athens'), ('Πεύκη', 'lykovrysi-pefki'))]
    page = visit(390, 844, town='', locale='el-GR'); read = """() => [document.querySelector('main:not([hidden])').innerText, ...[...document.querySelectorAll('main:not([hidden]) :is(textarea, input)')].map(e => e.value), ...[...document.querySelectorAll('[alt], [aria-label]')].map(e => e.alt || e.ariaLabel || '')]"""
    for path, ready in ((f'el/duel#a={a}&b={b}', '.say'), (f'el/duel#a={b}&b={c}', '.say'), (f'el/homes#a={homes[0]}&b={homes[1]}', 'main:visible .row'), *((f"{kind}#{town}/{','.join(map(str, known(kind, town)))}", 'main:visible .pic img') for kind in ('school', 'stop', 'hospital') for town in ('athens', 'chania'))):
        page.goto('about:blank'); page.goto(page.site + path); page.locator(ready).first.wait_for(); page.wait_for_load_state('networkidle')
        texts = page.evaluate(read); assert re.search(r'\d,\d' if path.startswith('el') else r'\d μ\.', ' '.join(texts)) and not [x for t in texts for x in pointed(t)], (path, [x for t in texts for x in pointed(t)])

def test_the_open_data_keeps_the_numbers_that_programs_read():
    rows = json.loads((SITE / 'data/v1/towns/athens.json').read_text(encoding='utf8'))['stretches']; assert all(isinstance(s['length_m'], (int, float)) for s in rows)
