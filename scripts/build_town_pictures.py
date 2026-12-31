"""Draw the picture of every town, <out_dir>/pictures/<town>-<el|en>.png: its name, one figure and its map. Apps show the Greek one beside a link to the town,
and visitors save or send it from "Share this town" (site/features/town-picture.js). <town>.json has the same in words, for people who cannot see it.
scripts/build_site.py runs it, so the pictures always say what the map says, and a new town needs nothing here.
Usage : python scripts/build_town_pictures.py <data_dir> <page_dir> <out_dir>     (the pictures alone, after a whole build)

- The figure is the headline of the town on the page, counted from the open dataset in the same way. tests/test_town_pictures.py compares the two.
  A town with parts has a headline for each part only, so its file has one for the whole town, preview.<town>.
- A town with planned widths only gets the share of its streets that are planned under PLANNED m, and a band that says it is no width of today.
- The map has the colours of the page. Red and orange are what the figure counts, blue is the rest, and grey is unknown or has no cars.
- The figure is of the length that could be read. How much that is stands below, with the credit of the source.
"""
import functools, hashlib, json, math, multiprocessing, os, re, sys
from PIL import Image, ImageDraw, ImageFont
import build_embed, kept_pictures, town_files
from figures import figure, put

WIDE, HIGH, PANEL, FOOT, SIDE = 1200, 630, 500, 92, 40       # pixels: the picture, the words on its left, the strip below, and the margin
FINE = 3                                                     # the map is drawn this many times larger and then made smaller, for smooth lines
ROAD, PLANNED, STEP = 5.5, 9, 6                              # metres: the limits of the two other headlines, and the class below PLANNED that has its own colour
LIMITS = {'metre': 1.0, 'from_165': 1.65, 'to_165': 1.65}    # what "narrow" means where the classes of the source do not split at 1.5 m, as in NARROW in site/index.html
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
LANGS = ('el', 'en')

def palette(page):
    """The light colours of the page, as every picture of a street has them."""
    with open(f'{page}/index.html', encoding='utf8') as f: return dict(re.findall(r'--(\w+):light-dark\((#\w{6}),', f.read()))

# ---- what is counted
def narrow(w, limit):
    """Whether a recorded width is under the limit: a class by its upper end, a figure in metres by its narrowest point."""
    return w['max_m'] is not None and w['max_m'] <= limit if w['figure'] == 'class' else w['min_m'] < limit

def sidewalks(s):
    """The width on the left and on the right, None where unknown. Where the source does not say which is on which side, the narrower comes first."""
    found = [w for w in s['widths'] if (w['part'], w['state']) == ('sidewalk', 'existing') and w['kind'] in ('surveyed', 'outline')]
    unsided = sorted((w for w in found if not w['side']), key=lambda w: w['min_m'])
    return unsided if len(unsided) == 2 else [next((w for w in found if w['side'] == side), None) for side in ('left', 'right')]

def whole(s, part, kinds): return next((w for w in s['widths'] if w['part'] == part and w['kind'] in kinds), None)

def measure(town, t, stretches, upto=False):
    """{figure: the text in large, say and note: a text and what goes in it, keys: the legend, lines: [(colour, side, line)]}. side is -1 for left, 1 for right, 0 for the street.
    upto: whether the headline counts a sidewalk that is exactly as wide as the limit, so that the legend says the same."""
    km = lambda m: ('km', m / 1000)
    share = lambda part, of: math.floor(100 * part / of + .5)
    lines, metres = [], lambda f: sum(s['length_m'] * f(s) for s in stretches)
    if 'walk' not in t['views']:
        plan = 'plan' in t['views']; limit = PLANNED if plan else ROAD
        width = {s['id']: whole(s, *(('street', ('city_plan', 'property_lines')) if plan else ('road', ('surveyed',)))) for s in stretches}
        under = lambda w: w['min_m'] < limit if plan else narrow(w, limit)
        for s in stretches:
            w = width[s['id']]
            lines.append(('unknown' if not w else 'w3' if not under(w) else 'w2' if plan and w['min_m'] >= STEP else 'w1', 0, s['line']))
        read, every = metres(lambda s: bool(width[s['id']])), metres(lambda s: 1)
        n = share(metres(lambda s: bool(width[s['id']]) and under(width[s['id']])), read)
        if not plan: return {'figure': f'{n}%', 'say': (f'headline.{town}', {'n': n}), 'note': ('share.roads', {'n': n, 'read': km(read), 'all': km(every)}), 'lines': lines,
                             'keys': [('w1', 'key.under', limit), ('w3', 'key.from', limit), ('unknown', 'key.unknown', None)]}
        law = 'property' if t.get('property_lines') else 'planned'
        return {'figure': f'{n}%', 'say': (f'preview.picture.{law}', {'n': n, 'w': limit}), 'note': (f'share.{law}', {'n': km(read), 'all': km(every)}), 'band': law == 'planned', 'lines': lines,
                'keys': [('w1', 'key.under', STEP), ('w2', 'key.between', (STEP, limit)), ('w3', 'key.from', limit), ('unknown', 'key.no_width', None)]}
    limit = LIMITS.get(t.get('walk_classes'), 1.5); obstacles = 'obstacles' in t['views']; blocks = {}
    for s in stretches:
        if obstacles: sides = [next((w for w in s['widths'] if (w['part'], w['side']) == ('sidewalk_at_obstacles', side)), None) for side in ('left', 'right')]
        else: sides = [None, None] if s['on_foot'] else sidewalks(s)
        if not any(sides): lines.append(('unknown', 0, s['line'])); continue
        for w, side in zip(sides, (-1, 1)): lines.append(('unknown' if not w else 'w0' if w['figure'] == 'none' and not obstacles else 'w1' if narrow(w, limit) else 'w3', side, s['line']))
    marked = any(c == 'w0' for c, *_ in lines)
    keys = [*([('w0', 'key.none', None)] if marked else []), ('w1', 'key.obstacle' if obstacles else 'key.up_to' if upto else 'key.under', limit), ('w3', 'key.over' if upto else 'key.from', limit), ('unknown', 'key.unknown_foot', None)]
    out = {'lines': lines, 'keys': keys}
    streets = [s for s in stretches if not s['on_foot']]; pairs = [(s['length_m'], [w and narrow(w, limit) for w in sidewalks(s)], [w and w['figure'] == 'none' for w in sidewalks(s)]) for s in streets]
    every = sum(m for m, *_ in pairs)
    if 'file' not in t:      # Agios Nikolaos and Elounda count streets, and only where both sides were read
        read = sum(m for m, a, _ in pairs if None not in a); n = {k: share(sum(m for m, *v in pairs if all(v[i])), read) for i, k in enumerate(('narrow', 'none'))}['none' if town == 'elounda' else 'narrow']
        return {**out, 'figure': f'{n}%', 'say': (f'headline.{town}', {'n': n}), 'note': ('share', {'n': n, 'both': km(read), 'all': km(every)})}
    read = sum(m * sum(x is not None for x in a) for m, a, _ in pairs); n = share(sum(m * a.count(True) for m, a, _ in pairs), read)
    say = f'preview.{town}' if t.get('parts') else f'headline.{town}'
    return {**out, 'figure': f'{n}%', 'say': (say, {'n': n}), 'note': ('share.sides', {'n': n, 'read': km(read), 'all': km(2 * every)})}

def readings(rows):
    """Piraeus counts sidewalks and not metres: one for each side of an inspected block, which can be drawn as several stretches."""
    found = {(p['street_name'], p.get(f'survey_block_{d}'), d): p[f'survey_at_obstacles_{d}_m'] for p in rows for d in ('left', 'right') if p.get(f'survey_at_obstacles_{d}_m') is not None}
    v = list(found.values()); return len(v), sum(w < 1.5 for w in v), sum(w == 0 for w in v)

# ---- the words
def words(T, lang, key, values=None):
    # ('km', 1575.0) has one decimal
    return put(T[key][lang], lang, {k: figure(v[1], lang, 1) if isinstance(v, tuple) else v for k, v in (values or {}).items()})

def recorded(T, lang, town, m):
    """Whether the widths are real, and when they were recorded, as the card of a street and the colours of the map say it (basis() in site/index.html). Planned widths have a band instead."""
    if m['say'][0].startswith('preview.picture.') or f'when.map.{town}' in T: return ''        # several sources with a year each, which the credit names
    if f'real.{town}' in T: return f" {T[f'real.{town}'][lang]}."
    return f" {T['real.seen'][lang].replace('{when}', T[f'when.{town}'][lang]) if f'when.{town}' in T else T['real.drawn'][lang]}."

def said(T, lang, town, m, credit):
    w = lambda key, limit: words(T, lang, f'preview.picture.{key}', {'a': limit[0], 'b': limit[1]} if isinstance(limit, tuple) else {'w': limit})
    return {'name': T[f'area.{town}'][lang], 'figure': m['figure'], 'say': words(T, lang, *m['say']), 'band': T['preview.picture.band'][lang] if m.get('band') else '',
            'keys': [(c, w(k, limit)) for c, k, limit in m['keys']], 'note': words(T, lang, *m['note']) + recorded(T, lang, town, m), 'credit': credit}

# ---- the picture
@functools.cache
def font(weight, size): return ImageFont.truetype(f'{FONTS}/Commissioner-{weight}.ttf', size)

def fold(text, f, width):
    out = ['']
    for word in re.sub(r'(\d) (?=[mμ])', '\\1\u00a0', text).split(' '):       # a figure stays with its unit
        longer = f'{out[-1]} {word}'.strip()
        if out[-1] and f.getlength(longer) > width: out.append(word)
        else: out[-1] = longer
    return out

def write(d, text, x, y, weight, sizes, width, most, color, gap=1.18):
    """Write text as large as fits, and give the height below it. It stops the build when a text is too long, rather than cutting it."""
    for size in range(sizes[0], sizes[1] - 1, -1):
        f = font(weight, size); lines = fold(text, f, width)
        if len(lines) <= most and all(f.getlength(l) <= width for l in lines): break
    else: sys.exit(f'A town\'s picture has no room for "{text}".')
    for l in lines: d.text((x, y + size * gap / 2), l, color, f, anchor='lm'); y += size * gap
    return y

def extent(lines):
    """The place that is shown: around the streets with a width, without the few that lie far from the rest. [(west, east), (south, north)]"""
    points = [c for colour, _, line in lines if colour != 'unknown' for c in line]; box = []
    for axis in (0, 1):
        v = sorted(p[axis] for p in points); low, high = v[len(v) // 100], v[-1 - len(v) // 100]
        if v[-1] - v[0] < 1.3 * (high - low): low, high = v[0], v[-1]       # nothing lies far away
        box.append((low, high))
    return box

def window(lines, width, height):
    """From places to pixels: (the function, and the pixels of a metre)"""
    metre = 111320 * math.cos(math.radians(lines[0][2][0][1])), 110950; at = lambda c: (c[0] * metre[0], c[1] * metre[1])
    box = [((low + high) / 2 * k, max((high - low) * k, 200) * 1.08) for (low, high), k in zip(extent(lines), metre)]
    m = min(width / box[0][1], height / box[1][1])
    return lambda c: ((at(c)[0] - box[0][0]) * m + width / 2, height / 2 - (at(c)[1] - box[1][0]) * m), m

def beside(line, by):
    """The line moved to its right by so many pixels."""
    line = [p for i, p in enumerate(line) if not i or p != line[i - 1]]
    if len(line) < 2: return line
    way = [(b[0] - a[0], b[1] - a[1], math.dist(a, b)) for a, b in zip(line, line[1:])]; out = []
    for i, (x, y) in enumerate(line):
        u, v = [sum(w[k] / w[2] for w in way[max(i - 1, 0):i + 1]) for k in (0, 1)]; n = math.hypot(u, v) or 1
        out.append((x - v / n * by, y + u / n * by))
    return out

def chart(lines, C, view=None):
    """The map, and the pixels of a metre on it. view: what window() gives, for a map of something else than the whole town."""
    w, h = (WIDE - PANEL) * FINE, (HIGH - FOOT) * FINE
    place, m = view or window(lines, w, h); image = Image.new('RGB', (w, h), C['land']); d = ImageDraw.Draw(image)
    thick = min(max(5 * m, 1.5 * FINE), 4 * FINE)       # a sidewalk, about 5 m of the map, and never too thin to see
    for colour in ('unknown', 'w3', 'w2', 'w1', 'w0'):
        for c, side, line in lines:
            if c != colour: continue
            at = [place(p) for p in line]
            if not any(-50 < x < w + 50 and -50 < y < h + 50 for x, y in at): continue
            d.line(beside(at, side * thick * .6) if side else at, C[c], round(thick * (.5 if c == 'unknown' else 1 if side else 1.5)), 'curve')
    return image.resize((w // FINE, h // FINE), Image.LANCZOS), m / FINE

def picture(x, map_, scale, C, T, lang, site):
    """The whole picture. x: the words, from said(). x['in'] is a line under the name, for a place in a town.
    x['scale'] is for a grade: every letter with what it stands for, beside the large one."""
    image = Image.new('RGB', (WIDE, HIGH), C['sea']); image.paste(map_, (PANEL, 0)); d = ImageDraw.Draw(image); ink, width = C['ink'], PANEL - 2 * SIDE
    d.rectangle((0, HIGH - FOOT, WIDE, HIGH), C['land']); d.line((0, HIGH - FOOT, WIDE, HIGH - FOOT), C['ink'], 2)
    y = write(d, x['name'], SIDE, 22, 800, (54, 24 if 'in' in x else 32), width, 1 if x['band'] else 2, ink, 1.06)
    if 'in' in x: y = write(d, x['in'], SIDE, y + 2, 600, (25, 18), width, 1, ink)
    if x['band']:
        f = font(800, 23); d.rectangle((SIDE, y + 8, SIDE + f.getlength(x['band']) + 24, y + 46), C['planned']); d.text((SIDE + 12, y + 27), x['band'], C['land'], f, anchor='lm'); y += 46
    low = HIGH - FOOT - 16 - 27 * len(x['keys'])
    for i, (colour, text) in enumerate(x['keys']):
        d.rectangle((SIDE, low + 27 * i + 8, SIDE + 30, low + 27 * i + 18), C[colour]); d.text((SIDE + 42, low + 27 * i + 13), text, ink, font(600, 19), anchor='lm')
    # the figure takes the room that the sentence under it leaves
    high = lambda size: len(fold(x['say'], font(600, size), width)) * size * 1.2
    size = next(n for n in range(27, 11, -1) if high(n) <= 118); room = low - y - high(size) - 12
    big = 60
    while big < 190 and font(800, big + 2).getlength(x['figure']) <= width and (big + 2) * .82 <= room: big += 2
    top = y + (room - big * .72) / 2 + 2; box = font(800, big).getbbox(x['figure'], anchor='ls')
    d.text((SIDE - box[0], top + big * .72), x['figure'], C['planned'] if x['band'] else ink if x['figure'] in ('A', 'B', 'C') else C['w0'], font(800, big), anchor='ls')
    if 'scale' in x:
        row = min(room / len(x['scale']), 38); left, start = PANEL - SIDE - 150, y + (room - row * len(x['scale'])) / 2 + 2; f = font(800, 22)
        for i, (l, share) in enumerate(x['scale']):
            own, middle = l == x['figure'], start + row * (i + .5)
            if own: d.rectangle((left, middle - row / 2 + 1, PANEL - SIDE, middle + row / 2 - 1), ink)
            d.text((left + 24, middle), l, C['land'] if own else ink, f, anchor='mm'); d.text((PANEL - SIDE - 12, middle), share, C['land'] if own else ink, f if own else font(600, 22), anchor='rm')
    write(d, x['say'], SIDE, y + room, 600, (size, size), width, 4, ink, 1.2)
    # the scale of the map
    long = next(n for n in (5000, 2000, 1000, 500, 200, 100, 50) if n * scale <= 190); a, b = WIDE - 24 - long * scale, HIGH - FOOT - 20; f = font(600, 19)
    label = words(T, lang, 'km' if long >= 1000 else 'm', {'w': long // 1000 if long >= 1000 else long})
    d.rectangle((a - 12, b - 36, WIDE - 12, b + 10), C['land']); d.line((a, b, WIDE - 24, b), ink, 4)
    for e in (a, WIDE - 24): d.line((e, b - 7, e, b + 1), ink, 3)
    d.text(((a + WIDE - 24) / 2, b - 21), label, ink, f, anchor='mm')
    f = font(800, 25); d.text((WIDE - SIDE, HIGH - FOOT / 2), site, ink, f, anchor='rm')
    write(d, f"{x['note']} {x['credit']}", SIDE, HIGH - FOOT + 9, 600, (17, 12), WIDE - 3 * SIDE - f.getlength(site), 4, ink, 1.2)
    # few colours make a small file, and those of the legend stay exactly as they are
    few = Image.new('P', (1, 1)); few.putpalette([v for c in C.values() for v in bytes.fromhex(c[1:])] + image.quantize(100, Image.Quantize.MEDIANCUT).getpalette()[:300])
    return image.quantize(palette=few, dither=Image.Dither.NONE)

def draw(job):
    """One town: its map once, and the words in each language."""
    town, t, data, out, C, T, about, sources, host = job
    with open(f'{out}/data/v1/towns/{town}.json', encoding='utf8') as f: m = measure(town, t, town_files.inside(data, json.load(f)['stretches']), 'or less' in T[f'headline.{town}']['en'])
    if 'obstacles' in t['views']:
        with open(f"{data}/{t['file']}.geojson", encoding='utf8') as f: rows = [x['properties'] for x in town_files.inside(data, json.load(f)['features'])]
        every, bad, nothing = readings(rows); m.update(figure=f'{bad}/{every}', say=(f'headline.{town}', {'n': bad, 'all': every}), note=('share.blocks', {'n': nothing, 'km': ('km', sum(p['length_m'] for p in rows) / 1000)}))
    map_ = functools.cache(lambda: chart(m['lines'], C)); units = {k: T[k] for k in ('km', 'm')}; told, both = {}, {}
    for lang in LANGS:
        x = said(T, lang, town, m, f"{about['credit'][lang].rstrip('.')}.{' ' + about['licence'] + '.' if about['licence'] else ''}"); file = f'{out}/pictures/{town}-{lang}.png'
        both[lang] = x
        address = f'{host}/{town}' if len(host) < 24 else host
        kept_pictures.save(file, lambda: picture(x, *map_(), C, units, lang, address), x, m['lines'], C, units, lang, address)
        with open(file, 'rb') as f: version = hashlib.sha256(f.read()).hexdigest()[:8]      # apps keep a picture by its address, so a new one needs a new address
        told[lang] = {'file': f'pictures/{town}-{lang}.png?v={version}', 'say': x['say'], 'band': x['band'], 'note': x['note'], 'counted': words(T, lang, *m['note']), 'alt': ' '.join(f"{v.rstrip('.')}." for v in (x['name'], x['band'], x['say'], x['note'], x['credit']) if v)}
    with open(f'{out}/pictures/{town}.json', 'w', encoding='utf8') as f: json.dump(told, f, ensure_ascii=False, separators=(',', ':'))
    build_embed.save(out, town, t, m['lines'], extent(m['lines']), both, C, about, sources, T)      # the same figure and colours, for other sites
    return town, told['el']

def build(data, page, out, site):
    """Draw them all, and give what the page for social apps needs: {town: {file, alt}} of the Greek picture. site: the address, which is on every picture."""
    os.makedirs(f'{out}/pictures', exist_ok=True); os.makedirs(f'{out}/embed', exist_ok=True)
    towns, T, C = town_files.towns(data), town_files.texts(data, page), palette(page)
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f); about = index['towns']
    jobs = [(n, t, data, out, C, T, about[n], index['sources'], site.split('://')[1]) for n, t in towns.items()]
    with multiprocessing.get_context('fork').Pool() as pool: return dict(pool.imap_unordered(draw, jobs))

if __name__ == '__main__':
    from address import SITE
    build(*sys.argv[1:4], SITE)
