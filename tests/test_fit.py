"""The first line of a street's card: whether a sidewalk of this stretch is wide enough for a wheelchair (site/fit.js). Worked out again here from the dataset."""
import json, re
from pathlib import Path
import pytest
import town_files
from conftest import press, stretch
from test_map import ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
NEED = 0.9

def side(p, d):
    """(least, most) of a side in metres, with what the narrowest obstacle leaves of it. None when it is unknown."""
    c = p.get(f'survey_sidewalk_{d}_class_m')
    if c == 'none': w = (0, 0)
    elif c:
        n = [float(x) for x in re.findall(r'[\d.]+', c)]; w = (0, n[0]) if c[0] in '<≤' else (n[0], 99) if c[0] in '>≥' else tuple(n)
    else:
        m = next((p[k] for k in (f'outline_sidewalk_{d}_width_m', f'visit_sidewalk_{d}_min_m', f'basemap_sidewalk_{d}_m', f'survey_sidewalk_{d}_min_m') if p.get(k) is not None), None)
        if m is None: return None
        w = (m, m)
    o = p.get(f'survey_at_obstacles_{d}_m')
    return w if o is None or o >= w[1] else (min(w[0], o), o)

def gone(p, d):
    """No sidewalk. The widest point decides: one of 0 to 1.5 m is missing only in places."""
    if p.get(f'survey_sidewalk_{d}_class_m'): return p[f'survey_sidewalk_{d}_class_m'] == 'none'
    return not any(p.get(k) for k in (f'survey_sidewalk_{d}_max_m', f'survey_sidewalk_{d}_min_m', f'visit_sidewalk_{d}_max_m', f'outline_sidewalk_{d}_width_m', f'basemap_sidewalk_{d}_m'))

def marked(p, d):
    """The plan marks obstacles on the whole sidewalk (Rafina, Kos, Florina), so it is not called wide enough."""
    return p.get(f'survey_sidewalk_{d}_obstacles') in ('many', 'some', 'under_1.5', 'up_to_4', 'over_7')

def verdict(p):
    if p.get('survey_sidewalk_narrower_m') is not None: s = [(p[k], p[k]) for k in ('survey_sidewalk_narrower_m', 'survey_sidewalk_wider_m')]
    else: s = [side(p, 'left'), side(p, 'right')]
    if not any(s): return None
    if p.get('survey_sidewalk_narrower_m') is None:
        state = sorted('missing' if w and gone(p, d) else 'blocked' if w and p.get(f'survey_at_obstacles_{d}_m') == 0 else 'other' for w, d in zip(s, ('left', 'right')))
        if state == ['missing', 'missing']: return 'none'
        if state in (['blocked', 'blocked'], ['blocked', 'missing']): return 'blocked' if state[1] == 'blocked' else 'blocked_one'
    if any(w and w[0] >= NEED for w in s): return 'fits' if any(w and w[0] >= NEED and not marked(p, d) for w, d in zip(s, ('left', 'right'))) else 'wide'
    return 'narrow' if all(w and (w[1] < NEED or w[0] < w[1] == NEED) for w in s) else 'unknown'

def rows(name): return [f['properties'] for f in json.loads((ROOT / f'data/{name}.geojson').read_text(encoding='utf8'))['features']]

def test_the_card_judges_every_stretch_as_the_dataset_says(visit):
    page = ready(visit(), False); seen = set()
    for name in ('segments', 'athens', 'chania', 'piraeus', 'larissa', 'rafina', 'kos', 'florina', 'thessaloniki', 'heraklion'):
        data = rows(name); keep = [{k: v for k, v in p.items() if 'sidewalk' in k or 'obstacles' in k} for p in data]
        found = page.evaluate('([rows, need]) => rows.map(p => Fit.card(p, need))', [keep, NEED]); assert found == [verdict(p) for p in data], name
        seen |= set(found)
    assert seen == {None, 'none', 'blocked', 'blocked_one', 'narrow', 'fits', 'wide', 'unknown'}

@pytest.mark.parametrize('town, wanted', [('chania', 'fits'), ('chania', 'unknown'), ('rafina', 'none'), ('chania', 'narrow')])
def test_the_answer_comes_before_the_widths_and_says_what_it_leaves_out(visit, town, wanted):
    page = visit(town=town, locale='el-GR'); ready(page, False)
    stretch(page, town, lambda p: p['street_name'] and verdict(p) == wanted and p.get('road_class') not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps'))
    said = page.inner_html('#fits'); assert said.startswith(TEXT[f'fit.{wanted}']['el'])
    assert ('δεν υπολογίζονται' in said) == (wanted != 'none') and page.locator('#fits').bounding_box()['y'] < page.locator('#card .t').first.bounding_box()['y'] and not page.problems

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
