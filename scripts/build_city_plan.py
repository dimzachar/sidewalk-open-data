"""Build the dataset of a town whose only official widths are planned ones: the width of each street in the municipality's city plan.

Usage : python scripts/build_city_plan.py <town> <cache_dir> <data_dir>     (writes <town>.geojson and <town>.csv; the towns are in TOWNS)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap) and the legal city blocks, which each municipality
publishes under CC BY 4.0. Heraklion's server is asked over plain http, the address the national catalogue gives, because
its https leaves out a certificate. Peristeri's server leaves one out too, and has no http: give curl a bundle with the missing
certificate (docs/towns/peristeri.md) in CURL_CA_BUNDLE.

city_plan_street_width_m  distance between the facing legal blocks: the whole street, sidewalks included, AS PLANNED.
                          Median of readings every 4 m, kept only where at least 3 readings and half of the stretch agree
                          and the plan does not step to a second width along it.
                          In the towns in STATED it is the figure that the municipality's own layer of streets gives.
plan_readings             how many readings that is
plan_state                unknown (nothing says how wide the street is today) or pedestrian (pedestrian streets and steps)
No official source found gives the road or the sidewalks as they are, so survey_* and clear_passage_m stay blank and
best_evidence is unknown: a plan is not evidence of the street today.
"""
import io, json, math, os, re, statistics as st, struct, subprocess, sys, xml.etree.ElementTree as ET, zipfile
from collections import Counter
from pyproj import Transformer
from shapely import make_valid, minimum_rotated_rectangle
from shapely.geometry import LineString, Polygon, box, shape
from shapely.ops import polygonize, substring, transform, unary_union
from shapely.strtree import STRtree
from map_layer import feature, side, write

WFS = '/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&srsName=EPSG:2100&outputFormat=application/json&typeNames='
PATRAS = 'https://portal.gispatras.gr/public_rasters/publish/OpenGeodata/%CE%9F%CE%99%CE%9A%CE%9F%CE%94%CE%9F%CE%9C%CE%99%CE%9A%CE%91%20%CE%A4%CE%95%CE%A4%CE%A1%CE%91%CE%93%CE%A9%CE%9D%CE%91%20%CE%A3%CE%A7%CE%95%CE%94%CE%99%CE%9F%CE%A5%20%CE%A0%CE%9F%CE%9B%CE%95%CE%A9%CE%A3_v2025.zip'
NIKAIA = 'https://gis.nikaia-rentis.gov.gr' + WFS + 'geonode:'
ORAIOKASTRO = 'https://gis.oraiokastro.gr' + WFS + 'oraiokastro_vec:'
VOLOS = 'https://services1.arcgis.com/pEPtv3H99tct0yyg/arcgis/rest/services/GIS_%CE%94%CE%AE%CE%BC%CE%BF%CF%82_%CE%92%CF%8C%CE%BB%CE%BF%CF%85/FeatureServer/22/query?where=1%3D1&outFields=*&outSR=2100&orderByFields=OBJECTID_1&f=geojson&resultRecordCount=1000&resultOffset='
PERISTERI = ('https://pgis.peristeri.gr/server/rest/services/peristeri/YpovathroNew/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=2100&f=json'
             '&orderByFields=objectid&resultRecordCount=1000')
PENTELI = 'https://services8.arcgis.com/2AXUGa0qHeEhhaKS/ArcGIS/rest/services/POLEODOMIKA_STOIXEIA_1_12_2023/FeatureServer/'
PENTELI_LINES = PENTELI + '3/query?where=1%3D1&outFields=*&outSR=2100&f=json&orderByFields=OBJECTID&resultRecordCount=1000'
# The national planning map of the Technical Chamber of Greece: the city blocks of every plan it has drawn from the Government Gazette, for towns that publish none themselves
CHAMBER = 'https://sdigmap.tee.gov.gr/mapping/rest/services/UDM/UDM_SERVICE_POLEODOMIKI_PLIROFORIA/MapServer/6/query'
def chamber(area, pages):
    """The addresses of the blocks in an area, 1,000 at a time. Those of the towns around it are needed too: a street on the boundary lies between both."""
    return tuple(f'{CHAMBER}?where=1%3D1&geometry={"%2C".join(map(str, area))}&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects'
                 f'&outFields=FEK%2COT_NUM%2CTITLE%2CKALL_DHM_NAME&outSR=2100&orderByFields=OBJECTID&f=geojson&resultRecordCount=1000&resultOffset={n}000' for n in range(pages))
# town: start of the ids, area covered, tiles it is asked for in (the street API limits each answer), city blocks (one layer or several)
TOWNS = {
    'heraklion': ('her', (25.098, 35.298, 25.187, 35.348), (5, 4), 'http://services.heraklion.gr' + WFS + 'herakliovect:tsp_pol_ot'),
    'patras': ('pat', (21.655, 38.155, 21.825, 38.312), (12, 12), PATRAS),
    'agrinio': ('agr', (21.352, 38.574, 21.462, 38.686), (6, 6), 'https://gis.agrinio.gov.gr' + WFS + 'agriniovec:tsp_pol_ot'),
    'messolonghi': ('mes', (21.240, 38.353, 21.446, 38.512), (10, 8), 'https://gis.messolonghi.gov.gr' + WFS + 'mesvec:tsp_pol_ot'),
    'kalamata': ('kal', (22.038, 36.991, 22.164, 37.086), (9, 8), 'https://gis.kalamata.gr' + WFS + 'klmtvec:tsp_pol_ot'),
    'ilion': ('ili', (23.683, 38.015, 23.730, 38.053), (4, 4), 'https://gis.ilion.gr' + WFS + 'ilionvec:tsp_pol_oikodomika_tetragona'),
    'egaleo': ('ega', (23.665, 37.976, 23.698, 38.010), (4, 4), 'https://gis.egaleo.gr' + WFS + 'gis:tsp_pol_ot'),
    'agia-paraskevi': ('agp', (23.805, 37.996, 23.849, 38.024), (4, 3), ('https://gis.agiaparaskevi.gr' + WFS + 'vec:tsp_pol_ot_xoris_tropop_ex',
                                                                      'https://gis.agiaparaskevi.gr' + WFS + 'vec:tsp_pol_ot_tropop_ex')),
    'keratsini-drapetsona': ('ker', (23.607, 37.943, 23.636, 37.980), (3, 4), 'https://services.keratsini-drapetsona.gr' + WFS + 'vec:ydom_pol_ot'),
    'maroussi': ('mar', (23.774, 38.024, 23.832, 38.068), (5, 4), 'https://gis.maroussi.gr' + WFS + 'maroussi:mar_ot_pl_geom_new_kxkf_v2'),
    'delta': ('del', (22.634, 40.601, 22.868, 40.702), (13, 6), 'https://gis.dimosdelta.gr' + WFS + 'delta_vec:tsp_pol_ot'),
    'oraiokastro': ('ora', (22.789, 40.682, 22.982, 40.820), (16, 14), ORAIOKASTRO + 'v_tsp_pol_ot'),
    'papagou-cholargos': ('pap', (23.780, 37.971, 23.817, 38.012), (4, 5), 'https://services.dpapxol.gov.gr' + WFS + 'papxol_vec:v_sx_ot_revision_fek_active'),
    'syros-ermoupoli': ('syr', (24.902, 37.427, 24.949, 37.453), (4, 3), 'https://syros.getmap.gr' + WFS + 'syros:tsp_pol_ot'),
    'katerini': ('kat', (22.420, 40.232, 22.590, 40.328), (9, 8), 'http://giskaterini.infodim.gr:8091' + WFS + 'Polites:xaraktirismoi_ot'),
    'penteli': ('pen', (23.810, 38.020, 23.905, 38.075), (6, 5), tuple(PENTELI_LINES + f'&resultOffset={n}' for n in range(0, 11000, 1000))),
    'volos': ('vol', (22.910, 39.346, 22.980, 39.395), (8, 6), tuple(f'{VOLOS}{n}' for n in range(0, 5000, 1000))),        # the server gives 1,000 blocks at a time
    'peristeri': ('per', (23.668, 37.992, 23.719, 38.036), (4, 4), tuple(PERISTERI + f'&resultOffset={n}' for n in (0, 1000))),
    'voula': ('vou', (23.750, 37.822, 23.789, 37.864), (3, 4), 'https://geoserver.geopolisgis.gr' + WFS + 'geopolis:layer_streets_voulas'),
    'rhodes': ('rho', (28.198, 36.408, 28.246, 36.46), (4, 5), chamber((28.198, 36.408, 28.246, 36.46), 2)),
    'ioannina': ('ioa', (20.795, 39.61, 20.905, 39.697), (9, 8), chamber((20.795, 39.61, 20.905, 39.697), 4)),
    'kordelio-evosmos': ('kor', (22.874, 40.654, 22.936, 40.693), (5, 4), chamber((22.874, 40.654, 22.936, 40.693), 4)),
    'kallithea': ('kll', (23.679, 37.935, 23.725, 37.968), (4, 3), chamber((23.679, 37.935, 23.725, 37.968), 4)),
    'glyfada': ('gly', (23.728, 37.85, 23.784, 37.907), (4, 5), chamber((23.728, 37.85, 23.784, 37.907), 4)),
    'trikala': ('tri', (21.732, 39.527, 21.797, 39.58), (6, 5), chamber((21.732, 39.527, 21.797, 39.58), 4)),
    'alexandroupoli': ('ale', (25.81, 40.836, 25.906, 40.87), (8, 4), chamber((25.81, 40.836, 25.906, 40.87), 3)),
    'karditsa': ('krd', (21.893, 39.341, 21.948, 39.387), (5, 5), chamber((21.893, 39.341, 21.948, 39.387), 3)),
    'veria': ('ver', (22.184, 40.498, 22.268, 40.566), (7, 7), chamber((22.184, 40.498, 22.268, 40.566), 3)),
    'drama': ('dra', (24.107, 41.121, 24.176, 41.167), (6, 5), chamber((24.107, 41.121, 24.176, 41.167), 3)),
    'xanthi': ('xan', (24.838, 41.087, 24.911, 41.152), (6, 6), chamber((24.838, 41.087, 24.911, 41.152), 3)),
    'komotini': ('kom', (25.373, 41.1, 25.425, 41.139), (5, 4), chamber((25.373, 41.1, 25.425, 41.139), 3)),
    'kifisia': ('kif', (23.765, 38.057, 23.866, 38.126), (9, 7), chamber((23.765, 38.057, 23.866, 38.126), 6)),
    'neapoli-sykies': ('nea', (22.928, 40.628, 23.013, 40.672), (7, 4), chamber((22.928, 40.628, 23.013, 40.672), 7)),
    'nea-smyrni': ('nsm', (23.694, 37.926, 23.734, 37.96), (4, 4), chamber((23.694, 37.926, 23.734, 37.96), 5)),
    'tripoli': ('trp', (22.353, 37.494, 22.402, 37.531), (4, 4), chamber((22.353, 37.494, 22.402, 37.531), 2)),
    'pyrgos': ('pyr', (21.42, 37.66, 21.468, 37.696), (4, 4), chamber((21.42, 37.66, 21.468, 37.696), 2)),
    'livadeia': ('liv', (22.853, 38.427, 22.902, 38.451), (4, 3), chamber((22.853, 38.427, 22.902, 38.451), 1)),
    'preveza': ('pre', (20.724, 38.941, 20.774, 38.998), (5, 6), chamber((20.724, 38.941, 20.774, 38.998), 1)),
    'arta': ('art', (20.954, 39.142, 21.009, 39.171), (5, 3), chamber((20.954, 39.142, 21.009, 39.171), 1)),
    'lefkada': ('lef', (20.687, 38.814, 20.719, 38.84), (3, 3), chamber((20.687, 38.814, 20.719, 38.84), 1)),
    'zakynthos': ('zak', (20.867, 37.764, 20.91, 37.804), (4, 4), chamber((20.867, 37.764, 20.91, 37.804), 1)),
    'sparta': ('spa', (22.401, 37.054, 22.447, 37.092), (4, 4), chamber((22.401, 37.054, 22.447, 37.092), 1)),
    'nafplio': ('naf', (22.789, 37.557, 22.825, 37.584), (3, 3), chamber((22.789, 37.557, 22.825, 37.584), 1)),
    'argostoli': ('ags', (20.474, 38.151, 20.504, 38.192), (3, 4), chamber((20.474, 38.151, 20.504, 38.192), 1)),
    'kastoria': ('kas', (21.232, 40.491, 21.283, 40.55), (5, 6), chamber((21.232, 40.491, 21.283, 40.55), 2)),
    'grevena': ('gre', (21.407, 40.065, 21.463, 40.097), (5, 3), chamber((21.407, 40.065, 21.463, 40.097), 2)),
    'igoumenitsa': ('igo', (20.241, 39.482, 20.283, 39.535), (4, 5), chamber((20.241, 39.482, 20.283, 39.535), 1)),
    'edessa': ('ede', (22.03, 40.789, 22.077, 40.82), (4, 3), chamber((22.03, 40.789, 22.077, 40.82), 1)),
    'kilkis': ('kil', (22.857, 40.977, 22.891, 41.008), (3, 3), chamber((22.857, 40.977, 22.891, 41.008), 1)),
    'karpenisi': ('krp', (21.779, 38.9, 21.819, 38.93), (4, 3), chamber((21.779, 38.9, 21.819, 38.93), 1)),
    'amfissa': ('amf', (22.365, 38.514, 22.391, 38.542), (3, 3), chamber((22.365, 38.514, 22.391, 38.542), 1)),
    'mytilene': ('myt', (26.537, 39.079, 26.573, 39.124), (3, 5), chamber((26.537, 39.079, 26.573, 39.124), 2)),
    'nikaia-rentis': ('nik', (23.608, 37.951, 23.693, 37.999), (4, 3), (NIKAIA + 'ot_polygon_NIKAIA', NIKAIA + 'ot_polygon_RENTI'))}
# the same for a town that also has widths of today, which a script of its own adds
SURVEYED = {'corinth': ('cor', (22.903, 37.923, 22.973, 37.953), (6, 3), chamber((22.903, 37.923, 22.973, 37.953), 2))}
# a layer of streets that carries their planned width, instead of blocks to measure between: the field, and the one with remarks
STATED = {'peristeri': ('width', 'notes'), 'voula': ('egk_platos', 'type_width')}
# towns from the national map: the municipality's name there. Only streets beside its own blocks are kept
NATIONAL = {'rhodes': 'ΡΟΔΟΥ', 'ioannina': 'ΙΩΑΝΝΙΤΩΝ', 'kordelio-evosmos': 'ΚΟΡΔΕΛΙΟΥ-ΕΥΟΣΜΟΥ', 'kallithea': 'ΚΑΛΛΙΘΕΑΣ', 'glyfada': 'ΓΛΥΦΑΔΑΣ',
            'trikala': 'ΤΡΙΚΚΑΙΩΝ', 'alexandroupoli': 'ΑΛΕΞΑΝΔΡΟΥΠΟΛΗΣ', 'karditsa': 'ΚΑΡΔΙΤΣΑΣ', 'veria': 'ΒΕΡΟΙΑΣ', 'drama': 'ΔΡΑΜΑΣ', 'xanthi': 'ΞΑΝΘΗΣ', 'komotini': 'ΚΟΜΟΤΗΝΗΣ', 'kifisia': 'ΚΗΦΙΣΙΑΣ', 'neapoli-sykies': 'ΝΕΑΠΟΛΗΣ-ΣΥΚΕΩΝ', 'nea-smyrni': 'ΝΕΑΣ ΣΜΥΡΝΗΣ',
            'corinth': 'ΚΟΡΙΝΘΙΩΝ', 'tripoli': 'ΤΡΙΠΟΛΗΣ', 'pyrgos': 'ΠΥΡΓΟΥ', 'livadeia': 'ΛΕΒΑΔΕΩΝ', 'preveza': 'ΠΡΕΒΕΖΑΣ', 'arta': 'ΑΡΤΑΙΩΝ', 'lefkada': 'ΛΕΥΚΑΔΑΣ',
            'zakynthos': 'ΖΑΚΥΝΘΟΥ', 'sparta': 'ΣΠΑΡΤΗΣ', 'nafplio': 'ΝΑΥΠΛΙΕΩΝ', 'argostoli': 'ΚΕΦΑΛΟΝΙΑΣ', 'kastoria': 'ΚΑΣΤΟΡΙΑΣ', 'grevena': 'ΓΡΕΒΕΝΩΝ', 'igoumenitsa': 'ΗΓΟΥΜΕΝΙΤΣΑΣ',
            'edessa': 'ΕΔΕΣΣΑΣ', 'kilkis': 'ΚΙΛΚΙΣ', 'karpenisi': 'ΚΑΡΠΕΝΗΣΙΟΥ', 'amfissa': 'ΔΕΛΦΩΝ', 'mytilene': 'ΛΕΣΒΟΥ'}
DRAWN = {'penteli'}                                        # a layer of the lines between blocks and streets, not of whole blocks
BOUNDARY = {'nikaia-rentis': NIKAIA + 'orio_dimou',
            'oraiokastro': ORAIOKASTRO + 'adm_pol_oria_dimou_kai_omoroi_dimoi_kallikratis&CQL_FILTER=mun_code%3D%270714%27'}        # where the box also holds streets of the towns around it: only those inside this line are kept
# where a block counts only if it has a number, or the title of its plan, in this field: nothing says that the others are in the plan
NUMBER = {'volos': 'arithmos_O', 'oraiokastro': 'titlos_poleodomikis_meletis'}
# where the layer draws strips of green as blocks, and some lie in a street: beside a narrow one it is not clear what the whole street is, so it gets no width
STRIPS = {'oraiokastro', 'papagou-cholargos'}
# where the layer says in one field what a block is: that field, the word for a traffic island, and the field with the word for a block that is only proposed. There the title lists every decree that ever touched a block, also one
# that was annulled itself, so it says nothing about the plan of today
KINDS = {'papagou-cholargos': ('ot_num', 'ΝΗΣΙΔΑ', 'type_ot', '(Πρόταση)', 'titlos')}
# where another layer of the municipality says which plans were annulled
ANNULLED = {'kalamata': 'https://gis.kalamata.gr' + WFS + 'klmtvec:tsp_pol_ot_rymotomika_oria_final',
            'penteli': PENTELI + '0/query?where=1%3D1&outFields=RefName&outSR=2100&f=geojson'}
# what a layer writes beside a block whose plan was annulled or never made, unless it was approved again ("εκτός σχεδίου περιοχή" is where a local plan was approved, in Delta, Messolonghi, Xanthi and Komotini)
NO_PLAN, AGAIN = re.compile(r'[άα]κ[υύ]ρ|κατ[έε]πεσ|εκτός\s+σχεδίου(?!(\s+(συνεχόμενη|κτηματική))?\s+περιοχ(ή|ές))|εκτοσ\s+σχεδιου|μη\s+θεσμοθετημ', re.I), re.compile('επανεγκρ', re.I)
NOT_ONE_WIDTH = re.compile(r'πλάτο|εγκεκριμ|ιδιωτικ|καταργο|μεταβλητ', re.I)      # a width that varies, an unapproved or private street, one to be abolished
OSM = 'https://api.openstreetmap.org/api/0.6/map?bbox='
KEEP = {'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street', 'pedestrian', 'steps', 'service'}
STEP, END, REACH, FEWEST = 4.0, 6.0, 25.0, 3      # metres between readings, left out at each end, looked each way; readings needed
ISLAND = 8.0                                      # metres: a strip without a number that is narrower lies in a street, it is no block
BESIDE = 6.0                                      # metres from a street to the line that states its width
PARALLEL, MAX_SPREAD, NEAR = 20, 1.5, 15          # degrees, metres, metres from a block for a street to count as inside the plan
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform

def fetch(folder, name, url):
    f = os.path.join(folder, name)
    if not os.path.exists(f): subprocess.run(['curl', '-sSf', '--proxytunnel', '-m', '120', '-o', f, url], check=True)
    return f

def legal_blocks(file, kinds=None):
    """The city blocks, from a GeoJSON file or a zipped shapefile, without the repealed ones (Agrinio marks them) and
    without traffic islands (Patras marks them, and a town in KINDS): a street goes on past an island."""
    if not zipfile.is_zipfile(file):
        found = [f for f in json.load(open(file, encoding='utf8'))['features'] if f['geometry']]
        return [make_valid(shape(f['geometry'])) for f in found if (f.get('properties') or {}).get('isxys_ot') != 'Κατεργηθέν' and not (kinds and f['properties'][kinds[0]] == kinds[1])]
    with zipfile.ZipFile(file) as z: shp, dbf = (z.read(next(n for n in z.namelist() if n.endswith(e))) for e in ('.shp', '.dbf'))
    count, head, size = struct.unpack('<IHH', dbf[4:12]); at, names = 1, {}
    for k in range(32, head - 1, 32): names[dbf[k:k + 11].split(b'\0')[0].decode('utf8')] = (at, at + dbf[k + 16]); at += dbf[k + 16]
    a, b = names['KOINOXRIST']; found, f = [], io.BytesIO(shp); f.seek(100)
    for n in range(count):
        body = f.read(struct.unpack('>2i', f.read(8))[1] * 2)
        if len(body) < 44 or not struct.unpack('<i', body[36:40])[0]: continue             # a record without a shape
        parts, points = struct.unpack('<2i', body[36:44]); first = 44 + 4 * parts
        cut = [*struct.unpack(f'<{parts}i', body[44:first]), points]; xy = list(struct.iter_unpack('<2d', body[first:first + 16 * points]))
        if 'ΝΗΣΙΔΑ' in dbf[head + n * size + a:head + n * size + b].decode('utf8', 'ignore'): continue
        rings = [xy[i:j] for i, j in zip(cut, cut[1:])]; found.append(make_valid(Polygon(rings[0], rings[1:])))
    return found

def without_a_plan(file, kinds=None):
    """The blocks that the layer itself says have no plan in force. A street beside one of them gets no planned width."""
    if zipfile.is_zipfile(file): return []
    island, called, kind, proposed, titles = kinds or (None,) * 5
    return [make_valid(shape(f['geometry'])) for f in json.load(open(file, encoding='utf8'))['features'] if f['geometry'] and not (kinds and f['properties'][island] == called)
            and (any(isinstance(v, str) and NO_PLAN.search(v) and not AGAIN.search(v) for k, v in f['properties'].items() if k != titles) or kinds and proposed in f['properties'][kind])]

def arcgis(files):
    """All features of a layer that an ArcGIS server sends in parts, or those of a GeoJSON file in the same form."""
    answers = [json.load(open(f, encoding='utf8')) for f in files]
    if answers[-1].get('exceededTransferLimit') or any('features' not in a for a in answers): raise SystemExit('the layer did not send all its lines')
    return [f if 'paths' in f['geometry'] else {'attributes': f['properties'], 'geometry': {'paths': f['geometry']['coordinates']}}
            for a in answers for f in a['features'] if f.get('geometry')]

def drawn(files):
    """The street lines of the plan, and the blocks they close. Some lines do not close, so there are fewer blocks than in the plan."""
    lines = [LineString(p) for f in arcgis(files) for p in f['geometry']['paths'] if len(p) > 1]
    return lines, list(polygonize(unary_union(lines)))

def national(files, name):
    """The blocks of the national map, without its traffic islands (narrow strips without a number); and which of them belong to the towns around this one."""
    answers = [json.load(open(f, encoding='utf8'))['features'] for f in files]
    if len(answers[-1]) == 1000: raise SystemExit('the national map has more blocks here than were asked for')
    found, others = [], []
    for f in (f for a in answers for f in a if f['geometry']):
        b = make_valid(shape(f['geometry'])); frame = minimum_rotated_rectangle(b)
        if not (f['properties']['OT_NUM'] or '').strip() and (frame.geom_type != 'Polygon' or min(math.dist(*frame.exterior.coords[k:k + 2]) for k in (0, 1)) < ISLAND): continue
        (found if f['properties']['KALL_DHM_NAME'] == name else others).append(b)
    return found + others, others

def narrow(block):
    """Is a block a strip under ISLAND metres wide, also where it bends? A long strip's area is its width times half its outline."""
    return bool(block.length) and 2 * block.area / block.length < ISLAND

def without_a_number(file, field):
    return [make_valid(shape(f['geometry'])) for f in json.load(open(file, encoding='utf8'))['features'] if f['geometry'] and not (f['properties'][field] or '').strip()]

def stated(files, width, remarks):
    """[(line, planned width or None)] from a layer of streets. A remark that says there is no single approved width makes it None."""
    number = lambda v: v if not isinstance(v, str) else float(v) if v.replace('.', '', 1).isdigit() else None      # Voula writes words where the width is not known
    return [(LineString(path), None if NOT_ONE_WIDTH.search(f['attributes'][remarks] or '') else number(f['attributes'][width]) or None)
            for f in arcgis(files) for path in f['geometry']['paths'] if len(path) > 1]

def alongside(line, lines, widths, tree):
    """The width stated beside a stretch, every 4 m, from the nearest line that runs the same way; and how many places were tried."""
    good, n, d = [], 0, min(END, line.length / 4)
    stop = line.length - d
    while d <= stop:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP; n += 1
        best = None
        for i in tree.query(p.buffer(BESIDE)):
            off, at = lines[i].distance(p), lines[i].project(p); u, v = lines[i].interpolate(max(0, at - 1)), lines[i].interpolate(at + 1)
            h = math.hypot(b.x - a.x, b.y - a.y) * math.hypot(v.x - u.x, v.y - u.y)
            if off <= BESIDE and h and abs((b.x - a.x) * (v.x - u.x) + (b.y - a.y) * (v.y - u.y)) / h > math.cos(math.radians(PARALLEL)) and (best is None or off < best[0]): best = off, widths[i]
        if best: good.append(best[1])
    return good, n

def agreed(v, n):
    """The one width that most of a stretch has, or None. A place without a width counts against it."""
    w, m = Counter(v).most_common(1)[0] if v else (None, 0)
    return (w, m) if w and m >= max(FEWEST, .7 * n) else (None, None)

def inside(file):
    """The area a municipality's boundary, published as a line, goes around."""
    return unary_union(list(polygonize(unary_union([shape(f['geometry']) for f in json.load(open(file, encoding='utf8'))['features']]))))

def streets(folder, area, grid, btree):
    """OpenStreetMap streets in metres: {way: (tags, date, node ids)}, {node: point}. Tiles without a city block are not asked for."""
    (x0, y0, x1, y1), (nx, ny), where, ways = area, grid, {}, {}
    for i in range(nx):
        for j in range(ny):
            b = (x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, x0 + (x1 - x0) * (i + 1) / nx, y0 + (y1 - y0) * (j + 1) / ny)
            if not len(btree.query(transform(to_m, box(*b)).buffer(100), 'intersects')): continue
            root = ET.parse(fetch(folder, f'osm_{i}_{j}.xml', OSM + ','.join(f'{v:.5f}' for v in b))).getroot()
            for n in root.iter('node'): where[n.get('id')] = to_m(float(n.get('lon')), float(n.get('lat')))
            for w in root.iter('way'):
                t = {x.get('k'): x.get('v') for x in w.iter('tag')}; kind = t.get('highway', '').removesuffix('_link')
                if kind in KEEP and t.get('area') != 'yes' and (kind != 'service' or t.get('name')):
                    ways[w.get('id')] = (t, w.get('timestamp')[:10], [n.get('ref') for n in w.iter('nd')])
    return ways, where

def pieces(ways, where):
    """Each way cut at its junctions, then into stretches of at most 60 m."""
    used = Counter(n for _, _, nd in ways.values() for n in nd)
    for way, (t, date, nd) in sorted(ways.items(), key=lambda w: int(w[0])):
        nd = [n for n in nd if n in where]; run, count = nd[:1], 0
        for k, n in enumerate(nd[1:], 1):
            run.append(n)
            if used[n] < 2 and k < len(nd) - 1: continue
            line = LineString([where[x] for x in run]); run = [n]
            if line.length < 3: continue
            parts = math.ceil(line.length / 60)
            for i in range(parts):
                yield way, t, date, count, substring(line, i / parts, (i + 1) / parts, normalized=True); count += 1

def readings(line, me, lines, network, edges, legal, blocks, btree):
    """Widths where parallel block edges face each other with this street, and no other, between them; and how many places were tried."""
    good, n, d = [], 0, min(END, line.length / 4)
    stop = line.length - d
    while d <= stop:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += STEP; n += 1
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h or any(blocks[i].contains(p) for i in btree.query(p, 'intersects')): continue
        ux, uy, ends = (b.x - a.x) / h, (b.y - a.y) / h, []
        for s in (1, -1):
            ray = LineString([p, (p.x - s * uy * REACH, p.y + s * ux * REACH)])
            hits = [(edges[i].intersection(ray).distance(p), i) for i in legal.query(ray, 'intersects')]
            if not hits: break
            w, i = min(hits); (x1, y1), (x2, y2) = edges[i].coords
            if abs((x2 - x1) * ux + (y2 - y1) * uy) / edges[i].length < math.cos(math.radians(PARALLEL)): break
            ends.append((w, (p.x - s * uy * w, p.y + s * ux * w)))
        if len(ends) < 2: continue
        if any(i != me and lines[i].distance(p) > .5 for i in network.query(LineString([ends[0][1], ends[1][1]]), 'intersects')): continue
        good.append(ends[0][0] + ends[1][0])
    return good, n

def two_widths(v, w):
    """Do these readings, in order along the stretch, step to a second width beside w? It must reach an end of the stretch and hold for
    FEWEST readings, or for two that are a quarter of them. Less is a notch in a block, and an opening in the middle is a recess or a side street
    without a line. A street that opens bit by bit towards its corner has no step."""
    parts = [v[:1]]
    for a, b in zip(v, v[1:]):
        if abs(b - a) > MAX_SPREAD: parts.append([])
        parts[-1].append(b)
    return any(len(p) >= min(FEWEST, max(2, len(v) / 4)) and abs(st.median(p) - w) > MAX_SPREAD for p in (parts[0], parts[-1]))

def settle(v, n):
    """(the width of a stretch, its readings), or nothing where too few of the places could be read or they give more than one width."""
    if len(v) < max(FEWEST, n / 2): return None, None
    q, w = st.quantiles(v, n=4), st.median(v)
    return (round(w, 1), len(v)) if q[2] - q[0] < MAX_SPREAD and not two_widths(v, w) else (None, None)

def main(town, cache, data):
    feats = features(town, cache); write(data, town, feats)
    km = lambda test: round(sum(f['properties']['length_m'] for f in feats if test(f['properties'])) / 1000, 1)
    print(len(feats), 'stretches', km(lambda p: 1), 'km, planned width for', km(lambda p: p['city_plan_street_width_m']), 'km')

def features(town, cache, survey=lambda lines: {}):
    """The stretches of a town. survey(lines) gives columns of its own for some of them, by number: those belong on its map also where no block of the plan is beside them."""
    start, area, grid, source = {**TOWNS, **SURVEYED}[town]; os.makedirs(cache, exist_ok=True)
    layers = [source] if isinstance(source, str) else source
    files = [fetch(cache, f'blocks{n or ""}', url) for n, url in enumerate(layers)]
    said = files + ([fetch(cache, 'annulled', ANNULLED[town])] if town in ANNULLED else [])
    known = stated(files, *STATED[town]) if town in STATED else None
    unsure = [b for f in files for b in without_a_number(f, NUMBER[town])] if town in NUMBER else []
    if known: blocks, void = [l for l, _ in known], STRtree([]); own_lines, own_widths = zip(*known)
    elif town in DRAWN: own_lines, blocks = drawn(files); void = STRtree([b for f in said[len(files):] for b in without_a_plan(f)])
    elif town in NATIONAL: blocks, unsure = national(files, NATIONAL[town]); void = STRtree([b for f in files for b in without_a_plan(f)])
    else: blocks = [b for f in files for b in legal_blocks(f, KINDS.get(town))]; void = STRtree([b for f in said for b in without_a_plan(f, KINDS.get(town))] + unsure + ([b for b in blocks if narrow(b)] if town in STRIPS else []))
    left_out = {b.wkb for b in unsure}; near = STRtree([b for b in blocks if b.wkb not in left_out])
    own = inside(fetch(cache, 'boundary', BOUNDARY[town])) if town in BOUNDARY else None
    btree = STRtree(blocks)
    rings = own_lines if town in DRAWN else [r for b in blocks for g in getattr(b, 'geoms', [b]) if g.geom_type == 'Polygon' for r in (g.exterior, *g.interiors)]
    edges = [LineString(c) for r in rings for c in zip(r.coords, r.coords[1:]) if c[0] != c[1]]; legal = STRtree(edges)
    cut = list(pieces(*streets(cache, area, grid, near))); lines = [c[4] for c in cut]; network = STRtree(lines); feats, own_columns = [], survey(lines)
    for i, (way, t, date, k, line) in enumerate(cut):
        middle = line.interpolate(line.length / 2)
        if i not in own_columns and not len(near.query(middle.buffer(NEAR), 'intersects')) or own and not own.contains(middle): continue
        plan, n = agreed(*alongside(line, own_lines, own_widths, btree)) if known else settle(*readings(line, i, lines, network, edges, legal, blocks, btree)); kind = t['highway'].removesuffix('_link')
        if plan and len(void.query(line.buffer(plan, cap_style='flat'), 'intersects')): plan = n = None
        walk = kind in ('pedestrian', 'steps')
        feats.append(feature(dict(
            id=f'{start}-{way}-{k}', settlement=town, osm_way=way, street_name=t.get('name'), road_class=kind, length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(t.get('oneway')), left_side_is=side(line, 1), right_side_is=side(line, -1),
            survey_pedestrian_street=None, survey_road_class_m=None, survey_sidewalk_left_class_m=None, survey_sidewalk_right_class_m=None, survey_date=None,
            clear_passage_m=None, city_plan_street_width_m=plan, plan_state=None if plan is None else 'pedestrian' if walk else 'unknown',
            plan_readings=n, osm_last_edit=date, best_evidence='unknown', confidence=None) | own_columns.get(i, {}), line))
    return feats

if __name__ == '__main__': main(*sys.argv[1:4])
