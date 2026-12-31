"""The count of streets with room for proper sidewalks: the same as the picture of each street, and as the towns' own files counted in another way."""
import csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
import pytest
import build_space as S, room, town_files
from test_map import ready
from conftest import many

ROOT = Path(__file__).parent.parent
TOWNS, _ = S.load(ROOT / 'data', ROOT / '_site')
PAGE = (ROOT / '_site/space.html').read_text(encoding='utf8')
stretches = lambda town: json.loads((ROOT / f'_site/data/v1/towns/{town}.json').read_text(encoding='utf8'))['stretches']

def test_every_stretch_is_counted_as_its_picture_shows_it(visit):
    page = ready(visit()); page.add_script_tag(url='picture.js'); seen = Counter()
    same = {'already': {'already'}, 'fits': {'fits 2.05'}, 'smaller': {'fits 1.7', 'already'}, 'unsure': {'unsure'}, 'narrow': {'one', 'level', 'tiny', 'narrow'}}
    for town in TOWNS:
        shown = many(page, """async town => { const { plan } = await import('./features/proper-sidewalk.js');
            return (await (await fetch(`data/v1/towns/${town}.json`)).json()).stretches.map(s => { const p = plan(Picture.facts(s)); return [p.is + (p.is === 'fits' ? ' ' + p.to : ''), p.road?.[0]]; }); }""", town)
        for s, (is_, rest) in zip(stretches(town), shown, strict=True):
            if 'rebuilt_by' in s: assert is_ == 'unknown', s['id']; continue      # the picture takes them for unknown, the share of the town counts them (docs/rebuilt.md)
            w = room.today(s); assert bool(w) == (is_ != 'unknown'), s['id']
            if not w: continue
            name, left = room.outcome(*w); seen[name] += 1; assert is_ in same[name], (s['id'], name, is_)
            if name == 'fits': assert left == pytest.approx(rest), s['id']
    assert set(seen) == set(same) and not page.problems

def test_athens_and_larissa_are_counted_again_from_their_own_files():
    """In centimetres and from the columns, with the divided roads taken out by name of the stretch."""
    least = {'none': 0, '<1.0': 0, '1.0-2.0': 100, '>2.0': 205}
    for town in ('athens', 'larissa'):
        apart = {s['id'] for s in divided_ones(town)}; read = has = keeps = 0
        with open(ROOT / f'data/{town}.csv', encoding='utf-8-sig') as f:
            for p in csv.DictReader(f):
                if p.get('survey_pedestrian_street') or p.get('survey_steps') or p['road_class'] in ('pedestrian', 'steps') or p['id'] in apart or not p['survey_road_width_m']: continue
                if town == 'athens': sides = [least.get(p[f'survey_sidewalk_{d}_class_m']) for d in ('left', 'right')]
                else:
                    pair = [p['survey_sidewalk_narrower_m'], p['survey_sidewalk_wider_m']] if p['survey_sidewalk_narrower_m'] else [p['survey_sidewalk_left_min_m'], p['survey_sidewalk_right_min_m']]
                    sides = [round(100 * float(x)) if x else None for x in pair]
                if None in sides: continue
                m = float(p['length_m']); taken = sum(max(0, 205 - x) for x in sides); rest = round(100 * float(p['survey_road_width_m'])) - taken
                read += m; has += m * (taken == 0 or rest >= 350); keeps += m * (taken > 0 and rest >= 600)
        t = S.room_for(TOWNS, [town]); assert [t['read'], t['room'], t['two']] == pytest.approx([read / 1000, has / 1000, keeps / 1000], abs=.01), town

def divided_ones(town):
    streets, all_ = defaultdict(list), stretches(town)
    for s in all_: streets[s['street_name']].append(s)
    return [s for s in all_ if s['street_name'] and any(room.divided(s['line'], d, [o['line'] for o in streets[s['street_name']] if o is not s]) for d in ('left', 'right'))]

def test_the_parts_add_up_and_a_range_never_makes_room():
    m = S.room_for(TOWNS); assert m['read'] == pytest.approx(sum(m[k] for k in ('already', 'fits', 'smaller', 'unsure', 'narrow'))) and m['fits'] == pytest.approx(m['two'] + m['one']) and 0 < m['room'] < m['read'] < m['all']
    w = lambda low, high=None, figure='single': {'figure': figure, 'min_m': low, 'max_m': low if high is None else high}
    assert room.outcome(w(1), w(1), w(5.6)) == ('fits', 3.5) and room.outcome(w(1), w(1), w(5.59))[0] == 'smaller'
    assert room.outcome(w(1, 2, 'class'), w(1), w(5.5))[0] == 'smaller' and room.outcome(w(None, 1, 'class'), w(None, 1, 'class'), w(6))[0] == 'unsure'
    assert room.outcome(w(3), w(1), w(5))[0] == 'fits' and room.outcome(w(2.05), w(3), w(2)) == ('already', 2) and room.outcome(w(1), w(1), w(3))[0] == 'narrow'

def test_the_page_says_the_figure_with_what_it_covers_and_leaves_out():
    m = S.room_for(TOWNS); share = f"{100 * m['room'] / m['read']:.0f}%"
    for lang, words in (('en', ['parking', 'traffic', 'trees', 'not a ranking']), ('el', ['στάθμευση', 'κυκλοφορία', 'δέντρα', 'Δεν είναι κατάταξη'])):
        part = re.search(rf'<section id="room-{lang}">.*?</section>', PAGE, re.S)[0]; quote = re.search('<blockquote>.*?</blockquote>', part, re.S)[0].lower()
        assert share in quote and all(w.lower() in part.lower() for w in words) and all(w in quote for w in words[:3]) and f"{100 * m['read'] / m['all']:.0f}%" in quote and not re.search(r'\{|None|€', part)
        assert f"{m['one']:.0f} {'km of them it keeps room for one direction' if lang == 'en' else 'χλμ. από αυτά μένει χώρος για μία κατεύθυνση'}" in quote      # whoever quotes the figure takes its price along
        assert {n for n in TOWNS if TOWNS[n]['room'].get('read', 0) >= S.LEAST * 1000} == set(re.findall(rf'id="room-([a-z-]+)-{lang}"', part))

def test_a_link_opens_at_the_figure_and_it_can_be_copied(browser, site):
    context = browser.new_context(locale='el-GR', viewport={'width': 360, 'height': 740}, permissions=['clipboard-read', 'clipboard-write']); page = context.new_page(); page.goto(site.url + 'space#room')
    part = page.locator('#room-el'); part.wait_for(); assert part.bounding_box()['y'] < 200
    part.locator('.copy').click(); page.wait_for_function("document.querySelector('#room-el .copy').textContent === 'Αντιγράφηκε'")
    said = page.evaluate('navigator.clipboard.readText()'); assert '2,05 μ.' in said and said.endswith('/space#room'); context.close()
