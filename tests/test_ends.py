""""Where the sidewalk ends": worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import json, math, re
from pathlib import Path
import pytest
import town_files
from conftest import choose
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))

def side(p, s):
    """'none', 'some' or None for unknown. The study of 2021 is newer than the survey."""
    for low, high in ((f'existing_sidewalk_{s}_min_m', f'existing_sidewalk_{s}_max_m'), (f'survey_sidewalk_{s}_min_m', f'survey_sidewalk_{s}_max_m')):
        if p.get(low) is not None: return 'some' if p[low] or p.get(high) else 'none'
    c = p.get(f'survey_sidewalk_{s}_class_m')
    if c: return 'none' if c == 'none' else 'some'
    return 'some' if p.get(f'outline_sidewalk_{s}_width_m') or p.get(f'basemap_sidewalk_{s}_m') else None

def streets(town, district=None):
    """The named streets as [(both sides, length, line)], without pedestrian streets and steps."""
    t = TOWNS[town]; names = load(t['names'] + '.json') if 'names' in t else {}; out = defaultdict(list)
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if p['settlement'] != town or district and p['district'] != district or not name: continue
        if p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps'): continue
        out[name].append(({side(p, 'left'), side(p, 'right')}, p['length_m'], f['geometry']['coordinates']))
    return out

def meet(a, b):
    """The point where line b goes on from line a, or None."""
    k = math.cos(math.radians(a[0][1]))
    for p, q in ((a[0], a[1]), (a[-1], a[-2])):
        for r, s in ((b[0], b[1]), (b[-1], b[-2])):
            if math.hypot((p[0] - r[0]) * k * 111320, (p[1] - r[1]) * 110950) <= 1 and (q[0] - p[0]) * (s[0] - r[0]) * k * k + (q[1] - p[1]) * (s[1] - r[1]) < 0: return tuple(p)

def ends(street):
    """(longest bare piece that a sidewalk leads to, number of places where one ends), or None."""
    bare = [x for x in street if x[0] == {'none'}]; walks = [x for x in street if 'some' in x[0]]; longest, places = 0, 0
    while bare:
        piece = [bare.pop()]
        for a in piece:
            for b in [b for b in bare if meet(a[2], b[2])]: bare.remove(b); piece.append(b)
        at = {meet(a[2], b[2]) for a in piece for b in walks} - {None}; m = sum(x[1] for x in piece)
        if at and m >= 30: longest = max(longest, m); places += len(at)
    return (longest, places) if places else None

def opened(page, town, part=None):
    choose(page, town); page.wait_for_function("t => document.getElementById('town').dataset.town === t", arg=town); ready(page)
    page.click('#find-ends summary'); page.wait_for_selector('#find-ends p, #find-ends .un'); return page

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('elounda', None), ('athens', '1'), ('rafina', None), ('chalkida', None), ('chania', None), ('lykovrysi-pefki', None)])
def test_the_list_is_what_the_data_gives(visit, town, district):
    want = {n: e for n, v in streets(town, district).items() if (e := ends(v))}; assert want
    page = opened(ready(visit()), town); box = page.locator('#find-ends')
    assert re.findall(r': (\d+)', box.locator('p').nth(1).inner_text()) == [str(len(want)), str(sum(n for _, n in want.values()))]
    if len(want) > 12: box.locator('.more').click()
    rows = box.locator('.rk'); assert rows.count() == min(60, len(want))
    shown = [(r.locator('b').inner_text(), int(r.locator('> span').last.inner_text().split()[0])) for r in rows.all()]
    assert all(abs(m - want[n][0]) <= .51 for n, m in shown) and [m for _, m in shown] == sorted((m for _, m in shown), reverse=True)
    assert page.locator('path.find-mark').count() == sum(n for _, n in want.values()) and not page.problems

@pytest.mark.parametrize('town', ['thessaloniki', 'chalandri'])
def test_a_source_that_never_says_none_gets_no_list(visit, town):
    page = opened(ready(visit()), town)
    assert 'does not say where a sidewalk is missing' in page.inner_text('#find-ends') and page.locator('#find-ends .rk, path.find-mark').count() == 0

def test_a_row_opens_the_street_and_the_marks_go_with_the_list(visit):
    page = opened(ready(visit(width=390, height=800, locale='el-GR')), 'agios-nikolaos'); row = page.locator('#find-ends .rk').first; name = row.locator('b').inner_text()
    assert 'μετά κανένα σε καμία πλευρά' in row.inner_text(); row.click()
    assert page.inner_text('#card h3') == name and page.inner_text('#card').count('χωρίς πεζοδρόμιο') >= 2
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('#find-ends summary'); page.wait_for_function("!document.querySelector('path.find-mark')")
    choose(page, 'heraklion'); page.wait_for_function("location.hash === '#heraklion'"); assert page.locator('#finds').is_hidden() and not page.problems

def test_an_unknown_side_is_never_an_end():
    line = lambda a, b: [[25 + a / 1e3, 35], [25 + b / 1e3, 35]]; some, none, half = ({'some'}, 50, line(0, 1)), ({'none'}, 50, line(1, 2)), ({'none', None}, 50, line(1, 2))
    assert ends([some, none]) == (50, 1) and ends([some, half]) is None and ends([none]) is None
