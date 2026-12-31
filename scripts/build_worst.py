"""The ten worst streets of a town to walk along: a page for each town, <out_dir>/worst/<town>.html, and the pictures to share. scripts/build_site.py runs it, and a new town needs nothing here.

The rule, the same for every town: the metres of a street where both sides were measured, and neither has a sidewalk of the width that the town's own headline asks for (1 m in Athens, 1.5 m
elsewhere). Somebody who walks there has no good side to change to. The street with the most such metres comes first.

- Only today's widths from a survey count. A planned width, one read from a drawing and an unknown side never do.
- A street is what "The whole street" on the map calls one: pieces of one name at most 300 m apart, without pedestrian streets and steps. The middle of a divided road is no side to walk on, so
  a stretch where that is one of the two sides is left out.
- A stretch whose sidewalks were rebuilt after the recording is left out (data/rebuilt/): how wide they are today is unknown.
- No list for a town with fewer than TOP such streets of LEAST m; where the source measures something else than the others ("compare" with "why" in data/towns/<town>.json); and where the street
  names must stay in a file of their own ("names"), because a list would join them to the widths.
- Where a source marks what is in the way, the page names it under each street, for the metres that count: at exact places in Chania, and in Athens by whole sides of blocks. It never changes the order. Nor do the schools and health services beside those metres, which
  the page names under the street (passes_by.py).

Search engines read it in English, and in Greek at /el/worst/<town>, which scripts/for_engines.py makes. What apps show beside a link is Greek at both.

It writes  worst/<town>.html               the address to send to people: apps read its preview, and each street leads to its card on the map, to "I can't pass here" and to the letter
           pictures/worst/<town>-<el|en>.png  the picture to send, 1080 x 1350, with all ten
           embed/worst/<town>.json            the list that other sites show in an article: /embed?town=<town>&list=worst, see site/embed.js
           <town>-question.json               the question for the municipal council with the first five, see build_question.py
           pictures/worst/<town>.png          the preview beside a link, 1200 x 630, in Greek as those of the towns are, with the first five
"""
from collections import defaultdict
import hashlib, html, json, math, os, re
from PIL import Image, ImageDraw
from shapely.geometry import LineString
import build_embed, build_promised, build_proposal, build_question, build_town_pictures as B, in_the_way, kept_pictures, own_finding, page_folds, passes_by, town_files
from address import SITE
from city_streets import pieces
from find_work import divided
from for_engines import NOINDEX
from latin import latin
from page_folds import fold, folds
from figures import figure, put

TOP, LEAST, FIRST = 10, 100, 5      # streets in a list, the metres that each must have, and the streets on the preview
TALL = 980                           # pixels: the height that the code for an article asks for. The longest list fits in it on a phone 320 wide, also in a wide font such as DejaVu Sans
WIDE, MAP = 1080, 320                # pixels: the picture to send, and the height of its map
FINE = 2                            # the map is drawn this many times larger and then made smaller

# ---- the list
def limit(t): return B.LIMITS.get(t['map'].get('walk_classes'), 1.5)

def said(pairs):
    """The widths on both sides of some stretches: (whether a sidewalk is missing somewhere, the narrowest, the widest, whether they are classes), all None where every one is missing."""
    found = [w for pair in pairs for w in pair]; there = [w for w in found if w['figure'] != 'none']      # a sidewalk in metres counts by its narrowest point
    if not there: return True, None, None, None
    low = [w['min_m'] for w in there]
    return len(there) < len(found), None if None in low else min(low), max(w['max_m'] if w['figure'] == 'class' else w['min_m'] for w in there), any(w['figure'] == 'class' for w in there)

def streets(rows, most):
    """Every street of a town with such metres, the worst first. rows: its stretches in the open dataset, most: the width in metres under which a sidewalk counts."""
    by, out = defaultdict(list), []
    for s in rows:
        if s['street_name'] and not s['on_foot'] and not s.get('rebuilt_by'): by[s['street_name']].append(s)
    for name, on in sorted(by.items()):
        k = math.cos(math.radians(on[0]['line'][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in s['line']]) for s in on]
        for group in pieces(range(len(on)), flat):
            here = [on[i] for i in group]; bad, read = [], 0
            for s in here:
                pair = B.sidewalks(s)
                if None in pair: continue
                others = [o['line'] for o in here if o is not s]
                if any(w['figure'] == 'none' and divided(s['line'], side, others) for w, side in zip(pair, ('left', 'right'))): continue
                read += s['length_m']
                if all(B.narrow(w, most) or w['figure'] == 'none' for w in pair): bad.append((s, pair))
            if not bad: continue
            sure = lambda pair: all(w['figure'] == 'none' for w in pair)
            out.append({'name': name, 'bad': sum(s['length_m'] for s, _ in bad), 'none': sum(s['length_m'] for s, p in bad if sure(p)), 'read': read, 'all': sum(s['length_m'] for s in here),
                        'widths': said([p for _, p in bad]), 'worst': max(bad, key=lambda x: (sure(x[1]), x[0]['length_m']))[0], 'lines': [(s['line'], sure(p)) for s, p in bad], 'sides': [(s['id'], side) for s, _ in bad for side in in_the_way.SIDES]})
    return sorted(out, key=lambda x: (-round(x['bad'], 1), x['name']))

def listed(t, rows):
    """The ten worst streets of a town, or None when it cannot have such a list."""
    if 'walk' not in t['map']['views'] or 'names' in t['map'] or t.get('compare', {}).get('why'): return None
    if any(w['kind'] != 'surveyed' for s in rows if not s['on_foot'] for w in B.sidewalks(s) if w): return None
    found = streets(rows, limit(t))[:TOP]
    return found if len(found) == TOP and found[-1]['bad'] >= LEAST else None

# ---- the words
def number(lang, v): return figure(v, lang)

class Words:
    def __init__(self, texts, lang, most, upto): self.texts, self.lang, self.most, self.upto = texts, lang, most, upto
    def __call__(self, key, **v): return put(self.texts[f'worst.{key}'][self.lang], self.lang, v)
    def rule(self): return self('rule.up_to' if self.upto else 'rule.under', w=number(self.lang, self.most))
    def name(self, x): return x['name'] if self.lang == 'el' else latin(x['name'])
    def widths(self, x):
        """The widths of a street where neither side is wide enough."""
        missing, low, high, classes = x['widths']; n = lambda v: number(self.lang, v)
        if high is None: return self('none')
        one = self('up_to' if self.upto else 'under', w=n(high)) if classes and not low else n(low) + ' ' + self('m') if low == high else self('between', a=n(low), b=n(high))
        return self('none_or', w=one) if missing or low == 0 else one

# ---- the pictures
def chart(rows, found, C, w, h):
    """The town in grey, and on it the ten streets with their places."""
    wide, high = w * FINE, h * FINE; image = Image.new('RGB', (wide, high), C['land']); d = ImageDraw.Draw(image)
    place, _ = B.window([('w1', 0, line) for x in found for line, _ in x['lines']], wide * .9, high * .84); at = lambda c: (place(c)[0] + wide * .05, place(c)[1] + high * .08)
    def draw(line, color, thick):
        p = [at(c) for c in line]
        if any(-50 < x < wide + 50 and -50 < y < high + 50 for x, y in p): d.line(p, color, thick, 'curve')
    for s in rows: draw(s['line'], C['line'], 2 * FINE)
    for x in reversed(found):
        for line, none in x['lines']: draw(line, C['w0' if none else 'w1'], 6 * FINE)
    taken, r, f = [], 15 * FINE, B.font(800, 19 * FINE)
    for n, x in enumerate(found, 1):      # beside each other where two streets meet
        long = max((l for l, _ in x['lines']), key=lambda l: LineString(l).length); points = [at(c) for l in [long, *(l for l, _ in x['lines'])] for c in [l[len(l) // 2]]]
        fits = lambda p: r < p[0] < wide - r and r < p[1] < high - r; free = lambda p: fits(p) and all(math.dist(p, q) > 2 * r for q in taken)
        spot = next((p for p in points if free(p)), None)
        if not spot:
            a, b = min(max(points[0][0], 2 * r), wide - 2 * r), min(max(points[0][1], 2 * r), high - 2 * r); round_it = [(a + k * r * math.cos(i * math.pi / 6), b + k * r * math.sin(i * math.pi / 6)) for k in (0, 2, 3, 4, 5, 6) for i in range(12)]
            spot = next((p for p in round_it if free(p)), (a, b))
        taken.append(spot); u, v = spot
        d.ellipse((u - r - FINE, v - r - FINE, u + r + FINE, v + r + FINE), C['land']); d.ellipse((u - r, v - r, u + r, v + r), C['ink']); d.text((u, v), str(n), C['land'], f, anchor='mm')
    return image.resize((w, h), Image.LANCZOS)

def few(image, C):
    """Few colours make a small file, and those of the page stay exactly as they are."""
    p = Image.new('P', (1, 1)); p.putpalette([v for c in C.values() for v in bytes.fromhex(c[1:])] + image.quantize(100, Image.Quantize.MEDIANCUT).getpalette()[:300])
    return image.quantize(palette=p, dither=Image.Dither.NONE)

def table(d, C, rows, left, right, top, step, size, m):
    """The streets, each with its place, its widths, its metres and a bar that shows how long that is."""
    most = max(x['bad'] for x in rows); big = B.font(800, size + 6)
    for n, x in enumerate(rows, 1):
        y = top + (n - 1) * step; metres = f"{x['metres']} {m}"; room = right - left - 46 - big.getlength(metres) - 20
        d.text((left, y + size * .62), str(n), C['soft'], B.font(800, size), anchor='lm'); d.text((right, y + size * .62), metres, C['w0'], big, anchor='rm')
        small = next(s for s in range(size, 9, -1) if B.font(800, s).getlength(x['name']) <= room); d.text((left + 46, y + size * .62), x['name'], C['ink'], B.font(800, small), anchor='lm')
        d.text((left + 46, y + size * 1.62), x['widths'], C['soft'], B.font(600, round(size * .72)), anchor='lm')
        end = left + 46 + (right - left - 46) * x['bad'] / most; cut = left + 46 + (right - left - 46) * x['none'] / most; low = y + size * 2.18
        d.rectangle((left + 46, low, end, low + 6), C['w1'])
        if x['none']: d.rectangle((left + 46, low, cut, low + 6), C['w0'])

def key(d, C, x, left, y, size):
    f = B.font(600, size)
    for color, text in (('w0', x['key.none']), ('w1', x['key.narrow'])):
        d.rectangle((left, y - 3, left + 28, y + 3), C[color]); d.text((left + 38, y), text, C['ink'], f, anchor='lm'); left += 38 + f.getlength(text) + 34

def tall(x, map_, C, host):
    W, H, S = WIDE, 1350, 48; image = Image.new('RGB', (W, H), C['sea']); d = ImageDraw.Draw(image); ink = C['ink']
    y = B.write(d, x['name'], S, 26, 800, (58, 30), W - 2 * S, 1, ink, 1.08); y = B.write(d, x['title'], S, y, 800, (46, 28), W - 2 * S, 1, C['w0'], 1.12)
    y = B.write(d, x['rule'], S, y + 6, 600, (25, 20), W - 2 * S, 1, ink, 1.22); key(d, C, x, S, 194, 21); image.paste(map_, (0, 222)); d.line((0, 222, W, 222), ink, 2); d.line((0, 222 + map_.height, W, 222 + map_.height), ink, 2)
    table(d, C, x['rows'], S, W - S, 222 + map_.height + 16, 68, 27, x['m'])
    d.rectangle((0, H - 96, W, H), C['land']); d.line((0, H - 96, W, H - 96), ink, 2); f = B.font(800, 24); d.text((W - S, H - 48), host, ink, f, anchor='rm')
    B.write(d, x['note'], S, H - 88, 600, (17, 12), W - 3 * S - f.getlength(host), 4, ink, 1.2)
    return few(image, C)

def broad(x, map_, C, host):
    W, H, S, P = B.WIDE, B.HIGH, B.SIDE, 640; image = Image.new('RGB', (W, H), C['sea']); d = ImageDraw.Draw(image); ink = C['ink']
    image.paste(map_, (P, 0)); low = H - 82; y = B.write(d, x['name'], S, 18, 800, (50, 26), P - 2 * S, 1, ink, 1.08)
    y = B.write(d, x['title'], S, y, 800, (36, 24), P - 2 * S, 1, C['w0'], 1.12); B.write(d, x['rule'], S, y + 4, 600, (20, 16), P - 2 * S, 2, ink, 1.2)
    table(d, C, x['rows'][:FIRST], S, P - S, 186, 72, 29, x['m'])
    d.rectangle((0, low, W, H), C['land']); d.line((0, low, W, low), ink, 2); f = B.font(800, 25); d.text((W - S, (low + H) / 2), host, ink, f, anchor='rm')
    B.write(d, x['note'], S, low + 8, 600, (17, 12), W - 3 * S - f.getlength(host), 3, ink, 1.2)
    return few(image, C)

def own():
    """This file, because kept_pictures.py only knows some of those that draw."""
    with open(__file__, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

def save(out, file, draw, *of):
    kept_pictures.save(f'{out}/{file}', draw, file, *of, own())      # with the name, because both kinds of picture are drawn from the same things
    with open(f'{out}/{file}', 'rb') as f: return f'{file}?v={hashlib.sha256(f.read()).hexdigest()[:8]}'

# ---- the page
def address(town, t, x, lang, then=''):
    """The card of the longest such stretch of a street on the map. then: what opens with it, as in site/share.js."""
    s = x['worst']; m = LineString(s['line']).interpolate(.5, normalized=True); part = f"-{x['part']}" if x['part'] else ''
    return f"{'/el' if lang == 'el' else '/'}#{town}{part}/{s['id']}/{m.y:.5f},{m.x:.5f}{then}"

def article(T, town, t, x, found):
    """What /embed shows of the list, in one language. The rule, the measured share and the credit are those of the picture. Links are relative, because the page may move."""
    return {'name': x['name'], 'title': x['title'], 'rule': x['rule'], 'keys': [['none', x['key.none']], ['narrow', x['key.narrow']]], 'm': x['m'], 'from': f"{x['measured']} {T('unread')} {x['credit']}",
            'rows': [{**r, 'href': '.' + address(town, t, s, T.lang)} for s, r in zip(found, x['rows'])]}

def code(T, town, x):
    """The box with the code for an article. The script of the page puts its own address in front, as Share.embed() does for the map."""
    esc = html.escape; frame = f'<iframe src="/embed?town={town}&amp;lang={T.lang}&amp;list=worst" title="{esc(x["name"])}: {esc(x["page"])}" width="100%" height="{TALL}" style="border:0" loading="lazy"></iframe>'
    return (f'<p>{esc(T("embed.lead"))}</p><label class="s" for="code-{T.lang}">{esc(T("embed.label"))}</label><textarea id="code-{T.lang}" class="code" readonly rows="5" spellcheck="false">{esc(frame)}</textarea>'
            f'<p class="act"><button class="copy-code" data-done="{esc(T.texts["sharing.embed_copied"][T.lang])}" data-failed="{esc(T("embed.by_hand"))}">{esc(T("embed.copy"))}</button></p><p class="told s" role="status"></p>')

def in_words(T, town, sides, exact, marks, year):
    """The sentence about what a source marks on some sides of a street. exact, marks: from in_the_way.py, for exact places and for whole sides of blocks. A town has one of them, or none."""
    if spots := in_the_way.named(exact, sides, T.texts, T.lang, town): return T('spots', all=spots).replace('..', '.')
    n, kinds = in_the_way.total(marks, sides)
    return T('marked', n=n, year=year, kinds=', '.join(T.texts[f'way.{k}.{town}'][T.lang] for k in kinds)) if n else ''

def content(T, town, t, x, found, file, about, sources, marked, note, beside):
    """beside: for each street the schools and health services that its metres on the list pass (passes_by.py). They stand under its name and never change the order. marked: for each street the sentence about what a source marks there, or nothing. note: the text that says what such marks are, or nothing."""
    esc = html.escape; most = found[0]['bad']; lang = T.lang; W = lambda key, **v: esc(T(key, **v)); shared = lambda key: esc(T.texts[key][lang])
    rows = ''
    for n, (s, r) in enumerate(zip(found, x['rows']), 1):
        way = f'<p class="marked">{esc(marked[n - 1])}</p>' if marked[n - 1] else ''
        bars = ''.join(f'<i class="{c}" style="width:{100 * v / most:.1f}%"></i>' for c, v in (('none', s['none']), ('narrow', s['bad'] - s['none'])) if v > 0)
        near = passes_by.line('', beside[n - 1], lambda k, **v: put(T.texts[f'question.text.{k}'][lang], lang, v), lang).removeprefix('. ')
        rows += (f'<li><details class="fold"><summary><span class="place">{n}</span><h2>{esc(r["name"])}</h2><b>{r["metres"]} {W("m")}</b><span class="bar" aria-hidden="true">{bars}</span>{f"<span class='s'>{esc(near)}</span>" if near else ""}</summary><div>'
                 f'<p class="widths">{esc(r["widths"][0].upper() + r["widths"][1:])}</p><p>{W("street", all=round(s["all"]), read=round(s["read"]), bad=r["bad"], missing=T("missing", none=r["none"]) if r["none"] else "")}</p>{way}<p class="act"><a class="first" href="{esc(address(town, t, s, lang, "/here"))}">{shared("cant-pass.button")}</a>'
                 f'<a href="{esc(address(town, t, s, lang, "/write"))}">{shared("cant-pass.write")}</a><a href="{esc(address(town, t, s, lang))}">{W("map")}</a></p></div></details></li>')
    notes = ''.join(f'<li>{v}</li>' for v in (W('note.street'), W('note.unknown'), W('note.clear'), *([esc(note)] if note else []), *([W('note.beside')] if any(beside) else []), W('note.who'), W('note.fix')))
    source = ''.join(f'<li><a href="{esc(s["url"])}">{esc(s["title" if lang == "en" else "title_el"])}</a></li>' for s in sources)
    return (f'<main lang="{lang}"{"" if lang == "en" else " hidden"}><p><a href="{"/el" if lang == "el" else "/"}#{town}">{W("back")}</a></p><h1>{esc(x["name"])}: {esc(x["page"])}</h1><p>{esc(x["rule"])} {W("lead")}</p>'
            f'<p class="s key"><span><i class="none"></i>{W("key.none")}</span><span><i class="narrow"></i>{W("key.narrow")}</span></p><ol>{rows}</ol><p class="s" style="margin-top:12px">{esc(x["measured"])}</p>'
            f'<h2>{W("share")}</h2><img src="/{esc(file)}" width="1080" height="1350" loading="lazy" alt="{esc(x["alt"])}"><p class="act"><button class="send first" hidden data-file="/{esc(file)}" data-name="{town}-worst.png" data-failed="{shared("sharing.not_sent")}">{shared("sharing.send")}</button>'
            f'<a href="/{esc(file)}" download="{town}-worst.png">{shared("sharing.save")}</a><button class="copy" data-done="{shared("sharing.copied")}">{W("copy")}</button></p><p class="said s" role="status"></p>'
            + folds(fold(W('own'), own_finding.line(T.texts, t['finding'], lang, why=False)) if 'finding' in t else '', fold(W('embed'), code(T, town, x)), fold(W('same'), f'<!-- others {lang} --><p><a href="{"/el" if lang == "el" else ""}/compare">{W("others")}</a></p>'), fold(W('how'), f'<ul>{notes}</ul>'), fold(W('sources'), f'<ul>{source}</ul><p class="s">{esc(about["coverage"][lang])} {esc(x["credit"])}</p>'))
            + f'<p style="margin-top:20px"><a href="{"/el" if lang == "el" else ""}/duel">{W("duel")}</a></p></main>\n')

def build(data, page, out, preview):
    """Write the lists, and give the towns that have one. preview: the function of build_site.py that writes what apps read."""
    texts, towns, C, host = town_files.texts(data, page), town_files.files(data), B.palette(page), SITE.split('://')[1]; there = []
    os.makedirs(f'{out}/worst', exist_ok=True); os.makedirs(f'{out}/embed/worst', exist_ok=True); os.makedirs(f'{out}/pictures/worst', exist_ok=True)
    # /worst without a town leads on to the page that has the lists of all towns. It takes the place of the bare template, which build_site.py copies with all of site/
    with open(f'{out}/worst.html', 'w', encoding='utf8') as f:
        f.write(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(texts["worst.title"]["en"])}</title>{NOINDEX}'
                f"<script>location.replace('/compare')</script></head><body><p><a href=\"/compare\">{html.escape(texts['compare.link']['en'])}</a> · <a href=\"/el/compare\" lang=\"el\">{html.escape(texts['compare.link']['el'])}</a></p></body></html>\n")
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    with open(f'{page}/worst.html', encoding='utf8') as f: template = page_folds.into(f.read())
    with open(f'{page}/index.html', encoding='utf8') as f: colours = ';'.join(f'--{k}:{v}' for k, v in re.findall(r'--(w0|w1|land|ink|soft|line|planned):(light-dark\([^)]*\))', f.read()))
    for town, t in towns.items():
        with open(f'{out}/data/v1/towns/{town}.json', encoding='utf8') as f: rows = town_files.inside(data, json.load(f)['stretches'])
        found = listed(t, rows)
        if not found and 'obstacles' in t['map']['views']:      # what is left at obstacles is no width of a sidewalk, so there is no list, but there are points to ask about
            with open(f'{out}/pictures/{town}.json', encoding='utf8') as f: build_question.save(out, town, build_question.at_obstacles(data, texts, town, t, json.load(f), index['towns'][town]))
            continue
        if not found and 'found' in t['map']:
            with open(f'{out}/pictures/{town}.json', encoding='utf8') as f: build_question.save(out, town, build_question.about_survey(texts, town, t, json.load(f), index['towns'][town]))
            continue
        if not found:
            with open(f'{out}/pictures/{town}.json', encoding='utf8') as f: told = json.load(f)
            build_question.save(out, town, build_promised.question(data, texts, town) or build_question.about_finding(texts, town, t, in_the_way.on_the_map(data, t), build_question.works_done(data, texts, town, False)) or build_question.about_measuring(data, texts, town, t) or build_question.about_plan_only(texts, town, t, told, rows, index['towns'][town], build_question.works_done(data, texts, town, False))); continue      # a question without a list: what a plan promised, or else what it finds, or else whether anything was measured
        there.append(town); parts = {}; centre = t.get('compare', {}).get('area') == 'centre'      # where only the centre was measured, the title says so
        about = index['towns'][town]
        if 'parts' in t['map']:
            with open(f"{data}/{t['map']['file']}.geojson", encoding='utf8') as f: parts = {x['properties']['id']: x['properties']['district'] for x in json.load(f)['features']}
        for x in found: x['part'] = parts.get(x['worst']['id'])
        cars = [s for s in rows if not s['on_foot']]; total = lambda some: sum(s['length_m'] for s in some) / 1000; read = total(s for s in cars if None not in B.sidewalks(s)); year = t['map'].get('surveyed') or ''
        exact, marks = in_the_way.exact(data, t), in_the_way.marks(data, t); near = passes_by.named(data, t, rows); beside = [passes_by.along(near, [i for i, _ in s['sides']]) for s in found]
        sources = [index['sources'][k] for k in sorted({w['source'] for s in cars for w in B.sidewalks(s) if w})]; main, word, file, shown_there = {}, {}, {}, {}
        drawn = [(x['name'], round(x['bad'], 1), x['none'], x['lines']) for x in found]; lines = [s['line'] for s in rows]
        for lang in B.LANGS:
            T = Words(texts, lang, limit(t), 'or less' in texts[f'headline.{town}']['en'] if f'headline.{town}' in texts else False)
            x = {'name': about['name'][lang], 'title': T('title.centre' if centre else 'title'), 'page': T('page.centre' if centre else 'page'), 'rule': T.rule(), 'm': T('m'), 'key.none': T('key.none'), 'key.narrow': T('key.narrow'),
                 'rows': [{'name': T.name(s), 'bad': round(s['bad']), 'metres': figure(round(s['bad']), T.lang), 'none': round(s['none']), 'widths': T.widths(s)} for s in found],
                 'measured': T('note_spots' if exact or marks else 'note', read=number(lang, round(read, 1)), all=number(lang, round(total(cars), 1)), year=T('year', y=year) if year.isdigit() else T('undated')),
                 'credit': f"{about['credit'][lang].rstrip('.')}.{' ' + about['licence'] + '.' if about['licence'] else ''}"}
            x['note'] = f"{x['measured']} {x['credit']}"; x['alt'] = f"{x['name']}. {x['title']}. {x['rule']} " + ' '.join(f"{n}. {r['name']}: {r['metres']} {x['m'].rstrip('.')}." for n, r in enumerate(x['rows'], 1)) + f" {x['note']}"
            file[lang] = save(out, f'pictures/worst/{town}-{lang}.png', lambda: tall(x, chart(rows, found, C, WIDE, MAP), C, host), x, drawn, lines, C, host)
            if lang == 'el': shown = save(out, f'pictures/worst/{town}.png', lambda: broad(x, chart(rows, found, C, B.WIDE - 640, B.HIGH - 82), C, host), x, drawn, lines, C, host)
            main[lang], word[lang] = content(T, town, t, x, found, file[lang], about, sources, [in_words(T, town, s['sides'], exact, marks, year) for s in found], T('note.spots', year=year) if exact else T('note.marked', year=year) if marks else '', beside), x; shown_there[lang] = article(T, town, t, x, found)
        build_embed.write(f'{out}/embed/worst/{town}.json', {**shown_there, 'colours': {'none': C['w0'], 'narrow': C['w1']}})
        x = word['el']; title = f"{x['name']}: {x['page']}"; say = f"{', '.join(r['name'] for r in x['rows'][:3])}. {x['rule']}" + (f" {t['finding']['el']}" if 'finding' in t else '')
        about_it = {l: Words(texts, l, limit(t), T.upto)('about.up_to' if T.upto else 'about.under', streets=', '.join(r['name'] for r in word[l]['rows'][:3]), w=number(l, limit(t))) for l in B.LANGS}
        fill = {'TITLE': html.escape(f"{word['en']['name']}: {word['en']['page']}"), 'DESCRIPTION': html.escape(about_it['en']), 'DESCRIPTION_EL': html.escape(about_it['el']), 'PREVIEW': preview(title, say, {'file': shown, 'alt': x['alt']}).strip(), 'COLOURS': colours, 'CONTENT': main['en'] + main['el'],
                'OTHER_EN': html.escape(texts['language.other']['en']), 'OTHER_EL': html.escape(texts['language.other']['el'])}
        with open(f'{out}/worst/{town}.html', 'w', encoding='utf8') as f: f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda m: fill[m[1]], template))
        # "Share this town" on the map leads to the list
        with open(f'{out}/pictures/{town}.json', encoding='utf8') as f: told = json.load(f)
        for lang in B.LANGS: told[lang]['worst'] = f'worst/{town}'
        rated, sides = in_the_way.rated(data, t), [e for x in found[:FIRST] for e in x['sides']]; marked = in_the_way.total(in_the_way.told(marks, rated), sides); poor = in_the_way.poor(rated, sides); slopes = in_the_way.ramps_on(in_the_way.ramps(data, t), [i for x in found[:FIRST] for i, _ in x['sides']])
        done = build_question.works_done(data, texts, town, True); path = in_the_way.guides_on_wide(data, page, t)
        build_question.save(out, town, {lang: build_question.text(texts, lang, town, told[lang], {**word[lang], 'rows': [{**r, 'beside': b} for r, b in zip(word[lang]['rows'][:FIRST], beside)]}, number(lang, limit(t)), T.upto, marked, year, in_the_way.named(exact, [e for x in found[:FIRST] for e in x['sides']], texts, lang, town), slopes, poor, t.get('finding'), in_the_way.parked_on(in_the_way.parked(data, t), sides), [figure(m / 1000, lang, 1) for m in path], build_question.about_plan(texts, lang, t, build_question.about_works(data, texts, lang, town)), in_the_way.on_the_map(data, t), build_question.city_check(texts, lang, t), done[lang], town_files.counted(town_files.works(data, rows), texts, lang)) for lang in B.LANGS})
        if 'parts' in t['map']: build_proposal.build(data, texts, town, t, about, out, near)      # for the council of each district
        with open(f'{out}/pictures/{town}.json', 'w', encoding='utf8') as f: json.dump(told, f, ensure_ascii=False, separators=(',', ':'))
    for town in there:      # each list leads to the others, because /compare does not rank all of these towns
        with open(f'{out}/worst/{town}.html', encoding='utf8') as f: whole = f.read()
        for lang in B.LANGS:
            others = sorted((index['towns'][o]['name'][lang], o) for o in there if o != town); mark = f'<!-- others {lang} -->'; assert whole.count(mark) == 1, town
            whole = whole.replace(mark, '<ul>' + ''.join(f'<li><a href="/worst/{o}">{html.escape(name)}</a></li>' for name, o in others) + '</ul>')
        with open(f'{out}/worst/{town}.html', 'w', encoding='utf8') as f: f.write(whole)
    return there
