"""The sentence of a route leaves nothing out: how much of the sidewalk is narrow, the footpaths, and the narrower side where both sides of a street were read."""
import json, re
from pathlib import Path
import pytest
from conftest import with_routes
from test_map import ready
from test_nameless import TEXT, rows
from test_nameless_tools import LANGS, middle, routed

ROOT = Path(__file__).parent.parent
def number(t): return int(re.match(r'[\d.,]+', t)[0].replace(',', '').replace('.', '')) if t[0].isdigit() else 5      # "under 10 m"
def said(page, key, l):
    """The metres that a sentence gives: of the second route and of the shortest one. None when it is not there."""
    m = r'(?:κάτω από |under )?[\d.,]+ (?:m|μ)\.?'; n = f"(?:(?P<x>{m}) (?:instead of|αντί για) (?P<y>{m})|(?P<z>{m}))"
    found = re.search(re.escape(TEXT[key][l].replace('.', '.')).replace(re.escape('{n}.'), n), page.inner_text('#wk-sum'))
    return found and [number(re.sub(r'^\D+', '', v)) for v in ((found['x'], found['y']) if found['x'] else (found['z'],) * 2)]
def table(page):
    all_ = page.evaluate("[...document.querySelectorAll('#wk-tab tbody tr:not(.sum):not(.cr)')].map(r => [...r.children].map(c => c.textContent))")
    return {r[0]: [number(re.sub(r'^\D+', '', c)) for c in (r[1], r[-1])] for r in all_}
def trip(page, town, a, b): all_ = rows(town); return routed(page, town, middle(all_[a][1]), middle(all_[b][1]))

@pytest.mark.parametrize('l, locale', LANGS)
def test_narrow_sidewalks_on_a_route_are_said(visit, l, locale):
    page = visit(320, 640, town='dafni-ymittos', locale=locale); trip(page, 'dafni-ymittos', 'daf-178-557', 'daf-191-145')
    narrow = [m for k, m in table(page).items() if re.search(r'under 1\.\d|κάτω από 1,\d|1\.0–1\.5|1,0–1,5', k)]; assert narrow
    got = said(page, 'route.sum.narrow', l); assert got and got[0] > 100 and all(abs(sum(n[i] for n in narrow) - got[i]) <= 10 * len(narrow) for i in (0, 1))
    assert not said(page, 'route.sum.path', l) and '..' not in page.inner_text('#wk-sum') and page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems

@pytest.mark.parametrize('l, locale', LANGS)
def test_sidewalks_with_works_since_the_recording_are_not_called_unknown(visit, l, locale):
    page = visit(320, 640, town='chalkida', locale=locale); there = [i for i, (name, *_) in rows('chalkida').items() if name == 'Αρεθούσης']
    trip(page, 'chalkida', there[0], there[-1]); label = TEXT['route.kind.rebuilt'][l]
    got = said(page, 'route.sum.rebuilt', l); assert min(got) > 100 and got == table(page)[label] and label in page.inner_text('#wk-list')
    assert max(said(page, 'route.sum.dark', l)) < min(got) and TEXT['route.mostly_unknown'][l] not in page.inner_text('#wk-note')
    assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems

def test_a_class_with_the_line_inside_it_and_footpaths_are_said(visit):
    page = visit(390, 844, town='athens'); trip(page, 'athens', 'ath-12604', 'ath-873'); t = table(page)
    assert said(page, 'route.sum.path', 'en') == t[TEXT['route.kind.path']['en']] and min(said(page, 'route.sum.path', 'en')) > 500
    parts = [said(page, k, 'en') for k in ('route.sum.walk', 'route.sum.path', 'route.sum.bare', 'route.sum.dark')]; whole = page.evaluate("[...document.querySelectorAll('#wk-tab .sum td')].map(c => c.textContent)")
    assert all(abs(sum(p[i] for p in parts) - number(whole[i])) <= 20 for i in (0, 1)) and min(said(page, 'route.sum.between', 'en')) > 0 and min(said(page, 'route.sum.narrow', 'en')) > 0 and not page.problems

def test_of_two_sides_that_cost_the_same_the_wider_one_is_taken(visit):
    page = with_routes(ready(visit()))
    for wide in (0, 1):
        for sidewalk in (True, False):
            got = page.evaluate("""([wide, sidewalk]) => {const net = Walk.network([{id: 'a', xy: [[23.7, 38], [23.71, 38]]}], {ramps: {}, kinds: () => (wide ? ['thin', 'broad'] : ['broad', 'thin'])});
              net.levels = {thin: 'narrow', broad: 'good'}; const at = x => Walk.snap(net, [x, 38]); return Walk.find(net, at(23.702), at(23.708), {sidewalk}).by}""", [wide, sidewalk])
            assert list(got) == ['broad'], (wide, sidewalk, got)

def test_a_sidewalk_on_one_side_only_is_narrow_where_the_route_says_so():
    """route.kind.part says "under 1.5 m". A wider one, once the data has it, needs other words."""
    found = 0
    for f in json.loads((ROOT / 'data/segments.geojson').read_text(encoding='utf8'))['features']:
        p = f['properties']
        if p.get('need_state') == 'ranked' or p.get('survey_pedestrian_street') or p.get('road_class') in ('steps', 'pedestrian'): continue
        for s in ('left', 'right'):
            w, c = p.get(f'existing_sidewalk_{s}_min_m'), p.get(f'survey_sidewalk_{s}_class_m')
            if w is None and c in (None, 'none'): continue
            found += 1; most = w if w is not None else float(re.findall(r'[\d.]+', c)[-1]) if not c.startswith(('>', '≥')) else 99
            assert most <= 1.5, (p.get('id'), w, c)
    assert found
