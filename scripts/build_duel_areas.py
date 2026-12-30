"""The link of every neighbourhood that can play on /duel, /duel/<town>/<neighbourhood>, and the picture that apps show beside it. scripts/build_site.py runs it after build_area_pages.py.

- <out_dir>/duel/<town>/<slug>.html leads on to /duel with that neighbourhood as the challenger. A file, so it never starts the Worker.
- <out_dir>/pictures/duel/<town>/<slug>.png is the picture, in Greek as those of the towns are: its name, its figure, its circle, and a second circle that is still empty.

There are few enough neighbourhoods for a file each, so the figure is their own. It and the map are those of the neighbourhood's own picture (build_area_pages.py), and only the
neighbourhoods that have one can play, because site/duel.js asks for as much to be measured. A new town needs nothing here.
"""
import functools, hashlib, html, json, multiprocessing, os
from PIL import Image, ImageDraw
import build_area_pages as A, build_town_pictures as B, kept_pictures, town_files
from address import SITE
from build_duel import HIGH, SIDE, WIDE, crown

WORSE = 50      # percent: from here on the challenger says that it is worse, as the last of SHARES in build_duel.py
ROUND, FOOT, RIGHT = 262, 92, 628      # pixels: the circles, the strip below, and where the first circle starts

@functools.cache
def _own():
    """This file, because kept_pictures.py only knows some of those that draw."""
    with open(__file__, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

def disc(file):
    """The circle of a neighbourhood's own picture."""
    middle = B.PANEL + (B.WIDE - B.PANEL) / 2, (B.HIGH - B.FOOT) / 2; r = A.AROUND * A.frame()[2] / B.FINE - 3      # without the dashes around it
    with Image.open(file) as f: return f.convert('RGB').crop([round(v) for v in (middle[0] - r, middle[1] - r, middle[0] + r, middle[1] + r)]).resize((ROUND, ROUND), Image.LANCZOS)

def picture(x, file, C, host):
    image = Image.new('RGB', (WIDE, HIGH), C['sea']); d = ImageDraw.Draw(image); ink, width = C['ink'], RIGHT - SIDE - 30
    d.rectangle((0, HIGH - FOOT, WIDE, HIGH), C['land']); d.line((0, HIGH - FOOT, WIDE, HIGH - FOOT), ink, 2)
    B.write(d, x['title'], SIDE, 36, 800, (52, 36), width, 4, ink, 1.08)
    f = B.font(600, 26); lines = B.fold(x['say'], f, width); top = HIGH - FOOT - 24 - len(lines) * 32; big = B.font(800, 128)
    B.write(d, x['say'], SIDE, top, 600, (26, 20), width, 4, ink, 1.2); d.text((SIDE - big.getbbox(x['figure'], anchor='ls')[0], top - 16), x['figure'], C['w0'], big, anchor='ls')
    mask = Image.new('L', (ROUND * 4, ROUND * 4)); ImageDraw.Draw(mask).ellipse((0, 0, ROUND * 4 - 1, ROUND * 4 - 1), 255); mask = mask.resize((ROUND, ROUND), Image.LANCZOS); high = 190
    for left, name, inner in ((RIGHT, x['mine'], disc(file)), (WIDE - 24 - ROUND, x['yours'], Image.new('RGB', (ROUND, ROUND), C['land']))):
        size = next((n for n in range(28, 11, -1) if B.font(800, n).getlength(name) <= ROUND), 11); d.text((left + ROUND / 2, high - 28), name, ink, B.font(800, size), anchor='mm')
        ring = Image.new('RGB', (ROUND + 8, ROUND + 8), ink); image.paste(ring, (left - 4, high - 4), mask.resize((ROUND + 8, ROUND + 8), Image.LANCZOS)); image.paste(inner, (left, high), mask)
    d.text((WIDE - 24 - ROUND / 2, high + ROUND / 2), '?', ink, B.font(800, 170), anchor='mm'); crown(d, RIGHT + ROUND / 2 - 38, 66, 76, ink)
    f = B.font(800, 25); d.text((WIDE - SIDE, HIGH - FOOT / 2), host, ink, f, anchor='rm'); B.write(d, x['note'], SIDE, HIGH - FOOT + 9, 600, (17, 11), WIDE - 3 * SIDE - f.getlength(host), 4, ink, 1.2)
    few = Image.new('P', (1, 1)); few.putpalette([v for c in C.values() for v in bytes.fromhex(c[1:])] + image.quantize(100, Image.Quantize.MEDIANCUT).getpalette()[:300])
    return image.quantize(palette=few, dither=Image.Dither.NONE)

def draw(job):
    """The picture of one neighbourhood, and the version of it that its address holds."""
    file, x, own, C, host = job
    with open(own, 'rb') as f: shown = hashlib.sha256(f.read()).hexdigest()
    kept_pictures.save(file, lambda: picture(x, own, C, host), 'duel', x, shown, C, host, _own())
    with open(file, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()[:8]

def build(data, page, out, preview):
    """preview: the function of build_site.py that writes what apps read."""
    texts, C, host = town_files.texts(data, page), B.palette(page), SITE.split('://')[1]; T = lambda key: texts[key]['el']; both = lambda key: f"{texts[key]['el']} {texts[key]['en']}"
    jobs, pages = [], []
    for town, areas in A.places(out).items():
        with open(f'{out}/pictures/{town}/areas.json', encoding='utf8') as f: told = json.load(f)
        for a in areas:
            x = told[a['key']]
            if 'el' not in x: continue
            figure, say = x['el']['say'].split(' ', 1); name = a['name']['el']; path = f"duel/{town}/{x['slug']}"; worse = not figure.startswith('<') and int(figure[:-1]) >= WORSE
            title = T('duel.area.title' if worse else 'duel.preview.area_low')
            for folder in (f'{out}/duel/{town}', f'{out}/pictures/duel/{town}'): os.makedirs(folder, exist_ok=True)
            jobs.append((f'{out}/pictures/{path}.png', {'title': title, 'figure': figure, 'say': say, 'mine': name, 'yours': T('duel.picture.area_yours'), 'note': x['el']['note']}, f"{out}/pictures/{town}/{x['slug']}-el.png", C, host))
            pages.append((path, title, f"{name}, {T(f'area.{town}')}: {figure} {say.rstrip('.')}.", f"/duel#a={town},n,{a['key']}"))
    with multiprocessing.get_context('fork').Pool() as pool: versions = pool.map(draw, jobs, 8)
    for (path, title, claim, to), v in zip(pages, versions):
        about = f"{claim} {both('duel.preview.area_about')}"
        with open(f'{out}/{path}.html', 'w', encoding='utf8') as f: f.write(f'''<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<meta name="robots" content="noindex"><meta name="description" content="{html.escape(about)}">
{preview(title, about, {'file': f'pictures/{path}.png?v={v}', 'alt': f'{title.rstrip(".")}. {claim}'})}<script>location.replace('{to}')</script></head><body><p><a href="{to}">{html.escape(T('duel.link'))} / {html.escape(texts['duel.link']['en'])}</a></p></body></html>
''')
