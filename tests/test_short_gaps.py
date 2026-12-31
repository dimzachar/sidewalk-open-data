""""Short gaps in a sidewalk": worked out again here, from the data, and compared with the page."""
from collections import defaultdict
import re
from pathlib import Path
import pytest
from conftest import choose
from test_ends import REBUILT, TOWNS, divided, load, side
from test_map import ready

ROOT = Path(__file__).parent.parent
AT = '#feature-problem-short-gaps'

def streets(town, district=None):
    out = defaultdict(list); t = TOWNS[town]
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']
        if p['id'] in REBUILT or p['settlement'] != town or district and p['district'] != district or not p['street_name']: continue
        if p.get('survey_pedestrian_street') or p.get('survey_steps') or p['road_class'] in ('pedestrian', 'steps'): continue
        out[p['street_name']].append({'m': p['length_m'], 'line': f['geometry']['coordinates'], 'left': side(p, 'left'), 'right': side(p, 'right')})
    return out

def walks(street):
    """Each side of the street as chains of (stretch, side), one after the other, broken where the street forks or ends."""
    at = defaultdict(list); point = lambda s, e: tuple(round(v, 5) for v in s['line'][e])
    for i, s in enumerate(street):
        for e in (0, -1): at[point(s, e)].append((i, e))
    def on(i, d, e):
        """The stretch after the end e of stretch i, with its side that goes on from side d, and its far end."""
        here = at[point(street[i], e)]
        if len(here) != 2 or here[0][0] == here[1][0]: return None
        j, f = next(x for x in here if x[0] != i)
        return j, d if f != e else {'left': 'right', 'right': 'left'}[d], -1 - f
    seen = set()
    for i in range(len(street)):
        for d in ('left', 'right'):
            if (i, d) in seen: continue
            chain = [(i, d)]
            for e in (-1, 0):
                x = on(i, d, e); part = []
                while x and x[:2] not in chain + part and x[0] not in [c[0] for c in chain + part]: part.append(x[:2]); x = on(*x)
                chain = chain + part if e else part[::-1] + chain
            seen.update(chain); yield chain

def gaps(street):
    """[(length of the gap, length of the sidewalk it joins)]"""
    out = []
    for chain in walks(street):
        state = [street[i][d] for i, d in chain]; length = [street[i]['m'] for i, _ in chain]; runs = []
        for k, s in enumerate(state):
            if runs and runs[-1][0] == s: runs[-1][1].append(k)
            else: runs.append((s, [k]))
        for before, (s, ks), after in zip(runs, runs[1:], runs[2:]):
            m = sum(length[k] for k in ks)
            if s != 'none' or before[0] != 'some' or after[0] != 'some' or not 30 <= m <= 100: continue
            if any(divided(street[chain[k][0]]['line'], chain[k][1], [o['line'] for o in street if o is not street[chain[k][0]]]) for k in ks): continue
            out.append((m, sum(length[k] for k in before[1] + after[1])))
    return sorted(out, key=lambda g: -g[1])

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('rafina', None), ('athens', '1'), ('chalkida', None)])
def test_the_list_is_what_the_data_gives(visit, town, district):
    want = {n: g for n, v in streets(town, district).items() if (g := gaps(v))}; assert want
    page = ready(visit()); choose(page, town); page.wait_for_function("t => document.getElementById('town').dataset.town === t", arg=town); ready(page)
    page.wait_for_function(f"document.querySelector('{AT} .n').textContent"); assert page.inner_text(f'{AT} .n').split()[0] == str(len(want))
    page.click(f'{AT} summary'); page.wait_for_selector(f'{AT} .rk'); box = page.locator(AT)
    said = box.locator('p').nth(1).inner_text(); assert re.findall(r'\d+', said)[0] == str(sum(map(len, want.values()))) and abs(int(re.findall(r'\d+', said)[1]) - sum(m for g in want.values() for m, _ in g)) <= .51
    if len(want) > 12: box.locator('.more').click()
    rows = page.evaluate(f"[...document.querySelectorAll('{AT} .rk')].map(e => e.innerText)"); assert len(rows) == min(60, len(want)); joined = []
    lengths = sorted(round(g[0][1]) for g in want.values())
    for r in rows: joined.append(int(re.search(r'join (\d+) m', r)[1]))
    assert joined == sorted(joined, reverse=True) and all(abs(a - b) <= 1 for a, b in zip(sorted(joined), lengths))
    assert sorted(int(re.findall(r'(\d+) m', r)[-1]) for r in rows) == pytest.approx(sorted(g[0][0] for g in want.values()), abs=.51) and not page.problems

def test_an_unknown_side_a_fork_and_the_middle_of_the_road_are_no_gap():
    s = lambda a, b, left='some', right=None: {'m': b - a, 'line': [[24 + a / 1e5, 38], [24 + b / 1e5, 38]], 'left': left, 'right': right}
    assert gaps([s(0, 60), s(60, 100, 'none'), s(100, 150)]) == [(40, 110)]
    assert gaps([s(0, 60), s(60, 100, 'none'), s(100, 150, None)]) == [] and gaps([s(0, 60), s(60, 200, 'none'), s(200, 250)]) == []
    fork = {'m': 50, 'line': [[24.001, 38], [24.001, 38.0005]], 'left': 'some', 'right': 'some'}; assert gaps([s(0, 60), s(60, 100, 'none'), s(100, 150), fork]) == []
    twin = {'m': 150, 'line': [[24, 38.0001], [24.0015, 38.0001]], 'left': None, 'right': None}; assert gaps([s(0, 60), s(60, 100, 'none'), s(100, 150), twin]) == []

def test_it_works_on_a_phone_in_greek_and_is_left_out_where_there_is_no_gap(visit):
    page = visit(width=390, height=800, locale='el-GR', town='rafina'); ready(page); page.click(f'{AT} summary'); row = page.locator(f'{AT} .rk').first; row.wait_for()
    assert 'θα ενώνονταν' in row.inner_text(); name = row.locator('b').inner_text(); row.click()
    assert page.inner_text('#card h3') == name and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    choose(page, 'florina'); page.wait_for_function("document.getElementById('town').dataset.town === 'florina'"); ready(page)
    page.goto('about:blank'); page.goto(f'{page.site}#florina'); ready(page); page.wait_for_function(f"document.querySelector('{AT}').classList.contains('none')"); assert page.locator(AT).is_hidden() and not page.problems
