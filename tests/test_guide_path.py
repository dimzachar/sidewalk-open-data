"""The guide path for blind people in Athens, as the survey marked it: on the card of a street, and in the letter to the municipality."""
import json, re
import pytest
import town_files
from test_in_the_way import FEATURES, ONCE, OWN, ROOT, ROWS, SIDES, TEXT, kinds, letter, stretch, walked
from test_map import english, ready
from test_report import flat, report
from figures import figure

path = lambda p, d: p[f'survey_guide_path_{d}']
known = lambda p: all(p[f'survey_sidewalk_{d}_class_m'] for d in SIDES)

def said(p, d):
    """What the page may say of a side: a missing path only on a sidewalk over 2 m, and not on a calmed street that has one opposite."""
    v, other = path(p, d), path(p, SIDES[d == 'left'])
    if v == 'none' and (p[f'survey_sidewalk_{d}_class_m'] != '>2.0' or p['road_class'] == 'calmed' and other in ('whole', 'part')): return None
    return v

def test_the_data_has_it_only_where_there_is_a_sidewalk():
    for p in ROWS:
        for d in SIDES:
            assert path(p, d) in (None, 'none', 'part', 'whole'), p['id']
            assert path(p, d) is None or p[f'survey_sidewalk_{d}_class_m'] != 'none' and not p['survey_pedestrian_street'] and not p['survey_steps'], p['id']

def test_the_shares_are_those_of_the_surveys_own_files():
    """Its map file marks a path along the whole side on 7.7% of the length of the block sides, and on a part of the side on 3.0%. Its strategy says 7%."""
    km = {v: sum(p['length_m'] for p in ROWS for d in SIDES if path(p, d) == v) for v in ('none', 'part', 'whole')}
    for v, share in (('whole', .077), ('part', .030)): assert abs(km[v] / sum(km.values()) - share) < .01, v

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_says_it_for_each_side_after_what_is_in_the_way(visit, lang, locale):
    page = visit(390, 844, town='athens-1', locale=locale); ready(page, False); T = lambda key: TEXT[key][lang]; title = re.sub(r'<[^>]+>|\{sides\}\.', '', T('way.guide.athens')).strip(' :')
    for wanted in (lambda p: kinds(p, 'left') and path(p, 'left') == 'whole' and said(p, 'right') == 'none', lambda p: not kinds(p, 'left') and not kinds(p, 'right') and path(p, 'left') == 'part'):
        p = stretch(page, '1', wanted); box = page.locator('#in-way'); assert box.count() == 1 and title in box.inner_text()
        line = box.inner_text().split(title)[1]; assert [v for v in ('whole', 'part', 'none') if T(f'way.guide_{v}.athens') in line] == [v for v in ('whole', 'part', 'none') if v in (said(p, 'left'), said(p, 'right'))]
        assert (re.sub('<[^>]+>', '', T('way.line.athens')).split('{')[0].strip() in box.inner_text()) == any(kinds(p, d) for d in SIDES)
        if lang == 'el': assert not english(page) - {'Walkable', 'Athens'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_a_missing_path_on_a_narrower_sidewalk_is_not_named(visit):
    page = visit(town='athens-6'); ready(page, False)
    p = stretch(page, '6', lambda p: p['street_name'] in ONCE and all(path(p, d) == 'none' and not kinds(p, d) and p[f'survey_sidewalk_{d}_class_m'] == '<1.0' for d in SIDES)); assert page.locator('#in-way').count() == 0
    text = letter(page); assert 'τυφλών' not in text and str(round(2 * p['length_m'])) in text and not page.problems

def test_a_calmed_street_with_a_path_on_one_side_is_not_told_to_have_two(visit):
    page = visit(town='athens-1'); ready(page, False); wide = {'survey_sidewalk_left_class_m': '>2.0', 'survey_sidewalk_right_class_m': '>2.0', 'survey_guide_path_left': 'whole', 'survey_guide_path_right': 'none'}
    assert page.evaluate("p => [Fit.guide({ ...p, road_class: 'calmed' }, 'right'), Fit.guide({ ...p, road_class: 'one_lane' }, 'right')]", wide) == [None, 'none']

def check(text, p):
    """The letter names each side that has something to say, with the metres of the whole side."""
    m = round(p['length_m'])
    for v in ('none', 'part', 'whole'):
        n = sum(p['length_m'] for d in SIDES if said(p, d) == v); line = '- ' + TEXT[f'ask-town.guide_{v}']['el'].replace('{n}', str(round(n))); assert (line in text) == bool(n), v
    if said(p, 'left') == said(p, 'right'): row = TEXT['ask-town.both']['el'] + ': ' + TEXT[f"ask-town.path_{said(p, 'left')}"]['el']      # said once
    else: row = ', '.join(f"{TEXT['ask-town.side.' + p[d + '_side_is']]['el']}: {TEXT[f'ask-town.path_{said(p, d)}']['el']}" for d in SIDES if said(p, d))
    assert f'({m} μ.): {row}' in text or f"({m} μ.): {', '.join(reversed(row.split(', ')))}" in text
    assert TEXT['ask-town.ask_both' if TEXT['ask-town.ramps']['el'].split('{')[0] in text else 'ask-town.ask_guide']['el'] in text and 'https://walkable.cityofathens.gr/' in text and '2022' in text and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', text)

def test_a_street_where_only_the_path_is_missing_gets_a_letter_about_that(visit):
    for district in '1234567':
        only = lambda p: p['street_name'] in ONCE and walked(p) and p['district'] == district and all(p[f'survey_sidewalk_{d}_class_m'] == '>2.0' and not kinds(p, d) for d in SIDES) and 'none' in (said(p, 'left'), said(p, 'right'))
        if any(only(p) for p in ROWS): break
    page = visit(town=f'athens-{district}'); ready(page, False); p = stretch(page, district, only); text = letter(page); check(text, p)
    assert 'δυσκολεύει την κίνηση' not in text and TEXT['ask-town.ask_marked']['el'] not in text and TEXT['ask-town.ask_unknown']['el'] not in text and text.replace(OWN, '').count('https://walkable') == 1 and not page.problems

def test_a_letter_says_where_a_path_stops_after_what_is_in_the_way(visit):
    some = lambda p: p['street_name'] in ONCE and walked(p) and known(p) and any(kinds(p, d) for d in SIDES) and 'part' in (said(p, 'left'), said(p, 'right'))
    district = next(p['district'] for p in ROWS if some(p)); page = visit(town=f'athens-{district}'); ready(page, False); p = stretch(page, district, some); text = letter(page); check(text, p)
    assert text.index('τι δυσκολεύει') < text.index('όδευση τυφλών, δηλαδή') and not page.problems

def test_a_street_of_many_parts_names_three(visit):
    page = visit(town='athens-2', locale='el-GR'); ready(page, False); stretch(page, '2', lambda p: p['district'] == '2' and p['street_name'] == 'Ανδρέα Συγγρού' and 'none' in (said(p, 'left'), said(p, 'right'))); text = letter(page)
    block = text[text.index('όδευση τυφλών, δηλαδή'):]; assert TEXT['ask-town.guide_worst']['el'] in block and len(re.findall(r'^- .+ \([\d.]+ μ\.\): ', block, re.M)) == 3 and not page.problems

def test_a_letter_that_would_be_too_long_keeps_the_metres_and_leaves_out_the_parts(visit):
    """Acharnon has so much to report that the parts without a path would make its letter longer than 430 words."""
    page = visit(town='athens-6', locale='el-GR'); ready(page, False); stretch(page, '6', lambda p: p['street_name'] == 'Αχαρνών' and 'none' in (said(p, 'left'), said(p, 'right'))); text = letter(page)
    block = text[text.index('όδευση τυφλών, δηλαδή'):]; assert re.search(TEXT['ask-town.guide_none']['el'].replace('{n}', r'[\d.]+'), block) and not re.search(r'^- .+ \([\d.]+ μ\.\): ', block, re.M) and len(text.split()) <= 430 and not page.problems

def test_a_street_whose_paths_are_whole_is_not_complained_about(visit):
    fine = lambda p: p['street_name'] in ONCE and walked(p) and p['survey_sidewalk_left_class_m'] == '<1.0' and path(p, 'left') == 'none' and said(p, 'right') == 'whole'
    p = next((p for p in ROWS if fine(p)), None); assert p
    page = visit(town=f"athens-{p['district']}"); ready(page, False); stretch(page, p['district'], fine); assert 'whole length' in page.inner_text('#in-way') and 'τυφλών' not in letter(page) and not page.problems

# --- the texts for the council: one total, because the streets that they list have no wide side

def total(rows, lang):
    """The kilometres of sidewalk over 2 m wide without a path, and all where the survey looked for one, as the texts write them."""
    sides = [(p, d) for p in rows for d in SIDES if p[f'survey_sidewalk_{d}_class_m'] == '>2.0' and said(p, d)]
    return tuple(figure(sum(p['length_m'] for p, _ in some) / 1000, lang, 1) for some in ([x for x in sides if said(*x) == 'none'], sides))

def told(key, lang, rows): n, all_ = total(rows, lang); return TEXT[key][lang].replace('{n}', n).replace('{all}', all_).replace('{year}', '2022')

def test_the_question_for_the_council_gives_the_total_and_asks_about_it():
    asked = lambda town: json.loads((ROOT / f'_site/{town}-question.json').read_text(encoding='utf8'))
    for lang, parts in asked('athens').items():
        assert parts[1].split('\n')[-1] == told('question.text.guide', lang, town_files.inside(ROOT / 'data', ROWS)) and f"3. {TEXT['question.text.plan_guide'][lang]}" in parts[-3].split('\n') and TEXT['question.text.unread'][lang] not in parts[-3]
        assert TEXT['question.text.guide_source'][lang] in parts[-2].split('\n')      # the survey itself has more such kilometres, along pedestrian streets
        other = asked('rafina')[lang]; assert TEXT['question.text.guide_source'][lang] not in other[-2] and TEXT['question.text.unread'][lang] not in other[-3] and TEXT['question.text.plan_guide'][lang] not in other[-3]

@pytest.mark.parametrize('town, button, locale', [('athens-4', '#sum-print', 'el-GR'), ('athens-1', '#sum-print', 'en-GB'), ('athens-1', '#sum-all', 'el-GR')])
def test_the_report_gives_the_total_of_the_district_or_the_town_once(visit, town, button, locale):
    page = visit(town=town, locale=locale); assert len(report(page, button)) <= 4; line = page.locator('#paper .guide'); rows = [p for p in town_files.inside(ROOT / 'data', ROWS) if button == '#sum-all' or p['district'] == town[-1]]
    assert line.count() == 1 and flat(line.locator('b').text_content()) == flat(told('council.guide', locale[:2], rows)) and not page.problems

def test_the_report_of_a_town_whose_survey_did_not_look_says_nothing(visit):
    page = visit(town='rafina'); report(page); assert page.locator('#paper .guide').count() == 0 and not page.problems
