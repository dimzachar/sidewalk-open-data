"""What the maps of Chania mark at exact places, in the texts that a councillor uses: the report of the town, the question for the council and the ten worst streets."""
from collections import Counter
import html, json, re
import pytest
import build_worst as W
from test_report import report, section, streets, text as said_by
from test_spots import LENGTHS, PLACES, ROWS, SIDES, SITE, TEXT, amount, name, read
from test_worst import FILES, page_of, stretches

BY_ID = {p['id']: p for p in ROWS}
asked = lambda town: json.loads((SITE / f'{town}-question.json').read_text(encoding='utf8'))

def marks(rows, lang):
    """All marks on both sides of some stretches, in words: the places first, then the lengths, the most first."""
    n = Counter()
    for p in rows:
        for d in SIDES: n.update({k: amount(k, at) for k, at in read(p, d).items()})
    return ', '.join(name(k, n[k], lang) for kinds in (PLACES, LENGTHS) for k in sorted((k for k in kinds if k in n), key=lambda k: (-n[k], k)))

def vehicles(rows, key, lang):
    """The sentence about the vehicles parked illegally on the sidewalks of some stretches. A count is of a whole side of a block, so it counts once."""
    n = sum({p[f'survey_parked_block_{d}']: p[f'survey_parked_on_sidewalk_{d}'] for p in rows for d in SIDES if p[f'survey_parked_on_sidewalk_{d}']}.values()); assert n
    return TEXT[key][lang].replace('{n}', str(n)).replace('{year}', '2019')

def parked_in_town(lang):
    """The sentence of the report: all vehicles, the sides of blocks, and the three streets with the most."""
    blocks = {p[f'survey_parked_block_{d}']: (p[f'survey_parked_on_sidewalk_{d}'], p['street_name']) for p in ROWS for d in SIDES if p[f'survey_parked_on_sidewalk_{d}']}; on = Counter()
    for n, street in blocks.values(): on[street] += n
    most = sorted((s for s in on if s), key=lambda s: (-on[s], s))[:3]; spell = W.latin if lang == 'en' else str
    return TEXT['council.parked'][lang].replace('{n}', '150').replace('{sides}', str(len(blocks))).replace('{year}', '2019').replace('{most}', ', '.join(f'{spell(s)} ({on[s]})' for s in most))

def counted():
    """The stretches that each of the ten worst streets counts."""
    return [[BY_ID[i] for i in dict.fromkeys(i for i, _ in x['sides'])] for x in W.listed(FILES['chania'], stretches('chania'))]

def test_the_stretches_are_those_without_a_good_side():
    for x, rows in zip(W.listed(FILES['chania'], stretches('chania')), counted()):
        assert abs(sum(p['length_m'] for p in rows) - x['bad']) < 1 and all(p[f'survey_sidewalk_{d}_min_m'] < 1.5 for p in rows for d in SIDES), x['name']

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_list_names_the_marks_of_each_street_and_does_not_count_them(lang):
    main = re.search(rf'<main lang="{lang}".*?</main>', page_of('chania'), re.S)[0]; rows = re.findall(r'<li><details class="fold"><summary><span class="place">.*?</details></li>', main, re.S); head, tail = TEXT['worst.spots'][lang].split('{all}'); assert len(rows) == 10
    for row, on in zip(rows, counted()): assert [html.unescape(v) for v in re.findall(r'<p class="marked">(.*?)</p>', row)] == ([(head + marks(on, lang) + tail).replace('..', '.')] if marks(on, lang) else [])
    plain = html.unescape(main); assert TEXT['worst.note.spots'][lang].replace('{year}', '2019') in plain and TEXT['worst.note_spots'][lang].split('{year}')[1] in plain and TEXT['worst.note'][lang].split('{year}')[1] not in plain

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_question_adds_up_its_five_streets_and_gives_the_year_and_claims_no_width(lang):
    whole = asked('chania')[lang]; line = whole[3]; on = [p for rows in counted()[:5] for p in rows]
    assert line == TEXT['question.text.spots'][lang].replace('{all}', marks(on, lang)).replace('{year}', '2019').replace('..', '.') + ' ' + vehicles(on, 'question.text.parked', lang)
    assert TEXT['way.source.chania'][lang] in whole[-2] and {'en': 'They are from 2019', 'el': 'Δείχνουν την κατάσταση του 2019'}[lang] in line and {'en': 'what width is left', 'el': 'πόσο πλάτος μένει'}[lang] in line

@pytest.mark.parametrize('lang', ['en', 'el'])
def test_the_question_asks_what_will_be_done_about_vehicles_on_the_sidewalk_and_names_the_count(lang):
    whole = asked('chania')[lang]; assert '\n3. ' + TEXT['question.text.stop_parking'][lang] in whole[-3] and TEXT['way.parked_source.chania'][lang] in whole[-2]
    for town in ('athens', 'rafina'): assert TEXT['question.text.stop_parking'][lang] not in '\n'.join(asked(town)[lang])

def test_other_towns_say_nothing_about_it():
    assert 'class="marked"' not in page_of('rafina')
    for town in ('athens', 'rafina'):
        assert all(TEXT['worst.note.spots'][l].split('{year}')[0] not in html.unescape(page_of(town)) and TEXT['question.text.spots'][l].split('{all}')[0] not in '\n'.join(asked(town)[l]) for l in ('en', 'el'))

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_report_names_them_for_the_streets_to_look_at_first_on_four_pages(visit, lang, locale):
    page = visit(town='chania', locale=locale); assert len(report(page)) <= 4; fix = section(page, 'fix'); lines = fix.locator('tbody tr'); seen = 0; clean = lambda v: re.sub(r'<.*?>', '', v).replace('\xa0', ' ')
    for i, street in enumerate(streets(fix)):
        # "Fix first" judges a stretch by its better side: where both are known, or one is wide enough
        on = [p for p in ROWS if W.latin(p['street_name'] or '') == street or p['street_name'] == street]; on = [p for p in on if not p['survey_pedestrian_street'] and p['road_class'] not in ('pedestrian', 'steps') and (None not in (w := [p[f'survey_sidewalk_{d}_min_m'] for d in SIDES]) or max(v or 0 for v in w) >= 1.5)]
        way = lines.nth(i).locator('.hinder'); want = marks(on, lang); assert way.count() == bool(want), street
        if want: seen += 1; assert clean(said_by(way)) == clean(TEXT['council.spots'][lang]).replace('{all}', want), street
    assert clean(said_by(fix.locator('.parked'))) == clean(parked_in_town(lang))
    note = clean(said_by(fix)); assert seen > 5 and note.count(TEXT['council.spots_note'][lang].replace('{year}', '2019')) == 1 and TEXT['council.way_note'][lang].split('(')[0] not in note and 'undated' not in note
    assert clean(said_by(section(page, 'question').locator('.un'))).count(TEXT['question.text.spots'][lang].split('{all}')[0]) == 1 and not page.problems
