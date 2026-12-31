"""Add what a second map in the same plan says of the condition of each sidewalk in seven towns, to the widths that are there already.

The plan of each of these towns draws one more map of the same streets, with a colour for each side. It is placed and read like the map of widths
(build_picture_towns.py), and only the new columns are written: the widths stay as they are. Run it after that script.

Usage : python scripts/read_quality.py <cache_dir> <data_dir> [town ...]
        <cache_dir> keeps the plans and the OpenStreetMap streets, so that a second run downloads nothing.
Output: survey_sidewalk_left_quality and survey_sidewalk_right_quality in the .csv and the .geojson of the town. Prints the length of each word.

A word says what the plan rates, because the plans do not rate the same thing:
both_*   : damaged slabs and obstacles together. Acharnes (figure 48, PDF page 119), Elefsina (figures 19 and 20, pages 47 and 48) and Chalkida (figure 17, page 65)
           say good or poor (καλή, κακή in the legend; both_not_good here). Agioi Anargyroi-Kamatero (map 8, page 33) has five steps, from very low to excellent.
paving_* : the paving alone: good, fair or poor. Elliniko-Argyroupoli (PDF page 43).
the rest : a quality of which the plan does not say what it rates. Chaidari has four steps (figure 12, PDF page 22), Pyli three (figure 3.18, PDF page 42).
           Pyli's picture is small, but its map of widths is a drawing, so the picture is read where the drawing has its sidewalks (build_pyli.py).

It is a column of its own, not survey_sidewalk_*_condition, because it is for the card of a street, the letter about it, the question for the council
and the report of the town only: no list or grade reads it. Nothing is kept on a side whose width is unknown, because its place in the picture is as unclear here, nor on one that has no sidewalk. WRONG are
the sides whose colour belongs to another street or that show two colours, found by looking at every stretch beside the plan.
"""
import copy, json, sys
from collections import Counter
import build_picture_towns, build_pyli, map_layer
from read_obstacles import NEAR, SIDES

ELEFSINA = [('both_good', (8, 110, 20)), ('both_not_good', (230, 246, 110)), ('none', (205, 8, 20)), (None, (60, 120, 160))]
# town: the maps of the condition, in the order of the maps of widths. The rest is as there, scaled to the width of this picture
MAPS = {
    'acharnes': [dict(page=119, width=3507, colours=[('both_good', (8, 116, 10)), ('both_not_good', (232, 248, 75)), ('none', (228, 8, 8))])],
    'elefsina': [dict(page=47, width=1237, colours=ELEFSINA), dict(page=48, width=1234, colours=ELEFSINA[:-1])],
    'chalkida': [dict(page=65, width=1739, colours=[('both_good', (50, 104, 30)), ('both_not_good', (239, 243, 102)), ('both_not_good', (250, 250, 160)), ('none', (176, 36, 40)), ('none', (235, 20, 20))])],
    'agioi-anargyroi-kamatero': [dict(page=33, width=1288, colours=[('both_very_low', (150, 20, 25)), ('both_low', (222, 30, 38)), ('both_medium', (235, 130, 30)), ('both_high', (60, 150, 60)),
                                                                    ('both_excellent', (50, 150, 190)), *build_picture_towns.ROADS, *build_picture_towns.NATURE])],
    'elliniko-argyroupoli': [dict(page=43, width=1489, colours=[('paving_good', (50, 160, 45)), ('paving_fair', (248, 184, 60)), ('paving_poor', (225, 28, 34)), build_picture_towns.ROADS[0]])],
    'chaidari': [dict(page=22, width=895, start=[[3.34, 0], [0, 3.34], [468437, 4207701]], skip=[(770, 450, 895, 604), (0, 560, 230, 604)], block=190, reach=20,
                      colours=[('very_low', (150, 20, 60)), ('low', (216, 56, 216)), ('medium', (40, 40, 152)), ('high', (56, 152, 56))])],
    'pyli': [dict(page=42, xref=362, pixel=2.456, corner=(-56, -55), skip=[(0, 380, 130, 469), (0, 0, 240, 30)], colours=[('poor_quality', (200, 40, 55)), ('medium', (225, 225, 60)), ('high', (50, 205, 75))])],
}
WORDS = {town: tuple(dict.fromkeys(w for m in maps for w, _ in m['colours'] if w not in (None, 'none'))) for town, maps in MAPS.items()}
WRONG = {
    'acharnes': {}, 'elliniko-argyroupoli': {},
    'pyli': {'238642212-0': (-1,)},
    'elefsina': {'31955526-0': (-1,), '91888569-0': (1,), '966519860-7': (-1,), '89661991-6': (-1,)},
    'chalkida': {'32243530-0': (1, -1), '693839008-1': (-1,), '693837812-5': (-1,), '663776393-1': (-1,), '689114131-0': (1,)},
    'agioi-anargyroi-kamatero': {'42769973-2': (-1,), '48068292-0': (-1,), '48068292-1': (-1,), '48068294-0': (-1,), '48068294-1': (-1,), '679421555-0': (1, -1), '868873033-0': (-1,)},
    'chaidari': {'698873932-10': (-1,), '1266739763-2': (1, -1), '1266739763-3': (1, -1), '32392735-1': (-1,), '663289163-0': (1,), '302301987-0': (-1,), '1017960525-5': (1,), '1017960525-6': (1,),
                 '213120253-6': (-1,), '213120253-7': (-1,)},
}

def scaled(m, new):
    """The settings of a map of widths, for a picture of the same place with another width."""
    r = m['width'] / new['width']; m = copy.deepcopy(m); (a, b), (c, d), at = m['start']
    m |= dict(start=[[a * r, b * r], [c * r, d * r], at], skip=[tuple(int(v / r) for v in box) for box in m['skip']], unclear={})
    if 'area' in m: m['area'] = [(x / r, y / r) for x, y in m['area']]
    return {**m, **new}

def drawn(town, cache):
    """{number of a stretch: (its line, {1: left, -1: right})}, every colour of the maps as a word."""
    if town == 'pyli': return build_pyli.quality(cache, MAPS[town][0])
    t = build_picture_towns.TOWNS[town]; found = {}
    for m, new in zip(t['maps'], MAPS[town]):
        for way, _, _, count, line, got in build_picture_towns.read(town, t, scaled(m, new), f'{cache}/{town}'): found.setdefault(f'{way}-{count}', (line, {}))[1].update({s: w for s, w in got.items() if w})
    return found

def words(town, stretch, row, found):
    """What is kept for the two sides of a published stretch, {'left': word or None, 'right': ...}."""
    line, got = found.get(stretch, (None, {}))
    if line is None or abs(line.length - row['length_m']) > NEAR: got = {}
    wrong = WRONG[town].get(stretch, ())
    return {k: got.get(s) if got.get(s) in WORDS[town] and s not in wrong and row[f'survey_sidewalk_{k}_class_m'] not in (None, 'none') else None for s, k in SIDES.items()}

def build(town, cache, data):
    with open(f'{data}/{town}.geojson', encoding='utf8') as f: features = json.load(f)['features']
    found, km = drawn(town, cache), Counter()
    for x in features:
        old = x['properties']; said = words(town, old['id'].split('-', 1)[1], old, found); row = {}
        for k, v in old.items():
            if k.endswith('_quality'): continue
            row[k] = v
            if k == 'survey_sidewalk_right_class_m': row |= {f'survey_sidewalk_{d}_quality': w for d, w in said.items()}
        x['properties'] = row
        for w in said.values(): km[w] += row['length_m'] / 1000
    map_layer.write(data, town, features)
    print(town, ', '.join(f'{w} {km[w]:.2f} km' for w in WORDS[town]))

if __name__ == '__main__':
    for town in sys.argv[3:] or MAPS: build(town, *sys.argv[1:3])
