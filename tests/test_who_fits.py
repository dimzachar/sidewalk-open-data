""""Where a wheelchair or pram fits": worked out again here, from the data, and compared with the page."""
import town_files
import json, re
from pathlib import Path
import pytest
from conftest import choose, painted, tap
from test_choice import HEAR
from test_map import TEXT, english, ready

ROOT = Path(__file__).parent.parent
BOX = '#feature-map-who-fits'
PRESSED = "[...document.querySelectorAll('.views [aria-pressed=true]')].map(e => e.id)"
REBUILT = town_files.rebuilt(ROOT / 'data')
NEEDS = {'wheelchair': .9, 'passing': 1.5, 'together': 2}
rows = lambda town: [f['properties'] for f in town_files.inside(ROOT / 'data', json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features'])]

def side(p, d, need):
    """'fits', 'narrow' or None when the source leaves it open."""
    c = p.get(f'survey_sidewalk_{d}_class_m')
    if c == 'none': return 'narrow'
    if c:
        ends = [float(x) for x in re.findall(r'[\d.]+', c)]
        if c[0] in '<≤': return 'narrow' if ends[0] <= need else None
        if ends[0] >= need: return 'fits'
        return 'narrow' if c[0] not in '>≥' and ends[1] <= need else None
    w = next((p[k] for k in (f'outline_sidewalk_{d}_width_m', f'visit_sidewalk_{d}_min_m', f'basemap_sidewalk_{d}_m', f'survey_sidewalk_{d}_min_m') if p.get(k) is not None), None)
    return None if w is None else 'fits' if w >= need else 'narrow'

def in_the_way(p, d, need):
    """Whether the source marks something on this side that can leave less than the need. The one rule for every town."""
    least = p.get(f'survey_at_obstacles_{d}_m')
    if least is not None: return least < need      # Piraeus measured what is left
    if p.get('visit_date'):                        # Chalandri: the text says it of a side, or of both together
        other = 'right' if d == 'left' else 'left'; at = other if p[f'visit_obstacles_{d}'] is None and p[f'visit_obstacles_{other}'] == 'part' else d
        left = p[f'visit_at_obstacles_{at}_m']; return p[f'visit_obstacles_{at}'] == 'unmeasured' or left is not None and left < need
    return p.get(f'survey_sidewalk_{d}_obstacles') in ('many', 'some', 'under_1.5', 'up_to_4', 'over_7', 'furniture') or p.get(f'survey_obstacles_{d}') not in (None, 'none') or bool(p.get(f'survey_marks_{d}')) or p.get(f'survey_sidewalk_{d}_condition') == 'good_obstacles'

def judge(p, need):
    if p.get('id') in REBUILT: return 'unknown'      # its widths are from before the works
    if p.get('survey_sidewalk_narrower_m') is not None:      # nobody says which is on which side
        wide = [d for d in ('narrower', 'wider') if p[f'survey_sidewalk_{d}_m'] >= need]
        return 'narrow' if not wide else 'hindered' if all(p.get(f'survey_sidewalk_{d}_condition') == 'good_obstacles' for d in wide) else 'fits'
    s = {d: side(p, d, need) for d in ('left', 'right')}; wide = [d for d in s if s[d] == 'fits']
    if wide: return 'hindered' if all(in_the_way(p, d, need) for d in wide) else 'fits'
    return 'narrow' if set(s.values()) == {'narrow'} else 'unknown'

def want(some, who):
    sums = dict.fromkeys(('fits', 'hindered', 'narrow', 'unknown'), 0)
    for p in some:
        if p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps'): sums[judge(p, NEEDS[who])] += p['length_m'] / 1000
    return sums

def opened(page, town):
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page)
    page.click('#m-who-fits'); page.locator(f'{BOX} .un').first.wait_for(); painted(page); return page.locator(BOX)

def shown(box): return {k: float(re.search(r'[\d.,]+', box.locator(f'[data-found={k}] b').last.inner_text())[0].replace(',', '')) for k in ('fits', 'hindered', 'narrow', 'unknown') if box.locator(f'[data-found={k}]').count()}

# Athens' classes split at 1 and 2 m; at 1.5 m only; at 0.85 and 1.5; metres; outlines; metres without a side
@pytest.mark.parametrize('town', ['athens-1', 'rafina', 'ilioupoli', 'lykovrysi-pefki', 'chania', 'chalandri', 'larissa', 'thessaloniki', 'kos', 'florina', 'piraeus', 'irakleio', 'orestiada'])
def test_the_page_says_what_the_data_gives(visit, town):
    page = visit(); box = opened(page, town); some = rows(town.split('-1')[0])
    if town == 'athens-1': some = [p for p in some if p['district'] == '1']
    for who in NEEDS:
        box.locator(f'[data-who={who}]').click(); assert box.locator('[aria-pressed=true]').get_attribute('data-who') == who
        got, right = shown(box), want(some, who); assert ('hindered' in got) == (right['hindered'] > 0) and all(abs(got.get(k, 0) - right[k]) <= .051 for k in right), (who, got, right)
    ped = [p for p in some if (p.get('survey_pedestrian_street') or p['road_class'] == 'pedestrian') and not p.get('survey_steps') and p['road_class'] != 'steps']
    line = box.locator('[data-found=ped] b'); assert line.count() == 2 * bool(ped)
    if ped: assert abs(float(re.search(r'[\d.]+', line.last.inner_text())[0]) - sum(p['length_m'] for p in ped) / 1000) <= .051
    assert not page.problems

MARKS = {'athens': {'survey_obstacles_left': 'poles;damage'}, 'chania': {'survey_marks_left': 'obstacle:12'}, 'rafina': {'survey_sidewalk_left_obstacles': 'some'}, 'kos': {'survey_sidewalk_left_obstacles': 'under_1.5'},
         'florina': {'survey_sidewalk_left_obstacles': 'up_to_4'}, 'orestiada': {'survey_sidewalk_left_obstacles': 'furniture'}, 'irakleio': {'survey_sidewalk_left_condition': 'good_obstacles'}, 'piraeus': {'survey_at_obstacles_left_m': .8}, 'chalandri': {'visit_date': '2024', 'visit_obstacles_left': 'side', 'visit_at_obstacles_left_m': .8}}

def test_what_a_source_marks_counts_alike_in_every_town(visit):
    """The same street with the mark of each source: never "wide enough", while a wide side opposite without a mark is enough. The page and the count here agree."""
    page = visit(); ask = lambda p, need=.9: page.evaluate('([p, n]) => Fit.judge(p, n)', [p, need]); W = {'survey_sidewalk_left_class_m': '>2.0', 'survey_sidewalk_right_class_m': 'none'}
    blank = {f'visit_{k}_{d}{m}': None for k, m in (('obstacles', ''), ('at_obstacles', '_m')) for d in ('left', 'right')}
    for town, mark in MARKS.items():
        p = {**blank, **W, **mark}; assert ask(p) == judge(p, .9) == 'hindered', town
        q = {**p, 'survey_sidewalk_right_class_m': '>2.0'}; assert ask(q) == judge(q, .9) == 'fits', town
        r = {**p, 'survey_sidewalk_left_class_m': '<1.0'}; assert ask(r, 1.5) == judge(r, 1.5) == 'narrow', town
    for free in ({'survey_obstacles_left': 'none'}, {'survey_sidewalk_left_obstacles': '0'}, {'survey_sidewalk_left_obstacles': 'few'}, {'survey_at_obstacles_left_m': .9}, {}): assert ask({**W, **free}) == judge({**W, **free}, .9) == 'fits', free
    # trees and vehicles that are only counted are no mark, because the source does not say that they are in the way
    assert ask({**W, 'survey_trees_left': 5, 'survey_illegal_parking_left': 3, 'survey_parked_on_sidewalk_left': 2}) == 'fits' and not page.problems

@pytest.mark.parametrize('town, marked', [('athens-1', True), ('piraeus', True), ('dafni-ymittos', False), ('lamia', False)])
def test_it_says_what_counts_as_in_the_way_and_what_does_not(visit, town, marked):
    page = visit(); box = opened(page, town); said = box.text_content()
    assert ('what this town’s source marked' in said) == ('same in every town' in said) == marked and ('Poles, trees, parked vehicles and missing ramps are not counted' in said) != marked
    assert ('There can be more.' in said) == marked and 'missing ramps' in said      # nobody may have looked where nothing is marked
    assert ('counted the trees' in said) == (town == 'dafni-ymittos') and 'does not mean that you can pass' in said and not page.problems

@pytest.mark.parametrize('c, need, says', [('1.0-2.0', .9, 'fits'), ('1.0-2.0', 1.5, 'unknown'), ('1.0-2.0', 2, 'narrow'), ('>2.0', 2, 'fits'), ('<1.0', .9, 'unknown'), ('≤0.8', .9, 'narrow'), ('<1.5', 1.5, 'narrow'), ('≥1.5', 1.5, 'fits'), ('≥1.5', 2, 'unknown')])
def test_a_class_counts_only_when_all_of_it_does(c, need, says):
    p = {'survey_sidewalk_left_class_m': c, 'survey_sidewalk_right_class_m': 'none'}; assert judge(p, need) == says
    if says == 'narrow': assert judge({**p, 'survey_sidewalk_right_class_m': None}, need) == 'unknown'      # the other side may be wide

def test_the_map_changes_with_it_and_goes_back(visit):
    page = visit(); box = opened(page, 'lamia'); roads = "document.querySelector('.leaflet-roads-pane').style.filter"; lines = "document.querySelector('.leaflet-who-fits-pane canvas').toDataURL()"
    assert page.evaluate(roads); before = page.evaluate(lines)
    seen = page.evaluate("""() => { const c = document.querySelector('.leaflet-who-fits-pane canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set();
        for (let i = 0; i < d.length; i += 4) if (d[i + 3] === 255) s.add(`rgb(${d[i]}, ${d[i + 1]}, ${d[i + 2]})`);
        return [...document.querySelectorAll('#feature-map-who-fits [data-found]:not([data-found=ped]) i')].map(e => s.has(getComputedStyle(e).borderTopColor)); }""")
    assert seen == [True] * 3, 'the lines have the colours of the key'
    box.locator('[data-who=together]').click(); page.wait_for_function(f'was => {lines} !== was', arg=before)
    tap(page); assert box.is_visible() and page.evaluate(roads)      # a street can still be pressed
    assert page.evaluate(PRESSED) == ['m-who-fits'] and page.locator('#keys').is_hidden()      # its own key stands in the place of the usual one
    page.click('#m-walk'); page.wait_for_function(f'!{roads}'); assert page.evaluate(PRESSED) == ['m-walk'] and page.locator('#keys').is_visible() and box.is_hidden() and not page.problems

def test_another_view_or_town_brings_the_colours_back(visit):
    page = visit(); box = opened(page, 'rethymno'); roads = "document.querySelector('.leaflet-roads-pane').style.filter"
    assert page.evaluate(roads); page.click('#m-road'); page.wait_for_function(f'!{roads}'); assert not box.evaluate('e => e.open')
    assert page.evaluate(PRESSED) == ['m-road']; page.click('#m-who-fits'); page.wait_for_function(roads)
    choose(page, 'patras'); page.wait_for_function(f'!{roads}'); assert page.locator('#m-who-fits').is_hidden() and page.locator('#keys').is_visible() and not page.problems

@pytest.mark.parametrize('town', ['heraklion', 'argos'])
def test_a_town_without_widths_of_today_is_not_known(visit, town):
    page = ready(visit(town=town), False); assert 'can’t say where a wheelchair fits' in page.inner_text('#no-fix') and page.locator('#m-who-fits').is_hidden() and not page.problems

def test_it_fits_a_phone_in_greek_and_promises_nothing(visit):
    page = visit(width=390, height=844, locale='el-GR'); box = opened(page, 'athens-1'); box.locator('.rest summary').click()
    assert 'δεν σημαίνει ότι μπορείτε να περάσετε' in box.inner_text() and not english(page) - {'Walkable', 'Athens'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems

def test_a_screen_reader_hears_what_the_tool_shows(visit):
    """The answer stands above the button that brings it, and every choice draws it anew."""
    page = visit(town='rafina', locale='en-GB'); page.add_init_script(HEAR); page.reload(); ready(page, False); last = lambda words: page.wait_for_function('w => heard.at(-1)?.includes(w)', arg=words); figure = lambda k: page.locator(f'{BOX} [data-found={k}] b').last.inner_text()
    page.focus('#m-who-fits'); page.keyboard.press('Enter'); last(TEXT['who-fits.above']['en']); said = page.evaluate('heard.at(-1)')
    assert said.startswith(TEXT['who-fits.wheelchair']['en']) and all(f"{TEXT[f'who-fits.is.{k}']['en']}: {figure(k)}" in said for k in ('fits', 'hindered', 'narrow', 'unknown'))
    page.focus(f'{BOX} [data-who=passing]'); page.keyboard.press('Enter'); last(TEXT['who-fits.passing']['en']); assert figure('fits') in page.evaluate('heard.at(-1)') and TEXT['who-fits.above']['en'] not in page.evaluate('heard.at(-1)')
    page.focus(f'{BOX} [data-reach=ask]'); page.keyboard.press('Enter'); last(TEXT['who-fits.reach.press']['en'])
    page.focus('#map'); page.keyboard.press('Enter'); last('in 10 minutes from here'); assert page.evaluate('heard.at(-1)') == page.evaluate(f"document.querySelector('{BOX} [data-reach=says]').textContent")
    page.click('#m-walk'); page.wait_for_function("!document.getElementById('who-fits-says').textContent"); assert not page.problems
