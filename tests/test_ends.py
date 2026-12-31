""""Where the sidewalk ends": worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import json, math, re
from pathlib import Path
import pytest
from shapely.geometry import LineString
import town_files
from conftest import choose, details, street_of
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
REBUILT = town_files.rebuilt(ROOT / 'data')      # after the recording, so no list of problems counts them (test_rebuilt.py)

def side(p, s):
    """'none', 'some' or None for unknown. The study of 2021 is newer than the survey."""
    for low, high in ((f'existing_sidewalk_{s}_min_m', f'existing_sidewalk_{s}_max_m'), (f'survey_sidewalk_{s}_min_m', f'survey_sidewalk_{s}_max_m'), (f'visit_sidewalk_{s}_min_m', f'visit_sidewalk_{s}_max_m')):
        if p.get(low) is not None: return 'some' if p[low] or p.get(high) else 'none'
    c = p.get(f'survey_sidewalk_{s}_class_m')
    if c: return 'none' if c == 'none' else 'some'
    return 'some' if p.get(f'outline_sidewalk_{s}_width_m') or p.get(f'basemap_sidewalk_{s}_m') else None

def streets(town, district=None):
    """The named streets as [(both sides, length, line)], without pedestrian streets and steps."""
    t = TOWNS[town]; names = load(t['names'] + '.json') if 'names' in t else {}; out = defaultdict(list)
    for f in town_files.inside(ROOT / 'data', load(t.get('file', 'segments') + '.geojson')['features']):
        if f['properties']['id'] in REBUILT: continue
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if p['settlement'] != town or district and p['district'] != district or not name: continue
        if p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps'): continue
        out[name].append(({side(p, 'left'), side(p, 'right')}, p['length_m'], f['geometry']['coordinates']))
    return out

def next_door(town, district):
    """The lines of each street in the other districts of the town, by name: the other carriageway of a divided road can be there. Empty when the whole town is asked for."""
    out = defaultdict(list)
    for n in TOWNS[town]['parts'] if district else ():
        if n != district:
            for name, on in streets(town, n).items(): out[name] += [line for _, _, line in on]
    return out

def meet(a, b):
    """The point where line b goes on from line a, or None."""
    k = math.cos(math.radians(a[0][1]))
    for p, q in ((a[0], a[1]), (a[-1], a[-2])):
        for r, s in ((b[0], b[1]), (b[-1], b[-2])):
            if math.hypot((p[0] - r[0]) * k * 111320, (p[1] - r[1]) * 110950) <= 1 and (q[0] - p[0]) * (s[0] - r[0]) * k * k + (q[1] - p[1]) * (s[1] - r[1]) < 0: return tuple(p)

def divided(line, side, others):
    """Whether another line of the same street runs beside the middle of this one, at most 50 m away on this side."""
    k = math.cos(math.radians(line[0][1])) * 111320; flat = lambda l: LineString([(x * k, y * 110950) for x, y in l])
    a = flat(line); m = a.interpolate(a.length / 2); p, q = a.interpolate(a.length / 2 - .01), a.interpolate(a.length / 2 + .01); u, v = (q.x - p.x) / .02, (q.y - p.y) / .02
    n = (-v, u) if side == 'left' else (v, -u); ray = LineString([(m.x + n[0] * d, m.y + n[1] * d) for d in (2, 50)])
    low, high = [[f(w[i] for w in ray.coords) + by for i in (0, 1)] for f, by in ((min, -1), (max, 1))]
    for o in ([(x * k, y * 110950) for x, y in l] for l in others):
        for c, d in zip(o, o[1:]):
            if any(max(c[i], d[i]) < low[i] or min(c[i], d[i]) > high[i] for i in (0, 1)): continue      # far from the ray, and there are many of these
            along = abs((d[0] - c[0]) * u + (d[1] - c[1]) * v); off = abs((d[0] - c[0]) * n[0] + (d[1] - c[1]) * n[1])
            if along > off and ray.distance(LineString([c, d])) < 1e-6: return True
    return False

def ends(street):
    """(longest bare piece that a sidewalk leads to, number of places where one ends), or None."""
    bare = [x for x in street if x[0] == {'none'} and not any(divided(x[2], s, [y[2] for y in street if y is not x]) for s in ('left', 'right'))]; walks = [x for x in street if 'some' in x[0]]; longest, places = 0, 0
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
    shown = [(street_of(r), int(r.locator('> span').last.inner_text().split()[0])) for r in rows.all()]
    assert all(abs(m - want[n][0]) <= .51 for n, m in shown) and [m for _, m in shown] == sorted((m for _, m in shown), reverse=True)
    assert page.locator('path.find-mark').count() == sum(n for _, n in want.values()) and not page.problems

@pytest.mark.parametrize('town', ['thessaloniki'])
def test_a_source_that_never_says_none_gets_no_list(visit, town):
    page = ready(visit()); choose(page, town); page.wait_for_function("t => document.getElementById('town').dataset.town === t", arg=town); ready(page)
    assert page.locator('#find-ends').is_hidden() and page.locator('#find-unread').is_visible() and not page.problems

def test_a_row_opens_the_street_and_the_marks_go_with_the_list(visit):
    page = opened(ready(visit(width=390, height=800, locale='el-GR')), 'agios-nikolaos'); row = page.locator('#find-ends .rk').first; name = row.locator('b').inner_text()
    assert 'μετά κανένα σε καμία πλευρά' in row.inner_text(); row.click()
    assert page.inner_text('#card h3') == name and details(page).count('χωρίς πεζοδρόμιο') >= 2
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('#find-ends summary'); page.wait_for_function("!document.querySelector('path.find-mark')")
    choose(page, 'heraklion'); page.wait_for_function("location.hash === '#heraklion'"); assert page.locator('#problems').is_hidden() and not page.problems

def test_an_unknown_side_is_never_an_end():
    line = lambda a, b: [[25 + a / 1e3, 35], [25 + b / 1e3, 35]]; some, none, half = ({'some'}, 50, line(0, 1)), ({'none'}, 50, line(1, 2)), ({'none', None}, 50, line(1, 2))
    assert ends([some, none]) == (50, 1)
    assert ends([some, none, ({'some'}, 50, [[25.002, 35.0002], [25.001, 35.0002]])]) is None      # the other carriageway, 22 m away, has a sidewalk
    assert ends([some, half]) is None and ends([none]) is None
