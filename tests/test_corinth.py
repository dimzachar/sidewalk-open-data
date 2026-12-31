"""Corinth: metres on the cross-sections of a drawing, beside the widths of the city plan."""
import csv, json, re, sys
from collections import Counter
import numpy as np
import pytest
from shapely.geometry import LineString, Point
from conftest import choose, views
from picture_town import ROOT, Town
from test_map import colours, ready
from test_ask_town import opened as letter
from test_report import report
sys.path.insert(0, str(ROOT / 'scripts'))
import build_city_plan as plans, build_corinth as build, map_layer as ml

TOWN = Town('corinth'); ROWS = TOWN.rows; SECTIONS = {n: (ends, parts, widths) for n, ends, parts, widths in build.sections(ROOT / 'data')}
LEFT, RIGHT = ([f'survey_sidewalk_{s}_{m}_m' for m in ('min', 'max')] for s in ('left', 'right')); ROAD, PLAN = 'survey_road_width_m', 'city_plan_street_width_m'
km = lambda test: sum(p['length_m'] for p in ROWS if test(p)) / 1000
known = lambda p: p['survey_section'] is not None

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/corinth.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]
    assert len({p['id'] for p in ROWS}) == len(ROWS)

def test_every_width_of_today_stands_on_its_section_of_the_drawing():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', ROAD, *LEFT, *RIGHT, PLAN, 'clear_passage_m'}
    for f in TOWN.features:
        p = f['properties']; walks = [p[LEFT[0]], p[RIGHT[0]]]
        assert p['clear_passage_m'] is None and walks == [p[LEFT[1]], p[RIGHT[1]]]
        assert (p['survey_date'], p['best_evidence'], p['confidence']) == (('2024', 'survey', 'medium') if known(p) else ('2024' if p['survey_sidewalk_left_guide_path'] or p['survey_sidewalk_right_guide_path'] else None, 'unknown', None)), p['id']
        if not known(p): assert walks == [None, None] and p[ROAD] is None, p['id']; continue
        ends, parts, widths = SECTIONS[p['survey_section']]; line = LineString([ml.to_metres(*c) for c in f['geometry']['coordinates']])
        here = Point(ends.mean(0)); assert here.hausdorff_distance(line) < build.FAR + 1 or line.distance(here) < 15, p['id']
        assert p[ROAD] in [None, *(w for k, w in zip(parts, widths) if k == 'R')] and any(w is not None for w in (p[ROAD], *walks))
        # the first end of the section lies on the side whose sidewalk has its first figure
        (ax, ay), (bx, by) = line.coords[0], line.coords[-1]; ux, uy = ends[1] - ends[0]; first, last = walks if (bx - ax) * uy - (by - ay) * ux < 0 else walks[::-1]
        assert first in (None, widths[0] if parts[0] == 'S' else None) and last in (None, widths[-1] if parts[-1] == 'S' else None), p['id']

def test_a_plan_is_never_taken_for_today():
    assert 'corinth' in plans.SURVEYED and 'corinth' not in plans.TOWNS and TOWN.file['map']['plan_alone']
    for p in ROWS: assert (p[PLAN] is None) == (p['plan_state'] is None) == (p['plan_readings'] is None) and (p[PLAN] is None or p['plan_readings'] >= plans.FEWEST), p['id']
    source = TOWN.file['sources']; assert source['corinth']['url'] == build.FOLDER and 'tee.gov.gr' in source['corinth_plan']['url']

def test_the_texts_give_the_lengths_in_the_data():
    walk, road, plan = round(km(lambda p: p[LEFT[0]] or p[RIGHT[0]])), round(km(lambda p: p[ROAD])), round(km(lambda p: p[PLAN])); t = TOWN.file['text']; assert km(known) == km(lambda p: p[ROAD] or p[LEFT[0]] or p[RIGHT[0]])
    for lang in ('en', 'el'):
        for text in (t['from.corinth'][lang] + t['from.corinth_plan'][lang], TOWN.file['open_data']['town']['coverage'][lang]): assert all(f'{n} ' in text for n in (walk, road, plan)), text

def test_streets_looked_at_on_the_drawing():
    """Read by eye: the sidewalks of these sections, by the side of the street they are on."""
    at = {}
    for p in ROWS:
        if known(p): at.setdefault(p['survey_section'], set()).add((frozenset({(p['left_side_is'], p[LEFT[0]]), (p['right_side_is'], p[RIGHT[0]])}), p[ROAD]))
    seen = Counter(v for found in at.values() for v in found)
    assert seen[frozenset({('north-east', 1.8), ('south-west', 1.9)}), 7.2] and seen[frozenset({('north-west', 4.1), ('south-east', 4.0)}), 12.8]

# --- the reading, on made-up lines

def test_the_figures_of_a_section_are_told_apart():
    for v, parts in (([7.0], 'R'), ([1.4, 6.5], 'SR'), ([7.6, 1.55], 'RS'), ([2.0, 7.2, 1.8], 'SRS'), ([10.0, 7.0, 5.0], 'RIR'), ([2.0, 1.6, 12.2, 2.4], 'SCRS'), ([1.5, 10.6, 6.5, 4.5], 'SRIR'),
                     ([4.0, 7.5, 1.2, 7.0, 4.05], 'SRIRS'), ([4.8, 2.2, 5.3, 1.7, 6.0], '?????'), ([3.0, 1.8, 6.2, 1.9, 7.5, 3.0], 'SCRIRS')): assert build.kinds(v) == parts, v
    assert all(parts == build.kinds(widths) for _, parts, widths in SECTIONS.values())

def survey(parts, widths, *streets, at=30, n=1):
    lines = [LineString(s) for s in streets]; half = sum(widths) / 2
    return {k: tuple(v[c] for c in (ROAD, LEFT[0], RIGHT[0])) for k, v in build.survey([(n, np.array([[at, -half], [at, half]]), parts, widths)], lines).items() if v}

def test_left_and_right_follow_the_direction_of_the_street():
    assert survey('SRS', [2.0, 7.0, 1.5], [(0, 0), (60, 0)]) == {0: (7.0, 1.5, 2.0)}       # the section starts in the south, which is on the right of a street to the east
    assert survey('SRS', [2.0, 7.0, 1.5], [(60, 0), (0, 0)]) == {0: (7.0, 2.0, 1.5)}

def test_a_width_does_not_go_round_a_corner():
    assert set(survey('SRS', [2.0, 7.0, 1.5], [(0, 0), (60, 0)], [(60, 0), (60, 30)])) == {0}
    assert set(survey('SRS', [2.0, 7.0, 1.5], [(0, 0), (60, 0)], [(90, 20), (60, 0)])) == {0, 1}      # a bend of 34 degrees
    where = {p['id']: p['survey_section'] for p in ROWS}; assert where['cor-366812263-0'] == 57 and where['cor-65066708-10'] is None and where['cor-661039173-0'] is None

def test_two_roads_have_only_their_outer_sidewalks():
    assert survey('SRIRS', [2.0, 7.0, 1.0, 6.0, 3.0], [(0, -5), (60, -5)], [(0, 4), (60, 4)]) == {0: (7.0, None, 2.0), 1: (6.0, 3.0, None)}
    assert survey('SRIRS', [2.0, 7.0, 1.0, 6.0, 3.0], [(0, 0), (60, 0)]) == {0: (None, 3.0, 2.0)}      # one line for both roads

def test_a_section_ends_at_the_junctions_and_after_100_metres():
    side = [(60, 0), (60, 50)]
    assert set(survey('R', [7.0], [(0, 0), (60, 0)], [(60, 0), (120, 0)], side)) == {0}
    assert set(survey('R', [7.0], *([(x, 0), (x + 60, 0)] for x in range(0, 300, 60)))) == {0, 1}
    assert set(survey('R', [7.0], [(0, 0), (240, 0)])) == {0}      # the long stretch that the section stands on
    assert not survey('?????', [4.8, 2.2, 5.3, 1.7, 6.0], [(0, 0), (60, 0)]) and not survey('R', [7.0], [(30, -20), (30, 20)])      # a street along the section

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = ready(visit()); choose(page, 'corinth'); page.wait_for_function("document.getElementById('ttl').textContent.includes('Corinth')"); ready(page)
    assert {'walk', 'road', 'plan'} <= views(page) and colours(page) > 2 and 'cross-section' in page.inner_text('#about-corinth') and not page.problems

def test_the_town_is_all_greek_on_a_phone(visit): TOWN.check_greek(visit, {'DENCO'})

def test_what_was_rebuilt_since_the_drawing_is_said_in_the_letters(visit):
    since, notes = TOWN.file['text']['since.corinth'], TOWN.file['text']['read.corinth_rebuilt']; assert 'read.corinth_rebuilt' in TOWN.file['about']['read'] and all(d in x for x in since.values() for d in ('50/2026', '134/2026'))
    assert all(re.findall(r'href="https://([^/]+)/[^"]*-(\d+)-2026-', x) == [('korinthos.gr', '134'), ('korinthos.gr', '50')] and x.count('href=') == 2 for x in notes.values())      # the municipality's own pages, which name no street
    page = ready(visit(town='corinth', locale='en-GB'), False); letter(page, 'Αποστόλου Παύλου')
    assert since['el'] in page.input_value('#ask-body') and since['en'] in page.locator('#ask-english').text_content() and not page.problems

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_the_council_is_asked_whether_the_two_extended_projects_are_finished(visit, locale):
    lang = locale[:2]; text = json.loads((ROOT / '_site/corinth-question.json').read_text(encoding='utf8'))[lang]; asked = [x for x in text[2].split('\n') if '134/2026' in x]
    assert len(asked) == 1 and '50/2026' in asked[0] and asked[0].endswith({'el': ';', 'en': '?'}[lang]) and all(f'-{n}-2026-' in text[-2] for n in (134, 50))
    whole = '\n'.join(text); assert not re.search(r'\blate\b|overdue|unfinished|delay|εκπρόθεσμ|καθυστ|ημιτελ', whole) and 'Παύλου' not in whole      # no page of the municipality says so, or names a street
    page = ready(visit(town='corinth', locale=locale)); sheets = report(page); assert len(sheets) <= 4 and '134/2026' in ' '.join(p.get_text() for p in sheets) and not page.problems
