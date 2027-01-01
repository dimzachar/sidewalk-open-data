"""The first line of a street's card: whether a sidewalk of this stretch is wide enough for a wheelchair (site/fit.js). Worked out again here from the dataset."""
import re
from pathlib import Path
import again
import pytest
import town_files
from conftest import press, stretch
from test_map import ready
from test_who_fits import REBUILT, judge, side

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
NEED = 0.9

def gone(p, d):
    """No sidewalk. The widest point decides: one of 0 to 1.5 m is missing only in places."""
    if p.get(f'survey_sidewalk_{d}_class_m'): return p[f'survey_sidewalk_{d}_class_m'] == 'none'
    return not any(p.get(k) for k in (f'survey_sidewalk_{d}_max_m', f'survey_sidewalk_{d}_min_m', f'visit_sidewalk_{d}_max_m', f'outline_sidewalk_{d}_width_m', f'basemap_sidewalk_{d}_m'))

def verdict(p):
    """The answer of the tool (judge in test_who_fits.py, by the total width and what is marked in the way), in the words of the card. Not for the streets that the plan of Chalandri describes: test_chalandri.py."""
    is_ = judge(p, NEED); known = [d for d in ('left', 'right') if side(p, d, 0) or p.get(f'survey_sidewalk_{d}_class_m')]; least = {d: p.get(f'survey_at_obstacles_{d}_m') for d in ('left', 'right')}
    if p.get('survey_sidewalk_narrower_m') is not None: return 'wide' if is_ == 'hindered' else is_
    if not known: return None
    state = sorted('missing' if d in known and gone(p, d) else 'blocked' if d in known and least[d] == 0 else 'other' for d in ('left', 'right'))
    if state == ['missing', 'missing']: return 'none'
    if state in (['blocked', 'blocked'], ['blocked', 'missing']): return 'blocked' if state[1] == 'blocked' else 'blocked_one'
    if is_ != 'hindered': return is_
    tight = {d for d in least if least[d] is not None and least[d] < NEED}
    return 'wide' if not tight else 'squeezed' if all(d in tight or side(p, d, NEED) == 'narrow' for d in least) else 'squeezed_one'

def rows(name): return [f['properties'] for f in again.read(ROOT / f'data/{name}.geojson')['features']]

def test_the_card_judges_every_stretch_as_the_dataset_says(visit):
    page = ready(visit(), False); seen = set()
    for name in ('segments', 'athens', 'chania', 'piraeus', 'larissa', 'rafina', 'kos', 'florina', 'thessaloniki', 'heraklion', 'irakleio', 'dafni-ymittos', 'orestiada'):
        data = rows(name); keep = [{**{k: v for k, v in p.items() if 'sidewalk' in k or 'obstacles' in k or 'marks' in k}, 'rebuilt': p['id'] in REBUILT} for p in data]
        found = page.evaluate('([rows, need]) => rows.map(p => Fit.card(p, need))', [keep, NEED]); assert found == [verdict(p) for p in data], name
        seen |= set(found)
    assert seen == {None, 'none', 'blocked', 'blocked_one', 'narrow', 'fits', 'wide', 'squeezed', 'unknown'} | seen & {'squeezed_one'}

@pytest.mark.parametrize('town, wanted', [('chania', 'fits'), ('chania', 'wide'), ('athens', 'fits'), ('athens', 'wide'), ('chania', 'unknown'), ('rafina', 'none'), ('chania', 'narrow')])
def test_the_answer_comes_before_the_widths_and_says_what_it_leaves_out(visit, town, wanted):
    page = visit(town=town, locale='el-GR'); ready(page, False)
    stretch(page, town, lambda p: p['street_name'] and p['id'] not in REBUILT and verdict(p) == wanted and p.get('road_class') not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps'))
    said = page.inner_html('#fits'); assert said.startswith(TEXT[f'fit.{wanted}']['el'])
    assert ('0,9 μ.' in said) == (wanted != 'none') and (wanted == 'wide' or wanted == 'none' or 'υπολογίζονται' in said) and page.locator('#fits').bounding_box()['y'] < page.locator('#card .t').first.bounding_box()['y'] and not page.problems

def test_a_sidewalk_that_an_obstacle_blocks_is_never_called_missing(visit):
    """Dafniou in Piraeus has 0.7 m on each side and nothing left at the narrowest obstacle. The card once said that it had no sidewalk."""
    found = {}
    for p in rows('piraeus'): found.setdefault(verdict(p), []).append(p)
    there = lambda p, d: (p[f'survey_sidewalk_{d}_max_m'] or 0) > 0
    assert 'pir-70' in {p['id'] for p in found['blocked']} and all(there(p, 'left') and there(p, 'right') for p in found['blocked']) and all(there(p, 'left') != there(p, 'right') for p in found['blocked_one'])
    for lang, locale in (('en', 'en-GB'), ('el', 'el-GR')):
        page = visit(town='piraeus', locale=locale); ready(page, False)
        for wanted in ('blocked', 'blocked_one'):
            stretch(page, 'piraeus', lambda p: verdict(p) == wanted)
            assert page.inner_html('#fits') == f"{TEXT[f'fit.{wanted}'][lang]} {TEXT['fit.note_blocked'][lang]}"
        assert not page.problems

def test_a_town_with_planned_widths_only_judges_no_sidewalk(visit):
    page = ready(visit(town='heraklion'), False); press(page)
    assert page.locator('#fits').count() == 0 and page.inner_text('#card .un').strip() in {TEXT[k]['en'] for k in ('card.nothing', 'card.not_held')} and not page.problems

def test_the_tools_of_the_card_are_in_two_groups(visit):
    page = ready(visit(390, 844), False); press(page); boxes = {'street-act': '#street-share, .rep, #feature-street-ask-town', 'street-more': '#feature-street-to-scale, #feature-street-compare-street, #feature-street-whole-street'}
    for group, tools in boxes.items(): assert page.locator(f'#{group}').locator(tools).count() == 3 and not page.locator(f'#{group}').locator(tools).first.is_visible()
    page.click('#street-more > summary'); fold = page.locator('#feature-street-whole-street'); fold.locator('summary').click(); row = fold.locator('button.rk').last; row.wait_for(); row.focus(); page.keyboard.press('Enter')
    page.wait_for_function("document.querySelector('#feature-street-whole-street').open"); assert page.locator('#street-more[open]').count() == 1 and fold.is_visible()       # the next street keeps what was open
    assert page.evaluate("document.activeElement !== document.body") and not page.problems
