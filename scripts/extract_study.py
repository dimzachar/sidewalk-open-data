"""Read street and sidewalk widths out of a municipal study (PDF): vector drawings, and street maps that are pictures.

  scan     list the width maps in a study: page, what is measured, scale, date, legend. Nothing is written.
           python extract_study.py scan <study.pdf>
  streets  download the street centrelines of an area from OpenStreetMap, to place the drawings on.
           python extract_study.py streets <west,south,east,north> <streets.geojson>
  extract  lift the drawn lines with their width class and place them on the map.
           python extract_study.py extract <study.pdf> <streets.geojson> <out.geojson>
               [--pages 250,252]   only these pages (default: every width map found)
               [--name 250,252=agios-nikolaos]   settlement to write on the lines of these pages; repeatable
               [--settings file.json]            what the pages do not say in readable form, see below
  picture  save the map picture of a page, to read off where its legend samples are.
           python extract_study.py picture <study.pdf> <page> <map.png>

Nothing about one study is built in. A width map is a page whose legend has a heading with the word "πλάτος" and entries that are
ranges in metres, each beside a sample line. The sample gives the colour and thickness to look for. The drawings carry no
coordinates, so the printed scale and the shape of the street network place them; other scales are tried if the printed one fails.
A map that does not fit clearly better than chance is refused, never guessed.

Settings, per page number: {"12": {"kind": "sidewalk", "scale": 5000, "area": [0, 0, 1080, 1190], "legend": {"#ff0f13": "<1,0", "#a8a8a8": "none"}}}
area is the part of the page that holds the map (left, top, right, bottom, in points), so that the legend's own samples are not read as streets.
kind is carriageway, sidewalk or street (a "street width" whose legend does not say if sidewalks are included).

A map that is a picture needs the place of each legend sample, in pixels of the saved picture, because its text cannot be read:
{"29": {"kind": "carriageway", "samples": {"<5,5": [70, 1595], ">11": [70, 1757]}, "skip": [[30, 1445, 335, 1840]]}}
skip lists the boxes that are not map: legend, scale bar. Lines must be at least 2 pixels thick, in colours that are not tints of
each other. Sidewalks are refused: the two sides of a street lie too close together in a picture. The result is incomplete:
in the one study with printed totals, 26% of the road length was missing.

It cannot read DWG files, maps turned away from north, or widths written as text beside a street.
"""
import argparse, json, re, sys, unicodedata, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pymupdf
import trace_picture
from pyproj import Transformer
from scipy.signal import fftconvolve
from scipy.spatial import cKDTree

fwd = Transformer.from_crs(4326, 2100, always_xy=True)   # Greek Grid, metres
inv = Transformer.from_crs(2100, 4326, always_xy=True)
POINT = .0254 / 72                                       # metres of paper in one PDF point
NOT_STREETS = {'footway', 'path', 'track', 'cycleway', 'steps', 'corridor', 'bridleway', 'proposed', 'construction', 'platform', 'service'}
MONTHS = ('ΙΑΝΟΥΑΡ', 'ΦΕΒΡΟΥΑΡ', 'ΜΑΡΤ', 'ΑΠΡΙΛ', 'ΜΑ', 'ΙΟΥΝ', 'ΙΟΥΛ', 'ΑΥΓΟΥΣΤ', 'ΣΕΠΤΕΜΒΡ', 'ΟΚΤΩΒΡ', 'ΝΟΕΜΒΡ', 'ΔΕΚΕΜΒΡ')
MIN_FIT, MIN_ABOVE_CHANCE = .70, .30                     # share of drawn points within 5 m of a street


# --- reading a page

LOOKALIKES = str.maketrans('ABEHIKMNOPTXYZ', 'ΑΒΕΗΙΚΜΝΟΡΤΧΥΖ')    # Latin letters typed among Greek ones

def plain(s):
    """Capitals without accents, in Greek letters where Latin ones look the same, so that titles and legends compare equal."""
    return ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).upper().translate(LOOKALIKES).strip()

def kind_of(text):
    t = plain(text)
    if 'ΠΛΑΤ' not in t: return None
    if 'ΠΕΖΟΔΡΟΜΙ' in t: return 'sidewalk'
    if 'ΟΔΟΣΤΡΩΜ' in t: return 'carriageway'
    return 'street' if re.search(r'\bΟΔ(ΟΥ|ΩΝ|ΙΚ)|\bΔΡΟΜ', t) else None

def read_class(label, kind):
    """(class, min, max) of a legend entry such as "5,5 - 7,5", or None if it is not a width."""
    t = re.sub(r'(?<=\d),(?=\d)', '.', plain(label)).replace('–', '-').replace('−', '-')
    t = re.sub(r'^ΠΛΑΤΟΣ\s+(ΟΔΟΣΤΡΩΜΑΤΟΣ|ΠΕΖΟΔΡΟΜΙΟΥ|ΠΕΖΟΔΡΟΜΙΩΝ|ΟΔΟΥ|ΟΔΩΝ)\s*:?\s*', '', t)
    t = re.sub(r'(?<=\d)\s*(ΜΕΤΡΑ|ΜΕΤΡΩΝ|Μ)(?![Α-Ω])\.?', '', t).strip()
    if t == plain('none') or re.match(r'(ΑΠΟΥΣΙΑ|ΧΩΡΙΣ|ΔΕΝ ΥΠΑΡΧΕΙ|ΑΝΥΠΑΡΚΤ)', t): return 'none', 0, 0
    if t == plain('pedestrian street') or re.fullmatch(
            r'ΠΕΖΟΔΡΟΜ(ΟΣ|ΟΙ|ΗΜΕΝ(ΟΣ?|ΟΙ|Α|Η|ΕΣ)( (ΤΜΗΜΑ(ΤΑ)?|ΟΔΟ[ΣΙ]|ΔΡΟΜΟ[ΣΙ]))?)', t): return 'pedestrian street', None, None
    n = r'(\d{1,2}(?:\.\d+)?)'
    short = lambda v: f'{v:g}' if kind != 'sidewalk' else f'{v:.1f}' if round(v, 1) == v else f'{v:g}'
    for pattern, low in ((rf'(?:<=?|≤|ΕΩΣ|ΜΕΧΡΙ|ΚΑΤΩ (?:ΑΠΟ|ΤΩΝ)|ΜΙΚΡΟΤΕΡΟ (?:ΑΠΟ|ΤΩΝ|ΤΟΥ))\s*{n}', False),
                         (rf'(?:>=?|≥|ΑΝΩ (?:ΑΠΟ|ΤΩΝ)|ΠΑΝΩ ΑΠΟ|ΜΕΓΑΛΥΤΕΡΟ (?:ΑΠΟ|ΤΩΝ|ΤΟΥ))\s*{n}', True)):
        if m := re.fullmatch(pattern, t):
            v = float(m[1])
            return ('>' + short(v), v, None) if low else ('<' + short(v), 0, v)
    if m := re.fullmatch(rf'(?:ΑΠΟ\s*)?(?:>=?|≥|ΑΝΩ (?:ΑΠΟ|ΤΩΝ))?\s*{n}\s*(?:-|(?:ΚΑΙ\s*)?(?:ΕΩΣ|ΜΕΧΡΙ))\s*(?:<=?|≤)?\s*{n}', t):
        a, b = float(m[1]), float(m[2])
        if a < b: return f'{short(a)}-{short(b)}', a, b

def text_lines(page):
    out = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if t: out.append((t, pymupdf.Rect(l['bbox'])))
    return out

def marks(g):
    """(colour, thickness, [lines]) of one drawing. A stroke is its own line. CAD programs draw a thick line as filled strips, two
    triangles a-b-c and b-c-d per piece, whose middle runs from halfway a-b to halfway c-d. Other filled shapes are not lines."""
    if g['fill'] is not None:
        t = [((i[1].x, -i[1].y), (i[2].x, -i[2].y)) for i in g['items'] if i[0] == 'l']
        if len(t) != len(g['items']) or not t or len(t) % 6: return g['fill'], None, []
        out, thick = [], []
        for k in range(0, len(t), 6):
            (a, b), (_, c), (d, _) = t[k], t[k + 1], t[k + 5]
            if t[k + 3] != (b, c) or t[k + 4][0] != c: return g['fill'], None, []
            a, b, c, d = map(np.array, (a, b, c, d))
            out.append(np.array([(a + b) / 2, (c + d) / 2])); thick.append((np.hypot(*(d - c)), np.hypot(*(b - a)), np.hypot(*(out[-1][1] - out[-1][0]))))
        long = max(thick, key=lambda x: x[2])
        return g['fill'], float(min(long[:2])), out
    if g['dashes'] not in ('[] 0', '', None): return g['color'], g['width'], []
    out, pts = [], []
    for it in g['items']:
        if it[0] == 'l': new = [it[1], it[2]]
        elif it[0] == 'c': new = [(1 - t) ** 3 * it[1] + 3 * t * (1 - t) ** 2 * it[2] + 3 * t * t * (1 - t) * it[3] + t ** 3 * it[4] for t in (0, .25, .5, .75, 1)]
        else: continue
        new = [(p.x, -p.y) for p in new]
        if pts and pts[-1] != new[0]: out.append(np.array(pts)); pts = []
        pts += new[1:] if pts else new
    if pts: out.append(np.array(pts))
    return g['color'], g['width'], out

def near_colour(a, b):
    return a is not None and b is not None and len(a) == len(b) and max(abs(x - y) for x, y in zip(a, b)) < .012

def read_legends(texts, drawings):
    """Legends on the page: [{kind, title, entries: [{label, class, min, max, color, width, filled, rect}], unread: [label]}]"""
    own = lambda t: kind_of(t) and read_class(t, kind_of(t))    # "πλάτος οδοστρώματος 3 - 4 μ.": heading and entry in one
    heads = [(t, r, kind_of(t)) for t, r in texts if kind_of(t) and not own(t)]
    found = {}
    for t, r in texts:
        if own(t): title, hr, kind = 'heading repeated in each entry', (), kind_of(t)
        else:
            above = [h for h in heads if h[1].y0 < r.y0 and abs(h[1].x0 - r.x0) < 200 and r.y0 - h[1].y0 < 400]
            if not above: continue
            title, hr, kind = max(above, key=lambda h: h[1].y0)
        c = read_class(t, kind)
        if not c: continue
        mid, size = (r.y0 + r.y1) / 2, max(r.height, 6)
        beside = [g for g in drawings if g['rect'].x1 <= r.x0 + 2 and r.x0 - g['rect'].x1 < 6 * size and 3 < g['rect'].width < 8 * size
                  and g['rect'].height < 2 * size and abs((g['rect'].y0 + g['rect'].y1) / 2 - mid) < .6 * size]
        samples = [g for g in beside if (g['fill'] is not None and g['rect'].height > .2) or (g['type'] == 's' and g['width'] > .05)]
        legend = found.setdefault((kind, title, tuple(hr)), dict(kind=kind, title=title, entries=[], unread=[]))
        if not samples: legend['unread'].append(t); continue
        g = samples[-1]                                  # the last one drawn lies on top of any casing
        filled = g['fill'] is not None
        legend['entries'].append(dict(label=t, **dict(zip(('class', 'min', 'max'), c)), color=g['fill'] if filled else g['color'],
                                      width=g['rect'].height if filled else g['width'], filled=filled, rect=g['rect']))
    return [l for l in found.values() if sum(e['class'][0] in '<>0123456789' for e in l['entries']) + len(l['unread']) >= 2]

def map_picture(page):
    """The largest picture on the page as RGB, and the matrix that takes its pixels to the page."""
    i = max(page.get_images(full=True), key=lambda i: i[2] * i[3], default=None) or sys.exit(f'page {page.number + 1} has no picture')
    pix = pymupdf.Pixmap(page.parent, i[0])
    if pix.alpha or pix.n != 3: pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(pix, 0) if pix.alpha else pix)
    _, to_page = page.get_image_rects(i[0], transform=True)[0]
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width * 3].reshape(pix.height, pix.width, 3), to_page

def picture_legend(page, setting):
    """A legend whose lines are already traced, from the sample places in the settings."""
    if setting['kind'] == 'sidewalk': sys.exit(f'page {page.number + 1}: sidewalks cannot be read from a picture, the two sides of a street run together')
    rgb, m = map_picture(page)
    colours = [trace_picture.sample_colour(rgb, *at) for at in setting['samples'].values()]
    labels = list(setting['samples'])
    if t := trace_picture.tints(colours):
        sys.exit(f'page {page.number + 1}: ' + ', '.join(f'"{labels[i]}" looks like the edge of "{labels[j]}"' for i, j in t) + '. Their lines cannot be told apart in a picture')
    entries = [dict(label=v, **dict(zip(('class', 'min', 'max'), read_class(v, setting['kind']) or sys.exit(f'Settings: "{v}" is not a width class'))),
                    color=tuple(c / 255), width=None, filled=None, rect=None) for v, c in zip(labels, colours)]
    h, w = rgb.shape[:2]
    place = lambda p: np.array([(q.x, -q.y) for q in (pymupdf.Point(x / w, y / h) * m for x, y in p)])
    return dict(kind=setting['kind'], title='picture', entries=entries, unread=[], traced=[(entries[k], place(p)) for k, p in trace_picture.trace(rgb, colours, setting.get('skip', []))])

def read_page(page, setting=None):
    """What the page says about itself, or None if it is not a width map."""
    texts = text_lines(page)
    whole = plain(' '.join(t for t, _ in texts))
    if not setting and 'ΠΛΑΤ' not in whole: return None
    if setting and 'samples' in setting: legends, drawings = [picture_legend(page, setting)], []
    else: drawings = page.get_drawings()
    if setting and 'area' in setting:
        area = pymupdf.Rect(setting['area'])
        inside = [g for g in drawings if g['rect'].x1 >= area.x0 and g['rect'].y1 >= area.y0 and g['rect'].x0 <= area.x1 and g['rect'].y0 <= area.y1]
    if setting and 'samples' in setting: pass
    elif setting and 'legend' in setting:
        entries = [dict(label=v, **dict(zip(('class', 'min', 'max'), read_class(v, setting['kind']) or sys.exit(f'Settings: "{v}" is not a width class'))),
                        color=tuple(int(k[i:i + 2], 16) / 255 for i in (1, 3, 5)), width=None, filled=None, rect=None) for k, v in setting['legend'].items()]
        legends = [dict(kind=setting['kind'], title='from settings', entries=entries, unread=[])]
    else:
        legends = read_legends(texts, drawings)
        if setting and 'kind' in setting:
            for l in legends: l['kind'] = setting['kind']
    if not legends: return None
    scales = {int(re.sub(r'\D', '', m)) for m in re.findall(r'\b1\s*:\s*(\d{1,3}(?:[. ]\d{3})+|\d{3,6})\b', whole)}
    dates = {f'{y}-{i + 1:02d}' for i, m in enumerate(MONTHS) for y in re.findall(rf'\b{m}[ΙΟΣΥ]*\s+(20\d\d)\b', whole)}
    about = ' '.join(plain(t) for t, _ in texts if kind_of(t) or 'ΚΑΤΑΣΤΑΣΗ' in plain(t))    # not "existing metro station"
    status = {k for k, w in (('planned', 'ΠΡΟΤΕΙΝ'), ('existing', 'ΥΦΙΣΤΑΜΕΝ')) if w in about}
    one = lambda s: next(iter(s)) if len(s) == 1 else None   # two different answers are no answer
    return dict(page=page.number + 1, legends=legends, drawings=inside if setting and 'area' in setting else drawings, scale=(setting or {}).get('scale') or one(scales), date=one(dates), status=one(status),
                picture=max((pymupdf.Rect(i['bbox']).get_area() for i in page.get_image_info()), default=0) / page.rect.get_area())

def drawn_lines(sheet, legend):
    """([(entry, points)] in page units with y up, number of lines in a legend colour whose thickness fits no entry).

    Thickness decides between classes that share a colour. Some drawings enlarge the samples, so the enlargement is measured on the
    classes that have a colour of their own."""
    if 'traced' in legend: return legend['traced'], 0
    samples = [e['rect'] for l in sheet['legends'] for e in l['entries'] if e['rect']]
    found = []
    for g in sheet['drawings']:
        c = g['fill'] if g['fill'] is not None else g['color']
        match = [e for e in legend['entries'] if near_colour(e['color'], c) and e['filled'] in (None, g['fill'] is not None)]
        if not match or g['rect'] in samples: continue
        _, thick, lines = marks(g)
        if lines: found.append((match, thick, lines))
    sized = lambda e, t, k: abs(t / (e['width'] * k) - 1)
    ratios = [t / m[0]['width'] for m, t, _ in found if len(m) == 1 and m[0]['width']]
    k = float(np.median(ratios)) if ratios else 1
    if abs(k - 1) < .1: k = 1
    out, unclear = [], 0
    for match, t, lines in found:
        e = min(match, key=lambda e: sized(e, t, k) if e['width'] else 0)
        if e['width'] and sized(e, t, k) > (.1 if k == 1 else .15): unclear += 1; continue
        out += [(e, l) for l in lines]
    return out, unclear


# --- placing it on the map

def dense(lines, step):
    """Points every `step` along the lines."""
    out = []
    for l in lines:
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]
        if d[-1] > 0:
            at = np.arange(0, d[-1], step)
            out.append(np.column_stack([np.interp(at, d, l[:, 0]), np.interp(at, d, l[:, 1])]))
    return np.concatenate(out) if out else np.empty((0, 2))

class Streets:
    def __init__(self, lines):
        self.points = dense(lines, 2)
        self.tree = cKDTree(self.points)
        self.origin = self.points.min(0)
        self.grid = {}

    def share_near(self, xy, reach=5):
        return float(np.mean(self.tree.query(xy)[0] < reach))

    def raster(self, cell):
        if cell not in self.grid:
            ij = np.unique(((self.points - self.origin) / cell).astype(int), axis=0)
            g = np.zeros(ij.max(0) + 3, np.float32)
            for a in (0, 1, 2):
                for b in (0, 1, 2): g[ij[:, 0] + a, ij[:, 1] + b] = 1     # a street and the cells touching it
            self.grid[cell] = g
        return self.grid[cell]

    def best_shift(self, xy, cell):
        """Where the drawing covers most street cells, over every possible position: (how much more it covers than places around it, shift).

        A drawing tried too small covers streets almost anywhere, so the share covered says little by itself."""
        low = xy.min(0)
        ij = np.unique(((xy - low) / cell).astype(int), axis=0)
        d = np.zeros(ij.max(0) + 1, np.float32); d[ij[:, 0], ij[:, 1]] = 1
        c = fftconvolve(self.raster(cell), d[::-1, ::-1])
        at = np.array(np.unravel_index(c.argmax(), c.shape))
        around = c[max(0, at[0] - 15):at[0] + 16, max(0, at[1] - 15):at[1] + 16]
        return (c.max() - np.median(around)) / len(ij), self.origin + (at - np.array(d.shape) + 1 - 1) * cell - low

    def refine(self, P, A):
        for lim in (40, 30, 20, 15, 10, 8, 8, 8, 8, 8):
            d, i = self.tree.query(P @ A[:2] + A[2]); m = d < lim
            if m.sum() < 50: break
            A = np.linalg.lstsq(np.column_stack([P[m], np.ones(m.sum())]), self.points[i[m]], rcond=None)[0]
        return A

    def judge(self, P, A, denominator):
        Q = P @ A[:2] + A[2]
        chance = np.mean([self.share_near(Q + 45 * np.array([np.cos(t), np.sin(t)])) for t in np.arange(0, 2 * np.pi, np.pi / 6)])
        sx, sy = np.linalg.norm(A[0]) / POINT, np.linalg.norm(A[1]) / POINT
        turn = np.degrees(np.arctan2(A[0, 1], A[0, 0]))
        fit = dict(A=A, share=self.share_near(Q), chance=float(chance), median=float(np.median(self.tree.query(Q)[0])), scale=(sx + sy) / 2, turn=float(turn))
        whole = abs(sx / sy - 1) < .02 and abs(turn) < 3 and abs(fit['scale'] / denominator - 1) < .05 and np.linalg.det(A[:2]) > 0
        fit['ok'] = bool(whole and fit['share'] >= MIN_FIT and fit['share'] - fit['chance'] >= MIN_ABOVE_CHANCE)
        return fit

    def place(self, lines, scale):
        """Fit the drawing at its printed scale. If that fails or is missing, try every scale from 1:1,000 to 1:60,000."""
        best = None
        for scales in ([scale] if scale else [], 1000 * 1.015 ** np.arange(0, 276)):
            tries = []
            for s in scales:
                P = dense([l * s * POINT for l in lines], 3)
                if len(P) < 100 or np.any(np.ptp(P, axis=0) > 1.5 * np.ptp(self.points, axis=0) + 500): continue
                clear, shift = self.best_shift(P, 5 if len(scales) == 1 else 10)
                tries.append((clear, s, shift))
            for _, s, shift in sorted(tries, key=lambda t: -t[0])[:5]:
                P = dense(lines, 1.5)
                A = self.refine(P, np.array([[s * POINT, 0], [0, s * POINT], shift]))
                f = self.judge(P, A, s)
                if best is None or (f['ok'], f['share'] - f['chance']) > (best['ok'], best['share'] - best['chance']): best = f
            if best and best['ok']: break
        return best


# --- commands

def sheets(pdf, pages=None, settings={}):
    doc = pymupdf.open(pdf)
    for n in pages or range(1, len(doc) + 1):
        s = read_page(doc[n - 1], settings.get(str(n)))
        if s: yield s
        elif pages: print(f'page {n}: no width legend could be read; describe it with --settings')

def describe(s):
    for l in s['legends']:
        lines, unclear = drawn_lines(s, l)
        n = Counter(e['class'] for e, _ in lines)
        print(f"page {s['page']}: {l['kind']} width, \"{l['title']}\", scale {'1:' + str(s['scale']) if s['scale'] else 'not found'}, date {s['date'] or 'not found'}, {s['status'] or 'existing or planned not stated'}")
        for e in l['entries']: print(f"    {e['class']:<18} {n[e['class']]:>5} lines   #{''.join(f'{round(c * 255):02x}' for c in e['color'])}")
        if l['unread']: print('    no sample line found beside:', ', '.join(l['unread']))
        if unclear: print(f'    {unclear} lines left out: a legend colour, but a thickness that fits no entry')
        if not n: print('    NO LINES drawn like the legend' + (f"; a picture covers {s['picture']:.0%} of the page, so the map is probably not a vector drawing" if s['picture'] > .2 else ''))

def picture_maps(a):
    """Captions of width maps that sit in the study as pictures."""
    doc = pymupdf.open(a.pdf)
    for n in a.pages or range(1, len(doc) + 1):
        page = doc[n - 1]
        for t, _ in text_lines(page):
            if re.match(r'(ΧΑΡΤΗΣ|ΕΙΚΟΝΑ|ΣΧΕΔΙΟ|ΣΧΗΜΑ)\b.*\d', plain(t)) and kind_of(t) \
                    and any(pymupdf.Rect(i['bbox']).get_area() > .25 * page.rect.get_area() for i in page.get_image_info()):
                print(f'page {n}: "{t}" is a picture: describe its legend with --settings')

def picture(a):
    rgb, _ = map_picture(pymupdf.open(a.pdf)[int(a.page) - 1])
    pymupdf.Pixmap(pymupdf.csRGB, rgb.shape[1], rgb.shape[0], rgb.tobytes(), False).save(a.out)
    print(f'{rgb.shape[1]} x {rgb.shape[0]} pixels')

def scan(a):
    found = 0
    for s in sheets(a.pdf, a.pages, a.settings): describe(s); found += any(drawn_lines(s, l)[0] for l in s['legends'])
    picture_maps(a)
    print(f'{found} readable width map{"" if found == 1 else "s"} found')

def extract(a):
    network = Streets([np.column_stack(fwd.transform(*np.array(c)[:, :2].T)) for f in json.loads(Path(a.streets).read_text(encoding='utf8'))['features']
                       if f['properties'].get('road_class', f['properties'].get('highway')) not in NOT_STREETS
                       for c in ([f['geometry']['coordinates']] if f['geometry']['type'] == 'LineString' else f['geometry']['coordinates'])])
    maps = [(s, l, *drawn_lines(s, l)) for s in sheets(a.pdf, a.pages, a.settings) for l in s['legends']]
    maps.sort(key=lambda m: m[1]['kind'] == 'sidewalk')      # street maps first: sidewalk lines lie beside the streets they are placed on
    placed, features, refused = [], [], 0
    for s, l, lines, unclear in maps:
        where = f"page {s['page']} ({l['kind']})"
        if not lines: print(where + ': no lines drawn like the legend, nothing extracted'); refused += 1; continue
        pts = [p for _, p in lines]
        P = dense(pts, 1.5)
        # a sheet drawn on the same frame as one already placed takes its position
        reach = 8 if l['kind'] == 'sidewalk' else 5
        shared = [(np.mean(cKDTree(Q).query(P)[0] * f['scale'] * POINT < reach), f, n) for Q, f, n in placed] if len(P) else []
        share, fit, same = max(shared, key=lambda x: x[0], default=(0, None, None))
        if share > .9: print(f'{where}: same frame as page {same}')
        else:
            fit = network.place(pts, s['scale'])
            if not fit: print(where + ': too little drawn, or an area larger than the street file covers'); refused += 1; continue
            print(f"{where}: {fit['share']:.0%} of drawn points within 5 m of a street ({fit['chance']:.0%} by chance), median {fit['median']:.1f} m; "
                  f"scale 1:{fit['scale']:.0f}, printed {'1:' + str(s['scale']) if s['scale'] else 'not found'}; turned {fit['turn']:.2f} deg")
            if not fit['ok']: print('    REFUSED: not a clear fit, nothing extracted from this page'); refused += 1; continue
            placed.append((P, fit, s['page']))
        if 'traced' in l: print('    INCOMPLETE: read from a picture. In the one study with printed totals, 26% of the road length was missing: '
                                  'roads under black print, such as a boundary, and the second side of divided roads')
        A = fit['A']
        for e, p in lines:
            xy = np.column_stack(inv.transform(*(p @ A[:2] + A[2]).T)).round(6).tolist()
            features.append(dict(type='Feature', properties=dict(settlement=a.name.get(s['page']), layer=l['kind'], width_class_m=e['class'], width_min_m=e['min'], width_max_m=e['max'],
                                                                page=s['page'], date=s['date'], status=s['status'], drawing='picture' if 'traced' in l else 'vector'), geometry=dict(type='LineString', coordinates=xy)))
        print(f'    {len(lines)} lines:', dict(Counter(e['class'] for e, _ in lines)), f'; {unclear} left out as unclear' if unclear else '')
    Path(a.out).write_text(json.dumps(dict(type='FeatureCollection', features=features), ensure_ascii=False), encoding='utf8')
    print(f'{len(features)} lines written, {refused} maps refused')
    sys.exit(0 if features else 1)

def osm(box):
    """The map data of a box, cut in four when the API says it holds too much."""
    w, s, e, n = box
    url = f'https://api.openstreetmap.org/api/0.6/map?bbox={w:.6f},{s:.6f},{e:.6f},{n:.6f}'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'street-width-extractor/1'}), timeout=120) as r: return [ET.fromstring(r.read())]
    except urllib.error.HTTPError as err:
        if err.code != 400 or e - w < .002: raise
    x, y = (w + e) / 2, (s + n) / 2
    return [r for b in ((w, s, x, y), (x, s, e, y), (w, y, x, n), (x, y, e, n)) for r in osm(b)]

def streets(a):
    w, s, e, n = map(float, a.bbox.split(','))
    nodes, ways = {}, {}
    cut = lambda lo, hi: np.linspace(lo, hi, int(np.ceil((hi - lo) / .02)) + 1)
    xs, ys = cut(w, e), cut(s, n)
    with ThreadPoolExecutor(2) as pool:                      # the API asks for no more than two at a time
        for root in (r for rs in pool.map(osm, [(x0, y0, x1, y1) for x0, x1 in zip(xs, xs[1:]) for y0, y1 in zip(ys, ys[1:])]) for r in rs):
            nodes.update({q.get('id'): (float(q.get('lon')), float(q.get('lat'))) for q in root.iter('node')})
            for way in root.iter('way'):
                tags = {t.get('k'): t.get('v') for t in way.iter('tag')}
                if 'highway' in tags: ways[way.get('id')] = tags, [r.get('ref') for r in way.iter('nd')]
    out = [dict(type='Feature', properties=dict(osm_way=int(i), highway=t['highway'], name=t.get('name')), geometry=dict(type='LineString', coordinates=[nodes[r] for r in refs if r in nodes]))
           for i, (t, refs) in ways.items() if sum(r in nodes for r in refs) > 1]
    Path(a.out).write_text(json.dumps(dict(type='FeatureCollection', features=out), ensure_ascii=False), encoding='utf8')
    print(len(out), 'streets, © OpenStreetMap contributors, ODbL')

if __name__ == '__main__':
    numbers = lambda s: [int(x) for x in s.split(',')]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    for f, args in ((scan, ['pdf']), (extract, ['pdf', 'streets', 'out']), (streets, ['bbox', 'out']), (picture, ['pdf', 'page', 'out'])):
        p = sub.add_parser(f.__name__); p.set_defaults(run=f)
        for x in args: p.add_argument(x)
        if f in (scan, extract):
            p.add_argument('--pages', type=numbers)
            p.add_argument('--settings', type=lambda s: json.loads(Path(s).read_text(encoding='utf8')), default={})
        if f is extract: p.add_argument('--name', action='append', default=[])
    a = ap.parse_args()
    if a.run is extract: a.name = {n: v for x in a.name for pages, v in [x.split('=', 1)] for n in numbers(pages)}
    a.run(a)
