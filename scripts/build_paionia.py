"""Build the municipality of Paionia (Polykastro, Axioupoli, Goumenissa) from maps Π.1.4 of its accessibility plan, "sidewalk widths", February 2023.

Each map is a picture that draws one line per side of a street, on the edge of its block, in the colour of its width class. A row of grey dots
means that there is no sidewalk. The maps show only the streets that the plan looked at. They have a scale bar and lie with north up, so each is laid on
today's OpenStreetMap streets by the white streets of its ground.

Usage : python scripts/build_paionia.py <cache_dir> <data_dir>
        <cache_dir> keeps the maps and the OpenStreetMap streets, so that a second run downloads nothing.
Output: paionia.csv and .geojson. Prints how well each map fits the streets and the length read per class.

sheet(rgb)    the picture with the dots painted in a colour of their own, because the blocks have grey outlines too
read(...)     the streets of one map, each with {1: left, -1: right}
"""
import io, os, sys, urllib.request, zipfile
from collections import Counter
import numpy as np
from PIL import Image
from scipy import ndimage
from shapely.ops import unary_union
from shapely.strtree import STRtree
import build_picture_towns, map_layer, read_sides

TOWN, MAPS = 'paionia', 'https://paionia.gov.gr/wp-content/uploads/2025/01/xartes_p1.zip'
PIXEL = .846                       # metres, from the scale bar: 591 pixels are 500 m
# the last letter of each map, the box of its streets, and the place of the picture's upper left corner (EPSG:2100), found by trying every place on the streets
SHEETS = {'Α': ('polykastro', (22.550, 40.978, 22.595, 41.012), (378761, 4540388)),
          'Β': ('axioupoli', (22.518, 40.970, 22.565, 41.003), (376037, 4539531)),
          'Γ': ('goumenissa', (22.425, 40.930, 22.472, 40.965), (368304, 4535171))}
# the streets that the maps rate, by their number in OpenStreetMap. A street beside them can lie so close that their lines would be read for it. The arms of
# the roundabout of Polykastro are left out: each is two lines there, and the coloured lines cannot be told apart. So is the lane beside
# the square of Axioupoli (1093960187), which today's map draws across the line of one side
RATED = {222350406, 222513194, 222513229, 222767799, 245250248, 770769983, 1375574279,
         182243066, 222767554, 222767564, 222767650, 303430184, 303430186, 672877542, 800559765,
         163776106, 182242980, 340541222, 340541699, 430591107, 430591113, 430928326, 626782281, 672488439}
NAMES = {182243066: 'Ολυμπιάδος', 222767564: 'Ρίτσου'}      # OpenStreetMap has these two in Latin letters. The municipality's tender of 2022 writes the first so
FRAME = (30, 20, 2695, 3480)       # the part of the picture with the map, in pixels; the legend lies to the right of it
BAR = (30, 3270, 760, 3480)        # the scale bar
DOTS = (255, 0, 255)               # a colour that the maps do not have
CLASSES = {(233, 171, 57): '<1.5', (238, 227, 80): '1.5-2.1', (177, 224, 137): '2.1-3.0', (60, 143, 54): '>3.0', DOTS: 'none'}
GREY, NEAR, DOT = 168, 22, 2.5       # the grey of the dots, how far a pixel may be from it, and the radius in pixels of what the outlines are too thin to hold
WINDOW = (1.5, 16)                 # metres from the middle of a street within which the line of a side is looked for

def maps(folder):
    os.makedirs(folder, exist_ok=True); f = f'{folder}/maps.zip'
    if not os.path.exists(f):
        with urllib.request.urlopen(urllib.request.Request(MAPS, headers={'User-Agent': 'street-width-extractor/1'}), timeout=300) as r, open(f + '.part', 'wb') as o: o.write(r.read())
        os.replace(f + '.part', f)
    with zipfile.ZipFile(f) as z:
        return {k: np.array(Image.open(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith(f'1.4.{k}.jpeg'))))).convert('RGB')) for k in SHEETS}

def sheet(rgb):
    disk = np.hypot(*np.mgrid[-3:4, -3:4]) <= DOT
    grey = (abs(rgb.astype(int) - GREY) <= NEAR).all(-1); dots = ndimage.binary_dilation(ndimage.binary_erosion(grey, disk), disk, iterations=1)
    out = rgb.copy(); out[ndimage.binary_closing(dots, disk, iterations=1)] = DOTS
    x0, y0, x1, y1 = FRAME; out[:y0], out[y1:], out[:, :x0], out[:, x1:] = 230, 230, 230, 230
    return out

def read(rgb, S, corner):
    lines, colours, names = [s[4] for s in S], list(CLASSES), list(CLASSES.values()); tree, (x, y) = STRtree(lines), corner
    A, off, fit, blocks = read_sides.align(rgb, colours, [BAR], [np.array(l.coords)[:, :2] for l in lines], [[PIXEL, 0], [0, PIXEL], [x, y]], 700, 120, light=247)
    print(f'{fit} of {blocks} blocks of the picture fit the streets, {off:.1f} m off (median), {np.sqrt(abs(np.linalg.det(A[:2]))):.4f} m a pixel')
    found = {}
    for i, l in enumerate(lines):
        q = read_sides.pixels(np.array(l.coords)[:, :2], A)
        if (q < FRAME[:2]).any() or (q > FRAME[2:]).any(): continue
        got = {1: [], -1: []} if int(S[i][0]) not in RATED else read_sides.sides(rgb, colours, A, l, WINDOW, blocked=lambda ray: any(j != i for j in tree.query(ray, 'intersects')))
        found[i] = {s: None if (k := read_sides.settle(v)) is None else names[k] for s, v in got.items()}
    return A, found

def build(cache, data):
    rows, km, all_ = [], Counter(), {}
    for (letter, (place, box, corner)), rgb in zip(SHEETS.items(), maps(f'{cache}/{TOWN}').values()):
        S = build_picture_towns.streets(f'{cache}/{TOWN}/{place}', box); rgb = sheet(rgb); print(f'{place}:', end=' '); A, found = read(rgb, S, corner); all_[place] = S, A, rgb, found
        area = unary_union([S[i][4].buffer(build_picture_towns.CLOSE) for i, v in found.items() if any(v.values())]).buffer(5 - build_picture_towns.CLOSE)
        for i, v in found.items():
            way, tags, edited, count, line = S[i]; known = any(v.values())
            if not known and not area.contains(line): continue
            rows.append(map_layer.feature(dict(
                id=f'pai-{way}-{count}', settlement=TOWN, osm_way=int(way), street_name=NAMES.get(int(way), tags.get('name')), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
                left_side_is=map_layer.side(line, 1), right_side_is=map_layer.side(line, -1), survey_date='2023-02' if known else None,
                survey_sidewalk_left_class_m=v[1], survey_sidewalk_right_class_m=v[-1], clear_passage_m=None, osm_last_edit=edited,
                best_evidence='survey' if known else 'unknown', confidence='medium' if known else None), line))
            for s in v.values(): km[place, s] += line.length / 1000
        print('   ', ', '.join(f'{k} {km[place, k]:.2f} km' for k in [*CLASSES.values(), None]))
    map_layer.write(data, TOWN, rows); print(f"{len(rows)} stretches, {sum(r['properties']['length_m'] for r in rows) / 1000:.1f} km")
    return all_

if __name__ == '__main__': build(*sys.argv[1:3])
