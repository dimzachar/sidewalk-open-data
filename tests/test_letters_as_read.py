"""The letters to the municipalities as the official reads them who gets one: what is asked comes first and once, a part can be found, and no line contradicts another."""
import json, re
from pathlib import Path
import pytest
import town_files
from shapely.geometry import LineString, Point
from pyproj import Transformer
from conftest import find
from test_letters_say_more import KINDS, letters, read
from test_map import ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
BOX = '#feature-street-ask-town'
POINTS = ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform

def opened(visit, town, street):
    page = ready(visit(town=town), False); find(page, street); page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body')
    both = {'el': page.input_value('#ask-body'), 'en': page.locator('#ask-english').text_content()}; assert not page.problems
    return both

def test_the_texts_that_are_put_together_exist():
    assert {k for k in TEXT if k.startswith('ask-town.side.')} == {f'ask-town.side.{d}' for d in POINTS} and {k for k in TEXT if k.startswith('ask-town.path_')} == {f'ask-town.path_{v}' for v in ('none', 'part', 'whole')}

def asked_first(text, asks, forward):
    """The request is above every figure, and the letter has it once."""
    head = text.split('\n\n')[:4]; body = '\n\n'.join(head); assert any(a in body for a in asks) and body.count(forward) == text.count(forward) == 1
    assert 'http' not in body.split(forward)[0] and not re.search(r'\d+ (μ\.|m)', body.split(forward)[0])
    for a in asks: assert text.count(a) <= 1

@pytest.mark.parametrize('town, street', [('rafina', 'Μαραθώνος'), ('irakleio', 'Ηρακλείου'), ('chania', 'Σελίνου'), ('athens-6', 'Αχαρνών')])
def test_the_letter_about_a_street_asks_before_it_gives_figures(visit, town, street):
    for l, text in opened(visit, town, street).items():
        asked_first(text, [TEXT[f'ask-town.{k}'][l] for k in ('ask', 'ask_marked', 'ask_state', 'ask_unknown')], TEXT['ask-town.forward'][l])
        assert not re.search(r'πεζοδρόμιο: χωρίς|sidewalk: no sidewalk|πεζοδρόμιο: δεν υπάρχει', text)      # "north sidewalk: no sidewalk"

@pytest.mark.parametrize('kind', KINDS)
def test_the_letter_about_a_place_asks_before_it_gives_figures(visit, kind):
    x = next(p for p in read(kind, 'rafina')['places'] if p['streets'])
    for l, text in letters(visit, kind, 'rafina', x).items(): asked_first(text, [TEXT[f'{kind}.ask'][l]], TEXT['school.forward'][l])

def test_a_part_without_named_crossings_is_given_by_a_point_on_the_street(visit):
    """Three parts called "part of the street" could not be told apart, or found."""
    lines = [LineString([to_m(*c) for c in f['geometry']['coordinates']]) for f in json.loads((ROOT / 'data/rafina.geojson').read_text(encoding='utf8'))['features'] if f['properties']['street_name'] == 'Μαραθώνος']
    for l, text in opened(visit, 'rafina', 'Μαραθώνος').items():
        found = re.findall(TEXT['ask-town.part'][l].replace('{at}', r'(\d+\.\d{5}), (\d+\.\d{5})'), text); assert found and len(set(found)) == len(found)
        for lat, lon in found: at = Point(to_m(float(lon), float(lat))); assert min(line.distance(at) for line in lines) < 25

def test_two_widths_without_a_side_are_said_to_be_of_two_sides(visit):
    for l, text in opened(visit, 'irakleio', 'Ηρακλείου').items():
        rows = [r for r in text.split(TEXT['ask-town.worst'][l] + '\n')[1].split('\n\n')[0].split('\n')]; assert len(rows) == 3
        pair = re.escape(TEXT['ask-town.pair'][l]).replace(r'\{a\}', '.+').replace(r'\{b\}', '.+'); assert all(re.search(rf"\): ({pair}|{TEXT['ask-town.both'][l]}: .+)$", r) for r in rows)

def test_sidewalks_in_good_condition_are_not_called_the_worst(visit):
    """Agias Varvaras is in good condition from end to end, and is named for the vehicles parked there."""
    for l, text in opened(visit, 'dafni-ymittos', 'Αγίας Βαρβάρας').items(): assert TEXT['ask-town.state_worst_parked'][l] in text and TEXT['ask-town.state_worst'][l] not in text and TEXT['condition.good'][l] in text
