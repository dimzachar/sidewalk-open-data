"""Read sidewalk classes for each side of a street out of a map that is a picture on top of OpenStreetMap. Used by build_picture_towns.py.

trace_picture.py follows lines, which fails where the lines of the two sidewalks run together. This goes the other way: the ground of
such a map is OpenStreetMap itself, so the picture can be laid on today's streets to within a few metres. Then the place of each
sidewalk is known beforehand, and only its colour has to be read there.

align(rgb, colours, skip, streets, start, block, reach)   place the picture: (matrix, median misfit in metres, blocks used)
sides(rgb, colours, matrix, line, window, ...)            {1: left, -1: right} of a street, each a list with one reading per place tried
middle(rgb, colours, matrix, line, within)                the same for a map with one line along the middle of a street: a single list
pair(rgb, colours, matrix, line, ...)                   for a map drawn so large that the two lines of a street stand apart: reads the outer two
lined(rgb, colours, matrix, line)                         whether a street has coloured lines at all, also where their colours mix
compare(rgb, classes, matrix, lines, ...)                 for lines so close together that their colours mix: draws every possible answer and keeps the nearest
single(rgb, colours, matrix, lines, ...)                  the same way for a map with one line along the middle of a street, too thin to show its own colour
settle(readings)                                          the class most readings give, or None when they are too few or differ
"""
import io, itertools
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.signal import fftconvolve
from shapely.geometry import LineString
from shapely.ops import substring
from shapely.strtree import STRtree
import trace_picture

EVERY = 3.0                      # metres between readings along a street
HALF = 4.0                       # half the usual distance between the two lines of a street: blurred this much, they peak in the middle
CLEAR = 4.0                      # how far a block's best position must stand out, in standard deviations
COVER, AGREE, FEWEST = .5, .7, 3 # share of the places that must show a colour, share of those that must agree, and readings needed

def pixels(xy, A): return (np.asarray(xy) - A[2]) @ np.linalg.inv(A[:2]) * [1, -1]

def align(rgb, colours, skip, streets, start, block, reach, rounds=5, half=HALF, ground=True, light=251):
    """Shift each block of the picture until its roads lie on the streets, then fit one matrix through all blocks. Blocks that disagree are left out.
    half: half the distance between the two lines of a street, in metres. Too small, and a block can settle on one of the lines.
    ground: whether the white streets under the lines help to place it. False for a map on an aerial photo, where white is roofs.
    light: how bright a pixel must be to count as such a street. Lower for a picture whose street map is dimmed."""
    H, W = rgb.shape[:2]
    road = trace_picture.classify(rgb, colours)[1]
    if ground: road = road | (rgb.min(-1) >= light)
    road = road.astype(np.float32)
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

def places(line, end):
    """Points every few metres along a street, with the direction across it. `end` metres near a junction are left out."""
    end = min(end, line.length / 4)
    at = np.linspace(end, line.length - end, max(1, round((line.length - 2 * end) / EVERY)) + 1)
    p, a, b = (np.array([line.interpolate(min(max(d + e, 0), line.length)).coords[0][:2] for d in at]) for e in (0, -2, 2))
    u = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]
    return p, np.column_stack([-u[:, 1], u[:, 0]])

def look(rgb, A, xy):
    """The colours of the picture at points in metres, white outside it."""
    q = pixels(xy.reshape(-1, 2), A) - .5; (H, W), lo, hi = rgb.shape[:2], np.floor(q.min(0)).astype(int) - 2, np.ceil(q.max(0)).astype(int) + 3
    part = np.full((*(hi - lo)[::-1], 3), 255, np.float32); (x0, y0), (x1, y1) = np.clip(lo, 0, [W, H]), np.clip(hi, 0, [W, H])
    part[y0 - lo[1]:y1 - lo[1], x0 - lo[0]:x1 - lo[0]] = rgb[y0:y1, x0:x1]
    return np.stack([ndimage.map_coordinates(part[..., k], (q - lo)[:, ::-1].T, order=1, cval=255) for k in range(3)], -1).reshape(*xy.shape[:-1], 3)

def common(numbers, fewest=2):
    return Counter(numbers.tolist()).most_common(1)[0][0] if len(numbers) >= fewest else None

def sides(rgb, colours, A, line, window, faint=None, blocked=None, end=8.0):
    """At each place, the colour that most of the window beside the street shows, as its number, or None. `end` metres near a junction are left out.
    faint: (number, window) of a colour drawn so thin that the wide lines of the other side can cover it. It counts only where no other colour shows.
    blocked: a function that says whether something, such as the other carriageway, lies on the way from a point to the edge of the window."""
    p, n = places(line, end)
    out, offs = {}, np.arange(0, max(w[1] for w in (window, faint[1] if faint else window)) + .01, .5)
    for s in (1, -1):
        xy = p[:, None] + s * n[:, None] * offs[None, :, None]
        c = look(rgb, A, xy)
        d, ink = trace_picture.classify(c, colours); k = d.argmin(0)
        within = lambda w: (offs >= w[0]) & (offs <= w[1])
        strong = ink & within(window) & (k != faint[0] if faint else True)
        out[s] = [common(r[m]) for r, m in zip(k, strong)]
        if faint:
            weak = (ink & within(faint[1]) & (k == faint[0])).sum(1) >= 3
            out[s] = [r if r is not None else faint[0] if w else None for r, w in zip(out[s], weak)]
        if blocked: out[s] = [None if blocked(LineString([a, a + s * v * (window[1] + 4)])) else r for a, v, r in zip(p, n, out[s])]
    return out

def middle(rgb, colours, A, line, within, end=8.0, share=.5):
    """At each place, the colour that most of the strip `within` metres of the middle shows, as its number, or None. It must fill `share` of the strip."""
    p, n = places(line, end); offs = np.arange(-within, within + .01, min(.5, within / 4))
    d, ink = trace_picture.classify(look(rgb, A, p[:, None] + n[:, None] * offs[None, :, None]), colours); k = d.argmin(0)
    return [common(r[m], len(offs) * share) for r, m in zip(k, ink)]

def pair(rgb, colours, A, line, gap, slack=.5, step=.25, end=8.0, share=.6):
    """The colours of the two lines of a street, {1: left, -1: right}, each a class or None. For a large map on an aerial photo that is placed by hand, where a
    line can lie a few metres off. Hence the side of a line is known only from the other one: a street with a single line gives nothing.
    Every pair of places beside the street is tried, `gap` (least, most) metres apart, and the one kept where both lines show along most of the street.
    slack: how far a line may wander from its place, in pixels.
    colours: (class, colour), where a class can have several and None is no sidewalk, such as the dots of a walking route between the lines."""
    p, n = places(line, end); pixel = np.sqrt(abs(np.linalg.det(A[:2]))); offs = np.arange(-gap[1], gap[1] + .01, step * pixel)
    d, ink = trace_picture.classify(look(rgb, A, p[:, None] + n[:, None] * offs[None, :, None]), [c for _, c in colours])
    names = [n for n, _ in colours]; kinds = [n for n in dict.fromkeys(names) if n is not None]; k = np.array([kinds.index(n) if n is not None else -1 for n in names])[d.argmin(0)]
    # for each class and offset, the share of the places that show it there, give or take the slack
    seen = np.stack([ndimage.maximum_filter1d((ink & (k == c)).astype(float), 2 * round(slack / step) + 1, axis=1).mean(0) for c in range(len(kinds))])
    best = seen.max(0); far = offs[None] - offs[:, None]; ok = (far >= gap[0]) & (far <= gap[1]) & (abs(offs[None] + offs[:, None]) <= gap[1])
    both = np.where(ok, np.minimum(best[:, None], best[None]), 0) + 1e-3 * (best[:, None] + best[None]) + .1 * far / gap[1]; i, j = np.unravel_index(both.argmax(), both.shape)
    if len(p) < FEWEST or not ok[i, j] or min(best[i], best[j]) < share: return {1: None, -1: None}
    clear = lambda c: kinds[c.argmax()] if len(c) < 2 or np.sort(c)[-2] <= (1 - AGREE) / AGREE * c.max() else None
    return {1: clear(seen[:, j]), -1: clear(seen[:, i])}

VIVID, SPAN = 90, .6             # difference between the strongest and weakest of red, green and blue in a drawn line; share of a street it must cover

def lined(rgb, colours, A, line):
    p, n = places(line, 8.0); q = np.floor(pixels((p[:, None] + n[:, None] * np.array([-3, 0, 3])[None, :, None]).reshape(-1, 2), A)).astype(int)
    c = rgb[q[:, 1].clip(0, len(rgb) - 1), q[:, 0].clip(0, rgb.shape[1] - 1)][None]
    on = trace_picture.classify(c, colours)[1][0] | (c.max(-1).astype(int) - c.min(-1) > VIVID)[0]
    return on.reshape(len(p), 3).any(1).mean() >= SPAN

def redraw(ground, classes, A, lines, answers, apart, wide, stored, shifts=None, fine=4):
    """The picture as it would be if each street had the classes in `answers` (left, right): `wide` metres of colour, `apart` metres from the middle.
    `shifts` moves the lines of each street to its left, in metres.
    Drawn `fine` times too large, made smaller, and stored as JPEG with the settings in `stored`, because that is what mixes the colours."""
    H, W = ground.shape[:2]; im = Image.fromarray(ground).resize((W * fine, H * fine), Image.NEAREST); pen = ImageDraw.Draw(im)
    thick = max(1, round(wide / np.sqrt(abs(np.linalg.det(A[:2]))) * fine))
    for line, answer, shift in zip(lines, answers, shifts if shifts is not None else [0] * len(lines)):
        for s, name in zip((1, -1), answer):
            beside = line.offset_curve(s * apart + shift)
            for part in getattr(beside, 'geoms', [beside]) if name is not None else ():
                if not part.is_empty: pen.line([tuple(q) for q in pixels(np.array(part.coords)[:, :2], A) * fine], fill=tuple(classes[name]), width=thick)
    f = io.BytesIO(); im.resize((W, H), Image.BOX).save(f, 'JPEG', **stored)
    return np.array(Image.open(f).convert('RGB'))

def around(line, A, size, reach, end=8.0):
    """The pixels within `reach` metres of a street, without its ends."""
    end = min(end, line.length / 4); area = substring(line, end, line.length - end).buffer(reach, cap_style='flat')
    q = pixels(np.array(max(getattr(area, 'geoms', [area]), key=lambda a: a.area).exterior.coords), A)
    lo = np.floor(q.min(0)).astype(int) - 1; im = Image.new('L', tuple(int(v) for v in np.ceil(q.max(0)).astype(int) + 2 - lo))
    ImageDraw.Draw(im).polygon([tuple(v) for v in q - lo], fill=1); r, c = np.nonzero(np.array(im)); r, c = r + lo[1], c + lo[0]
    ok = (r >= 0) & (r < size[0]) & (c >= 0) & (c < size[1])
    return r[ok], c[ok]

def compare(rgb, classes, A, lines, apart, wide, reach, stored, shifts=(-4, -2, 0, 2, 4), both=(), margin=.2, worst=3.0):
    """One (left, right) for each street, with None for a side that is not clear. For streets that are known to have lines.

    Every pair of classes is drawn on all the streets, moved sideways by each of `shifts`, since the picture lies a little off here and there.
    A class in `both`, such as a pedestrian street, always holds for the two sides together. Each street keeps the pair that comes nearest
    to the real picture. A side counts only when everything else there, no line included, fits clearly worse: by `margin` of the usual misfit.
    So a single line between the two sides, which fits either of them, counts for neither.
    A street that no pair fits, with `worst` times the usual misfit, stays blank. A side can also have no line at all, and then has no class.
    Gives the answers, the usual misfit, and for each street whether it shows a line of a clear class, on whichever side."""
    colours = list(classes.values()); ink = ndimage.binary_dilation(trace_picture.classify(rgb, colours)[1], iterations=2)
    ground = rgb.copy(); ground[ink] = 232; spots = [around(l, A, rgb.shape, reach) for l in lines]
    pairs = [p for p in itertools.product([None, *classes], repeat=2) if any(p) and (p[0] == p[1] or not set(p) & set(both))]
    misfit = np.full((len(pairs), len(lines)), np.inf)
    for i, pair in enumerate(pairs):
        for shift in shifts:
            off = ((redraw(ground, classes, A, lines, [pair] * len(lines), apart, wide, stored, [shift] * len(lines)).astype(np.float32) - rgb) ** 2).sum(-1)
            misfit[i] = np.minimum(misfit[i], [off[z].mean() for z in spots])
    usual, out, shows = np.median(misfit.min(0)), [], []
    for m in misfit.T:
        best = pairs[m.argmin()]
        clear = lambda s, *same: best[s] and m.min() < worst * usual and min(v for p, v in zip(pairs, m) if p[s] not in (best[s], *same)) - m.min() >= margin * usual
        out.append(tuple(best[s] if clear(s) else None for s in (0, 1))); shows.append(bool(clear(0, None) or clear(1, None)))
    return out, float(usual), shows

def bare(rgb, vivid=45, blur=3):
    """The picture without its coloured lines: every place gets the mean of the grey around it."""
    grey = (~ndimage.binary_dilation(rgb.max(-1).astype(int) - rgb.min(-1) > vivid)).astype(np.float32); share = np.maximum(ndimage.gaussian_filter(grey, blur), 1e-3)
    return np.stack([ndimage.gaussian_filter(rgb[..., k] * grey, blur) / share for k in range(3)], -1).clip(0, 255).astype(np.uint8)

def apart_from(lines, near):
    """A number for each street, so that no two streets within `near` metres of each other share one. Long streets go first."""
    tree, group = STRtree(lines), [-1] * len(lines)
    for i in sorted(range(len(lines)), key=lambda i: -lines[i].length):
        taken = {group[j] for j in tree.query(lines[i].buffer(near), 'intersects')}
        group[i] = next(k for k in itertools.count() if k not in taken)
    return np.array(group)

def single(rgb, colours, A, lines, wide, reach, stored, shifts=(-3, 0, 3), near=12, weight=(.15, 1, 1), margin=.4, worst=3.0):
    """The number of the colour of each street, or None where it is not clear, for a map with one line along the middle of a street.

    A red line one or two pixels wide on a grey photo comes out brown, so its colour cannot be looked up in the legend. Here every colour, and no
    line at all, is drawn on the streets as redraw() does, and the nearest to the real picture is kept. That is done twice: first with all streets
    in one colour, then with the streets beside each one in the colour found for them. Brightness counts less than colour (`weight`), because
    street names are printed over the lines. `margin` and `worst` are those of compare()."""
    ycc = lambda a: np.array(Image.fromarray(a).convert('YCbCr'), np.float32)
    ground, real, spots, some = bare(rgb), ycc(rgb), [around(l, A, rgb.shape, reach) for l in lines], dict(enumerate(colours))
    def off(answers, mine, shift):
        """How far the picture is from the real one around each street. The streets in `mine` are moved by `shift` metres and drawn on top."""
        order, moved = np.argsort(mine, kind='stable'), np.where(mine, shift, 0)
        drawn = redraw(ground, some, A, [lines[i] for i in order], [(answers[i], None) for i in order], 0, wide, stored, moved[order])
        d = ((ycc(drawn) - real) ** 2 * weight).sum(-1)
        return np.array([d[z].mean() for z in spots])
    every, groups = [None, *some], apart_from(lines, near)
    tries = [(k, c, s) for k, c in enumerate(every) for s in (shifts if c is not None else (0,))]
    first = np.full((len(every), len(lines)), np.inf); second = first.copy()
    for k, c, s in tries: first[k] = np.minimum(first[k], off([c] * len(lines), np.ones(len(lines), bool), s))
    best = [every[k] for k in first.argmin(0)]
    for g in range(groups.max() + 1):
        mine = groups == g
        for k, c, s in tries: second[k, mine] = np.minimum(second[k, mine], off([c if m else b for m, b in zip(mine, best)], mine, s)[mine])
    two, k = np.sort(second, 0)[:2], second.argmin(0); usual = np.median(two[0][k > 0])
    return [every[i] if b - a >= margin * usual and a < worst * usual else None for i, a, b in zip(k, *two)]

def settle(readings):
    seen = Counter(r for r in readings if r is not None); n = sum(seen.values())
    if n < max(FEWEST, COVER * len(readings)): return None
    k, m = seen.most_common(1)[0]
    return k if m >= AGREE * n else None
