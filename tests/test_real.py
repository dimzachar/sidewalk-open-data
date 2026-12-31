"""One line in the same words everywhere says whether a width is real, and when somebody recorded it, or only planned: on the card of a street and beside the colours of the map."""
import json, re
from pathlib import Path
import pytest
import town_files
from conftest import choose, tap
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data'); TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
REAL = {n for n, t in TOWNS.items() if {'walk', 'road'} & set(t['views'])}

def test_every_recorded_town_says_when():
    """A town with a survey has when.<town>. One whose widths were measured on a drawing says so instead."""
    assert {n for n in TOWNS if f'when.{n}' in TEXT} == {n for n in REAL if 'surveyed' in TOWNS[n] and f'real.{n}' not in TEXT}
    for n in TOWNS:
        if f'when.{n}' in TEXT: assert re.match('(by|in|from) ', TEXT[f'when.{n}']['en']) and re.search('20[12][0-9]', TEXT[f'when.{n}']['el']), n

def test_the_year_is_that_of_the_data():
    """The newest date that a town's streets have is in its text, and "by" stands before one that is only the date of the plan."""
    for n in REAL:
        if f'when.{n}' not in TEXT: continue
        rows = json.loads((ROOT / f"data/{TOWNS[n].get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']
        years = {f['properties'][k][:4] for f in rows for k in ('survey_date', 'survey_road_date') if f['properties'].get(k)}
        said = set(re.findall('20[0-9]{2}', TEXT[f'when.{n}']['en']))
        assert years <= said and (years or TOWNS[n]['surveyed'] == 'undated' and TEXT[f'when.{n}']['en'].startswith('by ')), n

@pytest.mark.parametrize('town, line, after', [
    ('chania', 'Real widths, recorded from summer to autumn 2019', 'They may have changed since.'), ('pyli', 'Real widths, recorded in 2025', 'They may have changed since.'),
    ('kalamaria', 'Real widths, measured by this site on the municipality’s undated map', 'They may have changed since.'),
    ('patras', 'Planned widths, only what the city plan foresees', 'Today’s street may be different.')])
def test_the_card_and_the_colours_say_the_same(visit, town, line, after):
    page = ready(visit()); choose(page, town); page.wait_for_function("t => document.getElementById('keys').innerText.includes(t)", arg=f'{line}. {after}')
    card = tap(page, line); assert after in card and '{' not in card and not page.problems

def test_both_kinds_in_one_town(visit):
    page = ready(visit()); choose(page, 'chania'); page.click('#m-plan')
    page.wait_for_function("() => document.getElementById('keys').innerText.includes('Real widths, recorded from summer to autumn 2019, against the planned ones.')")
    page.click('#m-steps'); page.wait_for_function("() => !document.getElementById('keys').innerText.includes('Real widths')"); assert not page.problems

def test_greek(visit):
    page = ready(visit(locale='el-GR')); choose(page, 'patras')
    page.wait_for_function("() => document.getElementById('keys').innerText.includes('Προβλεπόμενα πλάτη, μόνο ό,τι ορίζει το σχέδιο πόλης. Ο δρόμος σήμερα μπορεί να είναι διαφορετικός.')")
