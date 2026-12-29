"""Build Lykovrysi-Pefki from map Χ.4 of its mobility plan, "geometric characteristics of the streets", two CAD sheets of November 2022.

The sheets draw one cross-section per block: a line across the street, with the width of the road in metres written on its middle and a
letter for the class of the sidewalk on each arm. The legend says Α is 0 to 0.80 m, Β 0.80 to 1.50 m, Γ over 1.50 m, and a ringed Α is no
sidewalk. All of it is text and lines, so nothing is read from a picture.

Usage : python scripts/build_lykovrysi_pefki.py <cache_dir> <data_dir>
        <cache_dir> keeps the two sheets and the OpenStreetMap streets, so that a second run downloads nothing.
Output: lykovrysi-pefki.csv and .geojson. Prints how well the sheets fit the streets and how much was read.

symbols(page)              the cross-sections of a sheet, in points of the page: (middle, end of the road on one side, its width, class on that side, class on the other),
                           and the hatching of the pedestrian streets
join(first, second)        how far the second sheet lies from the first, from the cross-sections that both show
place(middles, across, streets)   the matrix that lays the sheets on the streets. They carry no coordinates, only their scale and north
ease(points, across, streets)     the drawing is up to 9 m off in places: shift each part of it by what the cross-sections around it say
blocks(stretches)          the stretches between two junctions, put together again
"""
import math, os, sys, urllib.request
from collections import Counter, defaultdict
import numpy as np, pymupdf
from scipy.ndimage import gaussian_filter
from scipy.signal import fftconvolve
from scipy.spatial import cKDTree
from shapely.geometry import Point
from shapely.ops import unary_union
from shapely.strtree import STRtree
import build_picture_towns, map_layer

TOWN, BOX = 'lykovrysi-pefki', (23.765, 38.045, 23.82, 38.095)
SHEETS = [f'https://likovrisipefki.gr/images/sbak/A%20PHASE/CH4.%20GEOMETRIKA%20CHARAKTERISTIKA%20ODON_{n}.pdf' for n in (1, 2)]
LAYERS, FOOT = {'Dist_Pez', 'Dist _ Pezo _ Odo'}, 'J_pezodromoi_ΥΦΙΣΤΑΜΕΝΟΙ 2021'      # the cross-sections, and the hatching of pedestrian streets
BLUE = 255                                     # the colour of the cross-sections' text; the green one is the width of an island
SCALE = 2500 * .0254 / 72                      # metres in one point of the page, 1:2,500
CLASS = {'Α': '<0.8', 'Β': '0.8-1.5', 'Γ': '>1.5'}
SPREAD = 150                                   # metres around a place whose cross-sections say how far the drawing is off there
NEAR, TURN, REACH = 6.0, 25, 100               # metres from a cross-section to its street; degrees off square; metres along the block it stands for

# stretches whose nearest cross-section stands round a bend on another street, or at a place that can't be told apart, looked at by eye: what is left blank there
WIDTH, LEFT, RIGHT = 0, 1, 2
MISREAD = {'96087391-2': (WIDTH, LEFT, RIGHT), '188257787-3': (WIDTH, LEFT, RIGHT), '361402635-0': (WIDTH, LEFT, RIGHT), '753572826-0': (WIDTH, LEFT, RIGHT),
           '753572826-1': (WIDTH, LEFT, RIGHT), '1066399176-0': (WIDTH, LEFT, RIGHT), '188257804-0': (WIDTH, RIGHT), '188257805-1': (WIDTH, LEFT),
           '83505428-4': (WIDTH, LEFT), '232067942-1': (WIDTH, RIGHT), '163614696-1': (LEFT,)}

def sheet(url, folder):
    os.makedirs(folder, exist_ok=True)
    f = f"{folder}/{url.rsplit('_', 1)[1]}"
    if not os.path.exists(f):
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'street-width-extractor/1'}), timeout=300) as r, open(f + '.part', 'wb') as o: o.write(r.read())
        os.replace(f + '.part', f)
    return pymupdf.open(f)[0]

def symbols(page):
    turn = page.rotation_matrix
    at = lambda x, y: np.array(tuple(pymupdf.Point(x, y) * turn))
    lines, rings, texts, foot = [], [], [], []
    for g in page.get_drawings():
        layer = (g.get('layer') or '').split('|')[-1]; r = g['rect']
        if layer == FOOT and g['type'] == 's': foot.append(at((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
        if layer not in LAYERS or g['type'] != 's': continue
        for i in g['items']:
            if i[0] == 'l' and abs(i[1] - i[2]) > 2: lines.append((at(*i[1]), at(*i[2])))
        if any(i[0] == 'c' for i in g['items']) and r.width > 8: rings.append(at((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
    for b in page.get_text('dict')['blocks']:
        for s in (s for l in b.get('lines', []) for s in l['spans']):
            t = s['text'].strip().translate(str.maketrans('AB', 'ΑΒ')); x0, y0, x1, y1 = s['bbox']
            if s['color'] == BLUE and t: texts.append((t, at((x0 + x1) / 2, (y0 + y1) / 2)))
    middles = cKDTree([(a + b) / 2 for a, b in lines]); ringed = cKDTree(rings); numbers, letters = {}, {}
    for t, p in texts:
        off, i = middles.query(p)
        if off > 8.5: continue
        if t in CLASS:
            c = CLASS[t] if ringed.query(p)[0] > 4 else 'none' if t == 'Α' else None
            letters[i] = c if letters.get(i, c) == c else None
        elif t[0].isdigit(): numbers.setdefault(i, set()).add(float(t.replace(',', '.')))
    out = []
    for i, v in numbers.items():
        if len(v) > 1: continue
        (a, b), arms = lines[i], []
        for e, other in ((a, b), (b, a)):
            u = (e - other) / np.hypot(*(e - other))
            # the arm goes on in the same direction; it starts at the road's line, or a little before its end
            arm = []
            for k in middles.query_ball_point(e, 14):
                run = [(q - e) @ u for q in lines[k]]; aside = [abs((q - e) @ [-u[1], u[0]]) for q in lines[k]]
                if k not in numbers and max(aside) < 1.5 and -12 < min(run) < 1.5 and max(run) > 1 and sum(run) > -9: arm.append(k)
            found = {letters[k] for k in arm if k in letters}
            arms.append(found.pop() if len(found) == 1 else None)
        out.append(((a + b) / 2, a, v.pop(), *arms))
    return out, np.array(foot)

def join(first, second):
    """The shift that brings most cross-sections with the same width and classes together."""
    shifts = np.array([a[0] - b[0] for a in first for b in second if a[2:] == b[2:]])
    votes = [len(v) for v in cKDTree(shifts).query_ball_point(shifts, .5)]
    if max(votes) < 50: raise SystemExit(f'only {max(votes)} cross-sections are on both sheets')
    return np.median(shifts[cKDTree(shifts).query_ball_point(shifts[int(np.argmax(votes))], .5)], axis=0), max(votes)

def place(middles, across, streets):
    """Try every position on the streets, then move, turn and scale the page a little until the cross-sections lie on the middle of their streets."""
    pts = np.array([l.interpolate(d).coords[0][:2] for l in streets for d in np.arange(0, l.length, 1.5)]); cell = 2.0
    low = pts.min(0) - 500; roads = np.zeros(((pts.max(0) + 500 - low) / cell).astype(int)[::-1], np.float32)
    q = ((pts - low) / cell).astype(int); roads[q[:, 1], q[:, 0]] = 1; roads = np.minimum(gaussian_filter(roads, 1.5) * 4, 1)
    flat = middles * [SCALE, -SCALE]; q = ((flat - flat.min(0)) / cell).astype(int)
    marks = np.zeros(q.max(0)[::-1] + 1, np.float32); marks[q[:, 1], q[:, 0]] = 1
    score = fftconvolve(roads, marks[::-1, ::-1], mode='valid'); y, x = np.unravel_index(score.argmax(), score.shape); best = score.max() / len(flat)
    score[max(0, y - 25):y + 25, max(0, x - 25):x + 25] = 0; second = score.max() / len(flat)
    if best < 1.5 * second: raise SystemExit(f'the sheet fits in two places: {best:.2f} and {second:.2f}')
    c = flat - flat.mean(0); M, t = np.eye(2), low + np.array([x, y]) * cell - flat.min(0) + flat.mean(0)
    u = across * [1, -1]; u = u / np.hypot(*u.T)[:, None]; tree = cKDTree(pts)
    for k in range(20):
        z = c @ M + t; off, j = tree.query(z); ok = off < (12 if k < 5 else 5); miss = ((pts[j] - z) * u).sum(1)      # only across the street: along it nothing says where the mark belongs
        J = np.column_stack([u, (u * c).sum(1) / 1000, (u * np.column_stack([-c[:, 1], c[:, 0]])).sum(1) / 1000])
        dx, dy, grow, spin = np.linalg.lstsq(J[ok], miss[ok], rcond=None)[0]
        M = M + np.array([[grow, spin], [-spin, grow]]) / 1000; t = t + [dx, dy]
    A = np.vstack([np.diag([SCALE, -SCALE]) @ M, t - flat.mean(0) @ M])
    return A, best, second

def ease(points, across, streets):
    """A function that gives the shift at any place. Each cross-section only says how far it is off along its own line, so its neighbours, on streets
    of other directions, are asked too. The nearer ones count for more, and a single one can't move anything by itself."""
    pts = np.array([l.interpolate(d).coords[0][:2] for l in streets for d in np.arange(0, l.length, 1)]); tree = cKDTree(pts)
    u = across / np.hypot(*across.T)[:, None]; shift = np.zeros_like(points)
    def at(places, miss, ok):
        out = np.zeros((len(places), 2))
        for i, p in enumerate(places):
            weight = ok * np.exp(-((points - p) ** 2).sum(1) / (2 * SPREAD ** 2)); U = u * weight[:, None]
            out[i] = np.linalg.solve(U.T @ u + np.eye(2), U.T @ miss)
        return out
    for k in range(8):
        off, j = tree.query(points + shift); ok = off < (12 if k < 3 else 6)
        miss = ((pts[j] - points) * u).sum(1); shift = at(points, miss, ok)
    return lambda places: at(places, miss, ok)

def blocks(lines):
    """For each stretch, its block and where its middle lies along it. A block goes on through a point where only two stretches meet."""
    key = lambda p: (round(p[0], 2), round(p[1], 2)); ends = defaultdict(list)
    for i, l in enumerate(lines):
        for e in (0, -1): ends[key(l.coords[e])].append((i, e))
    out = {}
    def walk(i, e):
        """The stretches met when leaving stretch i at its end e, each with the end it is left at."""
        while True:
            there = ends[key(lines[i].coords[e])]
            if len(there) != 2: return
            i, came = there[0] if there[0] != (i, e) else there[1]; e = -1 - came
            yield i, e
    for i in range(len(lines)):
        if i in out: continue
        chain = [i]
        for j, _ in walk(i, 0):
            if j == i: break
            chain.insert(0, j)
        else:
            for j, _ in walk(i, -1): chain.append(j)
        d = 0
        for j in chain: out[j] = (i, d + lines[j].length / 2); d += lines[j].length
    return out

def build(cache, data):
    folder = f'{cache}/{TOWN}'; S = build_picture_towns.streets(folder, BOX); lines = [s[4] for s in S]; tree = STRtree(lines)
    (one, hatch), (two, hatch2) = (symbols(sheet(url, folder)) for url in SHEETS)
    apart, both = join(one, two)
    two = [(p + apart, q + apart, *s) for p, q, *s in two]; seen = cKDTree([s[0] for s in one])
    found = one + [s for s in two if seen.query(s[0])[0] > 1]      # the rest of the second sheet is on the first one too
    mid, arm = (np.array([s[k] for s in found]) for k in (0, 1))
    A, best, second = place(mid, arm - mid, lines); flat = lambda p: np.column_stack([p, np.ones(len(p))]) @ A
    shift = ease(flat(mid), flat(arm) - flat(mid), lines); move = shift(flat(mid))
    off, before = ([lines[tree.nearest(Point(p))].distance(Point(p)) for p in q] for q in (flat(mid) + move, flat(mid)))
    print(f'{len(one)} and {len(two)} cross-sections, {both} on both sheets. Fit {best:.2f} (next best place {second:.2f}), turned {math.degrees(math.atan2(A[0, 1], A[0, 0])):.2f}°, '
          f'scale {np.hypot(*A[0]) / SCALE:.4f}, median {np.median(before):.1f} m from the middle of a street, '
          f'{np.median(off):.1f} m after shifts of up to {np.hypot(*move.T).max():.1f} m')
    sections, foot = [(p, q, *s[2:]) for p, q, s in zip(flat(mid) + move, flat(arm) + move, found)], flat(np.vstack([hatch, hatch2 + apart]))
    at, where = defaultdict(list), blocks(lines); used = Counter()
    for p, q, w, first, last in sections:
        u, best = (q - p) / np.hypot(*(q - p)), None
        for i in tree.query(Point(p).buffer(NEAR)):
            l = lines[i]; off = l.distance(Point(p))
            if off > NEAR or S[i][1]['highway'] in ('pedestrian', 'steps'): continue
            d = l.project(Point(p)); a, b = (np.array(l.interpolate(min(max(d + e, 0), l.length)).coords[0][:2]) for e in (-2, 2))
            v = (b - a) / np.hypot(*(b - a))
            if abs(u @ v) > math.sin(math.radians(TURN)): continue
            if best is None or off < best[0]: best = off, i, d, v[0] * u[1] - v[1] * u[0] > 0
        if best is None: used['no street under it'] += 1; continue
        _, i, d, first_is_left = best; used['placed'] += 1
        at[where[i][0]].append((lines[i].interpolate(d), i, w, *((first, last) if first_is_left else (last, first))))
    print(dict(used))
    foot = foot + shift(foot); chains = defaultdict(list)
    for i in sorted(where, key=lambda i: where[i][1]): chains[where[i][0]].append(i)
    hatch, rows, ways = cKDTree(foot), [], {}
    for i, (way, tags, edited, count, line) in enumerate(S):
        on_foot = tags['highway'] == 'pedestrian' and np.mean([hatch.query(line.interpolate(f, normalized=True).coords[0][:2])[0] < 3 for f in np.linspace(.1, .9, 7)]) > .7
        ways[i] = (None, None, None, bool(on_foot)); near = []
        for p, j, w, left, right in at[where[i][0]]:
            near.append((0 if i == j else abs(where[i][1] - where[j][1]), i != j, p.distance(line), w, left, right, i != j and turned(lines, chains[where[i][0]], i, j)))
        near = sorted((n for n in near if n[0] <= REACH), key=lambda n: n[:3])
        if near and tags['highway'] not in ('pedestrian', 'steps'):
            *_, w, left, right, back = near[0]
            ways[i] = (w, *((right, left) if back else (left, right)), bool(on_foot))
    area = unary_union([lines[i].buffer(build_picture_towns.CLOSE) for i, v in ways.items() if any(v)]).buffer(5 - build_picture_towns.CLOSE)
    for i, (way, _, _, count, _) in enumerate(S): ways[i] = tuple(None if k in MISREAD.get(f'{way}-{count}', ()) else v for k, v in enumerate(ways[i]))
    for i, (way, tags, edited, count, line) in enumerate(S):
        w, left, right, on_foot = ways[i]; known = any(ways[i])
        if not known and not area.contains(line): continue
        rows.append(map_layer.feature(dict(
            id=f'lyk-{way}-{count}', settlement=TOWN, osm_way=int(way), street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=map_layer.side(line, 1), right_side_is=map_layer.side(line, -1), survey_date='2022-11' if known else None, survey_pedestrian_street=on_foot or None,
            survey_road_width_m=w, survey_sidewalk_left_class_m=left, survey_sidewalk_right_class_m=right, clear_passage_m=None, osm_last_edit=edited,
            best_evidence='survey' if known else 'unknown', confidence='medium' if known else None), line))
    map_layer.write(data, TOWN, rows)
    km = lambda test: sum(r['properties']['length_m'] for r in rows if test(r['properties'])) / 1000
    print(f"{len(rows)} stretches, {km(lambda p: 1):.1f} km; road width {km(lambda p: p['survey_road_width_m']):.1f} km; on foot {km(lambda p: p['survey_pedestrian_street']):.1f} km")
    print({str(c): round(sum(km(lambda p: p[f'survey_sidewalk_{s}_class_m'] == c) for s in ('left', 'right')), 1) for c in ('none', *CLASS.values(), None)})

def turned(lines, chain, i, j):
    """Whether two stretches of a block are drawn in opposite directions, so that the left of one is the right of the other. `chain` is the block in order."""
    forward = {}
    for k, near in zip(chain, chain[1:] + chain[-2:-1]):
        meets = min(Point(lines[k].coords[-1]).distance(Point(lines[near].coords[e])) for e in (0, -1)) < .02      # its last point touches the one beside it
        forward[k] = meets == (k != chain[-1])
    return forward[i] != forward[j]

if __name__ == '__main__': build(*sys.argv[1:3])
