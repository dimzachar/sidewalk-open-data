"""The data rules for the towns whose widths come only from the city plan: planned, never as the street is today."""
from conftest import choose, find, views, tap
import csv, json, struct, sys, zipfile
import town_files
from pathlib import Path
import pytest
from shapely.geometry import LineString, Polygon
from shapely.strtree import STRtree

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_city_plan as build
from test_map import colours, english, ready

DATA = {t: json.loads((ROOT / f'data/{t}.geojson').read_text(encoding='utf8'))['features'] for t in build.TOWNS}
KM = {'heraklion': 280, 'patras': 400, 'agrinio': 190, 'messolonghi': 65, 'kalamata': 130, 'nikaia-rentis': 160, 'ilion': 95, 'egaleo': 110, 'agia-paraskevi': 90, 'keratsini-drapetsona': 120, 'maroussi': 135, 'delta': 160, 'oraiokastro': 65, 'papagou-cholargos': 66, 'syros-ermoupoli': 3.9, 'peristeri': 280, 'voula': 85, 'katerini': 195, 'penteli': 95, 'volos': 165,
      'rhodes': 70, 'ioannina': 230, 'kordelio-evosmos': 128, 'kallithea': 70, 'glyfada': 160,
      'trikala': 160, 'alexandroupoli': 101, 'karditsa': 130, 'veria': 109, 'drama': 112, 'xanthi': 78, 'komotini': 73, 'kifisia': 235, 'neapoli-sykies': 89, 'nea-smyrni': 63,
      'tripoli': 73, 'pyrgos': 48, 'livadeia': 44, 'preveza': 44, 'arta': 36, 'lefkada': 20, 'zakynthos': 24, 'sparta': 38, 'nafplio': 34, 'argostoli': 29, 'kastoria': 55, 'grevena': 28, 'igoumenitsa': 40, 'edessa': 39, 'kilkis': 51, 'karpenisi': 28, 'amfissa': 23, 'mytilene': 38}         # planned widths in each are at least this long
ROWS = {t: [f['properties'] for f in fs] for t, fs in DATA.items()}
WIDTHS = {'survey_road_class_m', 'survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m', 'city_plan_street_width_m'}
bad = lambda town, test: [p['id'] for p in ROWS[town] if not test(p)][:10]
towns = pytest.mark.parametrize('town', build.TOWNS)

def test_every_town_with_planned_widths_only_is_built_by_the_script():
    listed = town_files.towns(ROOT / 'data')
    assert {t for t, v in listed.items() if v['views'] == ['plan'] and not v.get('property_lines')} == set(build.TOWNS)

@towns
def test_ids_are_unique_and_places_are_inside_the_town(town):
    start, (x0, y0, x1, y1), *_ = build.TOWNS[town]; rows = ROWS[town]
    assert len({p['id'] for p in rows}) == len(rows) and sum(p['length_m'] for p in rows if p['city_plan_street_width_m']) / 1000 > KM[town]
    assert not bad(town, lambda p: p['id'].startswith(f"{start}-{p['osm_way']}-") and len(p['id']) <= 20 and p['settlement'] == town)
    assert not [f['properties']['id'] for f in DATA[town] for x, y in f['geometry']['coordinates'] if not (x0 - .02 < x < x1 + .02 and y0 - .02 < y < y1 + .02)]

@towns
def test_csv_and_geojson_hold_the_same_data(town):
    with open(ROOT / f'data/{town}.csv', encoding='utf-8-sig', newline='') as f:
        assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS[town]]

@towns
def test_the_plan_is_the_only_width_and_never_counts_as_today(town):
    """A new *_m column fails here until it gets a source of its own."""
    assert {k for p in ROWS[town] for k in p if k.endswith('_m')} == WIDTHS | {'length_m', 'clear_passage_m'}
    assert not bad(town, lambda p: not any(p[k] for k in WIDTHS - {'city_plan_street_width_m'}) and p['survey_date'] is None and p['clear_passage_m'] is None)
    assert not bad(town, lambda p: p['best_evidence'] == 'unknown' and p['confidence'] is None)

@towns
def test_a_planned_width_has_enough_readings_and_the_rest_is_blank(town):
    def ok(p):
        w = p['city_plan_street_width_m']
        if w is None: return p['plan_readings'] is None and p['plan_state'] is None
        return 0 < w <= 2 * build.REACH and p['plan_readings'] >= build.FEWEST and p['plan_state'] == ('pedestrian' if p['road_class'] in ('pedestrian', 'steps') else 'unknown')
    assert not bad(town, ok)

@towns
def test_the_card_names_the_document_that_the_open_dataset_names(town):
    """Never "the municipality" for blocks that are the Technical Chamber's. Each town's own file says whose they are."""
    x = json.loads((ROOT / f'_site/about-{town}.json').read_text(encoding='utf8')); shown = x['sources'][x['towns'][town]['source']]
    said = town_files.open_data(ROOT / 'data'); own = said['sources'][said['towns'][town]['sources']['city_plan']]; own = town_files.published(ROOT / 'data')['sources'][own['from']] if 'from' in own else own
    assert [shown[k] for k in ('title', 'title_el', 'url')] == [own[k] for k in ('title', 'title_el', 'url')]
    if 'tee.gov.gr' in shown['url']: assert 'Technical Chamber' in shown['title'] and 'Τεχνικού Επιμελητηρίου' in shown['title_el']

def test_leaves_out_repealed_blocks(tmp_path):
    block = lambda state, w: {'properties': {'isxys_ot': state}, 'geometry': {'type': 'Polygon', 'coordinates': [[(0, 0), (w, 0), (w, 1), (0, 1), (0, 0)]]}}
    (tmp_path / 'blocks').write_text(json.dumps({'features': [block('Ισχύοντα', 1), block('Κατεργηθέν', 2), block(None, 3)]}), encoding='utf8')
    assert [b.area for b in build.legal_blocks(tmp_path / 'blocks')] == [1, 3]

def test_reads_blocks_from_a_shapefile_without_the_traffic_islands(tmp_path):
    square = lambda x: [(x, 0), (x, 9), (x + 9, 9), (x + 9, 0), (x, 0)]
    def record(rings):
        points = [p for r in rings for p in r]; starts = [sum(map(len, rings[:i])) for i in range(len(rings))]
        body = struct.pack('<i4d2i', 5, 0, 0, 0, 0, len(rings), len(points)) + struct.pack(f'<{len(rings)}i', *starts) + b''.join(struct.pack('<2d', *p) for p in points)
        return struct.pack('>2i', 1, len(body) // 2) + body
    hole = [(2, 2), (4, 2), (4, 4), (2, 4), (2, 2)]
    shapes = bytes(100) + record([square(0), hole]) + struct.pack('>2i', 2, 2) + struct.pack('<i', 0) + record([square(20)])
    kinds = ['ΠΛΑΤΕΙΑ', '', 'Κ.Χ. ΝΗΣΙΔΑ ΟΔΟΥ']
    table = struct.pack('<4xIHH20x', 3, 65, 41) + b'KOINOXRIST\0C' + bytes(4) + bytes([40]) + bytes(15) + b'\r' + b''.join(b' ' + k.encode().ljust(40) for k in kinds)
    with zipfile.ZipFile(tmp_path / 'blocks', 'w') as z: z.writestr('a.shp', shapes); z.writestr('a.dbf', table)
    assert [b.area for b in build.legal_blocks(tmp_path / 'blocks')] == [81 - 4]

def test_a_block_without_a_plan_in_force_is_found_by_what_the_layer_says(tmp_path):
    square = {'type': 'Polygon', 'coordinates': [[[0, 0], [9, 0], [9, 9], [0, 9], [0, 0]]]}
    said = ['Άκυρο ΣτΕ', 'Κατέπεσε στο ΣΤΕ', 'Ακύρωση με την 3562/2015 Απόφαση ΣτΕ', 'ΕΚΤΟΣ  ΣΧΕΔΙΟΥ', None, 'Τροποποίηση', 'Ακυρώθηκε με 3727/80 αποφ. Επανεγκρίθηκε με ΦΕΚ.400/8',
            'Έγκριση τοπικού ρυμοτομικού σχεδίου στην εκτός σχεδίου περιοχή κοινότητας Καλοχωρίου',
            'Τροποποίηση του σχεδίου και έγκριση τοπικού ρυμοτομικού σχεδίου σε εκτός σχεδίου συνεχόμενη περιοχή',      # Messolonghi, FEK 554/Δ/1989
            'Έγκριση επέκτασης τοπικού ρυμοτομικού σχεδίου στην εκτός σχεδίου κτηματική περιοχή', 'Έγκριση τοπικού ρυμοτομικού σχεδίου σε εκτός σχεδίου περιοχές']      # Xanthi 847/Δ/1992, Komotini 802/Δ/1988
    (tmp_path / 'blocks').write_text(json.dumps({'features': [{'properties': {'note': s, 'id': 1}, 'geometry': square} for s in said]}), encoding='utf8')
    assert len(build.without_a_plan(tmp_path / 'blocks')) == 4 and len(build.legal_blocks(tmp_path / 'blocks')) == 11

def test_papagou_cholargos_says_in_one_field_what_a_block_is(tmp_path):
    """Its titles list every decree that touched a block, also one that was annulled, and say nothing about the plan of today."""
    square = lambda w: {'type': 'Polygon', 'coordinates': [[[0, 0], [w, 0], [w, 1], [0, 1], [0, 0]]]}; kinds = build.KINDS['papagou-cholargos']
    said = [('12', 'ΟΤ', 'ΑΚΥΡΩΘΗΚΕ - Τροποποίηση'), ('ΝΗΣΙΔΑ', 'ΚΧ (Μη θεσμοθετημένη)', 'α'), ('ΚΧ', 'ΚΧ (Πρόταση)', 'α'), ('7', 'ΚΦ (Μη θεσμοθετημένο)', 'α'), ('8', 'ΚΧ (Πρόταση αλλαγή Χρήσης)', 'α')]
    (tmp_path / 'blocks').write_text(json.dumps({'features': [{'properties': {'ot_num': n, 'type_ot': k, 'titlos': t}, 'geometry': square(w)} for w, (n, k, t) in enumerate(said, 1)]}), encoding='utf8')
    assert [b.area for b in build.legal_blocks(tmp_path / 'blocks', kinds)] == [1, 3, 4, 5] and [b.area for b in build.without_a_plan(tmp_path / 'blocks', kinds)] == [3, 4]

def test_a_block_without_a_number_is_found_where_only_numbered_blocks_count(tmp_path):
    square = {'type': 'Polygon', 'coordinates': [[[0, 0], [9, 0], [9, 9], [0, 9], [0, 0]]]}
    (tmp_path / 'blocks').write_text(json.dumps({'features': [{'properties': {'arithmos_O': n}, 'geometry': square} for n in ('253', ' ', None, '116Α')]}), encoding='utf8')
    assert len(build.without_a_number(tmp_path / 'blocks', build.NUMBER['volos'])) == 2

def test_kalamata_has_no_planned_width_where_the_plan_was_annulled():
    """Paralia Vergas, along the coast to the south-east: only another layer of the municipality says so."""
    there = [f['properties'] for f in DATA['kalamata'] if f['geometry']['coordinates'][0][0] > 22.146 and f['geometry']['coordinates'][0][1] < 37.0225]
    assert len(there) > 100 and not [p['id'] for p in there if p['city_plan_street_width_m']]

def test_reads_the_area_inside_a_boundary_line(tmp_path):
    lines = [[(0, 0), (9, 0), (9, 9)], [(9, 9), (0, 9), (0, 0)]]
    (tmp_path / 'line').write_text(json.dumps({'features': [{'geometry': {'type': 'LineString', 'coordinates': c}} for c in lines]}))
    assert build.inside(tmp_path / 'line').area == 81

def test_nikaia_rentis_says_which_widths_it_leaves_out(visit):
    page = opened(ready(visit()), 'nikaia-rentis', 'Nikaia-Rentis'); about = page.locator('#about-nikaia-rentis')
    assert 'Not used' in about.inner_text() and about.locator('a[href="https://nikaia-rentis.sump.gr/copyright/"]').count() == 1

def measure(blocks, *streets):
    edges = [LineString(c) for b in blocks for c in zip(b.exterior.coords, b.exterior.coords[1:])]; lines = [LineString(s) for s in streets]
    return build.settle(*build.readings(lines[0], 0, lines, STRtree(lines), edges, STRtree(edges), blocks, STRtree(blocks)))

SOUTH, NORTH = Polygon([(0, -30), (60, -30), (60, -4), (0, -4)]), Polygon([(0, 6), (60, 6), (60, 30), (0, 30)])
STREET = [(0, 0), (60, 0)]

def test_reads_the_distance_between_facing_blocks():
    assert measure([SOUTH, NORTH], STREET) == (10.0, 13)

def test_leaves_unclear_places_blank():
    slanted = Polygon([(0, 6), (60, 40), (60, 60), (0, 60)])
    assert measure([SOUTH], STREET) == (None, None)                                       # open on one side
    assert measure([SOUTH, slanted], STREET) == (None, None)                              # the block does not follow the street
    assert measure([SOUTH, NORTH], STREET, [(0, 3), (60, 3)]) == (None, None)             # a divided road: two lines between the blocks
    assert measure([SOUTH, NORTH, Polygon([(0, -2), (60, -2), (60, 2), (0, 2)])], STREET) == (None, None)     # the line runs over a block

def test_a_stretch_with_two_planned_widths_has_none():
    assert build.settle([7] * 6 + [22.7, 21.3, 20, 18.7, 17.6] + [17] * 19, 34) == build.settle([7] * 13 + [5.3] * 3, 16) == build.settle([12, 12] + [10] * 6, 11) == (None, None)
    step = Polygon([(0, 5), (40, 5), (40, 8), (60, 8), (60, 20), (0, 20)]); assert measure([SOUTH, step], STREET) == (None, None)      # the block on one side steps back
    for v in ([8] * 15 + [9.1, 11.3, 13.5, 15.7], [8] * 5 + [26.8] + [8] * 4, [6] * 5 + [16, 16] + [6] * 5, [5] * 9 + [7, 7], [10, 10.1, 9.9]):
        assert build.settle(v, len(v)) == (v[0], len(v))      # it opens towards its corner, a side street comes in, a recess, a notch at its end, one width

def test_streets_whose_plan_changes_along_the_way_are_blank():
    blank = {p['id'] for t in ROWS for p in ROWS[t] if p['city_plan_street_width_m'] is None}
    assert {'kif-89443814-0', 'pat-32639721-0', 'pat-32382089-1', 'pat-154075712-0', 'kal-385260309-0', 'trp-377095062-0', 'ega-698854135-1'} <= blank

# --- a layer of streets that states the width itself (Peristeri)

def test_a_street_without_one_approved_width_has_none(tmp_path):
    said = [(8.0, None), (8.0, 'Πεζόδρομος'), (8.0, 'Μη Εγκεκριμένη Οδός'), (8.0, 'Ιδιωτική Οδός'), (8.0, 'Κυμαινόμενο Πλάτος 7,15-8μ'), (8.0, 'Καταργούμενη'), (0.0, None), (None, None)]
    layer = {'features': [{'attributes': {'width': w, 'notes': n}, 'geometry': {'paths': [[[0, 0], [9, 0]]]}} for w, n in said]}
    (tmp_path / 'streets').write_text(json.dumps(layer), encoding='utf8')
    assert [w for _, w in build.stated([tmp_path / 'streets'], 'width', 'notes')] == [8.0, 8.0] + [None] * 6
    (tmp_path / 'streets').write_text(json.dumps({**layer, 'exceededTransferLimit': True}), encoding='utf8')
    with pytest.raises(SystemExit): build.stated([tmp_path / 'streets'], 'width', 'notes')

def test_street_lines_make_blocks_where_they_close(tmp_path):
    """Penteli: a width can be measured to a line that closes no block, but only inside a closed one is a street known to run over a block."""
    path = lambda *c: {'geometry': {'paths': [list(map(list, c))]}}
    square = [path((0, -30), (60, -30)), path((60, -30), (60, -4)), path((60, -4), (0, -4)), path((0, -4), (0, -30))]
    (tmp_path / 'lines').write_text(json.dumps({'features': [*square, path((0, 6), (60, 6)), {'attributes': {}}]}), encoding='utf8')
    lines, blocks = build.drawn([tmp_path / 'lines']); edges = [LineString(l.coords) for l in lines]; street = LineString(STREET)
    assert len(lines) == 5 and [b.area for b in blocks] == [60 * 26]
    assert build.settle(*build.readings(street, 0, [street], STRtree([street]), edges, STRtree(edges), blocks, STRtree(blocks))) == (10.0, 13)

def test_a_layer_that_writes_words_for_an_unknown_width_leaves_it_blank(tmp_path):
    """Voula: figures are written as text, and "not constant or unknown width" where there is none."""
    street = lambda width, kind: {'properties': {'egk_platos': width, 'type_width': kind}, 'geometry': {'coordinates': [[[0, 0], [60, 0]]]}}
    (tmp_path / 'streets').write_text(json.dumps({'features': [street('12.00', 'ΣΤΑΘΕΡΟΥ ΠΛΑΤΟΥΣ'), street("ΜΗ ΣΤΑΘΕΡΟ Η' ΑΓΝΩΣΤΟ ΠΛΑΤΟΣ", None),
                                                               street('10.00', 'ΜΕΤΑΒΛΗΤΟΥ ΠΛΑΤΟΥΣ')]}), encoding='utf8')
    assert [w for _, w in build.stated([tmp_path / 'streets'], *build.STATED['voula'])] == [12.0, None, None]

def beside(*streets, line=((0, 0), (60, 0))):
    lines, widths = zip(*((LineString(c), w) for c, w in streets))
    return build.agreed(*build.alongside(LineString(line), lines, widths, STRtree(lines)))

def test_a_stretch_takes_the_width_stated_beside_it():
    assert beside(([(-20, 2), (80, 2)], 8.0), ([(30, -40), (30, 40)], 12.0)) == (8.0, 13)     # the street that crosses does not count
    assert beside(([(-20, 9), (80, 9)], 8.0)) == (None, None)                                 # too far off
    assert beside(([(0, 1), (30, 1)], 8.0), ([(30, 1), (60, 1)], 10.0)) == (None, None)       # two widths along one stretch
    assert beside(([(0, 1), (60, 1)], None), ([(0, 5), (60, 5)], 10.0)) == (None, None)       # the nearest line has none: the next street says nothing about it

# --- the page

def opened(page, town='heraklion', name='Heraklion'):
    choose(page, town); page.wait_for_function(f"document.getElementById('ttl').textContent.includes('{name}')")
    return ready(page)

NOT_HELD = {'nikaia-rentis', 'keratsini-drapetsona', 'maroussi'}           # some of today's widths exist there but are not used here, so the page must not say none was found
PLACES = [('nikaia-rentis', 'Nikaia-Rentis', 'a55eca78-e69f-426d-9c64-78f3478587aa'), ('heraklion', 'Heraklion', 'tsp_pol_ot'), ('patras', 'Patras', 'gissrvweb.geopatras.gr/webapps/g-opengeodata/'), ('agrinio', 'Agrinio', 'agriniovec-tsp_pol_ot'), ('messolonghi', 'Messolonghi', 'mesvec-tsp_pol_ot'), ('kalamata', 'Kalamata', 'klmtvec-tsp_pol_ot'),
          ('ilion', 'Ilion', 'ilionvec-tsp_pol_oikodomika_tetragona'), ('egaleo', 'Egaleo', 'gis-tsp_pol_ot'), ('agia-paraskevi', 'Agia Paraskevi', 'vec-tsp_pol_ot_xoris_tropop_ex'),
          ('keratsini-drapetsona', 'Keratsini-Drapetsona', 'vec-ydom_pol_ot'), ('maroussi', 'Maroussi', 'maroussi-mar_ot_pl_geom_new_kxkf_v2'), ('delta', 'Delta', 'delta_vec-tsp_pol_ot'), ('oraiokastro', 'Oraiokastro', 'oraiokastro_vec-v_tsp_pol_ot'), ('syros-ermoupoli', 'Syros-Ermoupoli', 'syros-tsp_pol_ot'), ('peristeri', 'Peristeri', 'YpovathroNew/FeatureServer/0'), ('voula', 'Voula', 'bd4f4cde-daca-4eab-829a-22a58a4797b9'), ('katerini', 'Katerini', '?page_id=29784'), ('kifisia', 'Kifisia', 'sdigmap.tee.gov.gr/sdmquery/public/'), ('penteli', 'Penteli', '%CE%B3%CE%B5%CF%89%CF%80%CF%8D%CE%BB%CE%B7/')]

@pytest.mark.parametrize('town, name, source', PLACES)
def test_a_visitor_sees_planned_widths_and_no_claim_about_today(visit, town, name, source):
    page = opened(ready(visit()), town, name); rows = town_files.inside(ROOT / 'data', ROWS[town])
    km = lambda rows: f"{sum(p['length_m'] for p in rows) / 1000:.1f}"
    assert f"{km([p for p in rows if p['city_plan_street_width_m']])} of the {km(rows)} km" in page.inner_text('#share')
    assert page.locator('#keys .k').count() == 5 + any(p['road_class'] == 'steps' for p in rows) and colours(page) > 4      # steps have a line of their own
    stepless = 'stepless' in town_files.towns(ROOT / 'data')[town]['tools']        # routes that only avoid steps say nothing about today's sidewalks, see test_stepless.py
    for part in ('.views', '#plan', *(() if stepless else ('#walk',)), '#about-crete', '#about-athens', '#parts'):
        assert page.locator(part).is_hidden(), part
    if stepless: assert page.inner_text('#walk > summary') == 'Walking routes that avoid steps'
    card = tap(page, 'Planned widths')
    assert 'Planned widths, only what the city plan foresees' in card and 'Today’s street may be different.' in card and 'sidewalks included' in card and ('This map has no current road or sidewalk width' if town in NOT_HELD else 'No current road or sidewalk width found') in card
    assert 'survey' not in card.lower() and 'Difference' not in card and (town != 'kifisia' or 'Source: City blocks, national planning map of the Technical Chamber of Greece' in card)
    assert page.locator(f'#card a[href$="{source}"]').count() == 1 and page.locator('#card a[href*="dimosagn"]').count() == 0
    if town_files.towns(ROOT / 'data')[town]['about'] == 'planned':       # what it says about the source is about this town alone
        about = page.locator('#about-planned')
        assert about.locator(f'a[href$="{source}"]').count() == 1 and name in about.inner_text() and '{' not in about.inner_text() + page.inner_text('#credits')
        assert not [n for t, n, _ in PLACES if t != town and n in about.inner_text()]
    choose(page, 'agios-nikolaos'); page.wait_for_function("document.getElementById('ttl').textContent.includes('1.5 m')")
    assert {'walk', 'fix', 'road', 'plan', 'src', 'steps'} <= views(page)
    page.click('#m-plan')
    assert 'Wider than planned' in page.inner_text('#keys') and page.locator('#plan').is_visible() and not page.problems

def test_a_link_opens_heraklion_and_a_street_is_found(visit):
    page = ready(visit())
    page.goto('about:blank'); page.goto(page.site + '#heraklion')
    page.wait_for_function("document.getElementById('ttl').textContent.includes('Heraklion')")
    find(page, 'Κονδυλάκη')
    page.wait_for_function("document.querySelector('#card h3')?.textContent.includes('Κονδυλάκη')")
    page.click('#g-town > summary'); page.click('#g-sources > summary')
    with page.expect_download() as d: page.click('#csv')
    assert Path(d.value.path()).read_bytes() == (ROOT / 'data/heraklion.csv').read_bytes() and not page.problems

@pytest.mark.parametrize('width', [360, 1280])
@pytest.mark.parametrize('town, name', [('heraklion', 'Ηράκλειο'), ('patras', 'Πάτρα'), ('nikaia-rentis', 'Νίκαια'), ('ilion', 'Ίλιον'), ('keratsini-drapetsona', 'Κερατσίνι')])
def test_it_is_all_greek_and_fits(visit, width, town, name):
    page = opened(ready(visit(width, 780, locale='el-GR')), town, name)
    assert not english(page) - {'CC', 'BY'} and page.evaluate('document.documentElement.scrollWidth') <= width and not page.problems

def test_a_strip_of_green_is_told_from_a_block_also_where_it_bends():
    """Oraiokastro: the layer draws the green in the middle of a street as a block. Beside it the whole street is not clear."""
    strip, bent, block = Polygon([(0, 0), (90, 0), (90, 6), (0, 6)]), LineString([(0, 0), (60, 0), (60, 60)]).buffer(3), Polygon([(0, 0), (60, 0), (60, 30), (0, 30)])
    assert [build.narrow(b) for b in (strip, bent, block)] == [True, True, False]
