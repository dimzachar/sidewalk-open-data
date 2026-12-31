"""The question for the municipal council: the figures and streets of the site, only where a town has a list of its worst streets, and the same text to copy and on paper."""
from collections import Counter
import csv, json, re
from pathlib import Path
import again
import pytest
import town_files
from conftest import choose
from address import SITE as ADDRESS
from test_cant_pass import built, numbers
from test_map import english, ready
from test_report import flat, report, section
from figures import figure

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS = town_files.towns(ROOT / 'data')
LISTS = sorted(f.stem for f in (SITE / 'worst').iterdir())
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
read = lambda path: json.loads((SITE / path).read_text(encoding='utf8'))

def opened(visit, *size, **more):
    page = ready(visit(*size, **more)); page.click('#sum > summary'); return page

PROMISED = sorted(f.stem for f in (ROOT / 'data/promised').glob('*.json'))      # a plan promised wider sidewalks there, and tests/test_promised.py reads their question

FINDINGS = town_files.findings(ROOT / 'data')
FOUND = sorted({*FINDINGS} - {*LISTS, *PROMISED})      # the whole question is about what the municipality's own plan finds

UNMEASURED = sorted(t for t, m in TOWNS.items() if not {'walk', 'obstacles'} & {*m['views']} and t not in {*LISTS, *PROMISED, *FOUND})      # no width of a sidewalk
PLANS = {t: x['access_plan'] for t, x in town_files.files(ROOT / 'data').items() if 'access_plan' in x}

SURVEYED = sorted(t for t, m in TOWNS.items() if 'found' in m and t not in LISTS)      # what a survey found on whole sidewalks: tests/test_orestiada.py

ONLY = sorted({*PLANS} - {*LISTS, *PROMISED, *FOUND, *UNMEASURED, *SURVEYED, 'piraeus'})      # sidewalk widths, and nothing else to ask about than the accessibility plan
def asked(plan, read): return 'measure.approved' if not plan['approved'] else f"measure.works{'_read' if read else ''}{'_reported' if 'report' in plan else ''}"      # an approval that only a news report tells of is asked about
def line(town, lang):
    """The one line about the municipality's accessibility plan: what is known, and then what was built since, or whether it was approved."""
    return f"{PLANS[town][lang]} {TEXT[f'question.text.{asked(PLANS[town], True)}'][lang]}"

def test_only_towns_with_a_list_a_promise_a_finding_no_widths_or_a_known_plan_have_a_question():      # and Piraeus, below
    assert [t for t in sorted(TOWNS) if read(f'{t}-question.json')] == sorted({*LISTS, *PROMISED, *FOUND, *UNMEASURED, *ONLY, *SURVEYED, 'piraeus'})

DONE = re.compile(r'^\d\. (?:Έργα σε πεζοδρόμια που ολοκληρώθηκαν|Finished works on sidewalks): ')
def without_works(ask):
    """The questions without the one about finished works, which tests/test_works_done.py checks, numbered again."""
    first, *rest = ask.split('\n'); rest = [x for x in rest if not DONE.match(x)]; return '\n'.join([first, *(re.sub(r'^\d+', str(n), x) for n, x in enumerate(rest, 1))])

@pytest.mark.parametrize('town', sorted({*PLANS} - {*UNMEASURED, *ONLY}))
def test_the_question_has_one_line_about_the_accessibility_plan_in_place_of_the_unknown_streets(town):
    """The last one, or the one before where a plan's works are asked about too (Irakleio, tests/test_plan_works.py)."""
    for lang, parts in read(f'{town}-question.json').items():
        ask, sources = without_works(parts[-3]), parts[-2]; more = (ROOT / f'data/works/{town}.json').exists(); assert ask.split('\n')[-1 - more] == f"{ask.count(chr(10)) - more}. {line(town, lang)}" and '\n\n'.join(parts).count(PLANS[town][lang]) == 1
        assert PLANS[town]['url'] in sources and sources.count(PLANS[town]['url']) == 1 and all(TEXT[f'question.text.{k}'][lang] not in ask for k in ('unread', 'left_rest')) and len(ask.split('\n')) <= 6

FIGURE = {'thessaloniki': 'headline', 'kalamaria': 'headline', 'stavroupoli': 'headline', 'chalandri': 'none'}      # the figure of the whole town that opens the question
def km(m, lang): return figure(m / 1000, lang, 1)

def opening(town, lang):
    """The lines about the sidewalks, counted here from the town's own file."""
    if town not in FIGURE: return []
    T = lambda key: TEXT[key][lang]; rows = [p for f in town_files.inside(ROOT / 'data', again.read(ROOT / f'data/{town}.geojson')['features']) if (p := f['properties'])['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street')]
    sides = [[('none' if p.get(f'visit_sidewalk_{d}_max_m') == 0 else p.get(f'survey_sidewalk_{d}_class_m') or p.get(f'visit_sidewalk_{d}_max_m'), p.get(f'outline_sidewalk_{d}_width_m', p.get(f'basemap_sidewalk_{d}_m'))) for d in ('left', 'right')] for p in rows]; known = lambda v: any(x is not None for x in v); every = sum(p['length_m'] for p in rows)
    if FIGURE[town] == 'none':
        none, both = (sum(p['length_m'] for p, v in zip(rows, sides) if all(f(x) for x in v)) for f in (lambda x: x[0] == 'none', known))
        return [re.sub(r'\{(\w+)\}', lambda m: {'n': km(none, lang), 'read': km(both, lang), 'all': km(every, lang)}[m[1]], T(f'question.text.no_sidewalk.{town}'))]
    read, thin = (sum(p['length_m'] for p, v in zip(rows, sides) for x in v if f(x)) for f in (known, lambda x: x[1] is not None and x[1] < 1.5)); n = f'{100 * thin / read:.0f}'
    return [T(f'headline.{town}').replace('{n}', n).rstrip('.') + '.', re.sub(r'\{(\w+)\}', lambda m: {'n': n, 'read': km(read, lang), 'all': km(2 * every, lang)}[m[1]], T('share.sides')), T('question.text.drawn')]

def left_on_parts(town, lang):
    """What obstacles leave at the narrowest point of the parts that Chalandri's plan visited, counted here from the table of its text: a part counts once."""
    if town != 'chalandri': return []
    parts = {}
    for r in csv.DictReader((ROOT / 'data/visits/chalandri-obstacles.csv').read_text(encoding='utf8').splitlines()):
        if r['left_m']: parts[r['item']] = min(float(r['left_m']), parts.get(r['item'], 9))
    v = {'all': len(parts), 'n': sum(w < .9 for w in parts.values()), 'none': sum(w == 0 for w in parts.values()), 'w': '0,9' if lang == 'el' else '0.9'}
    assert {k: v[k] for k in ('all', 'n', 'none')} == TOWNS[town]['parts_left']
    return [re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), TEXT['question.text.parts'][lang])]

@pytest.mark.parametrize('town', ONLY)
def test_a_town_without_a_list_is_asked_about_its_plan_and_the_figure_of_the_whole_town_opens_the_question_where_it_is_fair(town):
    for lang, parts in read(f'{town}-question.json').items():
        T = lambda key: TEXT[f'question.text.{key}'][lang]; subject, known, ask, sources, sign = parts; ask = without_works(ask); plan = PLANS[town]; first = opening(town, lang); assert TEXT[f'area.{town}'][lang] in subject and sign == T('sign') and known.split('\n') == [*first, *left_on_parts(town, lang), T('measure.law'), plan[lang]]
        assert ask.split('\n') == [T('ask'), *(f"{n}. {T(k)}{' ' + T('budget') if k == 'measure.next' else ''}" for n, k in enumerate((asked(plan, False), *(['parts_clear'] if town == 'chalandri' else []), 'measure.next', *([f'extended.{town}'] if f'question.text.extended.{town}' in TEXT else []), *(['unread'] if first else [])), 1))] and plan['url'] in sources and ('/' + town in sources) == bool(first)
        assert town != 'chalandri' or '%' not in known      # streets with one good and one bad side are left out there, so its share is not the town's

def test_lamia_asks_about_its_plan_already(): assert 'lamia' not in PLANS and 'με ποια απόφαση' in read('lamia-question.json')['el'][-3]

@pytest.mark.parametrize('town', UNMEASURED)
def test_a_town_without_widths_is_asked_about_measuring_and_nothing_is_claimed(town):
    plan = PLANS.get(town); held = (plan or {}).get('recorded'); works = (ROOT / f'data/proposed/{town}.json').exists()      # what the plan's public maps propose: tests/test_proposed.py
    for lang, parts in read(f'{town}-question.json').items():
        T = lambda key: TEXT[f'question.text.{key}'][lang]; subject, known, ask, sources, sign = parts; assert TEXT[f'area.{town}'][lang] in subject and sign == T('sign')
        known = [x for x in known.split('\n') if not (works and x.startswith(T('measure.proposed').split('{')[0]))]; assert known == [T('measure.law'), *([plan[lang]] if plan else []), *([held[lang]] if held else []), T('measure.none').replace('{url}', ADDRESS)]      # the law first: what a map lacks is no reason for a municipality to answer
        second = 'measure.works_proposed' if works else 'measure.plan' if not plan else asked(plan, plan.get('online'))      # nobody asks whether there is a plan that is known, nor whether an approved one was approved
        assert ask.split('\n') == [T('ask'), f"1. {T('measure.recorded' if held else 'measure.data')}", f'2. {T(second)}', f"3. {T('measure.next')} {T('budget')}"]
        assert '5553/2021' in sources and (not plan or plan['url'] in sources and sources.endswith((held or plan)['url'])); whole = '\n'.join([subject, *known, ask, sign]); assert not re.search(r'\{\w+\}|None|\.\.|€|\beuro|ευρώ|\d+ ?%|[\d.,]+ (m|μ)\b', whole)
        assert '5122' not in whole + sources and ('Πράσινο Ταμείο' if lang == 'el' else 'Green Fund') in whole      # no official text with the last deadline could be opened, so the question names who says it
        assert not re.search(r'\blate\b|overdue|missed|εκπρόθεσμ|καθυστ', whole)      # no source says so of any town

def test_a_town_is_asked_for_recorded_data_only_where_the_municipality_says_that_it_has_them():
    held = {t: x['recorded'] for t, x in PLANS.items() if 'recorded' in x}; assert {'xanthi', 'kilkis'} <= {*held}
    for town, x in held.items():
        assert {*x} == {'en', 'el', 'url'} and x['url'].startswith('http') and x['en'].startswith('The municipality’s') and 'του δήμου' in x['el'], town
        for lang, parts in read(f'{town}-question.json').items(): assert 'Π1' in parts[2] and x[lang] in parts[1], (town, lang)

def test_what_is_known_of_an_accessibility_plan_is_dated_and_has_an_address():
    assert {*PLANS} <= {*TOWNS}
    for town, x in PLANS.items():
        assert {*x} - {'online', 'recorded', 'report'} == {'approved', 'en', 'el', 'url', 'seen'} and ('online' not in x or x['approved']) and x['url'].startswith('http') and re.fullmatch(r'\d{4}-\d\d-\d\d', x['seen']), town
        assert ('approved the accessibility plan' in x['en']) == x['approved'] == ('Προσβασιμότητας το ενέκρινε' in x['el']), town
        assert set(re.findall(r'\d+', x['en'])) == set(re.findall(r'\d+', x['el'])), town
        assert x['en'].startswith('According to a news report') == x['el'].startswith('Σύμφωνα με δημοσίευμα') == x.get('report', False), town      # a news report is named as one

NEWS_SITES = {'doxthi.gr', 'expressnews.gr', 'www.argolikeseidhseis.gr', 'sierafm.gr', 'cretaone.gr', 'ypodomes.com', 'www.otavoice.gr', 'lakonikos.gr', 'www.anagnostis.org', 'www.kalamaria24.gr', 'www.onlarissa.gr', 'www.kifissianorthcity.gr', 'mykonosticker.tv'}
def test_what_only_a_news_site_says_of_a_plan_is_marked_as_a_report(): assert {t for t, x in PLANS.items() if x['url'].split('/')[2] in NEWS_SITES} == {t for t, x in PLANS.items() if 'report' in x}

@pytest.mark.parametrize('town', FOUND)
def test_a_question_about_the_finding_has_the_words_page_and_date_of_the_plan_and_nothing_of_the_map(town):
    own, about = FINDINGS[town], json.loads((ROOT / f'data/towns/{town}.json').read_text(encoding='utf8'))['finding_about']; year, month = about['published'].split('-')
    for lang, parts in read(f'{town}-question.json').items():
        subject, found, ask, source, sign = parts; ask = without_works(ask); T = lambda key: TEXT[f'question.text.{key}'][lang]; assert TEXT[f'area.{town}'][lang] in subject and sign == T('sign') and source.split('\n')[0].endswith(own['url'])
        if built := TEXT.get(f'question.text.built.{town}'): assert found.endswith(f'\n{built[lang]}') and T(f'built_source.{town}') in source; found = found.removesuffix(f'\n{built[lang]}')      # what was built since the plan, with its sources
        first, *dated = found.split('\n'); hall = own.get('town_hall', {}).get(lang); dated = dated[:-1] if hall and dated[-1] == hall else dated; blocked = TOWNS[town].get('state') in ('obstacles', 'quality'); dated = dated[1:] if blocked else dated      # the line on obstacles: tests/test_plan_obstacles.py and test_plan_quality.py
        assert first == own[lang] and year in found and (len(dated) == 1 and dated[0].endswith(f' {year}.') if about['published_from'] == 'file' else not dated)
        own_ask = f'question.text.finding.plan.{town}'; plan = (TEXT[own_ask][lang] if own_ask in TEXT else T('finding.plan')) + f" {T('budget')}"; assert ask.split('\n') == [T('ask'), f"1. {TEXT.get(f'question.text.finding.since.{town}', TEXT['question.text.finding.since'])[lang]}", f'2. {plan}', f"3. {TEXT.get(f'question.text.finding.others.{town}', TEXT['question.text.finding.others'])[lang]}", *([f"4. {T('clear' if TOWNS[town]['state'] == 'obstacles' else f'mend.{town}' if f'question.text.mend.{town}' in TEXT else 'mend')}"] if blocked else []), *([f'{4 + blocked}. {line(town, lang)}'] if town in PLANS else [])]
        assert all(w in plan for w in {'en': ('by when', 'with what money'), 'el': ('έως πότε', 'με ποια χρήματα')}[lang]) and not re.search(r'\{\w+\}|None|\.\.|€|\beuro|ευρώ|/worst/', '\n'.join(parts))
        assert not own.get('why') or own['why'][lang] not in found      # it speaks of the share of the map, which is not here

def test_every_question_asks_once_whether_the_works_are_in_the_budget_and_names_no_cost():
    names = sorted(p.name for p in SITE.glob('*-question.json') if not re.match(r'athens-\d', p.name)); assert len(names) == len(TOWNS)
    for name in names:
        for lang, parts in read(name).items():
            said = TEXT['question.text.budget'][lang]; row = [x for p in parts for x in p.split('\n') if said in x]; assert len(row) == 1 and re.match(r'\d\. ', row[0]) and row[0].endswith(f"{'χρήματα;' if lang == 'el' else 'money?'} {said}"), (name, lang)
            assert not re.search(r'€|\beuro|\bευρώ', '\n'.join(parts).replace('https://data.europa.eu/', '')), (name, lang)
    for part in range(1, 8):
        for lang, parts in read(f'athens-{part}-question.json').items(): assert '\n'.join(parts).count({'el': 'άρθρο 368', 'en': 'article 368'}[lang]) == 1

def test_the_question_of_piraeus_counts_the_rows_of_the_plans_table():
    """From the table and not the map: a row is one side of a block. Dilaveri and Dafniou from Gravias to Dragatsaniou are not on the map, and so not counted anywhere."""
    with open(ROOT / 'data/piraeus_readings.csv', encoding='utf-8-sig', newline='') as f: rows = [r for r in csv.DictReader(f) if r['narrowest_m'] and r['street'] != 'Δηλαβέρη' and (r['start'], r['end']) != ('Γραβιάς', 'Δραγατσανίου')]
    left = lambda r: float(r['narrowest_m']); tight = [r for r in rows if left(r) < .9]; none = [r for r in tight if not left(r)]; room = [r for r in tight if float(r['sidewalk_min_m'] or 0) >= .9 and 'δεν υπάρχει πεζοδρόμιο' not in r['at_obstacles']]
    assert (len(rows), len(tight), len(none), len(room)) == (119, 66, 34, 54); by = Counter(r['street'] for r in tight); every = Counter(r['street'] for r in rows)
    for lang, parts in read('piraeus-question.json').items():
        T = lambda key: TEXT[f'question.text.{key}'][lang]; _, found, listed, ask, sources, _ = parts; assert '119' in found.split('\n')[0]
        said = T('left'); values = {'n': 66, 'none': 34, 'room': 54, 'w': '0,9' if lang == 'el' else '0.9', 'year': 2023}
        for k, v in values.items(): said = said.replace(f'{{{k}}}', str(v))
        assert found.split('\n')[1] == said and {'en': 'Only chosen routes', 'el': 'μόνο επιλεγμένες διαδρομές'}[lang] in found
        n = [tuple(map(int, re.findall(r'\d+', x.split(':')[1]))) for x in listed.split('\n')[1:]]; best = by.most_common(); assert len(n) >= 5 and n == [(c, every[s]) for s, c in sorted(best, key=lambda x: (-x[1], x[0]))[:len(n)]] and best[len(n)][1] < n[-1][0]
        order = [ask.index(T(k)) for k in ('left_since', 'left_clear', 'left_plan')]; assert order == sorted(order) and 'piraeus.gov.gr' in sources and not re.search(r'\{\w+\}|None|\.\.|€|«', '\n'.join(parts))      # no words of the plan

@pytest.mark.parametrize('town, wrong', [('ilioupoli', 'ανεπαρκές'), ('elliniko-argyroupoli', 'ανεπαρκές')])
def test_a_plan_that_finds_obstacles_is_asked_about_them_and_not_about_narrow_sidewalks(town, wrong): assert wrong not in read(f'{town}-question.json')['el'][2] and re.search('εμπόδια|εμποδίζουν', read(f'{town}-question.json')['el'][2])

BESIDE = re.compile(r'(?:(?<=μ\.)|(?<= m)\.) (?:Σχολεί[οα] δίπλα|Μονάδ(?:α|ες) υγείας δίπλα|Schools? beside it|Health services? beside it): .*$', re.M)      # tests/test_passes_by.py measures these again

@pytest.mark.parametrize('town', LISTS)
def test_it_says_what_the_picture_and_the_list_say(town):
    page = (SITE / f'worst/{town}.html').read_text(encoding='utf8'); told = read(f'pictures/{town}.json')
    for lang, text in read(f'{town}-question.json').items():
        text = '\n\n'.join(text); main = re.search(rf'<main lang="{lang}".*?</main>', page, re.S)[0]; rows = re.findall(r'<h2>([^<]*)</h2><b>([\d.]+) (.*?)</b>', main)[:5]
        assert text.split('\n')[2] == told[lang]['say'].rstrip('.') + '.' and told[lang]['note'] in text and f'{ADDRESS}/worst/{town}' in text
        assert re.findall(r'^\d\. (.*?): ([\d.]+) (.*)$', BESIDE.sub('', text), re.M) == rows and len(rows) == 5
        assert not re.search(r'\{\w+\}|None|\.\.', text) and not re.search(r'€|\beuro|\bευρώ|planned width|προβλεπόμεν', text.replace('https://data.europa.eu/', ''))      # the address of a source is no sum of money

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_visitor_copies_it_from_the_fold_of_the_report(visit, locale):
    page = opened(visit, 390, 844, locale=locale, town='rafina'); box = page.locator('#sum-ask'); area = box.locator('> textarea'); area.wait_for(); want = {k: '\n\n'.join(v) for k, v in read('rafina-question.json').items()}
    assert area.input_value() == want['el'] and area.get_attribute('lang') == 'el' and box.locator('details:not(.own)').count() == (locale == 'en-GB')
    law = box.locator('> p a'); assert law.get_attribute('href').endswith('/arthro-150') and '5314/2026' in law.text_content()
    if locale == 'en-GB': box.locator('details:not(.own) summary').click(); assert box.locator('details:not(.own) p').text_content() == want['en']
    else: assert english(page) <= {'CC', 'BY', 'VMC'}      # the licence and the name of the source
    page.evaluate("() => { Object.defineProperty(navigator, 'clipboard', { value: { writeText: async t => { window.kept = t; } }, configurable: true }); }")
    area.fill(want['el'] + '!'); box.locator('button').first.click(); page.wait_for_function('window.kept'); assert page.evaluate('window.kept') == want['el'] + '!' and box.locator('> [role=status]').text_content()
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw Error('no'); }; }"); box.locator('button').first.click(); page.wait_for_function("getSelection().toString().length > 100 || document.activeElement.tagName === 'TEXTAREA'")
    assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_it_follows_the_town_and_the_language(visit):
    page = opened(visit, town='rafina'); page.locator('#sum-ask > textarea').wait_for(); page.click('#lang'); page.wait_for_function("document.querySelector('#sum-ask textarea') && !document.querySelector('#sum-ask details:not(.own)')")
    choose(page, 'chalandri'); page.wait_for_function("document.getElementById('town').dataset.town === 'chalandri'"); page.wait_for_load_state('networkidle')
    page.wait_for_function("t => document.querySelector('#sum-ask textarea')?.value.startsWith(t)", arg=read('chalandri-question.json')['el'][0]); assert not page.problems

@pytest.mark.parametrize('town, locale', [('rafina', 'en-GB'), ('lamia', 'el-GR'), ('kos', 'en-GB'), ('mykonos', 'el-GR'), ('elliniko-argyroupoli', 'el-GR'), ('piraeus', 'el-GR'), ('piraeus', 'en-GB'), ('heraklion', 'en-GB'), ('corfu', 'el-GR'), ('volos', 'el-GR'), ('chalandri', 'en-GB')])
def test_the_report_prints_the_same_text(visit, town, locale):
    page = ready(visit(town=town, locale=locale)); sheets = [flat(p.get_text()) for p in report(page)]; want = read(f'{town}-question.json').get(locale[:2])
    if want: assert any(flat(TEXT['council.question'][locale[:2]]) in p and flat(want[0]) in p for p in sheets)      # the heading is not left behind at the foot of a page
    if want: assert [flat(p) for p in section(page, 'question').locator('.un p').all_text_contents()] == [flat(p) for n, p in enumerate(want) if n != len(want) - 2]      # the report has the sources at its end
    else: assert section(page, 'question').count() == 0
    assert not page.problems

@pytest.mark.parametrize('town, button', [('athens-7', '#sum-print'), ('athens-1', '#sum-all')])      # the longest reports there are
def test_with_presses_too_the_report_still_fits_on_four_pages(visit, town, button):
    page = visit(town=town, locale='el-GR'); here = {p['street_name'] for f in again.read(ROOT / 'data/athens.geojson')['features'] if str((p := f['properties'])['district']) == town[-1]}
    numbers(page, *([n, '', 100 - i, '2026-12-27'] for i, n in enumerate([n for n, split in built('names/athens').items() if not split and n in here][:7]))); page.reload()
    assert len(report(page, button)) <= 4 and section(page, 'cant-pass').locator('tbody tr').count() == 5 and section(page, 'question').count() == 1 and not page.problems
