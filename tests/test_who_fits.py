""""Where a wheelchair or pram fits": worked out again here, from the data, and compared with the page."""
import json, re
from pathlib import Path
import pytest
from conftest import choose, painted, tap
from test_map import english, ready

ROOT = Path(__file__).parent.parent
BOX = '#feature-map-who-fits'
PRESSED = "[...document.querySelectorAll('.views [aria-pressed=true]')].map(e => e.id)"
NEEDS = {'wheelchair': .9, 'passing': 1.5, 'together': 2}
rows = lambda town: [f['properties'] for f in json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']]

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

def judge(p, need):
    if p.get('survey_sidewalk_narrower_m') is not None: return 'fits' if p['survey_sidewalk_wider_m'] >= need else 'narrow'
    s = {side(p, d, need) for d in ('left', 'right')}
    free = any(side(p, d, need) == 'fits' and p.get(f'survey_sidewalk_{d}_obstacles') in (None, '0', 'few') for d in ('left', 'right'))      # a plan marks obstacles on the others
    return ('unknown' if p.get('visit_date') or not free else 'fits') if 'fits' in s else 'narrow' if s == {'narrow'} else 'unknown'

def want(some, who):
    sums = dict.fromkeys(('fits', 'narrow', 'unknown'), 0)
    for p in some:
        if p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps'): sums[judge(p, NEEDS[who])] += p['length_m'] / 1000
    return sums

def opened(page, town):
    page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page)
    page.click('#m-who-fits'); page.locator(f'{BOX} .un').first.wait_for(); painted(page); return page.locator(BOX)

def shown(box): return {k: float(re.search(r'[\d.,]+', box.locator(f'[data-found={k}] b').last.inner_text())[0].replace(',', '')) for k in ('fits', 'narrow', 'unknown')}

# Athens' classes split at 1 and 2 m; at 1.5 m only; at 0.65 and 1.5; metres; outlines; metres without a side
@pytest.mark.parametrize('town', ['athens-1', 'rafina', 'ilioupoli', 'lykovrysi-pefki', 'chania', 'chalandri', 'larissa', 'thessaloniki'])
def test_the_page_says_what_the_data_gives(visit, town):
    page = visit(); box = opened(page, town); some = rows(town.split('-1')[0])
    if town == 'athens-1': some = [p for p in some if p['district'] == '1']
    for who in NEEDS:
        box.locator(f'[data-who={who}]').click(); assert box.locator('[aria-pressed=true]').get_attribute('data-who') == who
        got, right = shown(box), want(some, who); assert all(abs(got[k] - right[k]) <= .051 for k in right), (who, got, right)
    ped = [p for p in some if (p.get('survey_pedestrian_street') or p['road_class'] == 'pedestrian') and not p.get('survey_steps') and p['road_class'] != 'steps']
    line = box.locator('[data-found=ped] b'); assert line.count() == 2 * bool(ped)
    if ped: assert abs(float(re.search(r'[\d.]+', line.last.inner_text())[0]) - sum(p['length_m'] for p in ped) / 1000) <= .051
    assert not page.problems

def test_in_piraeus_it_says_where_an_obstacle_leaves_less_than_that(visit):
    """Only a reading counts: a side without one is not said to be hindered."""
    page = visit(); box = opened(page, 'piraeus'); some = rows('piraeus')
    for who, need in NEEDS.items():
        box.locator(f'[data-who={who}]').click(); got, right = shown(box), want(some, who); assert all(abs(got[k] - right[k]) <= .051 for k in right), (who, got, right)
        fits = [(p, [d for d in ('left', 'right') if side(p, d, need) == 'fits']) for p in some if p['road_class'] not in ('pedestrian', 'steps') and judge(p, need) == 'fits']
        less = sum(p['length_m'] for p, wide in fits if all(p[f'survey_at_obstacles_{d}_m'] is not None and p[f'survey_at_obstacles_{d}_m'] < need for d in wide)) / 1000
        n, km = map(float, re.search(r'On ([\d.]+) of these ([\d.]+) km', box.locator('.un').first.inner_text()).groups()); assert 0 < less < km and abs(n - less) <= .051 and km == got['fits']
    assert not page.problems

@pytest.mark.parametrize('c, need, says', [('1.0-2.0', .9, 'fits'), ('1.0-2.0', 1.5, 'unknown'), ('1.0-2.0', 2, 'narrow'), ('>2.0', 2, 'fits'), ('<1.0', .9, 'unknown'), ('≤0.6', .9, 'narrow'), ('<1.5', 1.5, 'narrow'), ('≥1.5', 1.5, 'fits'), ('≥1.5', 2, 'unknown')])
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
