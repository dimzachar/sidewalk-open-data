"""Rafina, Acharnes, Elefsina, Chalkida and Kos: classes read from maps that are pictures, on the right side of each street, and blank where the picture is not clear."""
import csv, io, json, random, re, sys
import town_files
from collections import Counter
from pathlib import Path
import numpy as np
import pytest
from PIL import Image, ImageDraw
from shapely.geometry import LineString
from conftest import choose, details
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_picture_towns, read_sides

load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = {t: load(f'{t}.geojson')['features'] for t in ('rafina', 'acharnes', 'elefsina', 'chalkida', 'kos')}
ROWS = {t: [f['properties'] for f in F] for t, F in FEATURES.items()}
TOWNS = town_files.towns(ROOT / 'data')
WALKS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
CLASSES = {'rafina': {'none', '<1.5', '1.5-2.1', '2.1-3.0', '>3.0'}, 'acharnes': {'none', '<1.5', '≥1.5'}, 'elefsina': {'none', '<1.5', '≥1.5'},
           'chalkida': {'none', '<1.5', '≥1.5'}, 'kos': {'<1.5', '≥1.5'}}
towns = pytest.mark.parametrize('town', FEATURES)

def metres(town):
    m = Counter()
    for p in ROWS[town]:
        for k in WALKS: m[p[k]] += p['length_m']
    return m

def share(town, *classes):
    m = metres(town); del m[None]
    return 100 * sum(m[c] for c in classes) / sum(m.values())

# --- the data

@towns
def test_csv_and_geojson_hold_the_same_data(town):
    with open(ROOT / f'data/{town}.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS[town]]

@towns
def test_the_plan_gives_its_own_sidewalk_classes_and_no_other_width(town):
    rows = ROWS[town]; ids = [p['id'] for p in rows]
    assert len(set(ids)) == len(ids) and max(map(len, ids)) <= 20
    assert {k for p in rows for k in p if k.endswith('_m')} == {'length_m', *WALKS, 'clear_passage_m'}
    assert {p[k] for p in rows for k in WALKS} == CLASSES[town] | {None}
    assert all(p['clear_passage_m'] is None for p in rows)
    source = town_files.published(ROOT / 'data')['sources'][TOWNS[town]['source']]
    assert source['url'].startswith('https://') and 'PDF' in source['title']

@towns
def test_a_street_that_could_not_be_read_is_unknown(town):
    dated = TOWNS[town]['surveyed'] != 'undated'        # the plans of Chalkida and Kos do not say when the sidewalks were surveyed
    for p in ROWS[town]:
        known = any(p[k] for k in WALKS)
        assert (p['best_evidence'], p['confidence'], bool(p['survey_date'])) == (('survey', 'medium', dated) if known else ('unknown', None, False)), p['id']
    assert 0 < metres(town)[None] < .25 * sum(metres(town).values())

@towns
def test_the_lines_are_in_the_town(town):
    (south, west), (north, east) = TOWNS[town]['bounds']
    assert not [f['properties']['id'] for f in FEATURES[town] for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

def test_the_shares_are_near_those_the_plans_print():
    """Rafina, page 6, among the streets that have a sidewalk; Acharnes, page 117: about 21% wide enough; Elefsina, page 45: 10%; Chalkida, page 64: about 30%."""
    has = 100 - share('rafina', 'none'); printed = 34.46 + 7.74 + 2.81 + 1.71
    for c, published in (('<1.5', 34.46), ('1.5-2.1', 7.74), ('2.1-3.0', 2.81), ('>3.0', 1.71)):
        assert abs(100 * share('rafina', c) / has - 100 * published / printed) < 4, c
    assert abs(share('acharnes', '≥1.5') - 21) < 5 and abs(share('elefsina', '≥1.5') - 10) < 2 and abs(share('chalkida', '≥1.5') - 30) < 5

@pytest.mark.parametrize('town, wide', [('acharnes', '≥1.5'), ('elefsina', '≥1.5'), ('chalkida', '≥1.5'), ('rafina', None)])
def test_the_shares_written_in_the_texts_are_those_of_the_data(town, wide):
    """They are written by hand, so they go stale when sides are read again."""
    texts = json.loads((ROOT / 'data/towns' / f'{town}.json').read_text(encoding='utf8'))['text']; m = metres(town)
    read = f'{100 * (1 - m[None] / sum(m.values())):.0f}%'
    if wide:
        streets = [(p['length_m'], p[k]) for p in ROWS[town] if p['road_class'] not in ('pedestrian', 'steps') for k in WALKS if p[k]]
        shares = [share(town, wide), 100 * sum(l for l, c in streets if c == wide) / sum(l for l, _ in streets)]
    else: shares = [share(town, 'none'), share(town, '<1.5'), share(town, '1.5-2.1', '2.1-3.0', '>3.0')]
    for lang in ('en', 'el'):
        assert re.findall(r'\d+%', texts[f'read.{town}_picture'][lang])[-1] == read, lang
        for v in shares: assert f'{v:.0f}%' in texts[f'read.{town}_shares'][lang], (lang, v)

@pytest.mark.parametrize('town, street, side, expected', [      # read by eye on the maps
    ('acharnes', 'Δεκελείας', None, '≥1.5'), ('elefsina', 'Ηρώων Πολυτεχνείου', None, '≥1.5'),
    ('chalkida', 'Αβάντων', None, '≥1.5'), ('chalkida', 'Βώκου', None, '<1.5'), ('kos', 'Ιπποκράτους', None, '≥1.5'),
    ('kos', 'Ακτή Μιαούλη', 'west', '<1.5'), ('kos', 'Ακτή Μιαούλη', 'east', '≥1.5')])
def test_known_streets_have_their_class(town, street, side, expected):
    m = Counter()
    for p in ROWS[town]:
        if p['street_name'] == street:
            for k, lies in zip(WALKS, ('left_side_is', 'right_side_is')):
                if side is None or side in p[lies]: m[p[k]] += p['length_m']
    del m[None]
    assert m.most_common(1)[0][0] == expected, m

def test_the_orange_of_a_main_road_is_not_a_narrow_sidewalk():
    """Karamanli has red lines (no sidewalk) on the plan, Papadimitriou green ones (over 1.5 m). Both were once published as under 1.5 m."""
    p = {p['id']: p for p in ROWS['chalkida']}
    assert p['chk-32275468-2'][WALKS[1]] in (None, 'none') and p['chk-32243402-3'][WALKS[0]] in (None, '≥1.5')
    paint = np.array([[(255, 214, 172), (251, 230, 187), (252, 252, 160), (239, 243, 102), (176, 36, 40), (50, 104, 30), (255, 255, 255)]], np.uint8)
    m = build_picture_towns.TOWNS['chalkida']['maps'][0]; got = build_picture_towns.without(paint, [c for _, c in m['colours']], m['fill'])
    assert (got[0, 0] == 255).all() and (got[0, 2:] == paint[0, 2:]).all()

@pytest.mark.parametrize('town', build_picture_towns.UNCLEAR)
def test_a_side_that_the_map_does_not_show_clearly_stays_blank(town):
    """Compared with the map by eye: the colour there belongs to another street, or two colours run together."""
    rows = {f['properties']['id']: f['properties'] for f in load(f'{town}.geojson')['features']}; t = build_picture_towns.TOWNS[town]
    assert build_picture_towns.UNCLEAR[town] in [m.get('unclear') for m in t['maps']]
    for name, side in build_picture_towns.UNCLEAR[town].items():
        for s in side if isinstance(side, tuple) else (side,): assert not rows[f"{t['prefix']}-{name}"][WALKS[0 if s == 1 else 1]], f'{name}: blank, but still on the map as an unknown street'

@pytest.mark.parametrize('town', build_picture_towns.UNCLEAR_ROADS)
def test_a_road_width_that_belongs_to_something_else_stays_blank(town):
    """Compared with the map by eye: the colour there is another street's, the border of the town or OpenStreetMap's own."""
    rows = {f['properties']['id']: f['properties'] for f in load(f'{town}.geojson')['features']}; t = build_picture_towns.TOWNS[town]; left_out = build_picture_towns.UNCLEAR_ROADS[town]
    assert dict.fromkeys(left_out, 0) in [m.get('unclear') for m in t['maps']]
    assert not [n for n in left_out if rows[f"{t['prefix']}-{n}"]['survey_road_class_m']]

def test_road_widths_of_ilioupoli_that_belong_to_something_else_stay_blank():
    rows = {f['properties']['id']: f['properties'] for f in load('ilioupoli.geojson')['features']}; t = build_picture_towns.TOWNS['ilioupoli']
    assert not [n for n in build_picture_towns.ILIOUPOLI if rows.get(f"{t['prefix']}-{n}", {}).get('survey_road_class_m')]

# --- reading a picture whose answer is known

COLOURS = [(16, 112, 40), (226, 250, 50), (210, 10, 25)]

def drawn(scale=1.5, size=900, seed=3):
    """A made-up town: streets every 90 to 130 m, a coloured line 4 m to each side of most of them, stored as JPEG."""
    pick = random.Random(seed); at = [60]
    while at[-1] < size * scale - 200: at.append(at[-1] + pick.randint(90, 130))
    end = at[-1]; streets = [LineString([(a, b), (a, c)]) for a in at for b, c in zip(at, at[1:])] + [LineString([(b, a), (c, a)]) for a in at for b, c in zip(at, at[1:])]
    big = 4; im = Image.new('RGB', (size * big, size * big), (224, 223, 223)); pen = ImageDraw.Draw(im)
    put = lambda l, c, w: pen.line([(x / scale * big, (size - y / scale) * big) for x, y in l.coords], fill=c, width=round(w / scale * big))
    for s in streets: put(s, (255, 255, 255), 8)
    truth = {}
    for i, s in enumerate(streets):
        for side in (1, -1):
            truth[i, side] = pick.choice([0, 1, 1, 2, None])
            if truth[i, side] is not None: put(s.offset_curve(4 * side), COLOURS[truth[i, side]], 5)
    f = io.BytesIO(); im.resize((size, size), Image.BOX).save(f, 'JPEG', quality=85)
    return np.array(Image.open(f).convert('RGB')), streets, truth, np.array([[scale, 0], [0, scale], [0, size * scale]])

def test_a_picture_is_placed_and_read_on_the_right_side():
    rgb, streets, truth, A = drawn(); start = A.copy(); start[2] += [9, -7]
    found, off, fit, _ = read_sides.align(rgb, COLOURS, [], [np.array(s.coords) for s in streets], start, 300, 40)
    middle = np.array([450, -450])
    assert np.hypot(*(middle @ found[:2] + found[2] - middle @ A[:2] - A[2])) < 2 and off < 1      # a pixel is 1.5 m
    right = wrong = 0
    for i, s in enumerate(streets):
        for side, readings in read_sides.sides(rgb, COLOURS, found, s, (2, 8)).items():
            got = read_sides.settle(readings)
            if got is not None: right += got == truth[i, side]; wrong += got != truth[i, side]
    assert right > .9 * sum(v is not None for v in truth.values()) and wrong <= .02 * right

def test_a_picture_of_another_place_is_refused():
    rgb, streets, _, A = drawn(); other = np.random.default_rng(1).integers(0, 1300, (60, 2, 2)).astype(float)
    blank = np.full_like(rgb, 230)
    with pytest.raises(SystemExit): read_sides.align(blank, COLOURS, [], list(other), A, 300, 40)

def test_too_few_or_mixed_readings_are_no_class():
    assert read_sides.settle([1, 1, 1, None]) == 1
    assert read_sides.settle([1, 1, None, None, None, None]) is None and read_sides.settle([1, 1, 0, 0]) is None and read_sides.settle([1, 1]) is None

# --- the page

@towns
def test_a_visitor_opens_the_town(visit, town):
    page = ready(visit()); name = town_files.texts(ROOT / 'data', ROOT / 'site')[f'area.{town}']['en']
    choose(page, town); page.wait_for_function(f"document.getElementById('ttl').textContent.includes('{name}')"); ready(page)
    sides = [(p['length_m'], p[k]) for p in ROWS[town] if p['road_class'] not in ('pedestrian', 'steps') for k in WALKS if p[k]]      # as the page says under it
    assert f"{round(100 * sum(n for n, c in sides if c in ('none', '<1.5')) / sum(n for n, _ in sides))}%" in page.inner_text('#ttl') and colours(page) > 2
    assert page.locator(f'#about-{town}').is_visible() and page.locator('#about-crete').is_hidden()
    assert 'not clear passage' in page.inner_text(f'#about-{town}') and 'could be read' in page.inner_text(f'#about-{town}')
    card = details(page, 'obility plan')
    assert 'obility plan' in card and page.locator('#card dt:text-is("Road") + dd').inner_text() == 'No width found' and not page.problems

@towns
def test_the_town_is_all_greek_on_a_phone(visit, town):
    page = ready(visit(360, 780, locale='el-GR')); name = town_files.texts(ROOT / 'data', ROOT / 'site')[f'headline.{town}']['el'].split('{n}')[0]
    choose(page, town); page.wait_for_function(f"document.getElementById('ttl').textContent.startsWith('{name}')"); ready(page)
    assert not english(page) - {'PDF', 'VMC', 'CC', 'BY'}, english(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
