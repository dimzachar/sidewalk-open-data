"""Paionia: a class for each sidewalk of the main streets of three towns, read from the pictures of its accessibility plan."""
import json, sys
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString
from picture_town import ROOT, WALKS, Town
from test_ask_town import opened as letter
from test_map import ready
sys.path.insert(0, str(ROOT / 'scripts'))
import build_paionia as build, read_sides

TOWN = Town('paionia'); CLASSES = list(build.CLASSES.values())

def test_every_width_is_a_class_of_the_maps_and_unknown_stays_blank():
    TOWN.check_data(dict.fromkeys(WALKS, CLASSES))
    source = TOWN.file['sources'][TOWN.file['map']['source']]
    assert source['url'] == build.MAPS and build.MAPS.startswith('https://paionia.gov.gr/') and 'maps Π.1.4' in source['title']
    assert {p['survey_date'] for p in TOWN.rows} == {'2023-02', None} and TOWN.file['map']['surveyed'] == '2023-02'

def test_only_the_streets_that_the_plan_rates_have_a_class():
    assert {p['osm_way'] for p in TOWN.rows if p['survey_date']} <= build.RATED
    assert 11000 < sum(v for k, v in TOWN.metres(WALKS).items() if k) < 13500

def test_the_streets_have_the_widths_that_the_report_describes():
    """Pages 70 to 72: Megalou Alexandrou about 3.85 m, Kyprou 0.60 to 0.80 m, Stadiou about 2.90 m."""
    for street, name in (('Μεγάλου Αλεξάνδρου', '>3.0'), ('Κύπρου', '<1.5'), ('Σταδίου', '2.1-3.0')): assert TOWN.main_class(WALKS, street) == name, street

def test_a_side_is_the_side_of_the_map():
    """Looked at on the maps: Olympiados in Axioupoli has the stadium and a narrow sidewalk on its east, and none on its west."""
    sides = [{p['left_side_is']: p[WALKS[0]], p['right_side_is']: p[WALKS[1]]} for p in TOWN.rows if p['osm_way'] == 182243066 and '<1.5' in (p[WALKS[0]], p[WALKS[1]])]
    assert len(sides) >= 3 and all(s == {'east': '<1.5', 'west': 'none'} for s in sides)

# --- the reading, on a made-up map

STREET, A = LineString([(40, -100), (240, -100)]), np.array([[1, 0], [0, 1], [0, 0]], float)

def read(draw):
    im = Image.new('RGB', (280, 200), (232, 232, 232)); pen = ImageDraw.Draw(im); pen.rectangle((0, 92, 280, 108), fill=(255, 255, 255))
    for y in (92, 108): pen.line((0, y, 280, y), fill=(115, 115, 115), width=3)          # the outlines of the blocks
    draw(pen); frame, build.FRAME = build.FRAME, (0, 0, 280, 200)
    try: rgb = build.sheet(np.array(im))
    finally: build.FRAME = frame
    k = {s: read_sides.settle(v) for s, v in read_sides.sides(rgb, list(build.CLASSES), A, STREET, build.WINDOW).items()}
    return {s: None if v is None else CLASSES[v] for s, v in k.items()}

COLOUR = {v: k for k, v in build.CLASSES.items()}
def dots(pen, y, least=40, most=240): [pen.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(168, 168, 168)) for x in range(least, most, 11)]

def test_a_line_and_a_row_of_dots_are_read_and_an_outline_is_not():
    for name in CLASSES[:-1]: assert read(lambda pen: (pen.line((40, 92, 240, 92), fill=COLOUR[name], width=10), dots(pen, 108))) == {1: name, -1: 'none'}
    assert read(lambda pen: None) == {1: None, -1: None}

def test_what_is_not_clear_stays_blank():
    half = lambda pen: (pen.line((40, 92, 140, 92), fill=COLOUR['<1.5'], width=10), pen.line((140, 92, 240, 92), fill=COLOUR['>3.0'], width=10))
    covered = lambda pen: (pen.line((40, 92, 240, 92), fill=COLOUR['<1.5'], width=10), pen.ellipse((70, 40, 200, 170), fill=(44, 111, 157)))
    assert read(half)[1] is None and read(covered)[1] is None

# --- the page

def test_a_visitor_opens_the_town(visit):
    page = TOWN.visit(visit, TOWN.narrow('none', '<1.5'))
    assert 'Goumenissa' in page.inner_text('#about-paionia') + page.inner_text('body')

def test_each_of_the_three_towns_is_found_by_its_name(visit):
    page = ready(visit())
    for name in ('Goumenissa', 'Αξιούπολη', 'Πολύκαστρο'):
        page.fill('#town', name); page.locator('#a-paionia').wait_for()

def test_the_town_is_all_greek_on_a_phone(visit): TOWN.check_greek(visit)

def test_what_was_built_since_the_plan_is_said_everywhere(visit):
    texts = {k: TOWN.file['text'][f'{k}.paionia'] for k in ('lead', 'since', 'question.text.built')}
    for lang in ('el', 'en'): assert all('394/2026' in x for x in [*(v[lang] for v in texts.values()), TOWN.file['finding']['why'][lang]])
    page = ready(visit(town='paionia', locale='en-GB'), False); letter(page, 'Κύπρου')
    assert texts['since']['el'] in page.input_value('#ask-body') and texts['since']['en'] in page.locator('#ask-english').text_content() and not page.problems

def test_a_letter_about_goumenissa_leaves_out_what_was_built_in_the_other_two(visit):
    since = TOWN.file['text']['since.paionia']; inside = [p for p in TOWN.file['map']['apart'] if p.get('built')]; assert [p['en'] for p in inside] == ['Axioupoli', 'Polykastro'] and 'Goumenissa' not in since['en']
    page = ready(visit(town='paionia', locale='en-GB'), False); letter(page, 'Ροδόπουλου')
    assert page.input_value('#ask-body') and '394/2026' not in page.input_value('#ask-body') + page.locator('#ask-english').text_content() and not page.problems
    for kind in ('school', 'hospital'):
        town = json.loads((ROOT / f'_site/{kind}/paionia.json').read_text(encoding='utf8')); named = [p for p in town['places'] if p['name']]
        assert named and all(bool(p.get('same')) == ('Γουμένισσας' in p['name']) for p in named), kind
        for p in (p for p in town['places'] if p['streets']):
            page = visit(town=''); page.goto(f"{page.site}{kind}#paionia/{p['at'][0]},{p['at'][1]}"); page.wait_for_function("document.getElementById('body')?.value")
            assert ('394/2026' in page.input_value('#body')) == ('same' not in p), p['name']

def test_the_names_of_the_streets_are_in_greek_letters():
    assert not [n for n in {p['street_name'] for p in TOWN.rows if p['street_name']} if any('a' <= c.lower() <= 'z' for c in n)]
