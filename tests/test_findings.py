"""What a municipality's own plan says about its sidewalks (finding in data/towns/<town>.json): quoted with its page in the letters, the report of the town and the question for the council."""
import html, json, re
from pathlib import Path
import pytest
import town_files
from latin import latin
from test_ask_town import WORDS, opened
from test_map import ready
from test_ramps_in_letters import place
from test_report import flat, report

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
TOWNS, FINDINGS = town_files.files(ROOT / 'data'), town_files.findings(ROOT / 'data')
read = lambda path: json.loads((ROOT / '_site' / path).read_text(encoding='utf8'))
# the terms of these towns bar copying from their plans, or Dim's yes was for the widths alone (docs/findings.md)
NOT_CLEARED = {'piraeus', 'dafni-ymittos', 'serres', 'larissa', 'eleousa'}

def test_every_finding_names_its_plan_and_page_and_says_the_same_in_both_languages():
    assert 'chania' in FINDINGS and not NOT_CLEARED & set(FINDINGS) and read('findings.json') == FINDINGS
    for town, x in FINDINGS.items():
        assert set(x) - {'why', 'town_hall'} == {'en', 'el', 'url'} and x['url'].startswith('https://') and re.search(r'\bpages? [\d-]+', x['en']) and re.search(r'σελίδ(α|ες) [\d-]+', x['el']), town
        numbers = lambda lang: sorted(re.findall(r'\d+', x[lang])); assert numbers('en') == numbers('el'), town
        assert re.search('municipality’s own', x['en']) and 'του ίδιου του δήμου' in x['el'], town
        assert 'walk' in TOWNS[town]['map']['views'] or 'why' in x, town      # without a share of its own the page has nothing that it could differ from, but must say what is still unknown

def test_the_share_of_chania_comes_with_what_it_counts():
    x = FINDINGS['chania']; assert all(w in x['en'] for w in ('68%', 'length', 'main streets', '2019', 'page 123', '1.5 m of free passage')) and 'obstacles' in x['why']['en'] and 'ελεύθερη ζώνη όδευσης' in x['el']

@pytest.mark.parametrize('town', sorted(t for t in FINDINGS if read(f'{t}-question.json')))
def test_the_question_for_the_council_quotes_it_beside_the_headline_with_its_address(town):
    for lang, text in read(f'{town}-question.json').items():
        own = FINDINGS[town]; assert own[lang] in text[1].split('\n') or f"{own[lang]} {own.get('why', {}).get(lang)}" in text[1].split('\n')
        assert own['url'] in text[-2] and sum(p.count(own[lang]) for p in text) == 1

def test_the_streets_around_a_town_hall_are_narrow_on_both_sides_in_the_data():
    """The line names streets, so each stretch around the building must have both sides under 1.5 m, or none, and each street must be named."""
    towns = [t for t, x in FINDINGS.items() if 'town_hall' in x]; assert 'elefsina' in towns
    for town in towns:
        hall = FINDINGS[town]['town_hall']; found = {s['id']: s for s in read(f'data/v1/towns/{town}.json')['stretches']}; on = [found[i] for i in hall['stretches']]
        for s in on:
            sides = {w['side']: w for w in s['widths'] if (w['part'], w['state']) == ('sidewalk', 'existing')}
            assert set(sides) == {'left', 'right'} and all(w['figure'] == 'none' or w['max_m'] <= 1.5 for w in sides.values()), s['id']
        for name in {s['street_name'] for s in on}: assert name in hall['el'] and latin(name) in hall['en'], name
        for lang, text in read(f'{town}-question.json').items(): assert text[1].split('\n').count(hall[lang]) == 1

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_report_names_the_streets_around_the_town_hall(visit, locale):
    page = visit(town='elefsina', locale=locale); sheets = report(page); said = flat(page.locator('#paper .own').text_content())
    assert flat(FINDINGS['elefsina']['town_hall'][locale[:2]]) in said and said in flat(sheets[0].get_text()) and len(sheets) <= 4 and not page.problems

@pytest.mark.parametrize('town, locale', [('chania', 'el-GR'), ('kos', 'en-GB'), ('mykonos', 'el-GR'), ('agia-paraskevi', 'el-GR'), ('larissa', 'en-GB')])
def test_the_report_has_it_under_the_headline(visit, town, locale):
    page = visit(town=town, locale=locale); sheets = report(page); box = page.locator('#paper .own'); own = FINDINGS.get(town)
    assert box.count() == bool(own) and len(sheets) <= 4 and not page.problems
    if own: said = flat(box.text_content()); assert flat(own[locale[:2]]) in said and flat(own['why'][locale[:2]]) in said and said in flat(sheets[0].get_text())

@pytest.mark.parametrize('town, street, address', [('rafina', 'Μαραθώνος', False), ('irakleio', 'Ηρακλείου', True)])      # the plan is already named as the source of the widths, or it is another file
def test_the_letter_about_a_street_quotes_it_after_the_figures(visit, town, street, address):
    page = ready(visit(town=town), False); opened(page, street); own = FINDINGS[town]
    for lang, text in (('el', page.input_value('#ask-body')), ('en', page.locator('#ask-english').text_content())):
        assert text.count(own[lang]) == 1 and '{own}' not in text and (own['url'] in text) == address and own['url'].split('#')[0] in text and len(text.split()) <= WORDS
        assert text.index(own[lang]) > text.index('https://') or address
    assert not page.problems

@pytest.mark.parametrize('kind', ['school', 'stop'])
def test_the_letter_about_a_place_quotes_it_only_where_it_fits(visit, kind):
    for town, some in (('rafina', min), ('athens', max)):
        t = read(f'{kind}/{town}.json'); x = some((s for s in t['places'] if s['streets']), key=lambda s: len(s['streets'])); text = place(visit, kind, town, x)
        text = text if isinstance(text, str) else text['el']; assert len(text.split()) <= WORDS and text.count(FINDINGS[town]['el']) == (town == 'rafina')

def test_a_letter_is_of_use_when_it_does_not_load(visit):
    page = visit(town='rafina'); page.route('**/findings.json', lambda r: r.abort()); ready(page, False); opened(page, 'Μαραθώνος')
    assert FINDINGS['rafina']['el'] not in page.input_value('#ask-body') and 'Ευχαριστώ' in page.input_value('#ask-body')

def test_the_pages_that_people_share_quote_it_with_the_address_of_the_plan():
    """Under the list of the worst streets, and in the row of /compare where /grade/<town> leads, with why the figures differ only where a share stands above it."""
    page_of = lambda file: (ROOT / '_site' / file).read_text(encoding='utf8'); esc = html.escape; lists = {f.stem for f in (ROOT / '_site/worst').iterdir()}; graded = {f.stem for f in (ROOT / '_site/grade').iterdir()}; assert {'chania', 'rafina'} <= lists and {'lamia', 'rafina'} <= graded
    for town in lists | graded:
        own = FINDINGS.get(town); places = [(page_of(f'worst/{town}.html'), False)] if town in lists else []
        if town in graded: places.append((''.join(re.findall(rf'<li data-town="{town}" id="{town}-(?:en|el)">.*?</details></li>', page_of('compare.html'), re.S)), True))
        for text, share in places:
            assert text.count('<p class="own">') == (2 if own else 0), town
            for lang in ('en', 'el') if own else (): assert esc(own[lang]) in text and f'href="{esc(own["url"])}">{TEXT["finding.plan"][lang]}</a>' in text and ('why' not in own or (esc(own['why'][lang]) in text) == share), town
        for file in [f'{k}/{town}.html' for k, there in (('worst', lists), ('grade', graded)) if town in there]:
            said = re.search('og:description" content="(.*?)"', page_of(file))[1]; assert (esc(own['el']) in said) if own else 'του ίδιου του δήμου' not in said, file

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_on_a_phone_it_is_one_short_paragraph_under_the_list(visit, locale):
    page = visit(360, 780, town='', locale=locale); page.goto(f'{page.site}worst/chania'); at = page.locator('main:visible .own'); assert at.count() == 1 and at.bounding_box()['height'] < 260
    assert page.evaluate("() => { const m = [...document.querySelectorAll('main')].find(m => !m.hidden); return m.querySelector('ol').compareDocumentPosition(m.querySelector('.own')) & 4 }") and page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
