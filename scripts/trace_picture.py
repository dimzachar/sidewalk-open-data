"""Follow the coloured lines of a map that is a picture. Used by extract_study.py.

A pixel belongs to the legend colour it is clearly nearest to. The coloured areas are thinned to their middle line, followed from
junction to junction, and cut where the colour changes. Where something small and black is printed over a line (a dash, a letter) its
colour is taken from the nearest places where it shows. Nothing else is filled in.
"""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import LineString

NEAR = 70            # largest colour distance (RGB, 0-255) from the legend colour
HUE = .6             # smallest share of the legend colour's hue
ALONE = 12           # pixels: shorter lines that touch no other line are not streets
SHORTEST = 6         # pixels: shorter bits of colour are symbols, mixed edges or noise
DARK = 90            # pixels at most this bright count as printed on top
AROUND = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]

def sample_colour(rgb, x, y, half=6):
    """The colour in the middle of a legend sample, as the picture shows it. Thin lines come out mixed with what lies beside them,
    so the sample is a better guide to the lines on the map than the colour the author chose."""
    x, y = int(x), int(y)
    box = rgb[max(0, y - half):y + half + 1, max(0, x - half):x + half + 1].astype(float)
    ground = np.median(np.concatenate([box[:2].reshape(-1, 3), box[-2:].reshape(-1, 3)]), axis=0)
    far = np.sqrt(((box - ground) ** 2).sum(-1))
    return np.median(box[far.argmax(0), np.arange(box.shape[1])], axis=0)

def tints(colours, ground=(255, 255, 255)):
    """Pairs (pale, strong) where the pale colour is what the edge of a strong line looks like, so thin lines cannot be told apart."""
    g, out = np.array(ground, float), []
    for i, a in enumerate(np.asarray(colours, float)):
        for j, b in enumerate(np.asarray(colours, float)):
            u, v = a - g, b - g
            if i != j and (k := u @ v / (v @ v)) < .9 and np.linalg.norm(u - k * v) < 30: out.append((i, j))
    return out

def classify(rgb, colours):
    """Distance of every pixel to every legend colour, and whether it is clearly near one."""
    rgb, colours = rgb.astype(np.float32), np.asarray(colours, np.float32)
    d = np.stack([np.sqrt(((rgb - c) ** 2).sum(-1)) for c in colours])
    # black print, grey ground and pale areas can be near a dark or pale legend colour, but have too little of its hue
    hue, own = rgb - rgb.mean(-1, keepdims=True), colours - colours.mean(-1, keepdims=True)
    enough = np.stack([hue @ c > HUE * (c @ c) if c @ c > 600 else np.ones(rgb.shape[:2], bool) for c in own])
    near = np.where(enough, d, np.inf).min(0) < NEAR
    return np.where(enough, d, 2 * d), near

def thin(mask):
    """Middle lines, one pixel wide (Zhang and Suen, 1984)."""
    m = np.pad(mask, 1).astype(np.uint8)
    while True:
        before = m.sum()
        for step in (0, 1):
            p = [np.roll(m, (-a, -b), (0, 1)) for a, b in AROUND]
            n = sum(p); turns = sum((p[i] == 0) & (p[(i + 1) % 8] == 1) for i in range(8))
            a, b = ((p[0] * p[2] * p[4], p[2] * p[4] * p[6]), (p[0] * p[2] * p[6], p[0] * p[4] * p[6]))[step]
            m[(m == 1) & (n >= 2) & (n <= 6) & (turns == 1) & (a == 0) & (b == 0)] = 0
        if m.sum() == before: return m[1:-1, 1:-1].astype(bool)

def follow(skeleton):
    """Chains of (row, column) between ends and junctions."""
    on = {tuple(p) for p in np.argwhere(skeleton)}
    def near(p):
        straight = [q for a, b in AROUND[::2] if (q := (p[0] + a, p[1] + b)) in on]
        # a diagonal step counts only where no straight one leads to the same pixel
        return straight + [q for a, b in AROUND[1::2] if (q := (p[0] + a, p[1] + b)) in on and (p[0] + a, p[1]) not in on and (p[0], p[1] + b) not in on]
    links = {p: near(p) for p in on}
    done, chains = set(), []
    def walk(p, q):
        chain = [p, q]; done.add((p, q)); done.add((q, p))
        while len(links[q]) == 2 and q != chain[0]:
            nxt = next((r for r in links[q] if (q, r) not in done), None)
            if nxt is None: break
            done.add((q, nxt)); done.add((nxt, q)); chain.append(nxt); q = nxt
        chains.append(chain)
    for p in sorted(on, key=lambda p: len(links[p]) == 2):    # ends and junctions first, then closed loops
        for q in links[p]:
            if (p, q) not in done: walk(p, q)
    return chains

def runs(labels):
    """[(label, start, end)] with runs shorter than SHORTEST given to the longer neighbour."""
    r = []
    for i, l in enumerate(labels):
        if r and r[-1][0] == l: r[-1][2] = i + 1
        else: r.append([l, i, i + 1])
    while len(r) > 1:
        k = min(range(len(r)), key=lambda k: r[k][2] - r[k][1])
        if r[k][2] - r[k][1] >= SHORTEST: break
        j = max((j for j in (k - 1, k + 1) if 0 <= j < len(r)), key=lambda j: r[j][2] - r[j][1])
        r[k][0] = r[j][0]
        merged = []
        for x in r:
            if merged and merged[-1][0] == x[0]: merged[-1][2] = x[2]
            else: merged.append(x)
        r = merged
    return r

def smooth(p):
    """Take the pixel staircase out, which would make every line too long. The two ends stay where they are."""
    if len(p) < 5: return p[[0, -1]]
    s = ndimage.uniform_filter1d(p, 5, axis=0, mode='nearest'); s[0], s[-1] = p[0], p[-1]
    return np.array(LineString(s).simplify(.4).coords)

def trace(rgb, colours, skip=()):
    """[(number of the colour, points as (x, y) in pixels)]. skip: boxes (x0, y0, x1, y1) that are not map, such as the legend."""
    far, ink = classify(rgb, colours)
    for x0, y0, x1, y1 in skip: ink[max(0, int(y0)):int(y1) + 1, max(0, int(x0)):int(x1) + 1] = False
    dark = rgb.max(-1) < DARK
    printed = ndimage.maximum_filter(dark, 5)            # its edges are mixed with the line below, and look like a darker class
    ink |= dark & ndimage.maximum_filter(ink & ~printed, 9) & ndimage.maximum_filter(ink, 5)
    ink = ndimage.binary_closing(ink, np.ones((3, 3)))
    parts, n = ndimage.label(ink, np.ones((3, 3)))
    size = ndimage.sum_labels(ink, parts, range(n + 1))
    ink &= size[parts] >= 3 * SHORTEST
    out = []
    for c in follow(thin(ink)):
        c = np.array(c)
        if len(c) < 3: continue
        # the middle of a line has its purest colour, the edges are mixed with what lies beside it: ask along the middle only,
        # and under black print ask the nearest places where the line shows
        weight = (~printed[c[:, 0], c[:, 1]]).astype(np.float32)
        near = lambda v, w: ndimage.uniform_filter1d(v, w, axis=-1, mode='constant') * w
        seen, wide = near(weight, 7), near(weight, 25)
        d = far[:, c[:, 0], c[:, 1]] * weight
        say = np.where(seen >= 2, near(d, 7).argmin(0), np.where(wide >= 2, near(d, 25).argmin(0), -1))
        for k, a, b in runs(say):
            b = min(b, len(c) - 1)
            if b > a and k >= 0: out.append((int(k), smooth(c[a:b + 1, ::-1].astype(float) + .5)))
    # what still stands alone and short is not a street
    if not out: return out
    ends = cKDTree(np.concatenate([p[[0, -1]] for _, p in out]))
    joined = lambda p: all(len(ends.query_ball_point(q, 2)) > 1 for q in p[[0, -1]])
    alone = lambda p: all(len(ends.query_ball_point(q, 2)) < 2 for q in p[[0, -1]])
    return [(k, p) for k, p in out if LineString(p).length >= (ALONE if alone(p) else SHORTEST) or joined(p)]
