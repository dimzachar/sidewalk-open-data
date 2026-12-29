"""Read the sidewalk class of both sides of each street out of a map that is a picture, where the two lines of a street are only one or two
pixels wide and run together. Used by build_chalandri.py.

compare() in read_sides.py draws one pair of classes on all streets at once. Here every street is drawn by itself, with the streets around it in the
colours found for them so far, and the distance between its two lines is found too, because it differs from street to street. The nearest
drawing is kept, and a side only where every other class there fits clearly worse.

fit(rgb, A, lines, paint, wide, both)       for each street {pair: misfit}, or None. Several rounds, because each one knows the neighbours better
settle(line, misfits, usual)                (left, right) of one street, with None for a side that is not clear
draw(rgb, A, lines, answers, paint, wide)   the map as it would be with these answers, for a test with known answers
"""
import itertools, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.strtree import STRtree
import read_sides

FINE, SOFT = 4, .55                     # drawn this many times larger, and how far the colours then run, in pixels
APART = (0, 3.5, 5, 7, 9.5)             # metres from the middle of the street to each line. 0 is one line for both sides
SHIFT = (-4.5, -3, -1.5, 0, 1.5, 3, 4.5)           # metres that the picture may lie off beside a street
REACH, NEAR = 12, 45                    # metres around a street that are compared, and within which its neighbours are drawn
TO_YCC = np.array([[.299, .587, .114], [-.169, -.331, .5], [.5, -.419, -.081]], np.float32)
WEIGHT = np.array([.5, 1.5, 1.5], np.float32)      # brightness counts less than colour, because names are printed over the lines
FOUND, WORST, MARGIN = .7, 3, .15       # a street has lines when they explain this much of its colour; it stays blank over this many times the usual misfit; least margin
PROOF = 35                              # the margin times the metres of street. Set on a test copy of the map with known answers

def colours(rgb):
    """The picture as brightness and colour, with the colour spread as JPEG stores it."""
    y = rgb.astype(np.float32) @ TO_YCC.T
    for k in (1, 2): y[..., k] = ndimage.uniform_filter(y[..., k], 3, mode='nearest')
    return y

def smaller(im, size): return ndimage.gaussian_filter(np.array(im.resize(size, Image.BOX), np.float32), (SOFT, SOFT, 0))

def strokes(line, pair, apart, shift, A, both):
    """What is drawn for a street: [(class, points in pixels)]."""
    if not apart or pair[0] in both: wanted = [(pair[0], shift)]
    else: wanted = [(c, s * apart + shift) for s, c in zip((1, -1), pair) if c is not None]
    out = []
    for c, off in wanted:
        beside = line.offset_curve(off) if off else line
        out += [(c, read_sides.pixels(np.array(g.coords)[:, :2], A)) for g in getattr(beside, 'geoms', [beside]) if not g.is_empty]
    return out

class Map:
    def __init__(self, rgb, A, lines, paint, wide, both, answers, before):
        self.A, self.lines, self.paint, self.wide, self.both, self.answers, self.before = A, lines, paint, wide, both, answers, before
        self.ground, self.real, self.tree = read_sides.bare(rgb), colours(rgb), STRtree(lines); names = [c for c in paint if c not in both]
        self.pairs = [p for p in itertools.product([None, *names], repeat=2) if any(p)] + [(c, c) for c in both]

    def put(self, pen, found, corner):
        for c, q in found: pen.line([tuple(v) for v in (q - corner) * FINE], fill=tuple(self.paint[c]), width=self.wide[c])

    def misfits(self, i):
        """{pair: (misfit, metres apart, shift)} of a street, and its misfit without any line."""
        line, (H, W) = self.lines[i], self.real.shape[:2]; r, c = read_sides.around(line, self.A, (H, W), REACH)
        if len(r) < 4: return None
        x0, y0, x1, y1 = max(0, c.min() - 2), max(0, r.min() - 2), min(W, c.max() + 3), min(H, r.max() + 3); size = (int(x1 - x0), int(y1 - y0))
        base = Image.fromarray(self.ground[y0:y1, x0:x1]).resize((size[0] * FINE, size[1] * FINE), Image.NEAREST); pen = ImageDraw.Draw(base)
        for j in self.tree.query(line.buffer(NEAR), 'intersects'):
            if j != i and self.answers[j]: self.put(pen, strokes(self.lines[j], *self.answers[j], self.A, self.both), [x0, y0])
        real = self.real[r, c]; off = lambda im: float((((colours(smaller(im, size))[r - y0, c - x0] - real) * WEIGHT) ** 2).sum(-1).mean())
        def one(pair, apart, shift):
            im = base.copy(); self.put(ImageDraw.Draw(im), strokes(line, pair, apart, shift, self.A, self.both), [x0, y0]); return off(im), apart, shift
        def places(p):
            all_ = APART[:1] if p[0] in self.both else APART if p[0] == p[1] else APART[1:]
            if not self.before or not self.before[i]: return itertools.product(all_, SHIFT)
            _, a, s = self.before[i][1][p]; close = lambda values, v: values[max(0, values.index(v) - 1):values.index(v) + 2]      # only around where it lay in the round before
            return itertools.product(close(all_, a), close(SHIFT, s))
        return off(base), {p: min(one(p, a, s) for a, s in places(p)) for p in self.pairs}

def part(work):
    m = Map(*work[:-1]); return [(i, m.misfits(i)) for i in work[-1]]

def best(found):
    """The nearest drawing of a street, as (pair, metres apart, shift), or None when it hardly explains more than no line at all."""
    bare, by = found; p = min(by, key=lambda k: by[k][0])
    return (p, *by[p][1:]) if by[p][0] < .8 * bare else None

def fit(rgb, A, lines, paint, wide, both=(), rounds=(True, False, True, False), say=lambda *_: None):
    """rounds: whether each round tries every place of the lines again, or only those around the last one."""
    answers, found = [None] * len(lines), None; some = (os.cpu_count() or 1) * 8
    with ProcessPoolExecutor() as pool:
        for n, every in enumerate(rounds):
            before, found = None if every else found, [None] * len(lines)
            for done in pool.map(part, [(rgb, A, lines, paint, wide, both, answers, before, range(k, len(lines), some)) for k in range(some)]):
                for i, f in done: found[i] = f
            new = [f and best(f) for f in found]; say(n + 1, sum((a and a[0]) != (b and b[0]) for a, b in zip(answers, new))); answers = new
    return found, answers

def usual(found, answers): return float(np.median([min(m for m, *_ in f[1].values()) for f, a in zip(found, answers) if a]))

def settle(line, found, usual, both=(), proof=PROOF):
    if not found: return None, None
    bare, by = found; p = min(by, key=lambda k: by[k][0]); least = by[p][0]
    if least >= FOUND * bare or least > WORST * usual: return None, None
    def clear(others):
        margin = (min(others) - least) / usual; return margin >= MARGIN and margin * max(line.length - 8, 3) >= proof
    if p[0] in both: return p if clear(m for k, (m, *_) in by.items() if k != p) else (None, None)
    return tuple(p[s] if p[s] and clear(m for k, (m, *_) in by.items() if k[s] not in (p[s], None)) else None for s in (0, 1))

def draw(rgb, A, lines, answers, paint, wide, both=(), order=None):
    ground = read_sides.bare(rgb); H, W = ground.shape[:2]; im = Image.fromarray(ground).resize((W * FINE, H * FINE), Image.NEAREST); pen = ImageDraw.Draw(im)
    for i in order or range(len(lines)):
        for c, q in strokes(lines[i], *answers[i], A, both) if answers[i] else (): pen.line([tuple(v) for v in q * FINE], fill=tuple(paint[c]), width=wide[c])
    return smaller(im, (W, H)).clip(0, 255).astype(np.uint8)
