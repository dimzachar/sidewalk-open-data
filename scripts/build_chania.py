"""Build the Chania dataset from the street network of the municipality's mobility plan.

Usage : python scripts/build_chania.py <cache_dir> <data_dir>     (writes chania.geojson, chania.csv, chania-access.geojson and chania-crossings.geojson)
Downloads nine layers of the municipality's map server, all CC BY 4.0 in the national catalogue. None has a description
of its columns, so each column was checked against another layer before it was used (2026-12-26, the 820 stretches that have widths):

  wid_road           road from kerb to kerb. The distance between the lines of the kerb survey (mbm_lin_kraspedo) has the same middle value
  wid_sxed           whole street in the city plan, NOT today's. 93% are within 0.5 m of the distance between the plan's blocks (v6_ot_...)
  pez_l_*, pez_r_*   narrowest and widest point of the sidewalk on the left and right of the drawn line. `side_check` says for each stretch
                     whether the kerbs (mbm_lin_kraspedo) or sidewalks (svak_pol_pezodromia) and the plan's blocks show the same side as wider.
                     Nothing in the layers explains the stretches where they do not, so the source's sides are kept and the page says so
  0                  nothing entered, or no sidewalk. It only counts as "no sidewalk" where the plan's layer of obstacles says so too

Left blank, and counted when this runs: a narrowest point above the widest; a width where the obstacle layer says there is no sidewalk;
a planned width that the plan's blocks contradict. Streets the layer calls unopened are left out.

survey_marks_left, survey_marks_right: what the plan marks on that sidewalk, and where. "obstacle:12|48;bad:10-45" is an obstacle 12 m and another 48 m from the first
point of the stretch, and paving in bad condition from 10 to 45 m. The points are svak_poi_simeiaka_empodia, the lengths svak_lin_empodia_grammika. The layers say neither what
an obstacle is, nor what width is left beside it. A blank means that nothing is marked, which is not the same as nothing in the way.

survey_parked_on_sidewalk_left, _right: how many vehicles stood illegally on the sidewalk of that side when the plan counted them. A count is of the whole side of a city
block, so every stretch along it has the same number, and survey_parked_block_left, _right (the number of the source's line) tells which are one count: add up each only once.
The layer (svak_lin_paranomi_stathmeusi) does not describe its columns, but report P 6.1 of the plan does: its table 25 (page 108) gives the vehicles at the kerb, on the sidewalk and
double parked for each of seven zones, and par_odo, par_pezo and par_dipl add up to exactly those 21 numbers (ZONES). When this stops being so, the build stops. The count was made
from summer to autumn 2019 (pages 25 and 31); no day or hour is given. A blank is not a zero: it means that the plan has no vehicle there, or did not look.

chania-access.geojson holds the ramps of svak_lin_rampes_amea, each a line round a street corner, rated adequate or not adequate. The layer
says neither who rated them nor by which measure, so the rating is never turned into anything else.

chania-crossings.geojson holds the pedestrian crossings of svak_lin_diavaseis, each a line across the street. The layer says nothing but "crossing". Report P 6.1 says that the inventory of the main
streets recorded all pedestrian crossings and all ramps there (pages 25 and 51), and its maps draw both (pages 125 to 127). `ramps` is not in the layer. It is worked out here: an end has a ramp when a line of
the ramp layer lies within AT_END of it. 187 of the 352 ends are within 3 m of a ramp, 10 between 3 and 6 m, round the same corner, and 155 further, the nearest at 6.6 m across a traffic island. Adequate or not makes no difference to it.

survey_date is the year of the plan's inventory of streets and sidewalks, summer to autumn 2019. The layers do not give it. Report P 6.1 does (pages 25 and 51), and its tables and
maps show the same data as the layers: docs/towns/chania.md. It stands on the main streets, which are those that the inventory covered, and on a side street that has one of its marks.
"""
import json, math, statistics as st, sys
from collections import Counter, defaultdict
from shapely.geometry import LineString, shape
from shapely.strtree import STRtree
import map_layer as ml

DATE = '2019'      # summer to autumn: page 25 of the plan's report P 6.1. docs/towns/chania.md says how the layers were matched to it
SERVER = 'https://gisservices.chania.gr/geoserver/wfs'
STREETS, KERBS, OBSTACLES, BLOCKS, SIDEWALKS, RAMPS, POINTS, PARKED, CROSSINGS = ('chaniavec:' + n for n in ('svak_lin_net_road_study_area', 'mbm_lin_kraspedo', 'svak_lin_empodia_grammika', 'v6_ot_egkekrimenosxedio_praxeisefarmogis',
                                                                                 'svak_pol_pezodromia', 'svak_lin_rampes_amea', 'svak_poi_simeiaka_empodia', 'svak_lin_paranomi_stathmeusi', 'svak_lin_diavaseis'))
UNOPENED, NAMELESS = 'ΑΔΙΑΝΟΙΚΤΟΣ', ('ΑΓΝΩΣΤΟΣ', '-', '')
# the layer's classes, named after what OpenStreetMap calls most of the same streets. 7 is nearly all unopened streets
KIND = {'2': 'secondary', '3': 'secondary', '4': 'residential', '5': 'pedestrian', '6': 'calmed', '8': 'tertiary'}
BESIDE, MOST = 9.0, .5         # metres from the line in which "no sidewalk" is looked for, and the share of the side it must cover
KERB_GAP, PLAN_GAP = 2.0, .5   # metres: a road further from the kerb survey gets low confidence; a planned width further from the blocks is dropped
WIDER, TOTAL, THINNEST = .5, 1.0, .3    # metres: how much wider one sidewalk must be to tell the sides apart, how far both together may be from the source, least width
RATING = {'Επαρκείς ράμπες ΑΜΕΑ': 'adequate', 'Μη επαρκείς ράμπες ΑΜΕΑ': 'not_adequate'}
AT = 10.0                      # metres from an end or the middle of a ramp to the street it belongs to
AT_END = 6.0                   # metres from an end of a crossing to the ramp there
# what the two layers of obstacles call each thing, in the order of the column. "No sidewalk" is said by the widths, so it is only a mark where the side has none
MARKS = {'ΕΜΠΟΔΙΟ': 'obstacle', 'ΣΚΑΛΟΠΑΤΙΑ': 'steps', 'ΑΝΑΒΑΘΜΟΣ': 'raised', 'ΠΕΡΙΠΤΕΡΟ': 'kiosk', 'Προβληματικό πεζοδρόμιο': 'problem', 'Δύσβατο πεζοδρόμιο': 'rough',
         'Κακή κατάσταση πεζοδρομίου': 'bad', 'Κατάληψη πεζοδρομίου': 'taken', 'Διακοπή πεζοδρομίου': 'broken_off', 'Χωρίς πεζοδρόμιο': 'missing'}
NEXT_TO, FURTHEST = 10.0, 15.0 # metres from a mark to its street: the plan walked the main streets, so one of those within NEXT_TO comes before a side street that is nearer
MIDDLE = 1.0                   # a place drawn nearer than this (m) to the middle of its street is on neither sidewalk: its side is unknown and it is left out
ALONG, SHORTEST = 25, 3        # degrees a marked length may turn from its street, and the metres that a piece of it must have beside one street
# table 25 of the plan's report P 6.1: vehicles parked illegally at the kerb, on the sidewalk and double, by parking zone
ZONES = {1: (86, 29, 0), 2: (253, 8, 0), 3: (475, 39, 5), 4: (362, 15, 18), 5: (172, 34, 0), 6: (47, 11, 0), 7: (92, 14, 0)}
FACES, ALONG_SIDE = 25.0, 8.0  # metres from the side of a block to its street, which has the same name; and the least metres of it that a stretch must have to get its count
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
        out.append(ml.feature(dict(id=f"cha-r{p['gid']}", kind='ramp', settlement='chania', source='chania', date=DATE, rating=RATING[p['katastasi']],
                                   stretches=[features[i]['properties']['id'] for i in sorted(on)]), g))
    return out

def crossings(layer, ramped, features, lines):
    """The crossings as the source draws them, each with the streets that it crosses, or the nearest one within AT, and at how many of its ends the ramp layer has a ramp."""
    tree, near, out = STRtree(lines), STRtree(ramped), []
    for p, g in sorted(layer, key=lambda x: x[0]['gid']):
        g, = getattr(g, 'geoms', [g]); on = [i for i in tree.query(g) if lines[i].crosses(g)] or [i for d, i in [min(((lines[i].distance(g), i) for i in tree.query(g.buffer(AT))), default=(AT + 1, 0))] if d <= AT]
        ends = sum(len(near.query(g.interpolate(at, normalized=True), 'dwithin', AT_END)) > 0 for at in (0, 1))
        out.append(ml.feature(dict(id=f"cha-c{p['gid']}", kind='crossing', settlement='chania', source='chania', date=DATE, ramps=('none', 'one_end', 'both_ends')[ends],
                                   stretches=[features[i]['properties']['id'] for i in sorted(on)]), g))
    return out

def marks(points, lengths, main, lines):
    """{(number of the stretch, 'left' or 'right'): {kind: [metre] or [(from, to)]}}, and how many marks have no street. main: whether the plan walked that street."""
    tree, found, lost = STRtree(lines), defaultdict(lambda: defaultdict(list)), Counter()
    def way_at(i, d):
        a, b = lines[i].interpolate(max(0, d - 1)), lines[i].interpolate(min(lines[i].length, d + 1)); return b.x - a.x, b.y - a.y, a
    def beside(q, way=None):
        near = []
        for i in tree.query(q.buffer(FURTHEST)):
            away = lines[i].distance(q); d = lines[i].project(q); x, y, a = way_at(i, d)
            if away > FURTHEST or way and abs(x * way[0] + y * way[1]) < math.cos(math.radians(ALONG)) * math.hypot(x, y) * math.hypot(*way): continue
            near.append((not (main[i] and away <= NEXT_TO), away, int(i), 'left' if x * (q.y - a.y) - y * (q.x - a.x) > 0 else 'right', d))
        return min(near)[2:] if near else None
    seen = set()
    for p, q in sorted(points, key=lambda x: x[0]['gid']):
        if (p['typos'], q.wkb) in seen: lost['mark drawn twice'] += 1; continue
        seen.add((p['typos'], q.wkb)); at = beside(q)
        if at is None: lost['mark beside no street'] += 1; continue
        if lines[at[0]].distance(q) < MIDDLE: lost['mark on the middle of a street'] += 1; continue
        found[at[:2]][MARKS[p['typos']]].append(round(at[2]))
    for p, g in sorted(lengths, key=lambda x: x[0]['gid']):
        for part in getattr(g, 'geoms', [g]):
            runs = []
            for k in range(max(1, round(part.length))):
                d = (k + .5) * part.length / max(1, round(part.length)); q, a, b = part.interpolate(d), part.interpolate(max(0, d - 1)), part.interpolate(min(part.length, d + 1))
                at = beside(q, (b.x - a.x, b.y - a.y))
                if at is None: lost['metres of a marked length beside no street'] += 1
                elif runs and runs[-1][0] == at[:2]: runs[-1][1].append(at[2])
                else: runs.append((at[:2], [at[2]]))
            for on, ds in runs:
                if max(ds) - min(ds) >= SHORTEST: found[on][MARKS[p['perigrafi']]].append((round(min(ds)), round(max(ds))))
    return found, lost

def parked(sides, names, lines):
    """{(number of the stretch, 'left' or 'right'): (vehicles on the sidewalk, number of the source's line)}, and what has no place. sides: the lines of the count, one for each side of a block."""
    zones = defaultdict(lambda: [0, 0, 0])
    for p, _ in sides:
        for k, column in enumerate(('par_odo', 'par_pezo', 'par_dipl')): zones[p['park_zon']][k] += p[column] or 0
    if {z: tuple(n) for z, n in zones.items()} != ZONES: raise SystemExit(f'the count of illegal parking no longer agrees with table 25 of the plan: {dict(zones)}')
    tree, best, lost = STRtree(lines), {}, Counter()
    for p, g in sorted(sides, key=lambda x: x[0]['gid']):
        if not p['par_pezo']: continue
        on, steps = Counter(), max(4, round(g.length))
        for k in range(steps):
            q = g.interpolate((k + .5) / steps, normalized=True)
            near = min(((lines[i].distance(q), int(i)) for i in tree.query(q.buffer(FACES)) if names[i] == p['name_gr'].strip()), default=None)
            if near is None or near[0] > FACES: continue
            i = near[1]; d = lines[i].project(q); a, b = lines[i].interpolate(max(0, d - 1)), lines[i].interpolate(min(lines[i].length, d + 1))
            c, e = g.interpolate(max(0, g.length * (k + .5) / steps - 1)), g.interpolate(min(g.length, g.length * (k + .5) / steps + 1))
            left = (b.x - a.x) * (q.y - a.y) - (b.y - a.y) * (q.x - a.x) > 0; along = (b.x - a.x) * (e.x - c.x) + (b.y - a.y) * (e.y - c.y) > 0
            on[(i, 'left' if left else 'right'), left == along] += g.length / steps      # stretches can be drawn in opposite directions, so the block's own line says which side is the same
        if not on: lost['vehicles on a sidewalk beside no street of that name'] += p['par_pezo']; continue
        most = on.most_common(1)[0][0]
        for (at, way), m in on.items():
            if way == most[1] and (at == most[0] or m >= ALONG_SIDE) and m > best.get(at, (0,))[0]: best[at] = (m, p['par_pezo'], p['gid'])
    kept = {gid for _, _, gid in best.values()}; lost['vehicles on a sidewalk that another side of a block hides'] += sum(p['par_pezo'] or 0 for p, _ in sides if p['gid'] not in kept) - sum(lost.values())
    return {at: v[1:] for at, v in best.items()}, +lost

def written(kinds):
    """The marks of one side as the column has them, or None. Lengths of one kind that touch are one, because the source draws some there and back again."""
    out = []
    for kind in MARKS.values():
        if not (at := sorted(kinds.get(kind, []))): continue
        if isinstance(at[0], tuple):
            joined = [at[0]]
            for a, b in at[1:]:
                if a <= joined[-1][1] + 1: joined[-1] = (joined[-1][0], max(b, joined[-1][1]))
                else: joined.append((a, b))
            at = [f'{a}-{b}' for a, b in joined]
        out.append(f"{kind}:{'|'.join(map(str, at))}")
    return ';'.join(out) or None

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
    marked = layer(OBSTACLES); missing = [g for p, g in marked if p['perigrafi'] == 'Χωρίς πεζοδρόμιο']
    features, lines, main_street, left_out, seen = [], [], [], Counter(), set()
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
        lines.append(line); main_street.append(surveyed); features.append(ml.feature(dict(
            id=f"cha-{p['gid']}", settlement='chania', street_name=None if name in NAMELESS else name, road_class=KIND.get(p['classific']), length_m=round(line.length, 1),
            left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1), survey_date=DATE if surveyed else None, survey_pedestrian_street=True if pedestrian else None, survey_road_width_m=road,
            survey_sidewalk_left_min_m=walks[0], survey_sidewalk_left_max_m=walks[1], survey_sidewalk_right_min_m=walks[2], survey_sidewalk_right_max_m=walks[3], side_check=check, survey_marks_left=None, survey_marks_right=None,
            survey_parked_on_sidewalk_left=None, survey_parked_on_sidewalk_right=None, survey_parked_block_left=None, survey_parked_block_right=None,
            clear_passage_m=None, city_plan_street_width_m=plan,
            **dict(zip(('plan_state', 'plan_readings', 'today_basis', 'today_street_width_min_m', 'today_street_width_max_m', 'plan_gap_min_m', 'plan_gap_max_m'), state)),
            best_evidence='survey' if known else 'unknown', confidence=None if not known else 'low' if unsure else 'medium'), line))
    found, lost = marks(layer(POINTS), marked, main_street, lines); left_out += lost; said = Counter()
    for (i, d), kinds in found.items():
        row = features[i]['properties']
        if row['survey_pedestrian_street']: left_out['marks on a pedestrian street'] += sum(map(len, kinds.values())); continue
        nothing = row[f'survey_sidewalk_{d}_max_m'] == 0
        if nothing: left_out['marks where there is no sidewalk'] += sum(len(v) for k, v in kinds.items() if k != 'missing'); continue
        row[f'survey_marks_{d}'] = written(kinds)
        for k in row[f'survey_marks_{d}'].split(';'):
            kind, at = k.split(':'); at = [[int(m) for m in x.split('-')] for x in at.split('|')]; said[kind] += sum(x[-1] - x[0] for x in at) or len(at)
    stood, lost = parked(layer(PARKED), [f['properties']['street_name'] for f in features], lines); left_out += lost
    for (i, d), (n, block) in stood.items(): features[i]['properties'].update({f'survey_parked_on_sidewalk_{d}': n, f'survey_parked_block_{d}': block})
    for row in (f['properties'] for f in features):
        if any(row[f'survey_{k}_{d}'] for k in ('marks', 'parked_on_sidewalk') for d in ('left', 'right')): row['survey_date'] = DATE      # a mark of the same inventory, matched to a side street
    ml.write(data, 'chania', features)
    drawn = layer(RAMPS); access, across = ramps(drawn, features, lines), crossings(layer(CROSSINGS), [g for _, g in drawn], features, lines)
    for name, found in (('access', access), ('crossings', across)):
        with open(f'{data}/chania-{name}.geojson', 'w', encoding='utf8') as f:
            f.write('{"type":"FeatureCollection","features":[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in found) + '\n]}\n')
    rows = [f['properties'] for f in features]; km = lambda test: round(sum(r['length_m'] for r in rows if test(r)) / 1000, 1)
    print(len(rows), 'stretches,', km(lambda r: 1), 'km; road width', km(lambda r: r['survey_road_width_m']), 'km; both sidewalks',
          km(lambda r: None not in (r['survey_sidewalk_left_min_m'], r['survey_sidewalk_right_min_m'])), 'km; planned width', km(lambda r: r['city_plan_street_width_m']), 'km')
    for why, n in left_out.most_common(): print(f'{n:5} {why}')
    print(Counter(r['plan_state'] for r in rows), Counter(r['confidence'] for r in rows), Counter(r['side_check'] for r in rows))
    print('marks, places or metres:', dict(said), 'on', sum(bool(r['survey_marks_left'] or r['survey_marks_right']) for r in rows), 'stretches')
    print(sum(dict(set((b, n) for n, b in stood.values())).values()), 'vehicles on sidewalks, of', len({b for _, b in stood.values()}), 'sides of blocks on', len({i for i, _ in stood}), 'stretches')
    print(len(access), 'ramps', Counter(f['properties']['rating'] for f in access), 'streets each', Counter(len(f['properties']['stretches']) for f in access))
    print(len(across), 'crossings, ramps at', Counter(f['properties']['ramps'] for f in across), 'streets each', Counter(len(f['properties']['stretches']) for f in across))

if __name__ == '__main__': main(*sys.argv[1:3])
