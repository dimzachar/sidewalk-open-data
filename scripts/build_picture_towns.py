"""Build the towns whose widths come from a map in a mobility plan that is a picture: Rafina, Acharnes centre,
Elefsina, Chaidari, Chalkida, Kos, Agioi Anargyroi-Kamatero, Elliniko-Argyroupoli, Rethymno, Ilioupoli, and for roads only Argos,
Myrina on Lemnos and Mykonos.

The maps lie on top of OpenStreetMap and draw one line per side of a street, coloured by width class. A map of road widths draws one line
along the middle of each street, and has "within", half the width of that line in metres. read_sides.py places each
picture on today's OpenStreetMap streets and reads the colour beside them. A side that shows no clear colour stays blank.

Usage : python scripts/build_picture_towns.py <cache_dir> <data_dir> [town ...]
        <cache_dir> keeps the studies and the OpenStreetMap streets, so that a second run downloads nothing.
Output: one .csv and one .geojson for each town. Prints how well each picture fits and the length read per class.

The colours are those of the legend samples as the picture shows them. "start" is a first placing, found by trying every position at many
scales; align() corrects it. In Chaidari's picture the lines of the two sides are so thin that their colours mix. There "apart" and "wide"
(metres) say how the lines are drawn, and compare() draws every possible answer and keeps the nearest one. Rafina's picture is turned a quarter and
pressed together by 7% in the study. Rethymno's sidewalks and Lemnos are drawn in degrees, so those pictures are pressed together from east to west.
"ground" is False for a map on an aerial photo. "kinds" names the kinds of street that the map can show.
"pale" are colours for reading only: so near the ground that they would spoil the placing.
"fill" is the colour in which OpenStreetMap paints a main road, where it could pass for a pale legend colour. It is painted white before reading.
"legend" is for thin road lines on an aerial photo, where red looks brown: the true colours of the legend, "wide" how wide the lines are drawn and "near" how far
around a street the picture is compared, in metres. single() then draws every possible answer. A colour without a class is no width: steps, pedestrian streets, black borders.
"unclear" are stretches, with the side or sides (1 left, -1 right, 0 the road), whose colour belongs to another street when looked at by eye. They stay blank.
"pool" is for a map whose pixels are larger than a road: a stretch is then read together with the rest of its street that near, in metres.
"placed" is True for a picture that shows too few streets for align(): "start", found by hand and by the drawn lines, is then used as it is. "gap" is for a map drawn so
large that the two lines of a street stand apart: the least and most metres between them, for pair(), with "slack". "again" is for a map that may show streets of an
earlier one of the same survey, which the earlier one then decides.
"bare" are routes without a sidewalk on either side, by their number in the plan: every stretch that lies along one gets the class "none".
"area" is the outline, in pixels, of the only part of the picture that has widths.
"""
import io, os, sys, urllib.request, xml.etree.ElementTree as ET, zipfile
from collections import defaultdict
import numpy as np, pymupdf
from PIL import Image, JpegImagePlugin
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
import extract_study, map_layer, read_sides, trace_picture

FILES = 'https://elefsina.gr/sites/default/files/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%95%CE%BB%CE%B5%CF%85%CF%83%CE%AF%CE%BD%CE%B1%CF%82.pdf'
YELLOW = [('<1.5', (226, 250, 50)), ('<1.5', (236, 252, 100))]       # a thin yellow line comes out paler on a white street
ELEFSINA = [('≥1.5', (16, 112, 40)), *YELLOW, ('none', (210, 10, 25)), (None, (20, 70, 230))]      # blue is the island between two carriageways
ROADS = [(None, (247, 250, 191)), (None, (252, 214, 164)), (None, (232, 146, 162)), (None, (249, 178, 156))]      # OpenStreetMap's own main roads
NATURE = [(None, (170, 211, 223)), (None, (200, 250, 204)), (None, (173, 209, 158))]                              # its water and parks
AGAN, AGAN_BOX = 'https://agan.gov.gr/assets/images/pages/page_10110/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%91%CE%91%CE%9A.pdf', (23.675, 38.0, 23.76, 38.09)
AGAN_AREA = [(22, 185), (55, 150), (100, 143), (195, 188), (290, 203), (418, 118), (480, 153), (570, 146), (640, 120), (697, 122), (732, 256), (805, 279), (822, 240), (945, 330), (1002, 408), (1002, 437),
             (1035, 442), (1026, 518), (1148, 570), (1146, 660), (1125, 725), (1142, 765), (1135, 870), (1090, 945), (1050, 1000), (1027, 1100), (990, 1170), (960, 1260), (905, 1345), (858, 1443), (815, 1445),
             (805, 1480), (815, 1530), (780, 1620), (730, 1580), (627, 1515), (645, 1430), (640, 1390), (675, 1270), (678, 1197), (755, 1133), (752, 1075), (850, 1090), (1015, 710), (922, 675), (920, 625),
             (808, 603), (735, 640), (732, 695), (685, 692), (678, 722), (605, 725), (490, 715), (395, 665), (290, 612), (255, 642), (195, 588), (140, 580)]
# roads of Ilioupoli looked at by eye: the black border, a printed name or the end of another street was read there
ILIOUPOLI = '''211274800-2 5838913-0 23214787-0 24891730-3 31792001-0 32124059-5 32124067-5 173055935-4 174620238-4 174631872-0 174928725-0 175209464-0 211274800-0 220116928-2 259622108-1 279875914-0 279875914-2
             327215521-0 327215521-2 327215521-3 327246058-1 436003444-0 436003445-0 447570219-4 447570221-0 655984583-0 658272235-0 658284489-1 659594351-0 660050430-2 672650995-7 736460859-0
             837732934-0 889310253-0 915150909-0 975497641-0 976144646-0 1225416003-0 1268571760-2 1342656976-1 1342657064-1
             5838200-0 5838831-3 24932340-7 24932347-11 25003885-1 32123717-4 32124281-3 32124348-0 32124354-0 45735609-3 64156583-3 65243281-4 65245536-2 66105724-0
             66113498-0 87322653-8 87322655-2 126882769-0 142662202-0 174965933-5 175149153-0 175385802-0 327819644-0 382502055-0 436873979-0 436874001-0 439401997-1
             553739778-0 566538936-2 568634848-0 569432446-0 573247167-0 637404758-0 658909141-0 714342049-5 1029619880-0 1268566101-0 1301698753-0 1429231078-3'''.split()
# Rethymno: the town and the settlements that the plan maps. One set of streets for all of them, so that a street on two maps keeps its number
RETHYMNO = ((24.42, 35.335, 24.55, 35.385),
            (24.501, 35.354, 24.560, 35.403),
            (24.325, 35.282, 24.346, 35.304),
            (24.330, 35.321, 24.342, 35.334),
            (24.396, 35.349, 24.409, 35.363),
            (24.427, 35.343, 24.443, 35.360),
            (24.445, 35.344, 24.461, 35.361),
            (24.454, 35.296, 24.468, 35.311),
            (24.491, 35.330, 24.499, 35.338),
            (24.508, 35.323, 24.515, 35.330),
            (24.665, 35.322, 24.674, 35.332),
            (24.569, 35.357, 24.576, 35.363),
            (24.580, 35.377, 24.591, 35.388),
            (24.559, 35.374, 24.581, 35.392),
            (24.595, 35.383, 24.618, 35.401))
# sides that were read from another street, at a junction or where two colours run together, looked at by eye. BOTH is the whole street
BOTH = (1, -1)
UNCLEAR = {
    'chalkida': {'32243401-0': -1, '32243402-3': 1, '55892819-10': -1, '561553994-0': -1, '564706584-0': 1, '564706588-0': 1, '566232763-0': -1, '590885946-0': BOTH, '593517696-4': 1, '976145040-0': -1,
                 '1160371956-0': -1, '1160371964-0': -1, '1160371964-1': -1, '1480453304-0': 1, '1480453306-0': 1, '1480453307-0': -1, '372181535-1': 1},
    'acharnes': {'25730501-6': BOTH, '44049812-0': 1, '1017457090-1': -1, '1017457090-2': -1},
    'rafina': {'25480967-0': -1, '25481014-8': 1, '25481018-2': 1, '25481103-0': -1, '32685723-1': 1, '84679697-0': -1, '84679704-13': 1, '84679704-14': -1, '84679709-5': BOTH, '84679710-0': BOTH,
               '84679717-5': BOTH, '84679742-5': BOTH, '115852924-0': 1, '115852924-1': BOTH, '115852924-2': BOTH, '115852924-3': 1, '115852936-5': -1, '115852943-4': 1, '118469899-8': -1,
               '118495712-0': BOTH, '118495712-1': BOTH, '118497659-0': BOTH, '119208727-15': -1, '119211340-4': BOTH, '119211969-1': BOTH, '119211975-6': -1, '119213441-5': -1, '119429390-2': 1,
               '119430039-1': 1, '119430410-1': -1, '119430502-7': -1, '119572146-0': BOTH, '208915088-0': BOTH, '216899169-38': BOTH, '225734726-11': 1, '227328306-0': 1, '238217022-2': 1,
               '303644902-2': BOTH, '392957869-3': 1, '425104169-2': -1, '425104176-4': BOTH, '425328824-1': -1, '476935610-0': 1, '477875931-0': -1, '610687179-0': 1, '638495414-0': BOTH,
               '638526197-2': 1, '638526199-5': -1, '638526200-0': -1, '638533169-8': 1, '639811686-1': 1, '640084816-1': 1, '653427586-0': -1, '654082986-0': 1, '654321343-0': -1,
               '654804436-0': -1, '670952472-3': 1, '697775085-0': -1, '704083480-0': 1, '704083483-0': 1, '797315698-0': 1, '940869251-0': -1, '1028769097-0': -1, '1337809698-0': -1,
               '1337809698-1': -1, '1337809698-2': -1, '1337809698-3': -1, '1382415614-0': 1, '1385914820-0': BOTH, '1386123887-0': 1, '1427285934-0': -1, '1427285935-0': -1, '1427285935-1': -1,
               '1427285936-0': -1, '1427594036-0': -1, '1427594036-1': -1},
    'chaidari': {'23217414-1': 1, '23217414-2': 1, '32078169-0': 1, '32078245-1': -1, '32078245-3': -1, '32392474-0': 1, '32392577-0': 1, '32392649-1': BOTH, '32392649-2': -1, '44636239-3': 1,
                 '44636323-0': -1, '44636323-1': -1, '45017476-0': 1, '207787110-8': -1, '212699443-5': 1, '212733764-6': 1, '212733765-0': BOTH, '302047136-2': 1, '302047136-3': 1, '302047136-5': 1,
                 '302047136-6': 1, '302047136-7': 1, '302297170-1': -1, '302297170-2': -1, '302301987-0': 1, '302301987-6': -1, '303767216-1': -1, '303767221-1': -1, '345021531-0': -1,
                 '348501787-2': 1, '348753813-5': BOTH, '348753815-1': BOTH, '348753815-2': -1, '349132989-0': -1, '637190807-0': 1, '637190809-0': -1, '663289162-0': -1, '663289162-1': BOTH,
                 '663289162-6': -1, '698873932-0': -1, '698873932-2': -1, '698873932-7': -1, '967347495-1': BOTH, '1017960524-0': BOTH, '1595912335-2': 1, '698873932-5': 1, '698873932-6': 1,
                 # a single line, nearly as good on the other side of the street
                 '32078245-6': -1, '207787116-0': -1, '212733764-0': -1, '918226425-0': -1},
    'elefsina': {'15639583-0': 1, '60094660-6': -1, '60094753-9': 1, '588150754-1': 1, '760892307-0': -1, '966519860-9': 1, '1017208035-0': 1, '60095230-1': -1},
    'agioi-anargyroi-kamatero': {'175145839-5': 1, '818305269-0': -1},
    'elliniko-argyroupoli': {'24817264-14': 1, '24817433-2': -1, '28778279-1': -1, '28778281-2': 1, '28778281-3': 1, '399515826-6': BOTH, '439437352-0': 1, '452730276-17': 1, '485510104-2': 1,
                             '485510107-0': BOTH, '485587600-3': -1, '637506700-1': -1, '969909608-0': -1, '1029374462-0': -1, '1328583349-0': -1, '399515824-0': -1},
    'ilioupoli': {'5170043-0': -1, '5171561-2': 1, '5729743-0': -1, '5838831-3': -1, '23214646-6': -1, '23214646-15': BOTH, '24817612-0': -1, '24817619-1': -1, '24932332-4': -1, '25003868-0': 1,
                  '32123634-0': 1, '32123741-0': -1, '32123862-0': 1, '32123879-0': BOTH, '32123898-0': -1, '32123918-2': BOTH, '32123946-6': -1, '32123946-7': -1, '32123957-0': -1, '32124103-0': 1,
                  '32124258-0': 1, '32124281-0': 1, '32124327-0': -1, '32124548-2': -1, '32124606-1': -1, '32124610-0': -1, '32124610-4': BOTH, '42225266-2': -1, '45735919-6': -1, '46948703-2': 1,
                  '60121405-0': BOTH, '60126488-2': 1, '60126488-3': -1, '60126816-1': 1, '60201905-1': 1, '65243262-0': 1, '65243278-3': -1, '65245529-6': 1, '65245838-1': -1, '65245853-3': -1,
                  '66091207-4': 1, '66105724-0': -1, '66113486-6': -1, '66113486-7': -1, '66113534-1': -1, '85681821-0': BOTH, '85681821-1': BOTH, '96722212-1': 1, '116879876-1': -1,
                  '131648745-9': 1, '132434005-2': -1, '132434019-0': BOTH, '132474143-0': -1, '174620235-2': 1, '174996708-0': 1, '175385600-0': -1, '175385962-1': -1, '177093059-0': 1,
                  '190632887-0': 1, '216851598-5': -1, '216992092-0': -1, '220113280-2': 1, '327819644-0': -1, '382407903-0': BOTH, '382407941-0': -1, '382407946-3': -1, '382407946-4': 1,
                  '382502048-0': BOTH, '382502049-0': 1, '382629321-0': -1, '382629323-0': -1, '382629326-0': 1, '416805806-1': 1, '416805806-4': BOTH, '416805810-0': -1, '436872461-0': -1,
                  '437668538-0': -1, '439401999-0': 1, '439420809-0': -1, '447570217-0': 1, '447570217-5': -1, '447570220-0': -1, '447570225-11': -1, '569432446-0': -1, '573247167-0': -1,
                  '578669842-8': 1, '578669842-11': -1, '637215405-4': 1, '637215405-9': 1, '637215407-0': 1, '637404757-2': -1, '637432782-0': 1, '637432782-1': 1, '637436869-2': BOTH,
                  '637463747-0': BOTH, '637467979-0': -1, '637495153-4': 1, '656789499-0': 1, '658272228-1': -1, '658943166-0': -1, '659596372-0': 1, '659597607-0': 1, '659597610-0': -1,
                  '842961270-0': 1, '842961274-2': 1, '921496341-0': 1, '1015927857-0': 1, '1268566102-3': 1, '1453526841-0': BOTH,
                  # the pale edge of a dark line, or the light blue of a street that crosses, read as 2.05-3.7
                  '46948709-1': -1, '320046491-6': -1, '320046491-7': -1, '320046491-10': -1, '320046491-12': -1, '327727339-1': -1, '439420797-8': -1, '439420800-5': -1, '447570219-8': -1,
                  '448987039-6': -1, '637422262-0': -1, '712044582-3': -1, '637410353-0': 1, '174620236-0': -1, '1093997882-1': BOTH,
                  # a single line in the middle of the street, or the line of the road beside it: which side it belongs to can't be told
                  '132540965-0': 1, '382502047-1': 1, '436874000-2': 1, '32124256-4': -1, '65243257-1': 1, '658936926-0': -1, '32123971-1': 1,
                  # Anastaseos: one yellow band lies along the southern carriageway, as wide as both its sides; the light blue south of it is that of the side streets
                  '382502047-0': 1, '382502047-2': 1, '842961275-0': 1, '842961275-1': BOTH, '1298812290-0': BOTH, '60121403-0': 1, '60121403-1': 1, '60121403-2': 1, '60121403-3': BOTH},
}
# the same in Rethymno, by PDF page
MISREAD = {
    412: {'589256164-4': 1, '107459749-4': BOTH,      # also on the maps of page 413 and 419: the first differs there, the second is a link that crosses the drawn street
          '25636036-1': 1, '25636036-4': -1, '26764428-0': 1, '32318761-4': BOTH, '32318761-5': BOTH, '39220785-0': BOTH, '39221176-0': -1, '92905204-10': -1, '98737664-8':
          -1, '98737664-11': -1, '102962251-0': 1, '134273868-0': -1, '168058722-0': -1, '231903930-0': BOTH, '238584249-0': -1, '239133218-0': 1, '414866860-0': 1,
          '414866860-2': -1, '544300952-1': 1, '589256173-1': 1, '758499309-1': -1, '758499312-0': BOTH, '758500592-0': -1, '758500592-2': BOTH, '966586435-7': -1,
          '1213022174-0': BOTH, '1390460939-0': -1, '1577670341-0': BOTH,
          '39221176-3': 1, '519593128-0': 1, '42528832-1': -1, '414866859-3': -1},
    413: {'589256164-4': 1, '1057971901-0': 1, '582161368-1': 1, '247909071-9': -1, '383669671-0': -1, '383669671-2': 1, '383669671-3': 1,
          '519593133-0': 1, '519593135-0': BOTH, '519593135-1': BOTH, '519593135-3': 1},
    415: {'26243770-2': BOTH}, 418: {'1536891207-0': BOTH, '1536891208-0': BOTH, '1581219117-0': BOTH}, 419: {'107459749-4': BOTH}}
# roads that were read from another street, from the dashed border of a town or from OpenStreetMap's own colour of a main road, looked at by eye
UNCLEAR_ROADS = {
    'agioi-anargyroi-kamatero': '''28377654-0 28377662-17 32071974-0 32072004-2 32072017-0 32077448-3 42733771-0 42769970-2 42769973-6 42769976-1 42769976-2 42769976-3 42769976-5 42769976-6
        42769976-7 42769976-8 42769976-11 42769976-12 42783087-0 42783100-0 42783105-0 42783315-3 42783331-0 42783337-0 42783349-0 45340928-0 45340928-1 45400790-5
        45400790-6 45400790-7 45400790-8 51510716-0 51510722-0 51511962-0 51511962-1 82745722-3 97748389-1 97748389-8 97748403-0 114036666-0 114036667-0 226117626-0
        261150145-0 261150171-0 276078645-0 280286396-8 284208190-1 284208190-4 292867706-0 483166393-0 610328132-0 653216319-0 654789353-0 654789354-1 654789354-3
        696203204-13 732197360-3 755620898-0 815627068-0 827942567-0 837367913-1 837367914-0 837367915-0 837367915-1 837367916-0 860583732-0 881725962-0 917551196-0
        975834758-0 1337576186-0 1337576186-2 1337576186-3 1580193493-0'''.split(),
    'rethymno': '''26764444-1 34307597-5 39220474-0 39220864-5 41252832-0 42161272-0 98737713-0 113555379-6 276076690-0 349616261-1 519593127-0 589256171-0 589256174-0 589256177-0
        625649541-0 642894040-3 664164016-0 732132018-0 798353671-0 964369589-1 965764897-1'''.split(),
    'mykonos': '''75612338-0'''.split(),
    'lemnos': '''53590555-26 53590555-27 101310689-1 101310699-17 101310699-24 101310699-31 102453976-5 379779006-3 975987527-1 975987527-2 975987527-4 1205128744-16'''.split(),
}
PLAN = 'https://www.rethymno.gr/files/items/1/13495/paradoteo_p1a.pdf'
MISSING, DOTS = ('none', (112, 33, 33)), (None, (172, 60, 62))         # how the thin lines come out there, and the dots of the walking route between them
WIDER = [('1.65-2.05', (45, 35, 190)), ('1.65-2.05', (95, 85, 190)), ('>2.05', (75, 150, 55)), ('>2.05', (110, 160, 100))]
# page, least and most metres between the two lines, and where the picture lies. Those not in MIXED show a missing sidewalk on every line, looked at by eye
MIXED, SETTLEMENTS = (419, 424, 425, 426, 427), [
    (415, (6, 15), [[1.72083, 0.00857], [-0.0081, 2.09795], [529510.27, 3906416.95]]),
    (416, (4, 9), [[0.9764, 0.00486], [-0.00459, 1.19038], [529922.27, 3909765.38]]),
    (417, (4, 9), [[1.00813, 0.00502], [-0.00474, 1.22906], [535944.2, 3912921.43]]),
    (418, (4, 10), [[1.9652, 0.00978], [-0.00925, 2.39586], [538734.98, 3912668.99]]),
    (419, (4.5, 11), [[1.34169, 0.00668], [-0.00631, 1.63571], [540372.91, 3912819.5]]),
    (420, (4.5, 13), [[1.0713, 0.00533], [-0.00504, 1.30607], [541238.0, 3907215.48]]),
    (421, (3, 10), [[0.54323, 0.0027], [-0.00256, 0.66228], [544543.74, 3910269.53]]),
    (422, (3, 10), [[0.43041, 0.00214], [-0.00203, 0.52474], [546120.46, 3909392.64]]),
    (424, (3, 9), [[0.67893, 0.00338], [-0.00319, 0.82771], [560387.83, 3909640.38]]),
    (425, (4, 9), [[0.42866, 0.00213], [-0.00202, 0.5226], [551670.21, 3913101.39]]),
    (426, (4, 10), [[0.80305, 0.004], [-0.00378, 0.97903], [552617.64, 3915867.04]]),
    (427, (5.5, 15), [[1.89188, 0.00942], [-0.0089, 2.30647], [550743.35, 3916260.62]]),
    (428, (5, 9), [[1.87759, 0.00935], [-0.00884, 2.28906], [554021.07, 3917320.39]])]
# Mykonos: two routes that the accessibility plan describes as having no sidewalk anywhere (PDF pages 108 and 111), as its maps on pages 82 and 86 draw them, in metres.
# The others have one in places that it does not name, or lie in the lanes of the old town
NO_SIDEWALK = {
    'MYK-01': [(622789, 4145283), (622934, 4145216), (623033, 4145146), (623102, 4145079), (623141, 4144978), (623172, 4144946), (623282, 4144976), (623308, 4144972), (623329, 4144955), (623373, 4144851), (623567, 4144670), (623569, 4144648), (623499, 4144602)],
    'MYK-05': [(617234, 4144385), (617485, 4144545), (617552, 4144630), (617608, 4144685), (617563, 4144912), (617610, 4145030), (617666, 4145130), (617665, 4145172), (617630, 4145185), (617555, 4145296), (617497, 4145334)]}
WALKERS = 'pedestrian street'                                          # a colour that is no width: the whole street is for walking
TOWNS = {
    'rafina': dict(prefix='raf', date='2021-09', maps=[dict(
        url='https://rafina-pikermi.gr/wp-content/uploads/2023/02/%CE%9A%CE%95%CE%A6-8-%CE%95%CE%9D%CE%91%CE%9B%CE%9B%CE%91%CE%9A%CE%A4%CE%99%CE%9A%CE%97-%CE%9C%CE%95%CE%A4%CE%91%CE%9A__%CE%95%CE%9A%CE%942.pdf',
        page=7, width=1520, turn=-1, box=(23.895, 37.99, 24.02, 38.055), start=[[4.4374, -.0003], [.0008, 4.1445], [493327.37, 4210664.25]],
        # the lines of the two sides run together here: only the outer edge of a side is its own. Grey, no sidewalk, is much thinner
        colours=[('none', (125, 125, 125)), (None, (240, 50, 240)), ('<1.5', (250, 10, 20)), ('1.5-2.1', (255, 127, 0)), ('2.1-3.0', (45, 160, 40)), ('>3.0', (30, 40, 235))],
        window=(6, 11), faint=(0, (2, 8)), block=300, reach=30, skip=[(1590, 1120, 2009, 1520), (0, 1400, 460, 1520)], unclear=UNCLEAR['rafina'])]),
    'acharnes': dict(prefix='ach', date='2022', maps=[dict(
        url='https://acharnes.gr/sites/default/files/%CE%A3%CE%92%CE%91%CE%9A%20%CE%A3%CE%A4%CE%91%CE%94%CE%99%CE%9F2.zip',
        page=120, width=3507, box=(23.72, 38.07, 23.765, 38.10), start=[[.7498, .0003], [0, .7497], [475892.18, 4215600.91]],
        colours=[('≥1.5', (0, 110, 0)), ('<1.5', (232, 255, 56)), ('none', (228, 0, 0))], window=(2, 7), block=500, reach=40, skip=[(2640, 2010, 3507, 2480)], unclear=UNCLEAR['acharnes'])]),
    'elefsina': dict(prefix='ele', date='2022', maps=[
        dict(url=FILES, page=46, width=1229, box=(23.52, 38.03, 23.56, 38.055), start=[[1.9069, .0028], [.0006, 1.906], [458122.16, 4211172.0]],
             colours=ELEFSINA, window=(2, 8), block=200, reach=25, skip=[(0, 700, 300, 869)], unclear=UNCLEAR['elefsina']),
        dict(url=FILES, page=47, width=1241, box=(23.515, 38.06, 23.55, 38.085), start=[[1.081, 0], [.0043, 1.0785], [457259.09, 4214693.0]],
             colours=ELEFSINA[:-1], window=(2, 9), block=250, reach=25, skip=[(0, 735, 330, 878)], unclear=UNCLEAR['elefsina'])]),
    'chalkida': dict(prefix='chk', date=None, maps=[dict(
        url='https://dimoschalkideon.gr/wp-content/uploads/2022/06/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF-2_%CE%A3%CE%92%CE%91%CE%9A-%CE%A7%CE%B1%CE%BB%CE%BA%CE%AF%CE%B4%CE%B1%CF%82.pdf',
        page=66, width=1787, box=(23.570, 38.450, 23.612, 38.475), start=[[1.1719, -.0055], [.0056, 1.1669], [463056.1, 4257696.5]],
        colours=[('≥1.5', (50, 104, 30)), ('<1.5', (239, 243, 102)), ('<1.5', (250, 250, 160)), ('none', (176, 36, 40)), ('none', (235, 20, 20))],
        window=(2, 9), block=300, reach=40, half=8, skip=[(0, 1040, 455, 1263)], fill=(253, 212, 172), unclear=UNCLEAR['chalkida'])]),
    'kos': dict(prefix='kos', date=None, maps=[dict(
        url='https://kos.gov.gr/wp-content/uploads/2021/03/%CE%A3%CF%84%CE%B1%CC%81%CE%B4%CE%B9%CE%BF-2.pdf', page=32, only=1, light=224, width=1269, box=(27.278, 36.885, 27.302, 36.901), start=[[.7873, .0272], [-.0272, .787], [792500.9, 4088162.4]],
        colours=[('≥1.5', (63, 153, 55)), ('<1.5', (195, 17, 14))], window=(2, 8), block=200, reach=60, half=5, skip=[(995, 0, 1269, 200)])]),
    'chaidari': dict(prefix='cha', date='2023-01', maps=[dict(
        url='https://www.haidari.gr/wp-content/uploads/2023/04/%CE%A02-%CE%A3%CE%92%CE%91%CE%9A-%CE%94%CE%AE%CE%BC%CE%BF%CF%85-%CE%A7%CE%B1%CF%8A%CE%B4%CE%B1%CF%81%CE%AF%CE%BF%CF%85.pdf',
        page=21, width=605, box=(23.625, 37.995, 23.695, 38.035), start=[[4.917, .0067], [-.001, 4.9209], [468449.37, 4207746.83]],
        colours=[('none', (170, 30, 35)), ('<1.0', (250, 0, 68)), ('1.0-1.5', (255, 118, 0)), ('1.6-2.0', (116, 230, 0)), ('>2.0', (30, 30, 140)), (WALKERS, (255, 242, 23))],
        apart=1.8, wide=8.7, near=9, block=130, reach=14, skip=[(490, 305, 605, 428), (0, 400, 125, 428)], unclear=UNCLEAR['chaidari'])]),
    'agioi-anargyroi-kamatero': dict(prefix='aak', date='2022-11', maps=[
        dict(url=AGAN, page=31, width=1329, box=AGAN_BOX, start=[[3.9493, .00037], [-.00045, 3.95164], [472041.059, 4213437.88]], area=AGAN_AREA, colours=[('none', (205, 125, 215)), ('1.6-2.0', (200, 36, 40)), ('1.0-1.5', (245, 215, 50)), ('<1.0', (50, 145, 45)), ('>2.0', (45, 135, 155)), *ROADS, *NATURE],
             window=(3, 12), block=250, reach=20, skip=[(30, 1475, 375, 1850)], unclear=UNCLEAR['agioi-anargyroi-kamatero']),
        dict(url=AGAN, page=29, width=1332, box=AGAN_BOX, start=[[3.94064, .0008], [.00001, 3.94273], [472041.497, 4213437.607]], area=AGAN_AREA, colours=[('<5.5', (66, 150, 60)), ('5.5-7.5', (228, 135, 38)), ('7.5-11', (200, 40, 48)), ('>11', (118, 42, 48)), *ROADS],
             within=3, block=250, reach=20, skip=[(30, 1445, 335, 1840)], unclear=dict.fromkeys(UNCLEAR_ROADS['agioi-anargyroi-kamatero'], 0))]),
    'elliniko-argyroupoli': dict(prefix='ear', date='2023-11', maps=[dict(
        url='https://www.elliniko-argyroupoli.gr/wp-content/uploads/2023/11/%CE%A0%CE%B1%CF%81%CE%BF%CF%85%CF%83%CE%AF%CE%B1%CF%83%CE%B7-%CE%94%CE%B9%CE%BA%CF%84%CF%8D%CE%BF%CF%85-%CE%A0%CF%81%CE%BF%CF%83%CE%B2%CE%B1%CF%83%CE%B9%CE%BC%CF%8C%CF%84%CE%B7%CF%84%CE%B1%CF%82-%CE%94%CE%AE%CE%BC%CE%BF%CF%85-%CE%95%CE%BB%CE%BB%CE%B7%CE%BD%CE%B9%CE%BA%CE%BF%CF%8D-%CE%91%CF%81%CE%B3%CF%85%CF%81%CE%BF%CF%8D%CF%80%CE%BF%CE%BB%CE%B7%CF%82.pdf',
        page=42, width=1489, box=(23.705, 37.87, 23.78, 37.925), start=[[3.39612, .00211], [.00009, 3.39066], [475393.006, 4196596.765]],
        colours=[('>2.1', (35, 184, 232)), ('1.5-2.1', (155, 252, 50)), ('<1.5', (250, 150, 152)), ('none', (225, 25, 32)), ROADS[0]],
        window=(3, 11), block=200, reach=20, least=12, skip=[(0, 620, 365, 1053), (1172, 0, 1489, 1053), (0, 0, 370, 70)], unclear=UNCLEAR['elliniko-argyroupoli'])]),
    'rethymno': dict(prefix='ret', date='2023-11', road_date='2021-11', maps=[
        dict(url=PLAN, page=412, width=1490, box=RETHYMNO, ground=False, unclear=MISREAD[412],
             start=[[5.37726, .02788], [-.02762, 6.55845], [540836.6, 3917238.178]],
             colours=[('none', (115, 15, 18)), ('1.0-1.65', (222, 30, 38)), ('1.65-2.05', (45, 35, 190)), ('>2.05', (75, 150, 55))],
             apart=4.5, wide=9, near=12, block=130, reach=14, skip=[(965, 0, 1490, 1053), (0, 0, 965, 440)]),
        dict(url=PLAN, page=413, width=1490, box=RETHYMNO, placed=True, again=True, unclear=MISREAD[413], start=[[5.37721, .02677], [-.0253, 6.55561], [545434.26, 3917457.06]],
             colours=[('none', (115, 15, 18)), ('1.0-1.65', (222, 30, 38)), ('1.65-2.05', (45, 35, 190)), ('>2.05', (75, 150, 55))],
             apart=4.5, wide=9, near=12, skip=[(965, 0, 1490, 1053), (0, 0, 965, 400), (0, 0, 14, 1053), (0, 670, 965, 1053)]),
        *(dict(url=PLAN, page=page, width=1016 if page == 418 else 1490, box=RETHYMNO, placed=True, again=True, unclear=MISREAD.get(page, {}), start=start, gap=gap, slack=.5 if page in MIXED else 1,
               colours=[MISSING, *(WIDER if page in MIXED else []), DOTS], skip=[(654, 0, 1016, 718), (600, 0, 654, 90)] if page == 418 else [(963, 0, 1490, 1053), (885, 0, 963, 130)])
          for page, gap, start in SETTLEMENTS),
        dict(url='https://www.rethymno.gr/files/items/1/11121/stadio_2.pdf', page=63, width=1158, box=(24.42, 35.335, 24.55, 35.385), streets=RETHYMNO,
             start=[[4.80812, .02786], [-.01569, 4.81183], [541124.307, 3914839.096]],
             colours=[('<6.0', (250, 130, 15)), ('6.1-9.0', (5, 5, 240)), ('9.1-12.0', (55, 165, 50)), ('>12.0', (242, 20, 35)), *ROADS],
             within=3, block=180, reach=16, skip=[(785, 390, 1158, 612), (0, 0, 90, 110)], unclear=dict.fromkeys(UNCLEAR_ROADS['rethymno'], 0))]),
    'argos': dict(prefix='arg', date='2021-12', maps=[dict(
        url='https://www.sustainable-city.gr/uploads/6/5/4/7/65470187/p1.2_energeies_anaptiksis_sump_argos.pdf', page=90, width=1269, box=(22.695, 37.61, 22.755, 37.655),
        start=[[2.698, .00017], [-.00001, 2.69667], [386171.558, 4167092.228]], colours=[('<5.5', (28, 138, 75)), ('5.5-7.5', (62, 238, 35)), ('7.5-11', (238, 130, 25)), *ROADS, *NATURE[1:]],
        within=2.5, block=200, reach=20, skip=[(1010, 690, 1245, 882), (100, 20, 170, 95), (110, 830, 460, 880)])]),
    'lemnos': dict(prefix='lem', date='2021-10', maps=[dict(
        url='https://limnos.gov.gr/wp-content/uploads/2021/10/%CE%A3BAK2%CE%A0%CE%952-%CE%9B%CE%AE%CE%BC%CE%BD%CE%BF%CF%82.pdf', page=78, width=1379, box=(25.03, 39.855, 25.10, 39.895),
        start=[[1.87692, .02198], [-.02887, 2.43551], [589765.67, 4415702.4]], colours=[('<5.5', (218, 22, 34)), ('5.5-7.5', (253, 200, 125)), ('7.5-11', (196, 232, 166)), ROADS[0]],
        within=2, block=200, reach=24, skip=[(1140, 750, 1360, 960), (95, 920, 560, 975), (90, 35, 150, 105)], unclear=dict.fromkeys(UNCLEAR_ROADS['lemnos'], 0))]),
    'mykonos': dict(prefix='myk', date='2023-12', road_date='2020', bare=NO_SIDEWALK, maps=[dict(
        url='https://mykonos.gr/wp-content/uploads/2024/06/%CE%A01-%CE%A3%CE%91%CE%A0-%CE%94%CE%AE%CE%BC%CE%BF%CF%82-%CE%9C%CF%85%CE%BA%CF%8C%CE%BD%CE%BF%CF%85_compressed-1.pdf', page=78, width=795, box=(25.28, 37.40, 25.48, 37.50),
        start=[[21.74819, -.00936], [-.01125, 21.69339], [612710.453, 4151465.48]], ground=False, kinds=('primary', 'secondary', 'tertiary'),
        colours=[('<5.5', (35, 115, 35)), ('<5.5', (110, 150, 105)), ('5.5-7.5', (165, 212, 130)), ('7.5-11', (238, 132, 30)), ('>11', (200, 28, 38))], pale=[('5.5-7.5', (196, 224, 172))],
        within=28, end=1, share=.3, pool=60, block=160, reach=8, skip=[(620, 420, 795, 557), (20, 30, 50, 65)], unclear=dict.fromkeys(UNCLEAR_ROADS['mykonos'], 0))]),
    'ilioupoli': dict(prefix='ili', date='2020-05', maps=[dict(
        url='https://drive.google.com/uc?export=download&id=1M_UhUtjZE5sR7kVBJxscswXCisY0GRPs', page=5, width=516, box=(23.73, 37.912, 23.79, 37.955), ground=False,
        start=[[5.36085, .00055], [-.00016, 5.35212], [476964.317, 4200033.056]],
        colours=[('≤0.8', (210, 25, 35)), ('0.85-1.5', (250, 190, 30)), ('0.85-1.5', (255, 225, 110)), ('1.55-2.0', (70, 155, 35)), ('2.05-3.7', (85, 185, 225)), ('≥3.7', (40, 30, 190))],
        window=(3, 12), block=130, reach=14, skip=[(385, 390, 516, 510), (0, 680, 516, 711)], unclear=UNCLEAR['ilioupoli']),
        dict(url='https://drive.google.com/uc?export=download&id=1M_UhUtjZE5sR7kVBJxscswXCisY0GRPs', page=4, width=522, box=(23.73, 37.912, 23.79, 37.955), ground=False,
             start=[[5.33736, .00046], [-.00139, 5.32828], [476954.764, 4200012.704]],
             colours=[('3.5-7.0', (35, 85, 215)), ('≥7.0', (225, 25, 40)), ('3.25-6.5', (125, 85, 75)), ('≥6.5', (70, 230, 230))],
             legend=[('3.5-7.0', (0, 92, 230)), ('≥7.0', (255, 0, 0)), ('3.25-6.5', (137, 90, 68)), ('≥6.5', (0, 255, 255)), (None, (255, 170, 0)), (None, (205, 115, 20)), (None, (168, 205, 100)), (None, (165, 0, 230)), (None, (0, 0, 0))],
             within=3, wide=7, near=5, kinds=('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street'), block=130, reach=14, skip=[(415, 305, 522, 570), (0, 655, 522, 697), (0, 0, 11, 697), (514, 0, 522, 697), (0, 0, 522, 7)],
             unclear=dict.fromkeys(ILIOUPOLI, 0))])}
SHORT = 15      # metres: too little of a shorter stretch is left between two junctions to compare drawings
EDGE = 6        # pixels that a street may reach over the outline of the part with widths
ALONG = (12, .9) # a stretch belongs to a described route when this share of it lies within these metres of the route as drawn
CLOSE = 60      # metres: a street that nothing was read on is listed as unknown when streets that were read lie all around it

def study(url, folder, number=0):
    os.makedirs(folder, exist_ok=True)
    f = f"{folder}/study{f'-{number + 1}' if number else ''}" + os.path.splitext(url)[1]
    if not os.path.exists(f):
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'street-width-extractor/1'}), timeout=300) as r, open(f + '.part', 'wb') as o: o.write(r.read())
        os.replace(f + '.part', f)
    if not f.endswith('.zip'): return pymupdf.open(f)
    with zipfile.ZipFile(f) as z: return pymupdf.open('pdf', z.read(sorted(n for n in z.namelist() if n.lower().endswith('.pdf'))[0]))

def picture(doc, page, width, turn=0, only=None):
    """The map of a page, and how it is stored. A large one is stored as strips, put together here from the top down.
    only: which one, on a page with several maps of the same width."""
    strips = sorted((i for i in doc[page - 1].get_image_info(xrefs=True) if i['width'] == width), key=lambda i: i['bbox'][1])
    if only is not None: strips = strips[only:only + 1]
    parts = []
    for i in strips:
        p = pymupdf.Pixmap(doc, i['xref'])
        if p.alpha: p = pymupdf.Pixmap(p, 0)
        if p.n != 3: p = pymupdf.Pixmap(pymupdf.csRGB, p)
        parts.append(np.frombuffer(p.samples, np.uint8).reshape(p.height, p.width, 3))
    first = Image.open(io.BytesIO(doc.extract_image(strips[0]['xref'])['image']))
    stored = dict(qtables=first.quantization, subsampling=max(0, JpegImagePlugin.get_sampling(first))) if first.format == 'JPEG' else {}
    return np.rot90(np.concatenate(parts), turn).copy(), stored

def streets(folder, box):
    """OpenStreetMap streets of the box, or of several. The API refuses a large box, so it is fetched in parts and put together."""
    if not os.path.exists(f'{folder}/osm.xml'):
        os.makedirs(folder, exist_ok=True); all_, seen = ET.Element('osm'), set()
        for part in (r for b in (box if isinstance(box[0], tuple) else (box,)) for r in extract_study.osm(b)):
            for e in part:
                if e.tag in ('node', 'way') and (e.tag, e.get('id')) not in seen: seen.add((e.tag, e.get('id'))); all_.append(e)
        ET.ElementTree(all_).write(f'{folder}/osm.xml')
    return map_layer.osm_streets(folder, box)

def outside(q, m, size):
    """Whether a street, in pixels, leaves the picture or the part of it that has widths, or touches a legend."""
    if (q < 0).any() or (q >= size).any() or any(((q >= [x0, y0]) & (q < [x1, y1])).all(1).any() for x0, y0, x1, y1 in m['skip']): return True
    return 'area' in m and not Polygon(m['area']).buffer(EDGE).contains(LineString(q))

def without(rgb, colours, fill):
    """The picture with everything that is nearer to the fill of a road than to a legend colour painted white."""
    d, ink = trace_picture.classify(rgb, [*colours, fill]); rgb = rgb.copy(); rgb[ink & (d.argmin(0) == len(colours))] = 255
    return rgb

def place(town, m, rgb, colours, lines):
    A, off, fit, blocks = read_sides.align(rgb, colours[:len(m['colours'])], m['skip'], [np.array(l.coords)[:, :2] for l in lines], m['start'], m['block'], m['reach'],
                                           half=m.get('half', .1 if 'within' in m else read_sides.HALF), ground=m.get('ground', True), light=m.get('light', 251))
    print(f"{town}, page {m['page']}: {fit} of {blocks} blocks of the picture fit the streets, {off:.1f} m off (median)")
    return A

def read(town, t, m, folder):
    """The stretches inside the picture, each with its classes: 1 for the left side, -1 for the right side, 0 for the road."""
    urls = list(dict.fromkeys(x['url'] for x in t['maps'])); box = m.get('streets', m['box']); page = next(x['page'] for x in t['maps'] if x['box'] == box)
    rgb, stored = picture(study(m['url'], folder, urls.index(m['url'])), m['page'], m['width'], m.get('turn', 0), m.get('only'))
    S, names, colours = streets(f'{folder}/{page}', box), *zip(*m['colours'], *m.get('pale', []))
    lines = [s[4] for s in S]; tree = STRtree(lines)
    if 'placed' in m: A = np.array(m['start']); print(f"{town}, page {m['page']}: placed by hand")
    else: A = place(town, m, rgb, colours, lines)
    if 'fill' in m: rgb = without(rgb, colours, m['fill'])
    inside = [i for i, l in enumerate(lines) if S[i][1]['highway'].removesuffix('_link') in m.get('kinds', map_layer.STREETS) and not outside(read_sides.pixels(np.array(l.coords)[:, :2], A), m, rgb.shape[1::-1])]
    # two colours can stand for one class: settle on the class, and only then drop what is no width
    first = {n: k for k, n in reversed(list(enumerate(names)))}; found, no_side = {}, set()
    def one(readings):
        k = read_sides.settle([None if r is None else first[names[r]] for r in readings])
        return None if k is None else names[k]
    if 'legend' in m:
        drawn = [i for i in inside if lines[i].length >= SHORT]; kinds, paints = zip(*m['legend'])
        answers = dict(zip(drawn, read_sides.single(rgb, paints, A, [lines[i] for i in drawn], m['wide'], m['near'], stored)))
        found = {i: {0: None if answers.get(i) is None else kinds[answers[i]]} for i in inside}
    elif 'within' in m:
        got = {i: read_sides.middle(rgb, colours, A, lines[i], m['within'], m.get('end', 8.0), m.get('share', .5)) for i in inside}
        beside = lambda i: [j for j in tree.query(lines[i].buffer(m['pool']), 'intersects') if j in got and S[j][0] == S[i][0]] if 'pool' in m else [i]
        found = {i: {0: one([r for j in beside(i) for r in got[j]])} for i in inside}
    elif 'gap' in m: found = {i: read_sides.pair(rgb, m['colours'], A, lines[i], m['gap'], m['slack']) for i in inside}
    elif 'apart' in m:
        drawn = [i for i in inside if lines[i].length >= SHORT and read_sides.lined(rgb, colours, A, lines[i])]
        answers, _, shows = read_sides.compare(rgb, dict(m['colours']), A, [lines[i] for i in drawn], m['apart'], m['wide'], m['near'], stored, both=(WALKERS,))
        no_side = {i for i, s in zip(drawn, shows) if s}; answers = dict(zip(drawn, answers)); found = {i: dict(zip((1, -1), answers.get(i, (None, None)))) for i in inside}
    else:
        for i in inside:
            blocked = lambda ray: any(j != i for j in tree.query(ray, 'intersects'))
            got = read_sides.sides(rgb, colours, A, lines[i], m['window'], m.get('faint'), blocked) if lines[i].length >= m.get('least', 0) else {1: [], -1: []}
            found[i] = {s: one(v) for s, v in got.items()}
    # before the unclear sides are taken out: the streets around them stay on the map as unknown, or a school there would look as if every street beside it was read
    shown = unary_union([lines[i].buffer(CLOSE) for i in inside if any(found[i].values()) or i in no_side])
    for i in inside:
        sides = m.get('unclear', {}).get(f'{S[i][0]}-{S[i][3]}', ())
        found[i] |= dict.fromkeys(sides if isinstance(sides, tuple) else (sides,))
    for route in map(LineString, t.get('bare', {}).values()):
        beside = route.buffer(ALONG[0], cap_style='flat')
        for i in inside:
            if lines[i].intersection(beside).length >= ALONG[1] * lines[i].length: found[i] |= {1: 'none', -1: 'none'}
    out = [(*S[i], found[i]) for i in inside]
    area = unary_union([shown, *(l.buffer(CLOSE) for *_, l, got in out if any(got.values()))]).buffer(5 - CLOSE)
    return [r for r in out if any(r[5].values()) or area.contains(r[4])]

def build(town, cache, data):
    t, rows, all_, twice = TOWNS[town], [], {}, []
    walks, roads = (any(('within' in m) == road for m in t['maps']) for road in (False, True)); walks = walks or 'bare' in t
    for m in t['maps']:
        for way, tags, edited, count, line, got in read(town, t, m, f'{cache}/{town}'):
            name = f"{t['prefix']}-{way}-{count}"; have = all_.setdefault(name, (way, tags, edited, line, {}))[4]
            if have.keys() & got.keys() and 'again' not in m: raise SystemExit(f'{name} is on two maps')
            if any(have.get(k) for k in got): twice += [(name, k, have.get(k), v) for k, v in got.items() if have.get(k) and v]
            else: have.update(got)
    if twice: print(f'{sum(a == b for *_, a, b in twice)} of {len(twice)} sides on two maps have the same class on both')
    walkable = any(WALKERS in dict(m['colours']) for m in t['maps'])
    for name, (way, tags, edited, line, got) in all_.items():
        walked, road = got.get(1) or got.get(-1), got.get(0); known = bool(walked or road); columns = {}
        if walks:
            columns = {f'survey_sidewalk_{k}_class_m': None if got.get(s) == WALKERS else got.get(s) for s, k in ((1, 'left'), (-1, 'right'))}
            if walkable: columns['survey_pedestrian_street'] = True if WALKERS in got.values() else None
        if roads: columns['survey_road_class_m'] = road
        if 'road_date' in t: columns['survey_road_date'] = t['road_date'] if road else None
        dated = walked if 'road_date' in t else known
        rows.append(map_layer.feature(dict(
            id=name, settlement=town, osm_way=int(way), street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=map_layer.side(line, 1), right_side_is=map_layer.side(line, -1), survey_date=t['date'] if dated else None, **columns, clear_passage_m=None,
            osm_last_edit=edited, best_evidence='survey' if known else 'unknown', confidence='medium' if known else None), line))
    map_layer.write(data, town, rows); print(f"{len(rows)} stretches, {sum(r['properties']['length_m'] for r in rows) / 1000:.1f} km")
    for what, keys in (('street sides', ['survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m'] * walks), ('roads', ['survey_road_class_m'] * roads)):
        km = defaultdict(float)
        for r in rows:
            for k in keys: km[r['properties'][k]] += r['properties']['length_m'] / 1000
        known = sum(v for k, v in km.items() if k)
        if keys: print(f'{known:.1f} of {sum(km.values()):.1f} km of {what} read:', ', '.join(f'{k} {v:.1f} km ({v / known:.1%})' for k, v in sorted(km.items(), key=str) if k))

if __name__ == '__main__':
    for town in sys.argv[3:] or TOWNS: build(town, *sys.argv[1:3])
