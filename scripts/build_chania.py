"""Build the Chania dataset from the street network of the municipality's mobility plan.

Usage : python scripts/build_chania.py <cache_dir> <data_dir>     (writes chania.geojson, chania.csv and chania-access.geojson)
Downloads six layers of the municipality's map server, all CC BY 4.0 in the national catalogue. None has a survey date or a description
of its columns, so each column was checked against another layer before it was used (2026-12-26, the 820 stretches that have widths):

  wid_road           road from kerb to kerb. The distance between the lines of the kerb survey (mbm_lin_kraspedo) has the same middle value
  wid_sxed           whole street in the city plan, NOT today's. 93% are within 0.5 m of the distance between the plan's blocks (v6_ot_...)
  pez_l_*, pez_r_*   narrowest and widest point of the sidewalk on the left and right of the drawn line. `side_check` says for each stretch
                     whether the kerbs (mbm_lin_kraspedo) or sidewalks (svak_pol_pezodromia) and the plan's blocks show the same side as wider.
                     Nothing in the layers explains the stretches where they do not, so the source's sides are kept and the page says so
  0                  nothing entered, or no sidewalk. It only counts as "no sidewalk" where the plan's layer of obstacles says so too

Left blank, and counted when this runs: a narrowest point above the widest; a width where the obstacle layer says there is no sidewalk;
a planned width that the plan's blocks contradict. Streets the layer calls unopened are left out.

chania-access.geojson holds the ramps of svak_lin_rampes_amea, each a line round a street corner, rated adequate or not adequate. The layer
says neither who rated them, nor when, nor by which measure, so no date is written and the rating is never turned into anything else.
"""
import json, math, statistics as st, sys
from collections import Counter
from shapely.geometry import LineString, shape
from shapely.strtree import STRtree
import map_layer as ml

SERVER = 'https://gisservices.chania.gr/geoserver/wfs'
STREETS, KERBS, OBSTACLES, BLOCKS, SIDEWALKS, RAMPS = ('chaniavec:' + n for n in ('svak_lin_net_road_study_area', 'mbm_lin_kraspedo', 'svak_lin_empodia_grammika', 'v6_ot_egkekrimenosxedio_praxeisefarmogis',
                                                                                 'svak_pol_pezodromia', 'svak_lin_rampes_amea'))
UNOPENED, NAMELESS = 'ΑΔΙΑΝΟΙΚΤΟΣ', ('ΑΓΝΩΣΤΟΣ', '-', '')
# the layer's classes, named after what OpenStreetMap calls most of the same streets. 7 is nearly all unopened streets
KIND = {'2': 'secondary', '3': 'secondary', '4': 'residential', '5': 'pedestrian', '6': 'calmed', '8': 'tertiary'}
BESIDE, MOST = 9.0, .5         # metres from the line in which "no sidewalk" is looked for, and the share of the side it must cover
KERB_GAP, PLAN_GAP = 2.0, .5   # metres: a road further from the kerb survey gets low confidence; a planned width further from the blocks is dropped
WIDER, TOTAL, THINNEST = .5, 1.0, .3    # metres: how much wider one sidewalk must be to tell the sides apart, how far both together may be from the source, least width
RATING = {'Επαρκείς ράμπες ΑΜΕΑ': 'adequate', 'Μη επαρκείς ράμπες ΑΜΕΑ': 'not_adequate'}
AT = 10.0                      # metres from an end or the middle of a ramp to the street it belongs to
MARGIN = .5                    # metres either way on today's road, as for the road outlines of Agios Nikolaos

def walk(least, most, none):
    """(narrowest, widest, why it is blank) for one side. `none`: the obstacle layer says there is no sidewalk here."""
    if least > most: return None, None, 'narrowest above widest'
    if most == 0: return (0, 0, None) if none else (None, None, 'nothing entered')
    if none: return None, None, 'width, but marked as no sidewalk'
    return least, most, None

def reach(line, pieces, tree, s, far=20.0):
    """Middle distance from the street line to the nearest piece on its left (1) or right (-1), read every 4 m along the middle half."""
    got, d = [], line.length / 4
    while d <= line.length * .75:
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); d += ml.STEP
        h = math.hypot(b.x - a.x, b.y - a.y)
        if not h: continue
        ray = LineString([(p.x, p.y), (p.x - s * (b.y - a.y) / h * far, p.y + s * (b.x - a.x) / h * far)])
        hits = [pieces[i].intersection(ray).distance(p) for i in tree.query(ray, 'intersects')]
        if hits: got.append(min(hits))
    return st.median(got) if len(got) >= ml.FEWEST else None

def sides(walks, drawn):
    """Do the municipality's other layers show the same sidewalk as wider? `drawn`: (left, right) sidewalk widths as each layer draws them.
    None where the two sidewalks are the same or both unknown, so that swapping them would change nothing."""
    left, right = walks[:2], walks[2:]
    if left == right: return None
    if None in walks: return 'unchecked'
    if 0 in (left[1], right[1]): return 'agrees'       # walk() keeps a zero only where the obstacle layer marks that same side
    l, r, votes = sum(left) / 2, sum(right) / 2, set()
    for a, b in drawn:
        if min(a, b) >= THINNEST and abs(a + b - l - r) <= TOTAL and abs(l - r) >= WIDER and abs(a - b) >= WIDER: votes.add((l > r) == (a > b))
    return 'contradicted' if False in votes else 'agrees' if votes else 'unchecked'

def ramps(layer, features, lines):
    """The ramps as the source draws them, each with the streets nearest to its ends and its middle."""
    tree, out, seen = STRtree(lines), [], set()
    for p, g in sorted(layer, key=lambda x: x[0]['gid']):
        if g.wkb in seen: continue
        seen.add(g.wkb); on = set()
        for at in (0, .5, 1):
            q = g.interpolate(at, normalized=True); near = min(((lines[i].distance(q), i) for i in tree.query(q.buffer(AT))), default=(AT + 1, 0))
            if near[0] <= AT: on.add(near[1])
        out.append(ml.feature(dict(id=f"cha-r{p['gid']}", kind='ramp', settlement='chania', source='chania', date=None, rating=RATING[p['katastasi']],
                                   stretches=[features[i]['properties']['id'] for i in sorted(on)]), g))
    return out

def compare(plan, readings, pedestrian, road, walks):
    """plan_state, plan_readings, today_basis, today from and to, gap from and to. The states are those of add_plan_comparison.py."""
    if plan is None: return [None] * 7
    if pedestrian: return ['pedestrian'] + [None] * 6
    if not readings: return ['unclear'] + [None] * 6
    if road is None or None in walks: return ['unknown', readings] + [None] * 5
    lo, hi = round(road - MARGIN + walks[0] + walks[2], 1), round(road + MARGIN + walks[1] + walks[3], 1)
    least, most = round(plan - hi, 1), round(plan - lo, 1)
    return ['narrower' if least > 0 else 'wider' if most < 0 else 'overlap', readings, 'mobility_plan', lo, hi, least, most]

def main(cache, data):
    layer = lambda name: [(f['properties'], shape(f['geometry'])) for f in ml.download(SERVER, name, cache) if f['geometry']]
    kerbs = ml.segments(g for _, g in layer(KERBS)); kerb_tree = STRtree(kerbs)
    blocks = ml.segments(g for _, g in layer(BLOCKS)); block_tree = STRtree(blocks)
    paved = ml.segments(g for _, g in layer(SIDEWALKS)); paved_tree = STRtree(paved)
    missing = [g for p, g in layer(OBSTACLES) if p['perigrafi'] == 'Χωρίς πεζοδρόμιο']
    features, lines, left_out, seen = [], [], Counter(), set()
    for p, line in sorted(layer(STREETS), key=lambda x: x[0]['gid']):
        name = p['name_gr'].strip('" ')
        if name == UNOPENED: left_out['unopened street'] += 1; continue
        if line.wkb in seen: left_out['drawn twice'] += 1; continue
        seen.add(line.wkb)
        pedestrian, surveyed = p['classific'] == '5', p['main_net'] == 1
        road, plan, walks, readings, unsure, check = None, None, [None] * 4, None, False, None
        if surveyed:
            road, plan = p['wid_road'] or None, p['wid_sxed'] or None
            if road is None: left_out['no road width'] += 1
            for i, (k, s) in enumerate((('l', 1), ('r', -1))):
                beside = line.buffer(BESIDE * s, single_sided=True)
                none = sum(g.intersection(beside).length for g in missing) >= MOST * line.length
                *walks[2 * i:2 * i + 2], why = walk(p[f'pez_{k}_min'], p[f'pez_{k}_max'], none)
                if why: left_out['side: ' + why] += 1
            if not pedestrian:
                block = [reach(line, blocks, block_tree, s) for s in (1, -1)]
                edges = [[reach(line, e, t, s) for s in (1, -1)] for e, t in ((kerbs, kerb_tree), (paved, paved_tree))]
                check = sides(walks, [[b - e for b, e in zip(block, edge)] for edge in edges if None not in block + edge])
            kerb = ml.settle(*ml.facing(line, kerbs, kerb_tree)); unsure = bool(road and kerb and abs(road - kerb) > KERB_GAP)
            if plan:
                found, tried = ml.facing(line, blocks, block_tree); drawn = ml.settle(found, tried)
                if drawn and abs(drawn - plan) > PLAN_GAP: plan = None; left_out['planned width the blocks contradict'] += 1
                elif drawn: readings = len(found)
        known = road is not None or any(w is not None for w in walks) or pedestrian
        state = compare(plan, readings, pedestrian, road, walks)
        lines.append(line); features.append(ml.feature(dict(
            id=f"cha-{p['gid']}", settlement='chania', street_name=None if name in NAMELESS else name, road_class=KIND.get(p['classific']), length_m=round(line.length, 1),
            left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1), survey_date=None, survey_pedestrian_street=True if pedestrian else None, survey_road_width_m=road,
            survey_sidewalk_left_min_m=walks[0], survey_sidewalk_left_max_m=walks[1], survey_sidewalk_right_min_m=walks[2], survey_sidewalk_right_max_m=walks[3], side_check=check,
            clear_passage_m=None, city_plan_street_width_m=plan,
            **dict(zip(('plan_state', 'plan_readings', 'today_basis', 'today_street_width_min_m', 'today_street_width_max_m', 'plan_gap_min_m', 'plan_gap_max_m'), state)),
            best_evidence='survey' if known else 'unknown', confidence=None if not known else 'low' if unsure else 'medium'), line))
    ml.write(data, 'chania', features)
    access = ramps(layer(RAMPS), features, lines)
    with open(f'{data}/chania-access.geojson', 'w', encoding='utf8') as f:
        f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in access) + '\n]}\n')
    rows = [f['properties'] for f in features]; km = lambda test: round(sum(r['length_m'] for r in rows if test(r)) / 1000, 1)
    print(len(rows), 'stretches,', km(lambda r: 1), 'km; road width', km(lambda r: r['survey_road_width_m']), 'km; both sidewalks',
          km(lambda r: None not in (r['survey_sidewalk_left_min_m'], r['survey_sidewalk_right_min_m'])), 'km; planned width', km(lambda r: r['city_plan_street_width_m']), 'km')
    for why, n in left_out.most_common(): print(f'{n:5} {why}')
    print(Counter(r['plan_state'] for r in rows), Counter(r['confidence'] for r in rows), Counter(r['side_check'] for r in rows))
    print(len(access), 'ramps', Counter(f['properties']['rating'] for f in access), 'streets each', Counter(len(f['properties']['stretches']) for f in access))

if __name__ == '__main__': main(*sys.argv[1:3])
