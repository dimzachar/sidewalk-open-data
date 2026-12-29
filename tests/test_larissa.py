"""Larissa: widths typed into the municipality's street layer. Which sidewalk is on which side is not stated, so nothing may suggest that it is known."""
import csv, json, sys
from collections import Counter
from pathlib import Path
import pytest
import town_files
from conftest import choose, views, details, find
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_city_plan as plans, build_larissa as L, pack

FEATURES = json.loads((ROOT / 'data/larissa.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
LINES = {f['properties']['id']: f['geometry']['coordinates'] for f in FEATURES}
TOWN = town_files.towns(ROOT / 'data')['larissa']
SIDES = [f'survey_sidewalk_{s}_{m}_m' for s in ('left', 'right') for m in ('min', 'max')]
PAIR = ['survey_sidewalk_narrower_m', 'survey_sidewalk_wider_m']
pair = lambda p: [p[k] for k in PAIR]
PLAN = 'city_plan_street_width_m'
both = lambda p: [p[SIDES[0]]] * 2 if p[SIDES[0]] is not None else pair(p)
km = lambda test: sum(p['length_m'] for p in ROWS if test(p)) / 1000

# --- the data

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/larissa.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]
    assert len({p['id'] for p in ROWS}) == len(ROWS)

def test_every_width_comes_from_the_street_layer():
    assert {k for p in ROWS for k in p if k.endswith('_m')} == {'length_m', 'survey_road_width_m', *SIDES, *PAIR, 'clear_passage_m', PLAN}
    source = town_files.published(ROOT / 'data')['sources'][TOWN['source']]
    assert source['url'] == L.LAYER and source['url'].startswith('https://gis.larissa-dimos.gr/')
    assert all(p['clear_passage_m'] is None and p['survey_date'] is None for p in ROWS)      # the layer states neither
    assert all(0 < p['survey_road_width_m'] <= 25 for p in ROWS if p['survey_road_width_m'] is not None)
    assert all(0 <= w < 10 for p in ROWS for w in both(p) if w is not None)

def test_a_side_is_named_only_when_both_sidewalks_are_the_same():
    for p in ROWS:
        assert len({p[k] for k in SIDES}) == 1, p['id']
        n, w = pair(p); assert (n is None and w is None) or (n < w and p[SIDES[0]] is None), p['id']

def test_a_street_without_widths_is_unknown():
    for p in ROWS:
        known = p['survey_pedestrian_street'] or p['survey_road_width_m'] is not None or both(p)[0] is not None
        assert (p['best_evidence'], p['confidence']) == (('survey', 'medium') if known else ('unknown', None)), p['id']

def test_the_texts_give_the_lengths_in_the_data():
    texts = json.loads((ROOT / 'data/towns/larissa.json').read_text(encoding='utf8'))['text']
    road, walks, differ = round(km(lambda p: p['survey_road_width_m'] is not None)), round(km(lambda p: both(p)[0] is not None)), round(km(lambda p: pair(p)[0] is not None))
    for lang in ('en', 'el'):
        assert f'{road} ' in texts['from.larissa'][lang] and f'{walks} ' in texts['from.larissa'][lang] and f'{differ} ' in texts['read.larissa_sides'][lang]

# road and each sidewalk of the standard cross-sections, from the values of category_width in the same layer
SECTIONS = {(2.8, 1.6), (4.6, 1.2), (5, 1.5), (6, 1.5), (6.5, 1.75), (7, 2), (8, 2), (8, 4.5), (9, 2), (9, 2.5), (9, 3), (9, 4.5), (10, 3), (10, 4.5), (11, 2), (11, 4.5), (12, 2), (12, 2.5), (12, 3), (13, 3), (14, 3)}

def test_the_texts_say_how_many_widths_may_be_the_plan():
    same = [p for p in ROWS if (p['survey_road_width_m'], p[SIDES[0]]) in SECTIONS]; town = json.loads((ROOT / 'data/towns/larissa.json').read_text(encoding='utf8'))
    n = f"{round(sum(p['length_m'] for p in same) / 1000)} "; method = town['open_data']['sources']['larissa-streets']['method']
    assert f'{len(same)} pieces ({n}km)' in (ROOT / 'docs/towns/larissa.md').read_text(encoding='utf8')
    assert all(f'{on} {n}{km}' in t[lang] for t in (town['text']['read.larissa_columns'], method) for lang, on, km in (('en', 'On', 'km'), ('el', 'Σε', 'χλμ')))

def test_planned_widths_stand_apart_from_the_widths_of_today():
    assert town_files.published(ROOT / 'data')['sources'][TOWN['plan_source']]['url'] == L.BLOCKS and TOWN['plan_alone']
    for p in ROWS:
        w = p[PLAN]; assert (p['plan_state'], p['plan_readings'] is None) == ((None, True) if w is None else ('pedestrian' if p['survey_pedestrian_street'] else 'unknown', False)), p['id']
        assert w is None or 0 < w <= 2 * plans.REACH and p['plan_readings'] >= plans.FEWEST and w >= (p['survey_road_width_m'] or 0), p['id']
    texts = json.loads((ROOT / 'data/towns/larissa.json').read_text(encoding='utf8')); n = f"{round(km(lambda p: p[PLAN]))} "
    assert all(n in t[lang] for t in (texts['text']['from.larissa_plan'], texts['open_data']['town']['coverage']) for lang in ('en', 'el'))

@pytest.mark.parametrize('street, widths', [('ΦΑΡΣΑΛΩΝ', [22]), ('ΘΕΟΦΡΑΣΤΟΥ', [15, 22]), ('ΒΟΛΟΥ', [24, 30])])
def test_planned_widths_are_those_the_changes_of_the_plan_name(street, widths):
    """Layer 10 of the server says how wide these streets were made."""
    on = [p for p in ROWS if p['street_name'] == street and p[PLAN]]
    for w in widths: assert sum(p['length_m'] for p in on if abs(p[PLAN] - w) <= .3) >= sum(p['length_m'] for p in on) / (len(widths) + 1)

def test_a_piece_with_two_planned_widths_stays_blank():
    """Rodopoulou is 17 m wide in the plan, and 7 m past a traffic island. A street that opens towards its corner keeps its width."""
    assert L.two_widths([7] * 6 + [22.7, 21.3, 20, 18.7, 17.6] + [17] * 19, 17) and L.two_widths([7] * 13 + [5.3] * 3, 7)
    assert not L.two_widths([8] * 15 + [9.1, 11.3, 13.5, 15.7], 8) and not L.two_widths([8] * 5 + [26.8] + [8] * 4, 8) and not L.two_widths([10, 10.1, 9.9], 10)
    assert {p['id']: p[PLAN] for p in ROWS if p['id'] in ('lar-1149', 'lar-8727')} == {'lar-1149': None, 'lar-8727': None}

def test_the_open_data_calls_them_planned():
    out = {s['id']: s for s in json.loads((ROOT / '_site/data/v1/towns/larissa.json').read_text(encoding='utf8'))['stretches']}
    p = next(p for p in ROWS if p[PLAN]); w, = [w for w in out[p['id']]['widths'] if w['kind'] == 'city_plan']
    assert (w['part'], w['state'], w['min_m']) == ('street', 'planned', p[PLAN])

# --- how the layers are read

@pytest.mark.parametrize('said, left_out', [('Ακυρώθηκε με την Απόφαση ΣτΕ 240/2001', True), ('ΣΤΕ ακύρωση της 180ΑΑΠ/2015', True), ('Απορρίθηκε με την 7/29-12-2002 Απόφαση ΣΧΟΠ', True),
                                            ('ΑΚΥΡΩΣΗ ΜΕΓΙΣΤΟΥ ΕΠΙΤΡΕΠΟΜΕΝΟΥ ΥΨΟΥΣ', False), ('Τροποποίηση χρήσεων γης', False), (None, False)])
def test_a_change_that_was_undone(said, left_out):
    assert L.undone(dict(fek=None, descr=said, hints=None, comments=None)) == left_out

@pytest.mark.parametrize('width, material, read', [(1.5, 1, 1.5), (1.5, None, 1.5), (None, 1, None), (None, 7, 0), (0, 7, 0), (0, 1, None), (1.5, 7, None), (150, 1, None), (10, 1, None)])
def test_one_sidewalk(width, material, read):
    assert L.walk(width, material)[0] == read

def test_two_sidewalks():
    known = lambda a, b: {k.removeprefix('survey_sidewalk_'): v for k, v in L.place(a, b).items() if v is not None}
    assert known(1.5, 1.5) == {'left_min_m': 1.5, 'left_max_m': 1.5, 'right_min_m': 1.5, 'right_max_m': 1.5}
    assert known(2, 1) == known(1, 2) == {'narrower_m': 1, 'wider_m': 2}
    assert known(0, 0) == dict.fromkeys(('left_min_m', 'left_max_m', 'right_min_m', 'right_max_m'), 0)
    assert known(1.5, None) == known(None, None) == {}      # one sidewalk whose side is not stated says nothing about either side

def test_impossible_road_widths_are_blank():
    assert [L.road(w)[0] for w in (None, 0, 5.5, 25, 45, 700)] == [None, None, 5.5, 25, None, None]

def test_the_open_data_names_no_side_for_two_different_sidewalks():
    out = {s['id']: s for s in json.loads((ROOT / '_site/data/v1/towns/larissa.json').read_text(encoding='utf8'))['stretches']}
    p = next(p for p in ROWS if pair(p)[0] is not None)
    walks = [w for w in out[p['id']]['widths'] if w['part'] == 'sidewalk']
    assert [(w['side'], w['min_m'], w['max_m']) for w in walks] == [(None, w, w) for w in pair(p)]
    assert all('which side' in w['note'] for w in walks)

# --- the page

def open_larissa(page):
    choose(page, 'larissa'); page.wait_for_function("/Larissa|Λάρισα/.test(document.getElementById('ttl').textContent)")
    return ready(page)

def inside(p):
    """In the middle of the map as the town opens."""
    lat, lon = TOWN['start'][0]
    return all(abs(x - lon) < .0035 and abs(y - lat) < .0015 for x, y in LINES[p['id']])

def first(test):
    return next(p for p in sorted(ROWS, key=inside, reverse=True) if p['survey_road_width_m'] and not p['survey_pedestrian_street'] and test(p))

def only(visit, *rows, **options):
    """The page with a few stretches of Larissa on the map. The first one is selected, so its card is open and it is drawn in black."""
    page = visit(**options)
    drawn = page.evaluate("async () => Object.fromEntries(Data.unpack(await (await fetch('larissa.json')).json()).map(p => [p.id, {...p, xy: p.xy, xl: p.xl, xr: p.xr}]))")
    page.route('**/larissa.json', lambda r: r.fulfill(json=pack.rows([{k: v for k, v in drawn[p['id']].items() if v is not None} for p in rows])))
    return open_larissa(ready(page))

def test_a_visitor_opens_larissa(visit):
    page = open_larissa(ready(visit())); km = Counter()
    for p in ROWS:
        if p['survey_pedestrian_street']: continue
        for w in both(p): km[None if w is None else w < 1.5] += p['length_m']
    assert f'{round(100 * km[True] / (km[True] + km[False]))}%' in page.inner_text('#ttl')
    assert colours(page) > 4 and 'non-commercial' in page.inner_text('#credits').lower() and page.locator('#about-larissa').is_visible()
    assert {'walk', 'road', 'fix'} <= views(page) and not page.problems

def test_the_plan_is_shown_by_itself(visit):
    p = first(lambda p: p['street_name'] and p[PLAN] and p[PLAN] >= 6 and pair(p)[0]); page = only(visit, p); find(page, p['street_name'])
    assert page.inner_text('#m-plan') == 'Planned widths'; page.click('#m-plan')
    assert 'Planned 6 to under 9 m' in page.inner_text('#keys') and page.locator('#plan').is_hidden()
    card = details(page); assert 'City plan, planned' in card and f'{p[PLAN]:.1f} m, sidewalks included' in card and 'undefined' not in card
    assert page.locator(f'#card a[href="{L.BLOCKS}"]').count() and page.locator(f'#card a[href="{L.LAYER}"]').count() and not page.problems

@pytest.mark.parametrize('test, named, neither', [(lambda p: pair(p)[0] and pair(p)[1] < 1.5, False, True), (lambda p: pair(p)[0] and pair(p)[0] < 1.5 < pair(p)[1], False, False),
                                                  (lambda p: p[SIDES[0]] == 1, True, True)])
def test_the_card_names_a_side_only_when_it_is_known(visit, test, named, neither):
    p = first(lambda p: p['street_name'] and test(p)); page = only(visit, p); find(page, p['street_name']); text = details(page)
    assert 'date not stated' in text and all(f'{w:g} m' in text or f'{w:.1f} m' in text or f'{w:.2f} m' in text for w in both(p))
    assert ('does not say which side' in text) != named and ('Neither sidewalk reaches' in text) == neither
    assert (page.locator('#card dt:text-is("One sidewalk")').count() == 1) != named and not page.problems

@pytest.mark.parametrize('test, painted', [(lambda p: pair(p)[0] and 1.5 <= pair(p)[0] and pair(p)[1] <= 2.1, 'w3'), (lambda p: pair(p)[0] and pair(p)[0] < 1.5 < pair(p)[1], 'unknown')])
def test_two_sidewalks_colour_the_street_only_when_they_are_in_one_class(visit, test, painted):
    page = only(visit, first(lambda p: p['street_name'] and p[SIDES[0]] == 2.5), first(test))
    assert page.evaluate("""name => {const x=document.createElement('canvas').getContext('2d');const e=document.createElement('i');e.style.color=`var(--${name})`;document.body.append(e);x.fillStyle=getComputedStyle(e).color;x.fillRect(0,0,1,1);
        const w=x.getImageData(0,0,1,1).data;for(const c of document.querySelectorAll('.leaflet-roads-pane canvas')){const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
        for(let i=0;i<d.length;i+=4)if(d[i+3]>250&&d[i]==w[0]&&d[i+1]==w[1]&&d[i+2]==w[2])return true}return false}""", painted) and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
def test_larissa_is_all_greek_and_fits(visit, width):
    page = open_larissa(ready(visit(width, 780, locale='el-GR')))
    assert not english(page) - {'PDF'}
    assert page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

def test_the_card_of_two_different_sidewalks_is_all_greek(visit):
    page = only(visit, p := first(lambda p: p['street_name'] and pair(p)[0]), locale='el-GR'); find(page, p['street_name'])
    assert 'Το άλλο πεζοδρόμιο' in details(page) and not english(page) - {'PDF'} and not page.problems
