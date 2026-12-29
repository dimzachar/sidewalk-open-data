"""The grade of a town: one public rule, the same share as the ranking, and no letter where the data cannot carry one."""
import json, re
from pathlib import Path
import pytest
from PIL import Image
import build_compare as C, build_grades as G, town_files
from test_map import english, ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, _ = C.load(ROOT / 'data', SITE)
LISTS, REASONS = C.rank(TOWNS)
GRADES, TEXT = G.grades(TOWNS, LISTS), town_files.texts(ROOT / 'data', ROOT / 'site')
told = lambda town: json.loads((SITE / f'pictures/{town}-grade.json').read_text(encoding='utf8'))
PAGE = (SITE / 'compare.html').read_text(encoding='utf8')
FOLD = '#feature-town-town-grade'

@pytest.mark.parametrize('share, grade', [(0, 'A'), (10.4, 'A'), (10.6, 'B'), (25, 'B'), (26, 'C'), (50, 'C'), (51, 'D'), (75, 'D'), (75.6, 'F'), (100, 'F')])
def test_the_letter_follows_from_the_rounded_share(share, grade): assert G.letter(share) == grade

def test_the_rule_in_words_has_the_limits_of_the_script():
    for lang in ('en', 'el'):
        said = G.rule(TEXT, lang); assert re.findall(r'(\d+)%', said) == [str(most) for _, most in G.SCALE[:-1]] and re.findall(r'\b[A-F]\b', said) == [l for l, _ in G.SCALE] and said in PAGE

def test_only_towns_ranked_at_the_limit_have_a_grade_and_the_others_say_why():
    ranked = {r['town']: r['share'] for l in LISTS if l['limit'] == G.LIMIT for r in l['towns']}; assert set(GRADES) == set(ranked) and GRADES
    for town in TOWNS:
        for lang, x in told(town).items():
            assert not re.search(r'[{}]|None|nan', ' '.join(x.values())), (town, x)
            if town not in ranked: assert set(x) == {'why'} and len(x['why']) > 30 and x['why'].endswith('.'), town; continue
            assert x['grade'] == G.letter(ranked[town]) and f"{round(ranked[town])}%" in x['say'], town
            row = re.search(rf'<li data-town="{town}" id="{town}-{lang}">.*?</summary>', PAGE)[0]; assert f'>{x["grade"]}</span>' in row and f'<b>{round(ranked[town])}%</b>' in row, town

def test_a_plan_that_states_another_share_is_quoted_beside_the_grade_with_the_grade_it_gives():
    for town, own in (('chalkida', 70), ('acharnes', 79), ('rafina', 87.74)):
        for lang, x in told(town).items():
            assert f'{own}%'.replace('.', ',' if lang == 'el' else '.') in f"{x['own']} {x['note']}" and x['note'].rstrip('.').endswith(f' {G.letter(own)}' if town == 'chalkida' else (f'{G.letter(own)} too', f'{G.letter(own)}')), town
            assert C.html.escape(x['note']) in PAGE and C.html.escape(x['own']) in PAGE
    assert all('1,50' in x['note'] or '1.50' in x['note'] for x in told('lykovrysi-pefki').values()) and 'note' not in told('lamia')['en']

def test_the_plan_s_share_is_repeated_with_and_without_pedestrian_streets():
    for town in ('chalkida', 'acharnes', 'elefsina'):
        rows = json.loads((SITE / f'data/v1/towns/{town}.json').read_text(encoding='utf8'))['stretches']
        def wide(some):
            read = [(s['length_m'], w) for s in some for w in s['widths'] if w['part'] == 'sidewalk']; return round(100 * sum(m for m, w in read if (w['min_m'] or 0) >= 1.5) / sum(m for m, _ in read))
        for lang in ('en', 'el'): assert re.findall(r'(\d+)%', TEXT[f'read.{town}_shares'][lang])[1:] == [str(wide(rows)), str(wide([s for s in rows if not s['on_foot']]))], town

def test_athens_has_no_grade_and_says_what_it_could_be():
    """Its class of 1 to 2 m lies on both sides of the limit."""
    low, high = G.shares(TOWNS['athens']['m']); assert G.letter(low) != G.letter(high) and 'athens' not in GRADES
    for lang, x in told('athens').items(): assert f'{round(low)}%' in x['why'] and f'{round(high)}%' in x['why'] and x['why'] in PAGE

def test_the_picture_and_the_address_to_send():
    for town in GRADES:
        for x in told(town).values():
            file = SITE / x['file'].split('?')[0]; assert Image.open(file).size == (1200, 630) and file.stat().st_size < 300_000
        page = (SITE / f'grade/{town}.html').read_text(encoding='utf8')
        assert told(town)['el']['file'] in page and f"location.replace('../compare#{town}')" in page and 'noindex' in page
    assert {f.stem for f in (SITE / 'grade').iterdir()} == set(GRADES)

def test_a_visitor_can_save_and_send_the_grade_and_the_link_leads_to_it(visit):
    page = ready(visit(360, 780, locale='el-GR', town='lamia'))
    page.evaluate("() => { window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png' && d.files[0].size > 10000; navigator.share = async d => { sent.push([d.files[0].name, d.text]) } }")
    fold = page.locator(FOLD); fold.locator('summary').click(); fold.locator('#grade-send').wait_for()
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= 360 and fold.locator('img').get_attribute('alt') == told('lamia')['el']['alt']
    url = page.input_value('#grade-link'); assert url == f'{page.site}grade/lamia'
    page.click('#grade-send'); assert page.evaluate('sent') == [['lamia-grade.png', f"{told('lamia')['el']['say']}\n{url}"]]
    page.goto(url); page.wait_for_url('**/compare#lamia'); row = page.locator('main:visible #lamia-el'); row.locator('img').wait_for()
    assert row.locator('details').get_attribute('open') is not None and row.locator('.grade').inner_text() == told('lamia')['el']['grade'] and not page.problems

def test_a_town_without_a_grade_says_why_on_the_map(visit):
    page = ready(visit(town='athens')); fold = page.locator(FOLD); fold.locator('summary').click(); fold.locator('p').first.wait_for()
    assert fold.locator('p').first.inner_text() == told('athens')['en']['why'] and fold.locator('img').count() == 0 and not page.problems

def test_every_text_of_the_grades_is_used():
    scripts = ''.join((ROOT / f'scripts/{n}.py').read_text(encoding='utf8') for n in ('build_grades', 'build_compare'))
    for k in TEXT:
        if k.startswith('grades.'): assert f"'{k[7:]}'" in scripts or f'"{k[7:]}"' in scripts or f"'{k}'" in scripts or k[7:] in C.AREAS or k.startswith('grades.note.') and f"'{k.split('.')[2]}'" in scripts, k
