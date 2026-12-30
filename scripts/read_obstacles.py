"""Add what a second map in the same plan says of obstacles on the sidewalks of Rafina, Kos and Florina, to the widths that are there already.

The plan of each of these towns draws one more map of the same streets, with a colour for each side. It is placed and read like the map of widths
(build_picture_towns.py, build_florina.py), and only the new columns are written: the widths stay as they are. Run it after those two.

Usage : python scripts/read_obstacles.py <cache_dir> <data_dir> [town ...]
        <cache_dir> keeps the plans and the OpenStreetMap streets, so that a second run downloads nothing.
Output: survey_sidewalk_left_obstacles and survey_sidewalk_right_obstacles in the .csv and the .geojson of the town. Prints the length of each word.

Rafina  : the state of the sidewalks in the centre, PDF page 10. many is "many obstacles and broken slabs", some "obstacles, slabs in good condition", few "few or no
          obstacles, slabs in very good condition". It rates parts of a block by themselves, so a word is kept only where it holds along more than half of
          a side. The map of the whole municipality on page 9 is too coarse, and disagrees with the map of widths.
Kos     : figure 30, PDF page 33. "under_1.5" is "with obstacles, clear width under 1.5 m". The other colour, "1.5 m or more clear", is left blank: it says nothing of
          a wheelchair's whole way along a street, and some of those sidewalks are under 1.5 m wide in the plan's own map of widths.
Florina : figure 17, PDF page 52. How many obstacles stand on each 100 m: 0, up_to_4 or over_7. Up to 2 is drawn on two streets at the edge only, which
          can't be read for the title over them, and up to 6 on none.

Nothing is kept on a side whose width is unknown, because its place in the picture is as unclear here, nor on one that has no sidewalk. WRONG are the sides whose
colour belongs to another street or that show two colours, found by looking at every stretch beside the plan.
"""
import copy, json, os, sys
from collections import Counter
import build_florina, build_picture_towns, map_layer, read_sides

SIDES = {1: 'left', -1: 'right'}
NEAR = .5       # metres: how far today's stretch may differ in length from the published one with the same number
COVER = {'rafina': .75}      # share of the places along a side that must show a colour. Of those, read_sides.AGREE must show the same one, so the word holds along more than half of the side
WRONG = {'rafina': {'84679728-18': 1, '115852937-0': -1, '84679742-0': (1, -1)}, 'kos': {}, 'florina': {}}
RAFINA = dict(page=10, width=1478, box=(23.99, 38.005, 24.02, 38.035), start=[[1.52, 0], [0, 1.52], [499509, 4209194]], skip=[(690, 0, 939, 200), (0, 1390, 190, 1478)],
              colours=[('none', (125, 125, 125)), ('many', (248, 8, 20)), ('some', (248, 170, 55)), ('few', (35, 248, 25))], window=(2, 9), block=250, unclear={})
KOS = dict(page=33, only=0, colours=[('free', (63, 153, 55)), ('under_1.5', (195, 17, 14))])
FLORINA = dict(PAGE=52, WIDTH=1498, START=[[.72, 0], [0, .72], [280491, 4517603]], SKIP=[(0, 0, 755, 65), (1208, 715, 1498, 922)], MISREAD={},
               COLOURS=[('0', (24, 150, 64)), ('up_to_2', (168, 214, 100)), ('up_to_4', (248, 208, 50)), ('up_to_6', (245, 150, 90)), ('over_7', (212, 18, 28))])
WORDS = {'rafina': ('many', 'some', 'few'), 'kos': ('under_1.5',), 'florina': ('0', 'up_to_4', 'over_7')}

def drawn(town, cache):
    """{number of a stretch: (its line, {1: left, -1: right})}, every colour of the map as a word."""
    if town == 'florina':
        for k, v in FLORINA.items(): setattr(build_florina, k, v)
        _, _, S, got = build_florina.colours(cache); return {f'{S[i][0]}-{S[i][3]}': (S[i][4], g) for i, g in got.items()}
    t = copy.deepcopy(build_picture_towns.TOWNS[town]); m = t['maps'][0] | {'rafina': RAFINA, 'kos': KOS}[town]; t['maps'] = [m]
    usual = read_sides.COVER; read_sides.COVER = COVER.get(town, usual)
    try: return {f'{way}-{count}': (line, got) for way, _, _, count, line, got in build_picture_towns.read(town, t, m, f'{cache}/{town}')}
    finally: read_sides.COVER = usual

def words(town, stretch, row, found):
    """What is kept for the two sides of a published stretch, {'left': word or None, 'right': ...}."""
    line, got = found.get(stretch, (None, {}))
    if line is None or abs(line.length - row['length_m']) > NEAR: got = {}
    wrong = WRONG[town].get(stretch, ()); wrong = wrong if isinstance(wrong, tuple) else (wrong,)
    return {k: got.get(s) if got.get(s) in WORDS[town] and s not in wrong and row[f'survey_sidewalk_{k}_class_m'] not in (None, 'none') else None for s, k in SIDES.items()}

def build(town, cache, data):
    with open(f'{data}/{town}.geojson', encoding='utf8') as f: features = json.load(f)['features']
    found, km = drawn(town, cache), Counter()
    for x in features:
        old = x['properties']; said = words(town, old['id'].split('-', 1)[1], old, found); row = {}
        for k, v in old.items():
            if k.endswith('_obstacles'): continue
            row[k] = v
            if k == 'survey_sidewalk_right_class_m': row |= {f'survey_sidewalk_{d}_obstacles': w for d, w in said.items()}
        x['properties'] = row
        for w in said.values(): km[w] += row['length_m'] / 1000
    map_layer.write(data, town, features)
    print(town, ', '.join(f'{w} {km[w]:.2f} km' for w in WORDS[town])); return found

if __name__ == '__main__':
    for town in sys.argv[3:] or WORDS: build(town, *sys.argv[1:3])
