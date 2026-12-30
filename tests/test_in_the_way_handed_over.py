"""What hinders a wheelchair in Athens, in the other texts that people hand to the municipality: the letters about a school, a hospital and a bus stop, the town report and the councillor's question."""
from collections import Counter, defaultdict
import html, json, re
from pathlib import Path
from urllib.parse import unquote
import pytest
import build_worst as W
from conftest import plain
from test_in_the_way import KINDS, ROWS, SIDES, TEXT, kinds, told
from test_map import ready
from test_question import built, numbers
from test_report import report, section, streets, text
from test_worst import FILES, page_of, stretches
from test_figures import amount
from figures import figure

SITE = Path(__file__).parent.parent / '_site'
BY_ID = {p['id']: p for p in ROWS}
read = lambda path: json.loads((SITE / path).read_text(encoding='utf8'))
PLACES = {kind: read(f'{kind}/athens.json') for kind in ('school', 'hospital', 'stop')}

def counted(sides, kinds=told):
    """(metres, kinds) of some sides of blocks, from the columns of the data. Serious damage on a side in poor condition is told by its condition, except on /worst."""
    by = Counter()
    for p, d in sides:
        for k in kinds(p, d): by[k] += p['length_m']
    return sum(p['length_m'] for p, d in sides if kinds(p, d)), by

@pytest.mark.parametrize('kind', PLACES)
def test_a_street_near_a_place_has_the_marks_of_its_own_blocks_only(kind):
    """The worst piece of the row is one of them, and no row has more than the two sides of the street of that name."""
    all_ = defaultdict(list); seen = 0
    for p in ROWS: all_[p['street_name']] += [(p, d) for d in SIDES]
    for x in PLACES[kind]['places']:
        for name, m, _, _, at, *marked in x['streets']:
            worst = BY_ID[unquote(at.split('/')[1])]; own = {k for d in SIDES for k in told(worst, d)}
            if not marked: continue
            n, found = marked; most, there = counted(all_[plain(name)]); seen += 1
            assert 0 < n <= most + 1 and set(found) <= set(there) and len(set(found)) == len(found) and (own <= set(found) or worst['road_class'] in ('primary', 'secondary', 'tertiary', 'trunk')), (x['name'], name)
    assert seen > 300 and set(PLACES[kind]['marks']['kinds']) == set(KINDS)

def test_a_short_street_is_counted_by_whole_sides_of_its_blocks():
    """A street that is one stretch in the whole town: its marks are all of that stretch, also where it goes on beyond the 150 m."""
    once = {n for n, k in Counter(p['street_name'] for p in ROWS).items() if n and k == 1}; own = {p['street_name']: p for p in ROWS}; seen = beyond = 0
    for x in PLACES['school']['places']:
        for name, m, _, _, _, *marked in x['streets']:
            if plain(name) not in once: continue
            p = own[name]; n, found = counted([(p, d) for d in SIDES]); assert (round(n), set(found)) == ((marked[0], set(marked[1])) if marked else (0, set())), name
            seen += bool(marked); beyond += bool(marked) and p['length_m'] > m + 5
    assert seen > 20 and beyond

@pytest.mark.parametrize('kind', PLACES)
def test_the_letter_names_it_for_the_streets_that_it_already_has(visit, kind):
    t = PLACES[kind]; x = max((p for p in t['places'] if p['name']), key=lambda p: len(p['streets'])); assert len(x['streets']) > 8
    page = visit(390, 844, town=''); page.goto(f"{page.site}{kind}#athens/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for(); english = page.locator('main:visible .english').text_content()
    for lang, letter, m in (('el', page.input_value('#body'), 'μ.'), ('en', english, 'm')):
        if TEXT['school.marked_where_also'][lang].split('{')[0] not in letter:      # too long with a line for each street: then for all that it names together
            named = len(re.findall(rf'^- .* \([\d.]+ {re.escape(m)}\): ', letter.split('Walkable')[0], re.M)); some = [r for r in x['streets'][:named] if len(r) > 5]; assert named >= 3
            got = next(m for k in ('marked_total', 'marked_short') if (m := re.search(re.escape(TEXT[f'school.{k}'][lang]).replace(r'\{n\}', r'([\d.]+)').replace(r'\{near\}', '150').replace(r'\{kinds\}', '(.*)'), letter))); of = Counter(k for r in some for k in r[6]); listed = [k for k in KINDS if TEXT[f'way.{k}.athens'][lang] in got[2]]
            assert amount(got[1]) == sum(r[5] for r in some) and len(listed) == 3 and min(of[k] for k in listed) >= max(v for k, v in of.items() if k not in listed) and TEXT['school.marked_more'][lang].replace('{n}', str(len(of) - 3)) in got[2]; continue
        head, tail = letter.split(TEXT['school.marked_where_also'][lang].replace('{near}', '150')); lines = re.findall(rf'^- .* \(([\d.]+) {re.escape(m)}\): (.*)$', tail.split('\n\n')[0], re.M)
        named = head.count('\n- '); assert 3 <= named <= 8 and TEXT['school.worst'][lang].replace('{n}', str(named)) in head; some = [r for r in x['streets'][:named] if len(r) > 5]       # fewer streets where the letter would be too long
        say = lambda most: [(r[5], ', '.join([TEXT[f'way.{k}.athens'][lang] for k in r[6][:most]] + ([TEXT['school.marked_more'][lang].replace('{n}', str(len(r[6]) - most))] if len(r[6]) > most else []))) for r in some]
        assert [(amount(n), said) for n, said in lines] in (say(3), say(2)) and TEXT['school.marked_also'][lang] in head and t['marks']['source'][lang] in head and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', letter)
    assert not page.problems

def test_another_town_says_nothing_about_it(visit):
    for kind in PLACES: assert 'marks' not in read(f'{kind}/rafina.json') and all(len(r) == 5 for x in read(f'{kind}/rafina.json')['places'] for r in x['streets'])
    assert 'wheelchair' not in ''.join(read('rafina-question.json')['en'])
    x = next(x for x in read('school/rafina.json')['places'] if x['streets']); page = visit(town=''); page.goto(f"{page.site}school#rafina/{x['at'][0]},{x['at'][1]}"); page.locator('.pic img').wait_for()
    assert 'αμαξιδίου' not in page.input_value('#body') and not page.problems
    page = visit(town='rafina'); report(page); assert section(page, 'fix').locator('.hinder').count() == 0 and TEXT['council.way_note']['en'].split('(')[0] not in text(section(page, 'fix')) and not page.problems

def test_the_question_counts_the_stretches_of_its_five_streets():
    """The stretches of /worst where no side has 1 m: those of a divided road apart, which that page leaves out."""
    asked = read('athens-question.json'); names = re.findall(r'^\d\. (.*): ([\d.]+) ', asked['el'][2], re.M); sides = []
    for name, bad in names:
        here = [p for p in ROWS if p['street_name'] == name and p['road_class'] not in ('pedestrian', 'steps') and all(p[f'survey_sidewalk_{d}_class_m'] in ('none', '<1.0') for d in SIDES)]
        assert abs(sum(p['length_m'] for p in here) - amount(bad)) <= 1, name
        sides += [(p, d) for p in here for d in SIDES]
    n, found = counted(sides)
    for lang, unit in (('el', 'μ.'), ('en', 'm')):
        line = asked[lang][3]; most = sorted(found, key=lambda k: (-found[k], k)); assert f'{figure(round(n), lang)} {unit}' in line and '2022' in line and ', '.join(TEXT[f'way.{k}.athens'][lang] for k in most[:3]) + ', ' + TEXT['school.marked_more'][lang].replace('{n}', str(len(most) - 3)) in line and not re.search(r'[{}]', line)

@pytest.mark.parametrize('town, button', [('athens-1', '#sum-print'), ('athens-6', '#sum-print'), ('athens-6', '#sum-all')])
def test_the_report_names_it_for_the_streets_to_look_at_first_and_adds_no_points(visit, town, button):
    page = visit(town=town, locale='el-GR'); report(page, button); fix = section(page, 'fix'); names = streets(fix); rows = fix.locator('tbody tr'); part = town[-1] if button == '#sum-print' else None; seen = 0
    for i, name in enumerate(names):
        way = rows.nth(i).locator('.hinder'); here = [(p, d) for p in ROWS if p['street_name'] == name and part in (None, str(p['district'])) and p['road_class'] not in ('pedestrian', 'steps') and all(p[f'survey_sidewalk_{s}_class_m'] for s in SIDES) for d in SIDES]; n, found = counted(here)
        if not way.count(): assert not n, name; continue
        said = text(way); seen += 1; assert abs(amount(re.search(r'σε ([\d.]*\d)', said)[1]) - n) <= 1 and said.endswith(': ' + ', '.join(TEXT[f'way.{k}.athens']['el'] for k in sorted(found, key=lambda k: -found[k])[:2]) + (f' +{len(found) - 2}' if len(found) > 2 else '')), (name, said, n)
    assert seen and text(fix).count(TEXT['council.way_note']['el'].split('({year})')[0]) == 1 and not page.problems

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_report_of_every_district_fits_on_four_pages_also_with_presses(visit, locale):
    for n in '1234567':
        page = visit(town=f'athens-{n}', locale=locale); assert len(report(page)) <= 4, n
        here = {p['street_name'] for p in ROWS if str(p['district']) == n}; numbers(page, *([s, '', 100 - i, '2026-12-27'] for i, s in enumerate([s for s, split in built('names/athens').items() if not split and s in here][:7])))
        page.reload(); pages = len(report(page)); assert pages <= 4 and section(page, 'cant-pass').locator('tbody tr').count() == 5, (n, pages)
        if n == '1': page.keyboard.press('Control'); page.reload(); assert len(report(page, '#sum-all')) <= 4
    assert not page.problems

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_ten_worst_streets_name_every_kind_on_the_metres_that_they_count(lang):
    main = re.search(rf'<main lang="{lang}".*?</main>', page_of('athens'), re.S)[0]; rows = re.findall(r'<li><details class="fold"><summary><span class="place">.*?</details></li>', main, re.S); found = W.listed(FILES['athens'], stretches('athens')); assert len(rows) == 10
    for row, x in zip(rows, found):
        ids = {i for i, _ in x['sides']}; assert abs(sum(BY_ID[i]['length_m'] for i in ids) - x['bad']) < 1; n, there = counted([(BY_ID[i], d) for i in ids for d in SIDES], kinds); said = [html.unescape(v) for v in re.findall(r'<p class="marked">(.*?)</p>', row)]
        assert said == ([TEXT['worst.marked'][lang].format(year='2022', n=figure(round(n), lang), kinds=', '.join(TEXT[f'way.{k}.athens'][lang] for k in sorted(there, key=lambda k: (-there[k], k))))] if n else []), x['name']
    plain = html.unescape(main); assert TEXT['worst.note.marked'][lang].replace('{year}', '2022') in plain and TEXT['worst.note_spots'][lang].split('{year}')[1] in plain and TEXT['worst.note'][lang].split('{year}')[1] not in plain
