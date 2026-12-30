"""The condition of the sidewalks, trees and illegally parked vehicles, where a municipality's plan gives them beside the widths: on the card of a street, and in the letter to the municipality."""
from collections import Counter
import json, re, sys
from pathlib import Path
import pytest
import town_files
from conftest import unfold
from test_ask_town import BOX
from test_map import english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_dafni_ymittos as dafni, build_irakleio as irakleio
from test_figures import amount

TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
load = lambda town: json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']
DATA = {town: load(town) for town in ('dafni-ymittos', 'irakleio')}
WAYS = ('left', 'right', 'narrower', 'wider')
state = lambda p, d: p.get(f'survey_sidewalk_{d}_condition')
parked = lambda p, d: p.get(f'survey_illegal_parking_{d}') or 0
trees = lambda p, d: p.get(f'survey_trees_{d}') or 0
width = lambda p, d: p[f'survey_sidewalk_{d}_m'] if d in ('narrower', 'wider') else p[f'survey_sidewalk_{d}_min_m']
walked = lambda p: p['street_name'] and p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps')

def stretch(page, town, wanted, once=False):
    """Open the first stretch for which wanted(its row) holds, by its link. once: its street is that stretch alone."""
    many = Counter(f['properties']['street_name'] for f in DATA[town])
    f = next(f for f in DATA[town] if walked(f['properties']) and wanted(f['properties']) and not (once and many[f['properties']['street_name']] > 1)); p = f['properties']; (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#{town}/{p['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=p['street_name']); unfold(page); return p

def letter(page):
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); text = page.input_value('#ask-body')
    assert not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', text); return text

def test_a_row_says_only_what_the_table_does():
    row = lambda *v: [169, 1, 'Α', 'Β', 'Γ', '80', '6,0', 'Δεξιά', '1,5', *v]
    assert dafni.noted(row('2', '3', 'μέτρια', '7'), 1.5) == ('fair', 7, 3) and dafni.noted(row('0', '0', 'καλή', '0'), 1.5) == ('good', 0, 0)
    assert dafni.noted(row('', '', '', ''), 1.5) == (None, None, None)            # an empty cell is unknown, not 0
    assert dafni.noted(row('0', '2', '-', '0'), 0.) == (None, None, 2)            # no sidewalk has no condition and no trees, but vehicles stood on that side
    assert dafni.noted(row('0', '2', 'κακή', '4'), None) == dafni.noted(None, None) == (None, None, None)       # a contradicted width: the sides may be swapped
    assert [irakleio.state(s, 1.5) for s in ('Κ', 'K', 'Φ', 'KE', 'ΚΔ', '-', '')] == ['good', 'good', 'worn', 'good_obstacles', None, None, None] and irakleio.state('Φ', 0.) is None

def test_a_tick_read_into_the_row_above_goes_back_to_its_own(tmp_path):
    row = lambda n, poles, kiosk, path='': [188, n, 'ΚΥΜΟΘΟΗΣ', 'Α', 'Β', '65', '4,4', 'Δεξιά', '1,3', '0', '7', 'κακή', '4', '', poles, '', kiosk, path]
    (tmp_path / 'rows.json').write_text(json.dumps([row(1118, '√', ''), row(1119, '√ √', '√ √', '√'), row(1120, '', '')]), encoding='utf8')
    assert [r[13:] for r in dafni.table(str(tmp_path))] == [['', '√', '', '', ''], ['', '√', '', '√', '√'], ['', '√', '', '√', '']]

def test_a_tick_is_all_that_is_said_of_bins_kiosks_and_guide_paths():
    row = lambda bins='', poles='', kiosk='', path='', ramp='': [169, 1, 'Α', 'Β', 'Γ', '80', '6,0', 'Δεξιά', '1,5', '0', '0', 'καλή', '0', bins, poles, '', kiosk, path, ramp]
    assert dafni.ticked(row('√', '√', '√√', '√', '√'), 1.5) == ('bins;kiosk', 'present')      # poles and ramps are ticked in some places only, so they are left out
    assert dafni.ticked(row(), 1.5) == (None, None)            # a blank is unknown, never "none"
    assert dafni.ticked(row('√', path='√'), 0.) == dafni.ticked(row('√', path='√'), None) == dafni.ticked(None, 1.5) == (None, None)
    beside, paths = Counter(), Counter()
    for f in DATA['dafni-ymittos']:
        for d in ('left', 'right'):
            p = f['properties']; on, path = p[f'survey_beside_{d}'], p[f'survey_sidewalk_{d}_guide_path']; beside.update((on or '').split(';')); paths[path] += 1
            if on or path: assert width(p, d), p['id']
    assert set(beside) == {'', 'bins', 'kiosk'} and (beside['bins'], beside['kiosk']) == (485, 14) and dict(paths)['present'] == 125 and set(paths) == {None, 'present'}

@pytest.mark.parametrize('town', DATA)
def test_nothing_is_said_of_a_sidewalk_that_is_missing_or_unknown(town):
    rows = [f['properties'] for f in DATA[town]]; known = {'dafni-ymittos': {'good', 'fair', 'poor'}, 'irakleio': {'good', 'worn', 'good_obstacles'}}[town]
    assert {state(p, d) for p in rows for d in WAYS} - {None} == known
    for p in rows:
        for d in WAYS:
            if state(p, d) or trees(p, d): assert width(p, d), p['id']
            if p.get(f'survey_illegal_parking_{d}') is not None: assert width(p, d) is not None, p['id']
    assert not {k for p in rows for k in p if 'condition' in k or 'trees' in k or 'parking' in k} & {k for k in rows[0] if k.endswith('_m')}

def test_a_side_of_irakleio_is_never_named_by_its_condition():
    for f in DATA['irakleio']: assert state(f['properties'], 'left') == state(f['properties'], 'right')

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_has_one_line_for_each_side(visit, lang, locale):
    page = visit(390, 844, town='dafni-ymittos', locale=locale); ready(page, False); T = lambda k, **v: TEXT[k][lang].format(**v)
    p = stretch(page, 'dafni-ymittos', lambda p: state(p, 'left') in ('fair', 'poor') and parked(p, 'left') and trees(p, 'left') and state(p, 'right') and not parked(p, 'right'))
    for d in ('left', 'right'):
        said = page.locator(f'#card dl:has(.sd[data-side={d}]) dt:has(.sd[data-side={d}]) + dd').first.inner_text(); n = parked(p, d)
        assert T(f'condition.{state(p, d)}') in said and (T('state.parked', n=n) in said) == bool(n) and (T('state.trees', n=trees(p, d)) in said) == bool(trees(p, d)) and ': 0' not in said
    assert page.inner_text('#parked-once') == T('state.once') and not page.problems
    if lang == 'el': assert not english(page) - {'PDF'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390
    stretch(page, 'dafni-ymittos', lambda p: state(p, 'left') and not parked(p, 'left') and not parked(p, 'right')); assert page.locator('#parked-once').count() == 0

def test_the_card_of_irakleio_rates_both_and_names_no_side(visit):
    page = visit(town='irakleio'); ready(page, False); p = stretch(page, 'irakleio', lambda p: state(p, 'narrower') == 'worn' and state(p, 'wider') == 'good')
    one, other = [page.locator(f"#card dt:text-is('{TEXT[k]['en']}') + dd").first.inner_text() for k in ('walk.one', 'walk.other')]
    assert one.endswith(', worn') and other.endswith(', good condition') and page.locator('#parked-once').count() == 0 and not page.problems

def told(rows):
    """What the letter must give for a whole street: metres of each condition but good, vehicles and trees."""
    metres = Counter()
    for p in rows:
        for d in WAYS: metres[state(p, d)] += p['length_m']
    return {c: round(m) for c, m in metres.items() if c not in (None, 'good')}, sum(parked(p, d) for p in rows for d in WAYS), sum(trees(p, d) for p in rows for d in WAYS)

def test_a_street_with_wide_sidewalks_gets_a_letter_for_its_condition(visit):
    page = visit(town='dafni-ymittos'); ready(page, False)
    p = stretch(page, 'dafni-ymittos', lambda p: all((width(p, d) or 0) >= 2 for d in ('left', 'right')) and state(p, 'left') == 'fair' and parked(p, 'left'), once=True); text = letter(page); metres, n, all_ = told([p])
    for c, m in metres.items(): assert re.search(rf"^- {TEXT[f'condition.{c}']['el']}: ([\d.]+) μ\.$", text, re.M) and abs(amount(re.search(rf"^- {TEXT[f'condition.{c}']['el']}: ([\d.]+)", text, re.M)[1]) - m) <= 1
    assert f"- {TEXT['ask-town.state_parked']['el'].format(n=n)}\n" in text and TEXT['ask-town.state_counted']['el'] in text and 'SBAK_DafnisYmittou' in text and TEXT['ask-town.trouble']['el'] in text
    assert TEXT['ask-town.ask_state']['el'] in text and 'χωρίς πεζοδρόμιο:' not in text and not page.problems

def test_the_letter_about_a_long_street_adds_up_and_names_three_parts(visit):
    page = visit(town='dafni-ymittos', locale='en-GB'); ready(page, False); name = 'Κερασούντος'; stretch(page, 'dafni-ymittos', lambda p: p['street_name'] == name)
    text = letter(page); metres, n, all_ = told([f['properties'] for f in DATA['dafni-ymittos'] if f['properties']['street_name'] == name and walked(f['properties'])])
    assert f"- {TEXT['ask-town.state_parked']['el'].format(n=n)}\n" in text and f"- {TEXT['state.trees']['el'].format(n=all_)}\n" in text
    for c, m in metres.items(): assert abs(amount(re.search(rf"^- {TEXT[f'condition.{c}']['el']}: ([\d.]+)", text, re.M)[1]) - m) <= 1
    tail = text.split(TEXT['ask-town.state_worst']['el'])[1].split('\n\n')[0].strip().split('\n'); assert len(tail) == 3 and all(re.match(r'- .+ \([\d.]+ μ\.\): .+', r) for r in tail)
    assert TEXT['state.parked']['el'].split(':')[0] in '\n'.join(tail)       # it says side, never that they stood on the sidewalk
    assert text.index('Πηγή για τα πλάτη') < text.index(TEXT['ask-town.state_counted']['el']) and TEXT['ask-town.state_counted']['en'] in page.locator('#ask-english').text_content() and not page.problems

def test_the_card_and_the_letter_name_bins_kiosks_and_guide_paths(visit):
    page = visit(town='dafni-ymittos'); ready(page, False); name = 'Κανάρη'; T = lambda k, l='el', **v: TEXT[k][l].format(**v)
    p = stretch(page, 'dafni-ymittos', lambda p: p['street_name'] == name and any('kiosk' in (p[f'survey_beside_{d}'] or '') for d in ('left', 'right')))
    for d in ('left', 'right'):
        said = page.locator(f'#card dl:has(.sd[data-side={d}]) dt:has(.sd[data-side={d}]) + dd').first.inner_text().split(', '); on = (p[f'survey_beside_{d}'] or '').split(';')
        assert [T(f'state.{k}', 'en') in said for k in ('bins', 'kiosk')] == [k in on for k in ('bins', 'kiosk')] and (T('state.path_present', 'en') in said) == bool(p[f'survey_sidewalk_{d}_guide_path'])
    text = letter(page); rows = [f['properties'] for f in DATA['dafni-ymittos'] if f['properties']['street_name'] == name]
    n = Counter(k for p in rows for d in ('left', 'right') for k in (p[f'survey_beside_{d}'] or '').split(';'))
    assert f"- {T('ask-town.state_bins', n=n['bins'])}\n- {T('ask-town.state_kiosk', n=n['kiosk'])}\n{T('ask-town.state_beside')}\n" in text and T('state.path_none') not in text and not page.problems

def test_the_letter_of_irakleio_claims_no_count(visit):
    page = visit(town='irakleio'); ready(page, False); p = stretch(page, 'irakleio', lambda p: state(p, 'narrower') == 'worn' and width(p, 'narrower') < 1.5); text = letter(page)
    assert TEXT['ask-town.state_rated']['el'] in text and any(f"{TEXT[f'ask-town.{k}']['el']}: φθαρμένο" in text for k in ('narrower', 'both')) and 'οχήματα:' not in text and 'δέντρα' not in text and not page.problems

def test_athens_has_no_such_lines_in_its_letter(visit):
    page = visit(town='athens-6'); ready(page, False); assert not page.evaluate("Object.values(TOWNS).some(t => t.file === 'athens' && t.state)")
