"""Build the Chalandri dataset: the sidewalk of each side of the street, from three sources of the municipality.

Usage : python scripts/build_chalandri.py <cache_dir> <data_dir>     (writes chalandri.geojson and chalandri.csv, about 30 minutes)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap), the sidewalk outlines (layer sw_walkability, "Βαδισιμότητα", of the
municipality's map server) and the accessibility plan with the map of widths.

outline_sidewalk_*_width_m  usual width: median of readings every 2 m, square to the street, across the sidewalk outline.
                            Kept only where at least 3 readings and half of the stretch have one. The layer covers 53 city blocks of Kato Chalandri.
                            It gives no survey date and does not say how the outlines were drawn. Blank: it does not say that there is no sidewalk.
outline_sidewalk_*_widest_m the layer's own figure (a2_width_m), the largest where several outlines lie along the stretch. It equals the
                            widest circle that fits in the outline, so it is the width at the widest point and not the usual width.
survey_sidewalk_*_class_m   for every other side: the class on the map of the mobility plan of 2018, printed in the accessibility plan of 2024 (picture 6-2).
                            The map is a picture, so read_pairs.py draws each street in every pair of classes and keeps the nearest. Blank where that is not clear,
                            and wherever the two sides differ or only one could be read: at 6.5 m a pixel the picture does not show which side has which class.
                            Blank too where the plan's visits say otherwise, or give the width themselves.
                            The middle of a divided road has no sidewalk to miss, so "none" there is left out.
visit_sidewalk_*_min_m/max_m what the text of the same plan says from visits (PDF pages 244 to 293), the narrowest and widest width of the part of the street that it describes, with the
                            page. data/visits/chalandri.csv has the parts, plan_visits.py finds their stretches. A side with an outline keeps the outline, which is measured there.
visit_part_* and the columns after it  what the same text says of the obstacles, the paving, the trees and the poles of a whole part of a street, from data/visits/chalandri-obstacles.csv. visit_at_obstacles_*_m is the width left
                            at the narrowest obstacle of that part, which can be outside the stretch. docs/towns/chalandri.md explains the words.
"""
import os, pickle, statistics as st, subprocess, sys, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
import numpy as np
from shapely import maximum_inscribed_circle
from shapely.geometry import LineString, shape
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree
import build_picture_towns, map_layer as ml, plan_visits, read_pairs, read_sides
from find_work import divided

SERVER, LAYER, BOX = 'https://services.chalandri.gr/geoserver/ows', 'Dimos_Chalandriou:sw_walkability', (23.768, 37.985, 23.868, 38.062)
PLAN, PAGE, WIDTH, SURVEYED = 'https://www.chalandri.gr/wp-content/uploads/2024/06/SAP_Xalandriou_P1.pdf', 111, 1133, '2018'
BORDER = 'https://api.openstreetmap.org/api/0.6/relation/1391619/full'
START = [[6.5, 0], [0, 6.5], [480032.3, 4211008.03]]       # found by trying every position at many scales; align() corrects it
WALKERS = 'pedestrian street'
VISITED = '2023-12/2024-01'                                # PDF page 17 of the plan
PART = {'part_{}': 'part', 'part_page_{}': 'part_page', 'obstacles_{}': 'obstacles', 'at_obstacles_{}_m': 'left_m', 'state_{}': 'state', 'trees_{}': 'trees', 'poles_{}': 'poles', 'counted_{}': 'counted'}      # what the visits say of a part beside its widths
STOPS_SHORT = {'Ιθάκης': 70}                               # the last piece of the plan's Ithakis has another name in OpenStreetMap
# the colours as the picture shows them, worked out from streets with the same class on both sides, and how wide a line is, in quarters of a pixel
PAINT = {'none': (222, 8, 17), '<1.0': (245, 92, 0), '1.0-1.5': (246, 246, 12), '1.5-2.0': (40, 243, 0), '2.0-2.5': (0, 108, 32), '>2.5': (0, 14, 200), WALKERS: (255, 15, 195)}
WIDE = {**dict.fromkeys(PAINT, 4), 'none': 3, '<1.0': 5, WALKERS: 14}
SKIP = [(0, 0, 50, 60), (843, 784, 948, 795)]              # the arrow, and the edge of the legend
# Streets with the same class on both sides in the reading, but not in the picture: every one that is published was looked at beside it. Mostly a yellow or
# green line that is really two colours run together, or the colour of the avenue next to it. The first stretch of each block, as in its id.
UNCLEAR = set('''32117869-2 32117930-10 32118126-0 32118656-5 32118788-0 32118808-2 32118851-0 32134505-0 32209331-5 32209332-3 32209332-4 32231029-11 32474170-0 32474173-0
32474173-6 32474246-4 32474246-6 32474257-2 32474471-8 32543071-0 32543118-0 32543163-0 44009487-0 44009635-4 56188523-0 56254028-0 64358992-0 64358997-0 64359010-3
64549376-0 64549492-0 65181023-0 80394397-0 80394397-2 80394506-1 80394510-2 80394520-0 80394523-0 80394524-2 98642089-0 98767316-0 98890142-2 98912743-0 99027585-2
106931614-1 107543882-4 223600434-3 249704504-2 283113462-12 307428193-0 332932037-3 398789623-3 404300445-14 404547846-0 458811478-0 553096337-1 553096339-0
638130173-0 660527602-0 661618428-0 662189615-2 700353638-0 720021710-0 728877601-0 820357650-1 837006031-0 837006033-1 1203859430-1 1267110605-0'''.split())
ROADS = ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street', 'pedestrian')

def border(cache):
    """The municipality's outline in OpenStreetMap. The map shows nothing outside it."""
    if not os.path.exists(f'{cache}/border.xml'): subprocess.run(['curl', '-sSf', '-m', '120', '-A', 'street-width-extractor/1', '-o', f'{cache}/border.xml', BORDER], check=True)
    root = ET.parse(f'{cache}/border.xml').getroot(); at = {n.get('id'): ml.to_metres(float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
    return unary_union(list(polygonize(unary_union([LineString([at[r.get('ref')] for r in w.iter('nd')]) for w in root.iter('way')]))))

def blocks(cut):
    """The stretches joined from one junction to the next, because the longer a line, the surer it is read: [(numbers of the stretches, line)]."""
    key = lambda p: (round(p[0], 2), round(p[1], 2)); ends = Counter(key(c[4].coords[e]) for c in cut for e in (0, -1)); out = []
    for i, (way, tags, _, k, line) in enumerate(cut):
        if tags['highway'].removesuffix('_link') not in ROADS: continue
        if out and out[-1][0][-1] == i - 1 and cut[i - 1][0] == way and ends[key(line.coords[0])] == 2: out[-1][0].append(i); out[-1][1].extend(line.coords[1:])
        else: out.append(([i], list(line.coords)))
    return [(on, LineString([p[:2] for p in line])) for on, line in out]

def alike(pair):
    """Whether both sides of a street were read, with the same class. Only this much can be told from the picture, see docs/towns/chalandri.md."""
    return pair[0] is not None and pair[0] == pair[1]

def plan(cache, cut):
    """{number of the stretch: (left, right)} from the plan's map."""
    rgb, stored = build_picture_towns.picture(build_picture_towns.study(PLAN, cache), PAGE, WIDTH)
    A, off, good, tried = read_sides.align(rgb, list(PAINT.values()), SKIP, [np.array(c[4].coords)[:, :2] for c in cut], START, 130, 14)
    print(f'{good} of {tried} blocks of the picture fit the streets, {off:.1f} m off (median)')
    town = border(cache).buffer(25); some = [b for b in blocks(cut) if b[1].length >= 8 and town.contains(b[1])]; lines = [l for _, l in some]; kept = f'{cache}/read.pkl'
    if not os.path.exists(kept):
        got = read_pairs.fit(rgb, A, lines, PAINT, WIDE, (WALKERS,), say=lambda n, new: print(f'round {n}: {new} of {len(lines)} streets changed', flush=True))
        with open(kept, 'wb') as f: pickle.dump(got, f)
    with open(kept, 'rb') as f: found, answers = pickle.load(f)
    usual = read_pairs.usual(found, answers)
    read = [(on, read_pairs.settle(line, f, usual, (WALKERS,))) for (on, line), f in zip(some, found)]; first = lambda on: f'{cut[on[0]][0]}-{cut[on[0]][3]}'
    if UNCLEAR - {first(on) for on, _ in read}: raise SystemExit('a street of UNCLEAR is no longer there')
    return {i: pair if alike(pair) and first(on) not in UNCLEAR else (None, None) for on, pair in read for i in on}      # a street that is left out stays, as unread

def main(cache, data):
    outlines = [f for f in ml.download(SERVER, LAYER, cache) if f['properties']['a1_has_sidewalk']]         # two outlines are marked as not being a sidewalk
    walks, widest = [shape(f['geometry']) for f in outlines], [f['properties']['a2_width_m'] for f in outlines]; tree = STRtree(walks)
    as_circle = sum(abs(2 * maximum_inscribed_circle(w, tolerance=.01).length - a) < .05 for w, a in zip(walks, widest))
    if as_circle < .95 * len(walks): raise SystemExit('the layer\'s width is no longer the width at the widest point')
    build_picture_towns.streets(cache, BOX); cut = ml.osm_streets(cache, BOX); lines = [c[4] for c in cut]; network = STRtree(lines); features, met = [], set()
    read, named = plan(cache, cut), defaultdict(list)
    for c in cut: named[c[1].get('name')].append(c)
    streets = defaultdict(dict)
    for me in read: streets[cut[me][1].get('name')][me] = LineString([q[:2] for q in cut[me][4].coords])
    visits = plan_visits.widths(plan_visits.rows(f'{data}/visits/chalandri.csv'), streets, STOPS_SHORT)
    parts = plan_visits.obstacles(plan_visits.obstacle_rows(f'{data}/visits/chalandri-obstacles.csv'), streets, STOPS_SHORT, plan_visits.free_rows(f'{data}/visits/chalandri-free.csv'))
    said, described = {k: v for k, v in visits.items() if v[0] is not None}, {me for me, _ in [*visits, *parts]}      # the plan also describes parts whose width is left out here
    around = unary_union(walks).convex_hull.buffer(60)
    for me, (way, tags, date, k, line) in enumerate(cut):
        kind = tags['highway'].removesuffix('_link'); near = around.intersects(line)
        got, tried = ml.across(line, me, lines, network, walks, widest, tree) if near else ({1: [], -1: []}, 0)
        if me not in read and not any(got.values()): continue
        on_foot = kind in ('pedestrian', 'steps')          # a pedestrian street has no sidewalk to judge
        kept = {s: None if on_foot or len(v) < max(ml.FEWEST, tried / 2) else v for s, v in got.items()}
        met |= {i for v in kept.values() for _, i in v or []}
        usual = {s: v and round(st.median(w for w, _ in v), 2) for s, v in kept.items()}
        most = {s: v and max(widest[i] for _, i in v) for s, v in kept.items()}
        classes = dict(zip((1, -1), read.get(me, (None, None)))); walkers = WALKERS in classes.values() and not any(usual.values())
        others = [[ml.to_degrees(*p[:2]) for p in c[4].coords] for c in named[tags.get('name')] if c[0] != way] if tags.get('name') and tags.get('oneway') else []
        middle = lambda s: divided([ml.to_degrees(*p[:2]) for p in line.coords], 'left' if s == 1 else 'right', others)
        for s in classes:
            if usual[s] or on_foot or classes[s] == WALKERS or classes[s] == 'none' and middle(s): classes[s] = None
        seen = {s: None if usual[s] or on_foot or middle(s) else said.get((me, d)) for s, d in ((1, 'left'), (-1, 'right'))}
        for s in classes:
            if seen[s]: classes[s] = None                  # the visits are newer, and say more than the picture
        if walkers and any(seen.values()): walkers = False
        known, survey = any(usual.values()), walkers or any(classes.values())
        features.append(ml.feature(dict(
            id=f'chal-{way}-{k}', settlement='chalandri', osm_way=way, street_name=tags.get('name'), road_class=kind, length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(tags.get('oneway')), left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1),
            outline_sidewalk_left_width_m=usual[1], outline_sidewalk_right_width_m=usual[-1],
            outline_sidewalk_left_widest_m=most[1], outline_sidewalk_right_widest_m=most[-1],
            survey_date=SURVEYED if survey else None, survey_sidewalk_left_class_m=classes[1], survey_sidewalk_right_class_m=classes[-1], survey_pedestrian_street=True if walkers else None,
            visit_date=VISITED if me in described and not on_foot else None,
            **{f'visit_{k}': v for s, d in ((1, 'left'), (-1, 'right')) for k, v in zip((f'sidewalk_{d}_min_m', f'sidewalk_{d}_max_m', f'page_{d}'), seen[s] or (None, None, None))},
            **{f'visit_{column.format(d)}': None if on_foot or middle(s) else parts.get((me, d), {}).get(k) for s, d in ((1, 'left'), (-1, 'right')) for column, k in PART.items()},
            clear_passage_m=None, osm_last_edit=date, best_evidence='outline' if known else 'survey' if survey or any(seen.values()) else 'unknown', confidence='medium' if known or survey or any(seen.values()) else None), line))
    ml.write(data, 'chalandri', features)
    rows = [f['properties'] for f in features]; km = lambda test: round(sum(p['length_m'] for p in rows if test(p)) / 1000, 2)
    L, R = 'outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m'
    print(f'{len(walks)} outlines, {as_circle} with the widest circle as their width; {len(met)} read beside a street')
    print(len(rows), 'stretches,', km(lambda p: 1), 'km; outlines on both sides', km(lambda p: p[L] and p[R]), 'km, on one', km(lambda p: bool(p[L]) != bool(p[R])), 'km')
    sides = Counter()
    for p in rows:
        for d in ('left', 'right'): sides[p[f'survey_sidewalk_{d}_class_m'] or ('visited' if p[f'visit_sidewalk_{d}_min_m'] is not None else 'measured on outlines' if p[f'outline_sidewalk_{d}_width_m'] else 'pedestrian' if p['survey_pedestrian_street'] else None)] += p['length_m'] / 1000
    print('km of street sides:', {k: round(v, 1) for k, v in sides.items()})

if __name__ == '__main__': main(*sys.argv[1:3])
