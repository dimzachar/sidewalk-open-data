"""Build the towns whose sidewalk widths come from a map in a mobility plan that is a picture: Rafina, Acharnes centre, Elefsina, Chaidari, Chalkida and Kos.

The maps lie on top of OpenStreetMap and draw one line per side of a street, coloured by width class. read_sides.py places each
picture on today's OpenStreetMap streets and reads the colour beside them. A side that shows no clear colour stays blank.

Usage : python scripts/build_picture_towns.py <cache_dir> <data_dir> [town ...]
        <cache_dir> keeps the studies and the OpenStreetMap streets, so that a second run downloads nothing.
Output: one .csv and one .geojson for each town. Prints how well each picture fits and the length read per class.

The colours are those of the legend samples as the picture shows them. "start" is a first placing, found by trying every position at many
scales; align() corrects it. In Chaidari's picture the lines of the two sides are so thin that their colours mix. There "apart" and "wide"
(metres) say how the lines are drawn, and compare() draws every possible answer and keeps the nearest one. Rafina's picture is turned a quarter and pressed together by 7% in the study.
"""
import io, os, sys, urllib.request, xml.etree.ElementTree as ET, zipfile
from collections import Counter, defaultdict
import numpy as np, pymupdf
from PIL import Image, JpegImagePlugin
from shapely.ops import unary_union
from shapely.strtree import STRtree
import extract_study, map_layer, read_sides

FILES = 'https://elefsina.gr/sites/default/files/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF%202_%CE%A3%CE%92%CE%91%CE%9A%20%CE%95%CE%BB%CE%B5%CF%85%CF%83%CE%AF%CE%BD%CE%B1%CF%82.pdf'
YELLOW = [('<1.5', (226, 250, 50)), ('<1.5', (236, 252, 100))]       # a thin yellow line comes out paler on a white street
ELEFSINA = [('≥1.5', (16, 112, 40)), *YELLOW, ('none', (210, 10, 25)), (None, (20, 70, 230))]      # blue is the island between two carriageways
WALKERS = 'pedestrian street'                                          # a colour that is no width: the whole street is for walking
TOWNS = {
    'rafina': dict(prefix='raf', date='2021-09', maps=[dict(
        url='https://rafina-pikermi.gr/wp-content/uploads/2023/02/%CE%9A%CE%95%CE%A6-8-%CE%95%CE%9D%CE%91%CE%9B%CE%9B%CE%91%CE%9A%CE%A4%CE%99%CE%9A%CE%97-%CE%9C%CE%95%CE%A4%CE%91%CE%9A__%CE%95%CE%9A%CE%942.pdf',
        page=7, width=1520, turn=-1, box=(23.895, 37.99, 24.02, 38.055), start=[[4.4374, -.0003], [.0008, 4.1445], [493327.37, 4210664.25]],
        # the lines of the two sides run together here: only the outer edge of a side is its own. Grey, no sidewalk, is much thinner
        colours=[('none', (125, 125, 125)), (None, (240, 50, 240)), ('<1.5', (250, 10, 20)), ('1.5-2.1', (255, 127, 0)), ('2.1-3.0', (45, 160, 40)), ('>3.0', (30, 40, 235))],
        window=(6, 11), faint=(0, (2, 8)), block=300, reach=30, skip=[(1590, 1120, 2009, 1520), (0, 1400, 460, 1520)])]),
    'acharnes': dict(prefix='ach', date='2022', maps=[dict(
        url='https://acharnes.gr/sites/default/files/%CE%A3%CE%92%CE%91%CE%9A%20%CE%A3%CE%A4%CE%91%CE%94%CE%99%CE%9F2.zip',
        page=120, width=3507, box=(23.72, 38.07, 23.765, 38.10), start=[[.7498, .0003], [0, .7497], [475892.18, 4215600.91]],
        colours=[('≥1.5', (0, 110, 0)), ('<1.5', (232, 255, 56)), ('none', (228, 0, 0))], window=(2, 7), block=500, reach=40, skip=[(2640, 2010, 3507, 2480)])]),
    'elefsina': dict(prefix='ele', date='2022', maps=[
        dict(url=FILES, page=46, width=1229, box=(23.52, 38.03, 23.56, 38.055), start=[[1.9069, .0028], [.0006, 1.906], [458122.16, 4211172.0]],
             colours=ELEFSINA, window=(2, 8), block=200, reach=25, skip=[(0, 700, 300, 869)]),
        dict(url=FILES, page=47, width=1241, box=(23.515, 38.06, 23.55, 38.085), start=[[1.081, 0], [.0043, 1.0785], [457259.09, 4214693.0]],
             colours=ELEFSINA[:-1], window=(2, 9), block=250, reach=25, skip=[(0, 735, 330, 878)])]),
    'chalkida': dict(prefix='chk', date=None, maps=[dict(
        url='https://dimoschalkideon.gr/wp-content/uploads/2022/06/%CE%A3%CF%84%CE%AC%CE%B4%CE%B9%CE%BF-2_%CE%A3%CE%92%CE%91%CE%9A-%CE%A7%CE%B1%CE%BB%CE%BA%CE%AF%CE%B4%CE%B1%CF%82.pdf',
        page=66, width=1787, box=(23.570, 38.450, 23.612, 38.475), start=[[1.1719, -.0055], [.0056, 1.1669], [463056.1, 4257696.5]],
        colours=[('≥1.5', (50, 104, 30)), ('<1.5', (239, 243, 102)), ('<1.5', (250, 250, 160)), ('none', (176, 36, 40)), ('none', (235, 20, 20))],
        window=(2, 9), block=300, reach=40, half=8, skip=[(0, 1040, 455, 1263)])]),
    'kos': dict(prefix='kos', date=None, maps=[dict(
        url='https://kos.gov.gr/wp-content/uploads/2021/03/%CE%A3%CF%84%CE%B1%CC%81%CE%B4%CE%B9%CE%BF-2.pdf', page=32, only=1, light=224, width=1269, box=(27.278, 36.885, 27.302, 36.901), start=[[.7873, .0272], [-.0272, .787], [792500.9, 4088162.4]],
        colours=[('≥1.5', (63, 153, 55)), ('<1.5', (195, 17, 14))], window=(2, 8), block=200, reach=60, half=5, skip=[(995, 0, 1269, 200)])]),
    'chaidari': dict(prefix='cha', date='2023-01', maps=[dict(
        url='https://www.haidari.gr/wp-content/uploads/2023/04/%CE%A02-%CE%A3%CE%92%CE%91%CE%9A-%CE%94%CE%AE%CE%BC%CE%BF%CF%85-%CE%A7%CE%B1%CF%8A%CE%B4%CE%B1%CF%81%CE%AF%CE%BF%CF%85.pdf',
        page=21, width=605, box=(23.625, 37.995, 23.695, 38.035), start=[[4.917, .0067], [-.001, 4.9209], [468449.37, 4207746.83]],
        colours=[('none', (170, 30, 35)), ('<1.0', (250, 0, 68)), ('1.0-1.5', (255, 118, 0)), ('1.6-2.0', (116, 230, 0)), ('>2.0', (30, 30, 140)), (WALKERS, (255, 242, 23))],
        apart=1.8, wide=8.7, near=9, block=130, reach=14, skip=[(490, 305, 605, 428), (0, 400, 125, 428)])])}
SHORT = 15      # metres: too little of a shorter stretch is left between two junctions to compare drawings
CLOSE = 60      # metres: a street that nothing was read on is listed as unknown when streets that were read lie all around it

def study(url, folder):
    os.makedirs(folder, exist_ok=True)
    f = f'{folder}/study' + os.path.splitext(url)[1]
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
    """OpenStreetMap streets of the box. The API refuses a large box, so it is fetched in parts and put together."""
    if not os.path.exists(f'{folder}/osm.xml'):
        os.makedirs(folder, exist_ok=True); all_, seen = ET.Element('osm'), set()
        for part in extract_study.osm(box):
            for e in part:
                if e.tag in ('node', 'way') and (e.tag, e.get('id')) not in seen: seen.add((e.tag, e.get('id'))); all_.append(e)
        ET.ElementTree(all_).write(f'{folder}/osm.xml')
    return map_layer.osm_streets(folder, box)

def read(town, t, m, folder):
    """The stretches inside the picture, each with its two classes."""
    rgb, stored = picture(study(m['url'], folder), m['page'], m['width'], m.get('turn', 0), m.get('only'))
    S, names, colours = streets(f"{folder}/{m['page']}", m['box']), [c for c, _ in m['colours']], [c for _, c in m['colours']]
    lines = [s[4] for s in S]; tree = STRtree(lines)
    A, off, fit, blocks = read_sides.align(rgb, colours, m['skip'], [np.array(l.coords)[:, :2] for l in lines], m['start'], m['block'], m['reach'], light=m.get('light', 251), half=m.get('half', read_sides.HALF))
    print(f"{town}, page {m['page']}: {fit} of {blocks} blocks of the picture fit the streets, {off:.1f} m off (median)")
    H, W = rgb.shape[:2]; inside = []
    for i, line in enumerate(lines):
        q = read_sides.pixels(np.array(line.coords)[:, :2], A)
        if not ((q < 0).any() or (q >= [W, H]).any() or any(((q >= [x0, y0]) & (q < [x1, y1])).all(1).any() for x0, y0, x1, y1 in m['skip'])): inside.append(i)
    if 'apart' in m:
        drawn = [i for i in inside if lines[i].length >= SHORT and read_sides.lined(rgb, colours, A, lines[i])]
        answers, _ = read_sides.compare(rgb, dict(m['colours']), A, [lines[i] for i in drawn], m['apart'], m['wide'], m['near'], stored, both=(WALKERS,))
        answers = dict(zip(drawn, answers)); found = {i: dict(zip((1, -1), answers.get(i, (None, None)))) for i in inside}
    else:
        # two colours can stand for one class: settle on the class, and only then drop what is no width
        first = {n: k for k, n in reversed(list(enumerate(names)))}; found = {}
        for i in inside:
            blocked = lambda ray: any(j != i for j in tree.query(ray, 'intersects'))
            got = read_sides.sides(rgb, colours, A, lines[i], m['window'], m.get('faint'), blocked)
            got = {s: read_sides.settle([None if r is None else first[names[r]] for r in v]) for s, v in got.items()}
            found[i] = {s: None if k is None else names[k] for s, k in got.items()}
    out = [(*S[i], found[i]) for i in inside]
    area = unary_union([l.buffer(CLOSE) for *_, l, got in out if any(got.values())]).buffer(5 - CLOSE)
    return [r for r in out if any(r[5].values()) or area.contains(r[4])]

def build(town, cache, data):
    t, rows, seen = TOWNS[town], [], set()
    for m in t['maps']:
        for way, tags, edited, count, line, got in read(town, t, m, f'{cache}/{town}'):
            name = f"{t['prefix']}-{way}-{count}"; known = any(got.values())
            if name in seen: raise SystemExit(f'{name} is on two maps')
            seen.add(name); walkers = {'survey_pedestrian_street': True if WALKERS in got.values() else None} if WALKERS in dict(m['colours']) else {}
            got = {s: None if k == WALKERS else k for s, k in got.items()}
            rows.append(map_layer.feature(dict(
                id=name, settlement=town, osm_way=int(way), street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
                left_side_is=map_layer.side(line, 1), right_side_is=map_layer.side(line, -1), survey_date=t['date'] if known else None,
                survey_sidewalk_left_class_m=got[1], survey_sidewalk_right_class_m=got[-1], **walkers, clear_passage_m=None, osm_last_edit=edited,
                best_evidence='survey' if known else 'unknown', confidence='medium' if known else None), line))
    map_layer.write(data, town, rows)
    km = defaultdict(float)
    for r in rows:
        for k in ('left', 'right'): km[r['properties'][f'survey_sidewalk_{k}_class_m']] += r['properties']['length_m'] / 1000
    all_, known = sum(km.values()), sum(v for k, v in km.items() if k)
    print(f'{len(rows)} stretches, {all_ / 2:.1f} km; {known:.1f} of {all_:.1f} km of street sides read:', ', '.join(f'{k} {v:.1f} km ({v / known:.1%})' for k, v in sorted(km.items(), key=str) if k))

if __name__ == '__main__':
    for town in sys.argv[3:] or TOWNS: build(town, *sys.argv[1:3])
