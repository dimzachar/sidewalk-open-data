"""Write the page on which two streets or two neighbourhoods meet and the one with the worse sidewalks wins a crown, <out_dir>/duel.html, and the small pages behind its links. scripts/build_site.py runs it
after build_homes.py, whose files the page reads. site/duel.js does the comparing in the browser, so nothing is stored and a new town needs nothing here.

duel/<town>-<level>.html   what a challenge leads through, /duel/athens-80?a=<street>. Apps read its preview, and a browser goes on to the page. A file, so it never starts the Worker
duel/result.html           the same for a game that was played, /duel/result?a=<street>&b=<street>, and duel/result/areas.html for one between neighbourhoods
pictures/duel/<town>-<level>.png, pictures/duel/result.png   their pictures, in Greek, as those of the towns are

build_duel_areas.py writes the pages and pictures of the neighbourhoods, whose links are /duel/<town>/<neighbourhood>.
A preview with the street's own figure would need the Worker for every opening of a link, or a file for each of all streets. A level stands for many streets instead, and says only what is
true of each of them: "80" is at least 80% of the sidewalks narrow or missing, "none" at least 95% missing, and "any" says nothing about the street.
Only towns whose sidewalks are measured today have them. The limit for "narrow" is the town's own, in the words of site/text/homes.json.
"""
import functools, hashlib, html, json, os, re
from PIL import Image, ImageDraw
import build_homes, build_town_pictures as B, kept_pictures, page_folds, town_files
from address import SITE
from page_folds import fold, folds

NONE, SHARES = 95, (100, 90, 80, 70, 60, 50)      # percent, the highest first
MARGIN = 5      # points that are no difference, as MARGIN in site/duel.js
BOX = ('loading', 'not_loaded', 'none', 'only_town', 'missing', 'missing_why', 'hood', 'sources', 'undated')      # texts of /homes that this page has too
WIDE, HIGH, SIDE = 1200, 630, 48
CROWN = ((0, 3), (10, 14), (20, 0), (30, 14), (40, 3), (36, 23), (4, 23))

# ---- the pictures
def crown(d, x, y, size, color):
    """A crown of so many pixels in width."""
    k = size / 40; d.polygon([(x + a * k, y + b * k) for a, b in CROWN], color); d.rectangle((x + 4 * k, y + 26 * k, x + 36 * k, y + 30 * k), color)

def lane(d, C, x, share, level):
    """A street from above, 250 pixels wide: the road, and a sidewalk on each side of which so much is narrow or missing. None is the street that nobody knows yet."""
    top, low, walk = 128, 500, 34
    d.rectangle((x + walk, top, x + 250 - walk, low), C['soft'] if share is not None else C['unknown'])
    for y in range(top + 14, low - 20, 58): d.rectangle((x + 122, y, x + 128, y + 30), C['land'])
    for left in (x, x + 250 - walk):
        if share is None:
            for y in range(top, low, 26): d.rectangle((left, y, left + walk, y + 14), C['unknown'])
        else:
            cut = top + (low - top) * share / 100; d.rectangle((left, top, left + walk, cut), C['w0' if level == 'none' else 'w1'])
            if cut < low: d.rectangle((left, cut, left + walk, low), C['w3'])

def picture(x, C, host):
    """x: the words. share is None on a picture that says nothing about a street."""
    image = Image.new('RGB', (WIDE, HIGH), C['sea']); d = ImageDraw.Draw(image); ink = C['ink']; right = 620
    d.rectangle((0, HIGH - 74, WIDE, HIGH), C['land']); d.line((0, HIGH - 74, WIDE, HIGH - 74), ink, 2)
    y = B.write(d, x['title'], SIDE, 40, 800, (56, 36), right - SIDE - 30, 4, ink, 1.08)
    if x['share'] is not None:
        big = B.font(800, 128); before, _, figure = x['figure'].rpartition(' ')
        low = HIGH - 74 - 26; lines = B.fold(x['say'], B.font(600, 28), right - SIDE - 30); top = low - len(lines) * 34
        if x['level'] == 'none': B.write(d, x['say'], SIDE, y + 40, 800, (64, 36), right - SIDE - 30, 4, C['w0'], 1.06)
        elif figure:
            B.write(d, x['say'], SIDE, top, 600, (28, 22), right - SIDE - 30, 3, ink, 1.2); box = big.getbbox(figure, anchor='ls'); d.text((SIDE - box[0], top - 22), figure, C['w0'], big, anchor='ls')
            if before: d.text((SIDE, top - 22 - 118), before, ink, B.font(600, 28), anchor='ls')
    else: B.write(d, x['say'], SIDE, max(y + 24, 330), 600, (32, 24), right - SIDE - 30, 4, ink, 1.2)
    lanes = (right + 20, right + 20 + 250 + 32)
    for at, name, share in ((lanes[0], x['mine'], x['share']), (lanes[1], x['yours'], None)):
        size = next(n for n in range(28, 11, -1) if B.font(800, n).getlength(name) <= 262); d.text((at + 125, 98), name, ink, B.font(800, size), anchor='mm'); lane(d, C, at, share, x['level'])
        if share is None: d.text((at + 125, 315), '?', ink, B.font(800, 170), anchor='mm')
    crown(d, lanes[0] + (125 if x['share'] is not None else 266) - 38, 14, 76, ink)
    f = B.font(800, 25); d.text((WIDE - SIDE, HIGH - 37), host, ink, f, anchor='rm')
    B.write(d, x['credit'], SIDE, HIGH - 62, 600, (17, 12), WIDE - 3 * SIDE - f.getlength(host), 3, ink, 1.2) if x['credit'] else None
    few = Image.new('P', (1, 1)); few.putpalette([v for c in C.values() for v in bytes.fromhex(c[1:])] + image.quantize(60, Image.Quantize.MEDIANCUT).getpalette()[:180])
    return image.quantize(palette=few, dither=Image.Dither.NONE)

@functools.cache
def _own():
    """This file, because kept_pictures.py only knows the other two that draw."""
    with open(__file__, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

# ---- the small pages
def small(name, title, about, picture, preview, texts, keys):
    """keys: the streets that the address may hold."""
    return f'''<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<meta name="robots" content="noindex"><meta name="description" content="{html.escape(about)}">
{preview(title, about, picture)}<script>
const q=new URLSearchParams(location.search),streets={json.dumps(keys)}.filter(k=>/^[a-z-]+,(n,)?[-\\d.]+,[-\\d.]+$/.test(q.get(k)||'')).map(k=>k+'='+q.get(k)).join('&');
location.replace('/duel'+(streets?'#'+streets:''));
</script></head><body><p><a href="/duel">{html.escape(texts['duel.link']['el'])} / {html.escape(texts['duel.link']['en'])}</a></p></body></html>
'''

def links(out, texts, known, about, C, preview):
    os.makedirs(f'{out}/duel', exist_ok=True); os.makedirs(f'{out}/pictures/duel', exist_ok=True); host = SITE.split('://')[1]
    T = lambda key, **v: B.words(texts, 'el', key, v); both = lambda key: f"{texts[key]['el']} {texts[key]['en']}"
    def write(name, title, text, words, keys):
        words = {'title': title, 'level': None, 'share': None, 'figure': '', 'mine': '', 'yours': '', 'credit': '', **words}; file = f'{out}/pictures/duel/{name}.png'
        kept_pictures.save(file, lambda: picture(words, C, host), words, C, host, _own())
        with open(file, 'rb') as f: version = hashlib.sha256(f.read()).hexdigest()[:8]
        alt = ' '.join(f"{w.rstrip('.')}." if w[-1] not in ';?' else w for w in (words['title'], f"{words['mine']}: {words['figure']} {words['say']}" if words['mine'] else words['say']) if w)
        with open(f'{out}/duel/{name}.html', 'w', encoding='utf8') as f: f.write(small(name, title, text, {'file': f'pictures/duel/{name}.png?v={version}', 'alt': alt}, preview, texts, keys))
    write('result', T('duel.preview.result'), both('duel.preview.result_about'), {'say': texts['duel.preview.result_about']['el']}, ['a', 'b'])
    for folder in ('duel', 'pictures/duel'): os.makedirs(f'{out}/{folder}/result', exist_ok=True)
    write('result/areas', T('duel.preview.area_result'), both('duel.preview.area_result_about'), {'say': texts['duel.preview.area_result_about']['el']}, ['a', 'b'])
    for town, t in known.items():
        if not t['how']: continue
        narrow = T(f"homes.{'bad' if t['marks'] else 'only'}.{t['reach']}", w=f"{t['limit']:.2f}".removesuffix('0')); credit = f"{about[town]['credit']['el'].rstrip('.')}.{' ' + about[town]['licence'] + '.' if about[town]['licence'] else ''}"
        for level in (*(['none'] if t['marks'] else []), *SHARES, 'any'):
            if level == 'none': words = {'share': 100, 'say': T('duel.picture.none')}
            elif level == 'any': words = {'say': T('duel.picture.any')}
            else: words = {'share': level, 'figure': T('duel.picture.least', n=level) if level < 100 else '100%', 'say': texts['duel.picture.of']['el'].replace('{w}', narrow)}      # not with T(), which writes the full stop of "μ." as a decimal comma
            title = T('duel.title'); name = t['name']['el']
            claim = f"{name}: {words['figure']} {words['say']}. " if level not in ('none', 'any') else f"{name}: {words['say']}. " if level == 'none' else ''
            write(f'{town}-{level}', title, claim + both('duel.preview.about'), {**words, 'level': level, 'mine': name, 'yours': T('duel.picture.yours'), 'credit': credit if words.get('share') is not None else ''}, ['a'])

# ---- the page
def content(texts, lang, shown):
    """shown: the end of the address of a game between two neighbourhoods to look at, or nothing."""
    esc = html.escape; T = lambda key: esc(texts[f'duel.{key}'][lang].replace('{n}', str(MARGIN)))
    notes = ''.join(f'<li>{T("note." + k)}</li>' for k in ('rounds', 'limit', 'unknown', 'fair', 'area', 'clear', 'link'))
    look = f'<p class="intro"><a href="{esc(shown)}">{T("example")}</a></p>' if shown else ''
    return (f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p><h1>{T("title")}</h1><p class="intro">{T("lead")}</p><div class="tool"></div>{look}<noscript><p>{T("script")}</p></noscript>'
            + folds(fold(T('how'), f'<ul>{notes}</ul>')) + f'<p class="s"><a href="homes">{esc(texts["homes.link"][lang])}</a> · <a href="compare">{esc(texts["compare.link"][lang])}</a></p>')

def build(data, page, out, known, preview):
    """known: what build_homes.py knows about each town. preview: the function of build_site.py that writes what apps read."""
    texts, C = town_files.texts(data, page), B.palette(page)
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: about = json.load(f)['towns']
    towns = {}
    for town, t in known.items():
        with open(f'{out}/homes/{town}.json', encoding='utf8') as f: x = json.load(f)
        towns[town] = {**t, **{k: x[k] for k in ('how', 'limit', 'reach', 'marks')}}
    links(out, texts, towns, about, C, preview)
    words = {k.removeprefix('duel.'): v for k, v in texts.items() if k.startswith('duel.') and not k.startswith(('duel.note.', 'duel.preview.', 'duel.picture.')) and k not in ('duel.link', 'duel.example')}
    words |= {k: texts[f'homes.{k}'] for k in (*BOX, 'known', 'key.foot')} | {k.removeprefix('homes.'): v for k, v in texts.items() if k.startswith(('homes.bad.', 'homes.only.'))}
    script = json.dumps({'towns': {n: {k: t[k] for k in ('name', 'parts', 'names', 'how') if t.get(k)} for n, t in towns.items()}, 'text': words, 'levels': {'none': NONE, 'shares': SHARES}}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    # the same box on /compare, for the visitor's own street: fetched when a town is opened there (site/my-street.js)
    with open(f'{out}/my-street.json', 'w', encoding='utf8') as f:
        json.dump({'towns': {n: {k: t[k] for k in ('name', 'parts', 'names') if t.get(k)} for n, t in towns.items()}, 'text': {k: texts[f'homes.{k}'] for k in BOX} | {'yours': texts['duel.box']}}, f, ensure_ascii=False, separators=(',', ':'))
    with open(f'{page}/index.html', encoding='utf8') as f: colours = ';'.join(f'--{k}:{v}' for k, v in re.findall(r'--(w0|w1|w3|unknown|ped|land|sea|ink|soft|line|planned):(light-dark\([^)]*\))', f.read()))
    shown = build_homes.example(out)
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, l, shown)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/duel.html', encoding='utf8') as f: template = page_folds.into(f.read())
    with open(f'{out}/duel/result.html', encoding='utf8') as f: shown = re.search(r'pictures/duel/result\.png\?v=\w+', f.read())[0]
    esc = html.escape
    fill = {'TITLE': esc(texts['duel.title']['en']), 'DESCRIPTION': esc(texts['duel.lead']['en']), 'SITE': SITE, 'CONTENT': main, 'KNOWN': script, 'COLOURS': colours,
            'PREVIEW': preview(texts['duel.title']['en'], texts['duel.lead']['en'], {'file': shown, 'alt': ''}).strip(),
            'OTHER_EN': esc(texts['language.other']['en']), 'OTHER_EL': esc(texts['language.other']['el'])}
    with open(f'{out}/duel.html', 'w', encoding='utf8') as f: f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]], template))
