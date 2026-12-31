"""The card says that a street is steps or a pedestrian street, with its source, and a town without sidewalk widths says how many km are steps."""
import re
from pathlib import Path
import again
import pytest
import town_files
from conftest import painted
from test_map import TEXT, english, ready
from test_streets_next_town import opened

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
def rows(town): return [p for f in again.read(ROOT / f"data/{TOWNS[town].get('file', 'segments')}.geojson")['features'] if (p := f['properties'])['settlement'] == town]
def surveyed(p): return p.get('survey_steps') or p.get('survey_pedestrian_street') and p.get('road_class') != 'steps'

def test_every_such_stretch_has_a_line_in_openstreetmap():
    for town in TOWNS:
        assert all(re.fullmatch('[0-9]+', str(p['osm_way'])) for p in rows(town) if p.get('road_class') in ('steps', 'pedestrian') and not surveyed(p)), town

@pytest.mark.parametrize('town, kind, locale', [('kastoria', 'steps', 'el-GR'), ('mytilene', 'steps', 'en-GB'), ('patras', 'pedestrian', 'el-GR'), ('agios-nikolaos', 'steps', 'en-GB')])
def test_the_card_says_it_and_names_its_source(visit, town, kind, locale):
    p = next(p for p in rows(town) if p.get('road_class') == kind and p['street_name'] and not surveyed(p)); page = opened(visit, town, p, locale=locale)
    line = page.locator('#on-foot'); assert line.is_visible() and TEXT[f'class.{kind}'][locale[:2]] in line.inner_text()
    assert line.locator('a').get_attribute('href') == f"https://www.openstreetmap.org/way/{p['osm_way']}"
    assert (locale == 'en-GB' or not english(page)) and not page.problems

def test_a_street_for_cars_has_no_such_line(visit):
    page = opened(visit, 'kastoria', next(p for p in rows('kastoria') if p['street_name'] and p['road_class'] not in ('steps', 'pedestrian')))
    assert page.locator('#on-foot').count() == 0 and not page.problems

def test_what_a_survey_says_itself_is_not_said_twice(visit):
    page = opened(visit, 'athens', next(p for p in rows('athens') if p.get('survey_steps') and p.get('road_class') == 'steps' and p['street_name']))
    assert page.locator('#on-foot').count() == 0 and 'steps' in page.inner_text('#card') and not page.problems

@pytest.mark.parametrize('town, locale', [('kastoria', 'el-GR'), ('syros-ermoupoli', 'en-GB')])
def test_a_town_without_sidewalk_widths_says_how_many_km_are_steps(visit, town, locale):
    page = ready(visit(locale=locale, town=town), False); km = sum(p['length_m'] for p in rows(town) if p['road_class'] == 'steps') / 1000
    for lang in (locale[:2], 'en' if locale[:2] == 'el' else 'el'):
        said = page.inner_text('#no-fix'); assert said == f"{TEXT['fix.planned'][lang]} {TEXT['on-foot.town'][lang].replace('{km}', f'{km:.1f}'.replace('.', ',' if lang == 'el' else '.'))}"       # once, also after the language changes
        page.click('#lang')
    assert not page.problems

def test_no_figure_where_no_steps_are_recorded_and_none_beside_measured_sidewalks(visit):
    page = ready(visit(town='grevena'), False); assert page.inner_text('#no-fix') == TEXT['fix.planned']['en'] and not page.problems
    page = ready(visit(town='athens-1'), False); assert page.locator('#no-fix').is_hidden()

@pytest.mark.parametrize('town, locale', [('dafni-ymittos', 'el-GR'), ('agios-nikolaos', 'en-GB')])
def test_steps_that_a_survey_calls_a_pedestrian_street_are_still_named(visit, town, locale):
    p = next(p for p in rows(town) if p['road_class'] == 'steps' and p['survey_pedestrian_street']); page = opened(visit, town, p, locale=locale); lang = locale[:2]
    assert TEXT['class.steps'][lang] in page.inner_text('#on-foot') and TEXT['survey.pedestrian'][lang] in page.inner_text('#card dl') and not page.problems

@pytest.mark.parametrize('said', [True, False])
def test_a_plan_is_the_source_only_of_what_it_says(visit, said):
    """Chalandri's plan draws some pedestrian streets. Others are known from OpenStreetMap alone, and the card must not name the plan for them."""
    p = next(p for p in rows('chalandri') if p['road_class'] == 'pedestrian' and p['street_name'] and bool(p['survey_pedestrian_street']) == said); page = opened(visit, 'chalandri', p)
    assert (TEXT['survey.type']['en'] in page.locator('#card dt').all_inner_texts()) == said and page.locator('#on-foot').count() == (not said) and not page.problems

DARK = """() => { const c = document.querySelector('.leaflet-roads-pane canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;
  for (let i = 0; i < d.length; i += 4) n += d[i + 3] > 200 && d[i] < 60 && d[i + 1] < 70 && d[i + 2] < 80; return n; }"""

def test_steps_are_drawn_with_short_lines_across_and_can_be_hidden(visit):
    page = ready(visit(390, 844, locale='el-GR', town='kastoria'), False); key = page.locator('#k-stairs'); km = sum(p['length_m'] for p in rows('kastoria') if p['road_class'] == 'steps') / 1000
    assert key.locator('b').all_inner_texts() == [TEXT['on-foot.key']['el'], f'{km:.1f} χλμ.'.replace('.', ',', 1)]
    last = page.locator('#keys .k').last.bounding_box(); assert last['y'] + last['height'] <= 844, 'the colours do not fit on the first screen'
    painted(page); drawn = page.evaluate(DARK); key.click(); painted(page)
    assert key.get_attribute('aria-pressed') == 'false' and page.evaluate(DARK) < drawn / 4 and drawn > 500
    key.click(); painted(page); assert page.evaluate(DARK) == drawn and not page.problems

@pytest.mark.parametrize('town', ['grevena', 'agios-nikolaos'])
def test_no_line_in_the_key_without_steps_or_beside_measured_sidewalks(visit, town):
    page = ready(visit(town=town), False); assert page.locator('#keys .k').count() and page.locator('#k-stairs').count() == 0 and not page.problems
