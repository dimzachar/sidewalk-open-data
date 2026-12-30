"""An address to send to people for every neighbourhood of build_neighbourhoods.py, /<town>/<neighbourhood>, and a picture of it. scripts/build_site.py runs it.

- <out_dir>/<town>/<slug>.html is a small page as /<town> is: apps read its preview, and a browser goes on to the map. A file, so it never starts the Worker.
- <out_dir>/pictures/<town>/<slug>-<el|en>.png is the picture: the name, the figure of site/features/around-here.js, and the map with the circle that is counted.
  It is there only where enough is measured for a share, and not for a point in the next municipality. Elsewhere the preview is the picture of the town.
- <out_dir>/pictures/<town>/areas.json says what there is, by the point of the neighbourhood, for site/features/share-area.js.

The count is that of around-here.js, from the open dataset: the same circle, the same limits. tests/test_share_area.py compares the two.
An address holds the Greek name in Latin letters. Renaming a point in OpenStreetMap changes it, and an old link then leads to the page /404.
"""
import collections, functools, hashlib, html, json, math, multiprocessing, os
import numpy as np
from PIL import Image, ImageDraw
import build_town_pictures as B, kept_pictures, town_files
from build_neighbourhoods import AROUND
from latin import latin, slug

SURE, HALF, SHOWN = 2000, .5, 1.12      # metres of street sides, and the share of all sides, as in around-here.js; how much more than the circle the map shows
EAST, NORTH = 111320, 110950            # metres of a degree, as in around-here.js

def inside(line, lon, lat):
    """How much of a line lies in the circle, from 0 to 1: inside() of around-here.js."""
    east = EAST * math.cos(math.radians(lat)); flat = [((x - lon) * east, (y - lat) * NORTH) for x, y in line]; every = within = 0
    for (x, y), b in zip(flat, flat[1:]):
        dx, dy = b[0] - x, b[1] - y; long = math.hypot(dx, dy)
        if not long: continue
        half = -(x * dx + y * dy) / long; off = half * half - (x * x + y * y - AROUND * AROUND); every += long
        if off > 0: within += max(0, min(long, half + math.sqrt(off)) - max(0, half - math.sqrt(off)))
    return within / every if every else 0

class Near:
    """Finds the things whose line comes near a point, by the box around the line. It spares the exact count for the streets far away."""
    def __init__(self, things, line):
        self.things = things; self.box = np.array([(min(xs), max(xs), min(ys), max(ys)) for xs, ys in (zip(*line(x)) for x in things)])
    def __call__(self, lon, lat, metres):
        dx, dy = metres / (EAST * math.cos(math.radians(lat))), metres / NORTH; west, east, south, north = self.box.T
        return [self.things[i] for i in np.flatnonzero((west <= lon + dx) & (east >= lon - dx) & (south <= lat + dy) & (north >= lat - dy))]

def count(stretches, limit, lon, lat):
    """Metres of street sides in the circle: all, read, and narrow or missing."""
    every = read = bad = 0
    for s in stretches:
        if s['on_foot']: continue
        long = s['length_m'] * inside(s['line'], lon, lat)
        for w in B.sidewalks(s) if long else ():
            every += long
            if w: read += long; bad += long * B.narrow(w, limit)
    return every, read, bad

def frame():
    """The width and height of the map in pixels, and the pixels of a metre."""
    h = (B.HIGH - B.FOOT) * B.FINE; return (B.WIDE - B.PANEL) * B.FINE, h, h / (2 * AROUND * SHOWN)

def around(lines, lon, lat): w, _, m = frame(); return lines(lon, lat, w / m / 2 + 20)

def chart(lines, C, lon, lat):
    """The map around the point. What is not counted, outside the circle, is pale. lines: those that around() finds."""
    w, h, m = frame(); east = EAST * math.cos(math.radians(lat))
    place = lambda c: ((c[0] - lon) * east * m + w / 2, h / 2 - (c[1] - lat) * NORTH * m)
    full, scale = B.chart(lines, C, (place, m)); size = full.size; pale = Image.blend(full, Image.new('RGB', size, C['land']), .72)
    r = AROUND * m; ring = (w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r); mask = Image.new('L', (w, h)); ImageDraw.Draw(mask).ellipse(ring, 255)
    pale.paste(full, mask=mask.resize(size, Image.LANCZOS)); dashes = Image.new('L', (w, h)); d = ImageDraw.Draw(dashes)
    for a in range(0, 360, 5): d.arc(ring, a, a + 2.8, 255, 3 * B.FINE)
    pale.paste(Image.new('RGB', size, C['ink']), mask=dashes.resize(size, Image.LANCZOS))
    return pale, scale

def draw(job):
    """Some neighbourhoods of one town: {point: what areas.json says}"""
    town, t, areas, out, C, T, credits, host = job; told = {}
    with open(f'{out}/data/v1/towns/{town}.json', encoding='utf8') as f: stretches = json.load(f)['stretches']
    able = 'walk' in t['views'] and 'obstacles' not in t['views']
    if able:
        limit, upto = B.LIMITS.get(t.get('walk_classes'), 1.5), 'or less' in T[f'headline.{town}']['en']; m = B.measure(town, t, stretches, upto)
        outline = any(w['kind'] == 'outline' and w['part'] == 'sidewalk' for s in stretches for w in s['widths']); reach = 'up_to' if upto else 'usually' if outline else 'under'
        missing = any(w['figure'] == 'none' and w['part'] == 'sidewalk' for s in stretches for w in s['widths'])
        units = {k: T[k] for k in ('km', 'm')}      # the only texts that picture() takes itself
        streets, lines = Near(stretches, lambda s: s['line']), Near(m['lines'], lambda x: x[2])
    for a in areas:
        lat, lon = a['at']; x = told[a['key']] = {'slug': a['slug']}
        if not able or a['next']: continue      # beyond the boundary nothing is measured, so there is no figure for what lies around it
        every, read, bad = count(streets(lon, lat, AROUND), limit, lon, lat)
        if t.get('alike_only') or read < SURE or read < HALF * every: continue
        shown = around(lines, lon, lat); map_ = functools.cache(functools.partial(chart, shown, C, lon, lat)); share = 100 * bad / read; os.makedirs(f'{out}/pictures/{town}', exist_ok=True)
        for lang in B.LANGS:
            narrow = B.words(T, lang, f'around-here.{reach}', {'w': ('km', limit)}); figure = '<1%' if bad and share < 1 else f'{math.floor(share + .5)}%'
            key, known = 'preview.area.say' if missing else 'preview.area.say_only', {'read': ('km', read / 2000), 'all': ('km', every / 2000), 'r': AROUND}
            words = {**B.said(T, lang, town, {**m, 'figure': figure, 'say': ('preview.area.osm', {}), 'note': ('preview.area.note', known)}, credits[lang]), 'name': a['name'][lang], 'in': T[f'area.{town}'][lang], 'say': T[key][lang].replace('{r}', str(AROUND)).replace('{w}', narrow)}
            file = f"{out}/pictures/{town}/{a['slug']}-{lang}.png"; kept_pictures.save(file, lambda: B.picture(words, *map_(), C, units, lang, host), words, shown, lon, lat, C, units, lang, host, AROUND)
            with open(file, 'rb') as f: version = hashlib.sha256(f.read()).hexdigest()[:8]
            x[lang] = {'v': version, 'say': f"{figure} {words['say']}", 'note': f"{words['note']} {credits[lang]}"}
    return town, told

def places(out):
    """{town: its neighbourhoods}, from the file that the search box reads."""
    with open(f'{out}/neighbourhoods.json', encoding='utf8') as f: file = json.load(f)
    found, used = collections.defaultdict(list), collections.Counter()
    for name, en, _, i, lon, lat, *more in file['named']:
        town, part = [*file['places'][i], None][:2]; s = slug(name); used[town, s] += 1; n = used[town, s]
        found[town].append({'name': {'el': name, 'en': en or latin(name)}, 'part': part, 'at': (lat, lon), 'key': ','.join(str(v).removesuffix('.0') for v in (lat, lon)), 'slug': s if n == 1 else f'{s}-{n}', 'next': len(more) > 1})
    return found

def build(data, page, out, site, T, preview, town_pictures):
    """preview: the function of build_site.py that writes what apps read. town_pictures: the picture of each town, for a neighbourhood without one."""
    with open(f'{out}/towns.json', encoding='utf8') as f: towns = json.load(f)
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: about = json.load(f)['towns']
    C, found = B.palette(page), places(out)
    credit = lambda town, lang: f"{about[town]['credit'][lang].rstrip('.')}.{' ' + about[town]['licence'] + '.' if about[town]['licence'] else ''} {T['preview.area.osm'][lang]}"
    jobs = [(town, towns[town], areas, out, C, T, {lang: credit(town, lang) for lang in B.LANGS}, site.split('://')[1]) for town, every in found.items() for areas in [every[i:i + 45] for i in range(0, len(every), 45)]]
    jobs.sort(key=lambda j: -len(j[2])); told = collections.defaultdict(dict)      # the longest first, so that nobody waits for it at the end
    with multiprocessing.get_context('fork').Pool() as pool:
        for town, some in pool.imap_unordered(draw, jobs): told[town].update(some)
    kept_pictures.tidy()
    for town, areas in found.items():
        os.makedirs(f'{out}/pictures/{town}', exist_ok=True)
        with open(f'{out}/pictures/{town}/areas.json', 'w', encoding='utf8') as f: json.dump({a['key']: told[town][a['key']] for a in areas}, f, ensure_ascii=False, separators=(',', ':'))
        kind = town_files.shows(towns[town]); os.makedirs(f'{out}/{town}', exist_ok=True)
        for a in areas:
            x = told[town][a['key']]; name = f"{a['name']['el']}, {T[f'area.{town}']['el']}"; title = T[f'preview.title.{kind}']['el'].replace('{town}', name); picture, text = town_pictures[town], T[f'preview.text.{kind}']['el']
            if 'el' in x: picture, text = {'file': f"pictures/{town}/{a['slug']}-el.png?v={x['el']['v']}", 'alt': f"{name}. {x['el']['say']}"}, x['el']['say']
            to = f"../#{town}{'-' + a['part'] if a['part'] else ''}/area/{a['key']}"
            with open(f"{out}/{town}/{a['slug']}.html", 'w', encoding='utf8') as o: o.write(f'''<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(text)}">
{preview(title, text, picture)}<script>location.replace('{to}')</script></head><body><p><a href="{to}">{T['preview.open']['el']} / {T['preview.open']['en']}</a></p></body></html>
''')
