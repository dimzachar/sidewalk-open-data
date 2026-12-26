"""Read sidewalk classes for each side of a street out of a map that is a picture on top of OpenStreetMap. Used by build_picture_towns.py.

trace_picture.py follows lines, which fails where the lines of the two sidewalks run together. This goes the other way: the ground of
such a map is OpenStreetMap itself, so the picture can be laid on today's streets to within a few metres. Then the place of each
sidewalk is known beforehand, and only its colour has to be read there.

align(rgb, colours, skip, streets, start, block, reach)   place the picture: (matrix, median misfit in metres, blocks used)
sides(rgb, colours, matrix, line, window, ...)            {1: left, -1: right} of a street, each a list with one reading per place tried
settle(readings)                                          the class most readings give, or None when they are too few or differ
"""
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.signal import fftconvolve
from shapely.geometry import LineString
import trace_picture

EVERY = 3.0                      # metres between readings along a street
HALF = 4.0                       # half the usual distance between the two lines of a street: blurred this much, they peak in the middle
CLEAR = 4.0                      # how far a block's best position must stand out, in standard deviations
COVER, AGREE, FEWEST = .5, .7, 3 # share of the places that must show a colour, share of those that must agree, and readings needed

def pixels(xy, A): return (np.asarray(xy) - A[2]) @ np.linalg.inv(A[:2]) * [1, -1]

def align(rgb, colours, skip, streets, start, block, reach, rounds=5, light=251, half=HALF):
    """Shift each block of the picture until its roads lie on the streets, then fit one matrix through all blocks. Blocks that disagree are left out.
    light: how bright a pixel must be to count as a road without a line. Lower for a picture whose street map is dimmed.
    half: half the distance between the two lines of a street, in metres. Too small, and a block can settle on one of the lines."""
    H, W = rgb.shape[:2]
    road = ((rgb.min(-1) >= light) | trace_picture.classify(rgb, colours)[1]).astype(np.float32)
    for x0, y0, x1, y1 in skip: road[y0:y1, x0:x1] = 0
    road -= ndimage.uniform_filter(road, 61)
    A = np.array(start, float)
    for _ in range(rounds):
        drawn = Image.new('L', (W, H)); pen = ImageDraw.Draw(drawn)
        for s in streets: pen.line([tuple(p) for p in pixels(s, A)], fill=1)
        drawn = np.array(drawn, np.float32); src, dst = [], []
        for y in range(0, H - block + 1, block // 2):
            for x in range(0, W - block + 1, block // 2):
                t = drawn[y:y + block, x:x + block]; y0, x0 = max(0, y - reach), max(0, x - reach)
                r = road[y0:y + block + reach, x0:x + block + reach]
                if t.sum() < block or min(r.shape) < block + reach: continue
                c = ndimage.gaussian_filter(fftconvolve(r, t[::-1, ::-1], mode='valid'), max(.7, half / np.linalg.norm(A[0])))
                j, i = np.unravel_index(c.argmax(), c.shape)
                if not c.max() - np.median(c) > CLEAR * c.std(): continue
                middle = np.array([x + block / 2, y + block / 2])
                src.append((middle + [i + peak(c[j], i) + x0 - x, j + peak(c[:, i], j) + y0 - y]) * [1, -1]); dst.append(middle * [1, -1] @ A[:2] + A[2])
        if len(src) < 8: raise SystemExit(f'only {len(src)} blocks of the picture fit the streets')
        src, dst = np.array(src), np.array(dst); ok = np.ones(len(src), bool)
        for _ in range(8):
            A = np.linalg.lstsq(np.column_stack([src[ok], np.ones(ok.sum())]), dst[ok], rcond=None)[0]
            off = np.hypot(*(src @ A[:2] + A[2] - dst).T); ok = off < max(2.5 * np.median(off[ok]), 1)
    return A, float(np.median(off[ok])), int(ok.sum()), len(src)

def peak(v, i):
    """Where between the pixels the top of a curve lies."""
    if not 0 < i < len(v) - 1: return 0
    a, b, c = v[i - 1:i + 2]
    return .5 * (a - c) / (a - 2 * b + c)

def sides(rgb, colours, A, line, window, faint=None, blocked=None, end=8.0):
    """At each place, the colour that most of the window beside the street shows, as its number, or None. `end` metres near a junction are left out.
    faint: (number, window) of a colour drawn so thin that the wide lines of the other side can cover it. It counts only where no other colour shows.
    blocked: a function that says whether something, such as the other carriageway, lies on the way from a point to the edge of the window."""
    end = min(end, line.length / 4)
    at = np.linspace(end, line.length - end, max(1, round((line.length - 2 * end) / EVERY)) + 1)
    p, a, b = (np.array([line.interpolate(min(max(d + e, 0), line.length)).coords[0][:2] for d in at]) for e in (0, -2, 2))
    u = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]; n = np.column_stack([-u[:, 1], u[:, 0]])
    out, offs = {}, np.arange(0, max(w[1] for w in (window, faint[1] if faint else window)) + .01, .5)
    for s in (1, -1):
        xy = p[:, None] + s * n[:, None] * offs[None, :, None]
        q = pixels(xy.reshape(-1, 2), A) - .5
        c = np.stack([ndimage.map_coordinates(rgb[..., k].astype(np.float32), q[:, ::-1].T, order=1, cval=255) for k in range(3)], -1).reshape(len(at), len(offs), 3)
        d, ink = trace_picture.classify(c, colours); k = d.argmin(0)
        within = lambda w: (offs >= w[0]) & (offs <= w[1])
        strong = ink & within(window) & (k != faint[0] if faint else True)
        out[s] = [Counter(r[m].tolist()).most_common(1)[0][0] if m.sum() >= 2 else None for r, m in zip(k, strong)]
        if faint:
            weak = (ink & within(faint[1]) & (k == faint[0])).sum(1) >= 3
            out[s] = [r if r is not None else faint[0] if w else None for r, w in zip(out[s], weak)]
        if blocked: out[s] = [None if blocked(LineString([a, a + s * v * (window[1] + 4)])) else r for a, v, r in zip(p, n, out[s])]
    return out

def settle(readings):
    seen = Counter(r for r in readings if r is not None); n = sum(seen.values())
    if n < max(FEWEST, COVER * len(readings)): return None
    k, m = seen.most_common(1)[0]
    return k if m >= AGREE * n else None
