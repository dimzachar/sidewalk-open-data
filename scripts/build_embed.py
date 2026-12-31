"""The map of one town or street that other sites can show in an article: <out_dir>/embed.html, and what it reads, <out_dir>/embed/.
scripts/build_town_pictures.py calls save() for every town, so the figure, the colours and the legend are those of the town's picture, and a new town needs nothing here.
scripts/build_site.py calls build() after that.

embed/<town>.json   el, en: the words. keys: the legend. lines: the streets, by colour and side. box: west, south, east, north. index: the terms and sources that
                    site/picture.js needs for the sentence about one street. names: the file with the street names, for a town that keeps them apart
embed/street.json   the texts of that sentence, which only the map of a street needs
"""
import json, re
from shapely.geometry import LineString

NEAR = .000007      # degrees, about 0.7 m: how far a line may move when it loses points
ORDER = ('unknown', 'w3', 'w2', 'w1', 'w0')       # what is drawn last is on top, as on the picture
# Every other page stays out of other sites, so that nobody can lay a page of their own over its buttons. The embed page may load only from here: no fonts, no cookies, no counters.
# "!" takes away what the first rule has set. Cloudflare would otherwise join the two, and the stricter would win.
HEADERS = '''/*
  Content-Security-Policy: frame-ancestors 'self'
/embed
  ! Content-Security-Policy
  Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors *
'''

def write(path, x):
    with open(path, 'w', encoding='utf8') as f: json.dump(x, f, ensure_ascii=False, separators=(',', ':'))

def joined(lines):
    """The lines of each colour and side, with those that follow each other made into one: {(colour, side): [line]}"""
    found = {}
    for colour, side, line in lines:
        own = found.setdefault((colour, side), [])
        if own and own[-1][-1] == line[0]: own[-1] += line[1:]
        else: own.append(list(line))
    return found

def packed(lines):
    """n: the points of each line. d: longitude and latitude in millionths of a degree, each point as the step from the one before it."""
    out = []; groups = joined(lines)
    for colour, side in sorted(groups, key=lambda k: (ORDER.index(k[0]), k[1])):
        n, d, x, y = [], [], 0, 0
        for line in groups[colour, side]:
            points = [(round(a * 1e6), round(b * 1e6)) for a, b in LineString(line).simplify(NEAR).coords]; n.append(len(points))
            for a, b in points: d += [a - x, b - y]; x, y = a, b
        out.append({'c': colour, 's': side, 'n': n, 'd': d})
    return out

def dated(T, lang, t):
    """What the card of a street says of the date of its widths, as a sentence, because an article is read years later. Often it is that of the plan, which does not say when somebody measured.
    Nothing for a plan's own widths, and nothing where several sources have a year each (Chalandri): the credit names those."""
    if 'surveyed' not in t or 'visits' in t: return ''
    kind = 'blocks' if 'obstacles' in t['views'] else t.get('walk_classes') or ('' if 'walk' in t['views'] else 'road')
    return ' ' + T['embed.dated'][lang].replace('{source}', T[f"survey.{t['surveyed']}{'.' * bool(kind)}{kind}"][lang])

def save(out, town, t, lines, box, words, C, about, sources, T):
    write(f'{out}/embed/{town}.json', {
        **{lang: {**{k: x[k] for k in ('name', 'figure', 'say', 'band', 'credit')}, 'note': x['note'] + dated(T, lang, t)} for lang, x in words.items()},
        'keys': [{'c': c, **{lang: x['keys'][i][1] for lang, x in words.items()}} for i, (c, _) in enumerate(words['el']['keys'])],
        'colours': {c: C[c] for c in ORDER}, 'box': [box[0][0], box[1][0], box[0][1], box[1][1]], 'lines': packed(lines),
        'index': {'towns': {town: {k: about[k] for k in ('licence', 'openstreetmap')}}, 'sources': {n: {k: sources[n][k] for k in ('title', 'title_el', 'published') if k in sources[n]} for n in about['sources']}},
        **({'names': t['names'] + '.json'} if 'names' in t else {})})

def build(page, out, T):
    with open(f'{page}/embed.html', encoding='utf8') as f: html = f.read()
    with open(f'{page}/index.html', encoding='utf8') as f: colours = dict(re.findall(r'--(\w+):light-dark\((#\w{6}),', f.read()))
    own = {k: v for k, v in T.items() if k.startswith(('embed.', 'zoom.')) and k != 'embed.dated'}
    for mark, text in (('__COLOURS__', ';'.join(f'--{k}:{colours[k]}' for k in ('ink', 'soft', 'land', 'line', 'planned', 'w0'))), ('__TEXT__', json.dumps(own, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))):
        assert html.count(mark) == 1; html = html.replace(mark, text)
    with open(f'{out}/embed.html', 'w', encoding='utf8') as f: f.write(html)
    write(f'{out}/embed/street.json', {k: v for k, v in T.items() if k.startswith(('sharing.', 'walk.', 'width.')) or k in ('road', 'source', 'm', 'card.stretch', 'card.unnamed')})
    with open(f'{out}/_headers', 'a') as f: f.write(HEADERS)
