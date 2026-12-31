"""The proposal that the council of a district of Athens can adopt: the streets and metres of the district's own report, what the law gives that council, and the same text to copy and on paper."""
import json, re
from pathlib import Path
import again
import pytest
import town_files
from address import SITE as ADDRESS
from figures import figure
from test_figures import amount
from test_map import ready
from test_report import flat, report, section, streets

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
PARTS = town_files.files(ROOT / 'data')['athens']['map']['parts']
ROWS = [f['properties'] for f in town_files.inside(ROOT / 'data', again.read(ROOT / 'data/athens.geojson')['features'])]
SIDES = ('left', 'right')
read = lambda part: json.loads((ROOT / f'_site/athens-{part}-question.json').read_text(encoding='utf8'))
line = re.compile(r'^\d\. (.*?): (.*)$', re.M)

@pytest.mark.parametrize('part', PARTS)
def test_it_has_the_share_and_the_metres_of_the_district(part):
    here = [p for p in ROWS if str(p['district']) == part and not p['survey_pedestrian_street'] and not p['survey_steps']]; width = lambda p: [p[f'survey_sidewalk_{d}_class_m'] for d in SIDES]
    known = sum(p['length_m'] for p in here for w in width(p) if w); thin = sum(p['length_m'] for p in here for w in width(p) if w in ('none', '<1.0'))
    for lang, (subject, headline, listed, ask, sources, sign) in read(part).items():
        assert f'{100 * thin / known:.0f}%' in headline and figure(known / 1000, lang, 1) in sources and figure(2 * sum(p['length_m'] for p in here) / 1000, lang, 1) in sources and '2022' in sources and f'{ADDRESS}/athens?part={part}' in sources
        assert len(line.findall(listed)) == 5 and len(line.findall(re.sub(r'^(\d\. )', r'\1x: ', ask, flags=re.M))) == 4 and not re.search(r'\{\w+\}|None|€|\beuro|\bευρώ', '\n'.join((subject, headline, listed, ask, sources, sign)))
    for name, said in line.findall(read(part)['el'][2]):
        both = [(p['length_m'], width(p)) for p in here if p['street_name'] == name and all(width(p))]      # the better side counts
        none = round(sum(m for m, w in both if w == ['none', 'none'])); less = round(sum(m for m, w in both if '<1.0' in w and set(w) <= {'none', '<1.0'}))
        assert [amount(n) for n in re.findall(r'σε ([\d.]+) μ', said)] == [n for n in (none, less) if n] and ('χωρίς πεζοδρόμιο' in said) == bool(none), name

def test_it_asks_only_what_the_council_can_do():
    for part in PARTS:
        text = '\n'.join(read(part)['el']); assert f'{part}ης Δημοτικής Κοινότητας' in text and 'άρθρο 164, παράγραφος 2' in text and text.count('άρθρο 170') == 2 and 'εισηγείται' in text and 'Ρωτώ' not in text and 'αποφασίζει' not in text
        assert 'μέσα σε οκτώ ημέρες' in text and 'μέσα σε έναν μήνα' in text and 'άρθρο 150' not in text      # a member has no question of their own
    for lang in ('el', 'en'):
        for key in ('question.part.law', 'council.question_part_law'): assert all(n in TEXT[key][lang] for n in ('5314/2026', '164', '166', '170', '150')) and {'el': 'δεν λέει από ποια ημέρα', 'en': 'does not say from which day'}[lang] in TEXT[key][lang]

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
@pytest.mark.parametrize('part', PARTS)
def test_the_report_of_the_district_prints_it_with_its_own_first_streets_on_four_pages(visit, part, locale):
    lang = locale[:2]; page = ready(visit(town=f'athens-{part}', locale=locale)); ttl = page.inner_text('#ttl'); sheets = report(page); want = read(part)[lang]; asked = section(page, 'question'); fix = section(page, 'fix')
    assert len(sheets) <= 4 and flat(want[1].split('\n')[0]) == flat(ttl) + '.' and want[1].count('\n') == 1 and [n for n, _ in line.findall(want[2])] == streets(fix)[:5]
    for row, (_, said) in zip(fix.locator('tbody tr').all(), line.findall(want[2])): there = flat(row.text_content()); assert all(re.search(rf'(?<![\d.]){re.escape(n)} (μ|m)\b', there) for n in re.findall(r'(?:σε|for) ([\d.]+) ', said)), (said, there)
    assert [flat(p) for p in asked.locator('.un p').all_text_contents()] == [flat(p) for n, p in enumerate(want) if n != 4] and flat(asked.locator('h2').text_content()) == TEXT['council.question_part'][lang]
    assert any(flat(TEXT['council.question_part'][lang]) in flat(p.get_text()) and flat(want[0]) in flat(p.get_text()) for p in sheets) and not page.problems      # the heading is not left behind at the foot of a page

def test_the_report_of_all_athens_keeps_the_question_for_the_municipal_council(visit):
    page = ready(visit(town='athens-3', locale='el-GR')); assert len(report(page, '#sum-all')) <= 4; want = json.loads((ROOT / '_site/athens-question.json').read_text(encoding='utf8'))['el']
    assert flat(section(page, 'question').locator('h2').text_content()) == TEXT['council.question']['el'] and flat(want[0]) in flat(section(page, 'question').text_content()) and not page.problems

def test_the_fold_has_the_proposal_of_the_open_district(visit):
    page = ready(visit(390, 844, town='athens-2', locale='en-GB')); page.click('#sum > summary'); box = page.locator('#sum-ask'); area = box.locator('textarea').first; area.wait_for()
    assert area.input_value() == '\n\n'.join(read('2')['el']) and box.locator('h3').inner_text() == TEXT['question.part.title']['en']
    assert [a.get_attribute('href').rsplit('-', 1)[1] for a in box.locator('.rest a').all()] == ['164', '166', '170', '150']; law, english = box.locator('details.rest'), box.locator('details:not(.rest, .own)')
    law.locator('summary').click(); assert law.locator('a').count() == 4 and law.locator('p').is_visible(); english.locator('summary').click(); assert english.locator('p').text_content() == '\n\n'.join(read('2')['en'])
    page.select_option('#part', '5'); page.wait_for_function("t => document.querySelector('#sum-ask textarea')?.value === t", arg='\n\n'.join(read('5')['el'])); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_a_resident_can_propose_it_with_the_conditions_of_the_law(visit, locale):
    lang = locale[:2]; page = ready(visit(390, 844, town='athens-3', locale=locale)); page.click('#sum > summary'); own = page.locator('#sum-ask .own'); own.locator('summary').click(); said = own.locator('p').first; law = 'https://ta.ypes.gov.gr/vivlio-b/meros-a/'
    assert [a.get_attribute('href') for a in said.locator('a').all()] == [law + 'kefalaio-c/arthro-124', law + 'kefalaio-h/arthro-167', law + 'kefalaio-h/arthro-163', 'https://www.cityofathens.gr/who/symvoylio-3is-dimotikis-koinotitas/']
    assert all(w in said.text_content() for w in {'el': ('Δεν υποχρεώνει κανέναν', 'τουλάχιστον μία ημέρα πριν'), 'en': ('obliges nobody', 'at least one day before')}[lang])
    page.evaluate("() => { Object.defineProperty(navigator, 'clipboard', { value: { writeText: async t => { window.kept = t; } }, configurable: true }); }"); area = page.locator('#sum-ask > textarea'); area.fill(area.input_value() + '!')
    own.locator('button').click(); page.wait_for_function('window.kept'); kept = page.evaluate('window.kept')      # in Greek, with the proposal as the visitor changed it
    assert kept == TEXT['question.part.own_letter']['el'].replace('{n}', '3') + '\n\n' + '\n\n'.join(read('3')['el']) + '!' and (TEXT['question.part.own_letter']['en'].replace('{n}', '3') in own.text_content()) == (lang == 'en')
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

@pytest.mark.parametrize('town', ['athens-3', 'rafina'])
def test_a_browser_that_refuses_to_copy_selects_the_letter_with_the_question(visit, town):
    page = ready(visit(390, 844, town=town)); page.click('#sum > summary'); own = page.locator('#sum-ask .own'); own.locator('summary').click(); field = own.locator('textarea'); first = field.input_value() + '!'; field.fill(first)
    page.evaluate("() => { Object.defineProperty(navigator, 'clipboard', { value: { writeText: async t => { window.kept = t; throw Error('no'); } }, configurable: true }); }")
    for _ in range(2):      # once more adds nothing
        page.evaluate("() => { window.kept = ''; getSelection().removeAllRanges(); }"); own.locator('button').click(); page.wait_for_function("e => document.activeElement === e && e.selectionEnd === e.value.length && e.selectionStart === 0 && e.value === window.kept", arg=field.element_handle())
        text = field.input_value(); assert text.startswith(first + '\n\n') and len(text) > len(first) + 300 and text.count(page.input_value('#sum-ask > textarea')[:60]) == 1      # the letter alone before, and it ends with "The question:"
    changed = field.input_value().rstrip(']') + ' Μ. Παπαδοπούλου'; field.fill(changed)      # as the gap for the president's name at the end of a district's proposal
    page.evaluate("window.kept = ''"); own.locator('button').click(); page.wait_for_function('window.kept'); assert page.evaluate('window.kept') == changed == field.input_value()      # the question does not come a second time
    assert not page.problems

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
@pytest.mark.parametrize('town', ['rafina', 'volos', 'trikala'])      # with an address for email, with a contact page, with neither
def test_a_resident_of_any_town_can_propose_the_question_to_the_municipal_council(visit, town, locale):
    lang = locale[:2]; page = ready(visit(390, 844, town=town, locale=locale)); page.click('#sum > summary'); own = page.locator('#sum-ask .own'); own.locator('summary').click(); law = 'https://ta.ypes.gov.gr/vivlio-b/meros-a/kefalaio-c/arthro-'; to = town_files.files(ROOT / 'data')[town].get('letter', {})
    assert [a.get_attribute('href') for a in own.locator('a').all()] == [law + n for n in ('124', '126', '129')] + ([to['page']] if to else []) and (to.get('email') or '') in own.text_content()
    assert all(w in own.locator('p').first.text_content() for w in {'el': ('Δεν υποχρεώνει κανέναν', 'τουλάχιστον μία ημέρα πριν', 'μόνο η πλειοψηφία'), 'en': ('obliges nobody', 'at least one day before', 'only a majority')}[lang])
    assert all(w in own.locator('p').nth(1).text_content() for w in {'el': ('όσα προτείνει ο δήμαρχος', 'έως τρεις φορές τον χρόνο', 'παράγραφοι 1 και 2', 'Κανείς τους δεν είναι υποχρεωμένος'), 'en': ('the mayor proposes', 'up to three times a year', 'paragraphs 1 and 2', 'None of them is obliged')}[lang])
    page.evaluate("() => { Object.defineProperty(navigator, 'clipboard', { value: { writeText: async t => { window.kept = t; } }, configurable: true }); }"); own.locator('button').click(); page.wait_for_function('window.kept'); *asked, sign = json.loads((ROOT / f'_site/{town}-question.json').read_text(encoding='utf8'))['el']
    letter = TEXT['question.own_letter']['el'].replace('{place}', TEXT[f'area.{town}']['el']); assert page.evaluate('window.kept') == '\n\n'.join([letter, *asked]) and 'συμβούλου' in sign      # a resident does not sign as a councillor
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

