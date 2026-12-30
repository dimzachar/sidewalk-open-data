"""Streets of our towns that lie in the municipality next door: they stay where they are, the card says so, and the letter goes to the right one."""
import json
from pathlib import Path
from urllib.parse import quote
import pytest
import town_files
from test_map import TEXT, english
from test_ask_town import BOX

ROOT = Path(__file__).parent.parent
NEXT = json.loads((ROOT / 'data/streets_next_town.json').read_text(encoding='utf8')); PLACES = NEXT['municipalities']; LETTERS = town_files.letters(ROOT / 'data'); TOWNS = town_files.towns(ROOT / 'data')
features = lambda town: json.loads((ROOT / f'data/{TOWNS[town].get("file", "segments")}.geojson').read_text(encoding='utf8'))['features']
rows = lambda town: {f['properties']['id']: f['properties'] for f in features(town)}

def one(town, kind, known):
    """A named street of the town that lies in, or beside, a municipality with (known) or without an address of its own here."""
    for number, ids in NEXT['towns'][town][kind].items():
        if (PLACES[number].get('town') in LETTERS) != known: continue
        for i in ids:
            if (p := rows(town)[i])['street_name'] and not any(p.get(k) for k in ('survey_pedestrian_street', 'survey_steps')) and p.get('road_class') not in ('pedestrian', 'steps'): return p, PLACES[number]
    raise LookupError(town)

def test_every_stretch_is_still_in_its_town_and_in_one_list_only():
    for town, x in NEXT['towns'].items():
        own = rows(town); ids = [i for v in x.values() for l in v.values() for i in l]
        assert len(ids) == len(set(ids)) and all(own[i]['settlement'] == town for i in ids), town
        assert all(PLACES[n].get('town') != town for v in x.values() for n in v)
    assert sum(len(l) for x in NEXT['towns'].values() for l in x.get('in', {}).values()) > 700

def opened(visit, town, p, **more):
    page = visit(town=town, **more); x, y = middle(p['id'], town); page.goto('about:blank'); page.goto(f"{page.site}#{town}/{quote(p['id'], safe='')}/{y:.5f},{x:.5f}")
    page.wait_for_selector('#card h3'); return page

def middle(i, town):
    xy = next(f for f in features(town) if f['properties']['id'] == i)['geometry']['coordinates']; return xy[len(xy) // 2]

def letter(page):
    page.evaluate("document.getElementById('street-act').open = true"); page.click(f'{BOX} summary'); page.wait_for_selector('#ask-body')
    page.wait_for_function("document.getElementById('ask-to').textContent"); return page.input_value('#ask-body'), page.inner_text('#ask-to')

def test_the_letter_goes_to_the_municipality_where_the_street_lies(visit):
    p, place = one('kifisia', 'in', True); page = opened(visit, 'kifisia', p, locale='el-GR')
    assert place['el'] in page.inner_text('#lies') and not english(page)
    body, to = letter(page); assert f"({place['el']})" in body and 'Κηφισιά' not in body
    assert LETTERS[place['town']].get('email', LETTERS[place['town']].get('page')) in to + page.inner_html('#ask-to') and LETTERS['kifisia']['email'] not in to
    assert '#kifisia/' in page.url and not page.problems      # the link stays as it is

def test_without_an_address_the_letter_names_no_other_municipality(visit):
    p, place = one('agia-paraskevi', 'in', False); page = opened(visit, 'agia-paraskevi', p)
    body, to = letter(page); assert place['el'] in body and to == TEXT['ask-town.no_address']['en'] and '@' not in to
    assert place['en'] in page.inner_text('#lies') and not page.problems

def test_the_card_speaks_of_no_letter_where_none_is_offered(visit):
    ids = {i for l in NEXT['towns']['lykovrysi-pefki']['in'].values() for i in l}; p = next(p for i, p in rows('lykovrysi-pefki').items() if i in ids and p['survey_sidewalk_left_class_m'] == p['survey_sidewalk_right_class_m'] == '>1.5')
    page = opened(visit, 'lykovrysi-pefki', p); page.wait_for_selector('#street-act', state='attached')
    assert page.locator(BOX).is_hidden() and 'next door' in page.inner_text('#lies') and 'letter' not in page.inner_text('#lies') and not page.problems

def test_a_street_along_the_boundary_stays_with_its_town(visit):
    p, place = one('chalandri', 'edge', False); page = opened(visit, 'chalandri', p)
    assert place['en'] in page.inner_text('#lies') and 'may belong to both' in page.inner_text('#lies') and not page.problems

def test_a_street_well_inside_its_town_says_nothing_of_a_boundary(visit):
    away = {i for x in NEXT['towns']['chalandri'].values() for l in x.values() for i in l}; p = next(p for i, p in rows('chalandri').items() if i not in away and p['street_name'])
    page = opened(visit, 'chalandri', p)
    assert page.locator('#lies').count() == 0 and not page.problems

def test_a_street_of_the_next_municipality_counts_in_no_figure_or_list_of_the_town(visit):
    import build_compare
    out = {i for l in NEXT['towns']['rafina']['in'].values() for i in l}; own = rows('rafina')
    m = build_compare.measure(town_files.inside(ROOT / 'data', json.loads((ROOT / '_site/data/v1/towns/rafina.json').read_text(encoding='utf8'))['stretches']))
    roads = [p for i, p in own.items() if i not in out and not any(p.get(k) for k in ('survey_pedestrian_street', 'survey_steps')) and p.get('road_class') not in ('pedestrian', 'steps')]
    every = 2 * sum(p['length_m'] for p in roads); read = sum(p['length_m'] * sum(bool(p[f'survey_sidewalk_{s}_class_m']) for s in ('left', 'right')) for p in roads); told = f'{read / 1000:.1f} of {every / 1000:.1f} km'
    assert abs(m['read'] - read) < 1 and told in (ROOT / '_site/compare.html').read_text(encoding='utf8')
    kept = {s['id'] for s in json.loads((ROOT / '_site/data/v1/towns/rafina.json').read_text(encoding='utf8'))['stretches']}; assert out <= kept      # they stay in the dataset, with their ids
    page = visit(town='rafina'); page.wait_for_selector('#keys .k')
    page.wait_for_function("document.getElementById('sum-text').textContent"); text = page.locator('#sum-text').text_content()
    assert f'{read / 1000:.1f} km of {every / 1000:.1f} km' in text, text
    assert not page.problems
