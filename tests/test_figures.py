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
    assert put('{n} {year} {years} {page} {y} {all} {name} {km} {due}', 'el', {'n': 2022, 'year': 2022, 'years': '2022', 'page': 1200, 'y': '2019', 'all': '1500', 'name': 'Οδός 1770 μ.', 'km': '1.575,0', 'due': 2025}) == '2.022 2022 2022 1200 2019 1.500 Οδός 1770 μ. 1.575,0 2025'

def test_the_scripts_of_the_pages_write_them_as_the_build_does(visit):
    page = visit(); script = (SITE / 'number.js').read_text(encoding='utf8'); script = re.sub(r'/\*.*?\*/', '', script, flags=re.S).replace('export ', '')
    cases = [[v, l, d] for v in (0, 7, 999, 1000, 1187, 1575, 1.5, 2.05, 12345.6, 1234567) for l in ('el', 'en') for d in (None, 0, 1, 2)]
    ran = page.evaluate('([s, cases]) => Function(s + ";return cases => cases.map(c => figure(...c))")()(cases)', [script, cases]); assert ran == [figure(v, l, d) for v, l, d in cases]
    gaps = {'n': 1187, 'all': '1500', 'year': '2022', 'page': 1200, 'y': 2019, 'w': 1.5, 'name': 'Α. 1770 μ.'}; text = '{n} {all} {year} {page} {y} {w} {name}'
    assert page.evaluate('([s, text, v]) => Function(s + ";return put")()(text, "el", v)', [script, text, gaps]) == put(text, 'el', gaps) == '1.187 1.500 2022 1200 2019 1,5 Α. 1770 μ.'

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

def test_the_open_data_keeps_the_numbers_that_programs_read():
    rows = json.loads((SITE / 'data/v1/towns/athens.json').read_text(encoding='utf8'))['stretches']; assert all(isinstance(s['length_m'], (int, float)) for s in rows)
