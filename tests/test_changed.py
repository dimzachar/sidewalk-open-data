"""Streets where something changed after the recording and no source says that it is finished (data/changed/): the card says so, and nothing else of the town changes."""
import json

import pytest

import town_files
from conftest import ROOT, stretch

DATA = str(ROOT / 'data')
CHANGED, TOWN = town_files.changed(DATA), 'agios-nikolaos'
ROWS = {f['properties']['id']: f['properties'] for f in json.load(open(f'{DATA}/segments.geojson', encoding='utf8'))['features'] if f['properties']['settlement'] == TOWN}
TEXTS = json.load(open(ROOT / 'site/text/changed.json', encoding='utf8'))


def those(what): return {i for i, x in CHANGED.items() if x == (TOWN, what)}


def test_each_note_has_a_text_with_a_link_and_lies_on_streets_of_its_town():
    assert those('seafront') | those('square') <= set(ROWS)
    for _, what in CHANGED.values():
        for text in TEXTS[f'changed.{what}'].values(): assert '<a href="https://' in text
    assert not set(CHANGED) & set(town_files.rebuilt(DATA))      # a street is one or the other


def test_the_notes_lie_where_the_municipality_says():
    """The seafront is the part that its plan for two-way traffic is about. The south-east side of the square keeps its traffic, and what the map already has as pedestrian or steps did not change."""
    assert those('seafront') == {i for i, p in ROWS.items() if p['planned_source'] == 'seafront'}
    assert {ROWS[i]['street_name'] for i in those('square')} == {'Ελευθερίου Βενιζέλου', '28ης Οκτωβρίου', 'Αρκαδίου', 'Γαβριήλ', 'Θέμιδος', 'Κλυτωνύμου', 'Δαμασκηνού'}
    assert '81c71713-0000' not in CHANGED and not {ROWS[i]['road_class'] for i in those('square')} & {'pedestrian', 'steps'}


@pytest.mark.parametrize('locale, sea, square', [('en-GB', 'Works announced for November 2026', 'Pedestrian since 15 December 2026'), ('el-GR', 'Ανακοινώθηκαν έργα για τον Νοέμβριο του 2026', 'Πεζόδρομος από τις 15 Δεκεμβρίου 2026')])
def test_the_card_says_what_changed_and_keeps_the_widths(visit, locale, sea, square):
    page = visit(locale=locale)
    for what, says, links in (('seafront', sea, 1), ('square', square, 2)):
        stretch(page, TOWN, lambda p: p['id'] in those(what) and p['survey_sidewalk_left_class_m']); note = page.locator('#changed')
        assert says in note.inner_text() and note.locator('a[href^="https://www.agiosnikolaos.gr/2026/"]').count() == links
        assert page.locator('#fits').count() and not page.locator('#rebuilt').count()
    stretch(page, TOWN, lambda p: p['id'] == '81c71713-0000'); assert not page.locator('#changed').count()
    assert not page.problems
