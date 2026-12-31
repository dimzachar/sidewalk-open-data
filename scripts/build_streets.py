"""Write every town's streets and widths as text, for people who cannot read the map: <out_dir>/streets.html and <out_dir>/streets/<language>/<town>...
scripts/build_site.py runs it, from the open dataset that build_open_data.py has just written, so a new town is in it by itself.

/streets                          the towns, in both languages
/streets/<en|el>/<town>           how to read the tables, sources, terms, and where each street is
/streets/<en|el>/<town>/<n>       the tables. A town with "parts", as Athens, has <part>-<n>. scripts/pack_tables.py then puts several in one file

- A page ends after ROWS rows, so that it stays small on a phone, and a street with a name is never split. Cloudflare's free plan takes 20,000 files
  for the whole site, so there can be no page for each of the 21,000 streets.
- Stretches that follow each other with the same widths on the same sides make one row. No width is averaged, rounded or filled in.
- Every width says where it comes from. A side that no source describes says unknown. A kind of width that a town lacks altogether has no column:
  the town's page says that it is unknown. A street with nothing planned or estimated has no column for that either.
- The title of a page says what the town has: sidewalks, roads or only planned widths. The figure of a town is the one on its picture (build_town_pictures.py).
- A town whose street names have terms of their own ("names" in its file) gets them from the visitor's browser, as on the map. They are never in one file with its widths.
"""
import html, json, math, os, re, unicodedata
from collections import defaultdict
import again, for_engines, nameless, page_folds, side_by_side, town_files
from build_legal import operator
from build_open_data import middle
from figures import figure, put
from page_folds import fold, folds
from latin import voiced

ROWS = 200
LANGS = ('en', 'el')
KINDS = ('surveyed', 'study', 'outline', 'property_lines', 'city_plan', 'proposal', 'openstreetmap', 'estimated')
COLUMNS = ('sidewalk', 'road', 'street', 'planned', 'estimated')
COLUMN = {'sidewalk': 'sidewalk', 'sidewalk_at_obstacles': 'sidewalk', 'road': 'road', 'street': 'street', 'between_buildings': 'estimated'}      # a new part stops the build here
NAMES = '''<script>
// these names have terms of their own, so they are fetched beside the widths and never stored with them
fetch('/__FILE__.json').then(r=>r.json()).then(n=>{for(const a of document.querySelectorAll('a[data-id]'))if(n[a.dataset.id]){const s=document.createElement('span');s.lang='el';s.textContent=n[a.dataset.id];a.append(', ',s)}}).catch(()=>{})
</script>'''

def column(w):
    """Which column a width belongs to. A planned width never stands beside today's."""
    return 'planned' if w['state'] == 'planned' else COLUMN[w['part']]

def said(s):
    """What the sources say about a stretch, by compass side, so that it does not matter which way its line is drawn."""
    face = {'left': s['left_faces'], 'right': s['right_faces'], None: None}
    widths = frozenset((column(w), w['part'], face[w['side']], w['kind'], w['figure'], w['min_m'], w['max_m'], (w['as_published'] or '')[:1] in ('≤', '≥')) for w in s['widths'])
    return s['on_foot'], frozenset((s['left_faces'], s['right_faces'])), widths, s.get('rebuilt_by'), s.get('rebuilt_part')

ends = lambda s: [tuple(round(v, 5) for v in s['line'][k]) for k in (0, -1)]       # about a metre

def rows(stretches, crossing):
    """The parts of one street: runs of stretches that say the same, in the order of the street. crossing: the street names at each junction."""
    at = defaultdict(list)
    for s in stretches:
        for e in set(ends(s)): at[e].append(s)
    free, out = {s['id']: s for s in stretches}, []
    def follow(s, end):
        """The stretches after s, as long as exactly one follows and it says the same."""
        run = []
        while len(at[end]) == 2:
            nxt = next(x for x in at[end] if x['id'] != s['id'])
            if nxt['id'] not in free or said(nxt) != said(s): break
            del free[nxt['id']]; run.append(nxt)
            a, b = ends(nxt); s, end = nxt, b if a == end else a
        return run, end
    for s in stretches:
        if s['id'] not in free: continue
        del free[s['id']]
        a, b = ends(s)
        back, first = follow(s, a); on, last = follow(s, b)
        run = [*reversed(back), s, *on]; own = s['street_name']
        names = [next(iter(sorted(crossing.get(e, set()) - {own}, key=order)), None) for e in (first, last)]
        out.append({'run': run, 'ends': names, 'first': first, 'last': last, 'length': sum(x['length_m'] for x in run), 'at': middle(run[len(run) // 2]['line'])})
    k = math.cos(math.radians(out[0]['at'][0]))
    north, east = (max(v) - min(v) for v in ([r['at'][0] for r in out], [r['at'][1] * k for r in out]))
    way = (lambda e: -e[1]) if north > east else (lambda e: e[0])      # from north to south, or from west to east
    out.sort(key=lambda r: (way(r['at'][::-1]), r['run'][0]['id']))
    for r in out:
        if way(r.pop('first')) > way(r.pop('last')): r['ends'].reverse()      # named in the same order
    return out

def order(name):
    """Alphabetical without accents."""
    return ''.join(c for c in unicodedata.normalize('NFD', name.casefold()) if not unicodedata.combining(c)), name

def divide(streets, unnamed):
    """Pages of at most ROWS rows: named streets whole, in alphabetical order, then the parts without a name. A page is (first name, last name, [(name, rows)])."""
    pages, now, n = [], [], 0
    for name in sorted(streets, key=order):
        if now and n + len(streets[name]) > ROWS: pages.append(now); now, n = [], 0
        now.append((name, streets[name])); n += len(streets[name])
    if now: pages.append(now)
    return [(p[0][0], p[-1][0], p) for p in pages] + [(None, None, [(None, unnamed[k:k + ROWS])]) for k in range(0, len(unnamed), ROWS)]

class Words:
    """The texts in one language."""
    def __init__(self, texts, lang): self.texts, self.lang = texts, lang
    def raw(self, key, **v): return put(self.texts[key][self.lang], self.lang, v)
    def __call__(self, key, **v): return self.raw(f'list.{key}', **v)
    def num(self, v): return figure(v, self.lang)
    def name(self, text):
        """A street's name, marked as Greek on an English page, so that a screen reader says it in Greek."""
        return voiced(text, self.lang)

    def width(self, *size): return re.sub(r'(?<=\d) (?=[mμ])', '\u00a0', self.size(*size))      # the unit stays on the line of its figure
    def size(self, figure, low, high, including):
        if figure == 'none': return self('none')
        a, b = (None if v is None else self.num(v) for v in (low, high))
        if low is None: return self('width.up_to' if including else 'width.under', b=b)
        if high is None: return self('width.at_least' if including else 'width.over', a=a)
        return self('width.exact', a=a) if low == high else self('width.range', a=a, b=b)

    def cell(self, col, s):
        """One cell: every width of this kind, each with its source, and what is unknown."""
        on_foot, faces, widths, *_ = said(s)
        by = defaultdict(list)
        for w in sorted((w for w in widths if w[0] == col), key=lambda w: (KINDS.index(w[3]), w[1], w[5] or 0, w[6] or 0)):
            _, part, side, kind, *size = w
            text = self.width(*size)
            if part == 'sidewalk_at_obstacles': text = self('obstacles', width=text)
            if col == 'planned': text = self(f'planned.{part}') + ' ' + text
            by[side].append(f"{text}, {self(f'kind.{kind}')}")
        if col == 'sidewalk':
            foot = [self(f'on_foot.{on_foot}')] if on_foot else []
            if not by: return foot or [self('unknown')]
            for w in {w[2] for w in widths if w[1] == 'sidewalk_at_obstacles'} - {w[2] for w in widths if w[0] == col and w[1] == 'sidewalk'}: by[w].insert(0, self('unknown'))
            if None in by: return foot + [f"{self('no_side')}: {t}" for t in by[None]] + [f"{self(f'side.{f}')}: {'; '.join(t)}" for f, t in by.items() if f]
            if not on_foot:
                for f in faces: by.setdefault(f, [self('unknown')])
            lines = {f: '; '.join(by[f]) for f in sorted(by, key=lambda f: list(SIDES).index(f))}
            if len(lines) == 2 and len(set(lines.values())) == 1: return foot + [f"{self('both')}: {next(iter(lines.values()))}"]
            return foot + [f"{self(f'side.{f}')}: {t}" for f, t in lines.items()]
        if not by: return [self('unknown')]
        return by.pop(None, []) + [f"{self(f'side.{f}')}: {t}" for f, found in by.items() for t in found]

SIDES = ('north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west')

LIMIT = 1.5
def tight(s):
    """Whether today's sidewalk is missing or at most LIMIT metres wide on a side. The link of such a row ends in "here": the map then has "I can't pass here" on top of the card (site/share.js)."""
    return not s['on_foot'] and 'rebuilt_by' not in s and any(w['part'] == 'sidewalk' and w['state'] != 'planned' and (w['figure'] == 'none' or w['max_m'] is not None and w['max_m'] <= LIMIT) for w in s['widths'])

def beside(T, street, run, ends):
    """Where a part without a name is: what the map says of the whole street, and which end this part is at when it is only a piece of a street between two others."""
    at = street['block']['at']; text = nameless.where(street['spot'], street['block'], T.lang, T.name); text = text[0].upper() + text[1:]
    mine = [n for n in dict.fromkeys(ends) if n in at]
    stop = '' if re.sub('<[^>]+>', '', text).endswith('.') else '.'      # a name can end with a shortened word
    return f"{text}{stop} {T('one_end', a=T.name(mine[0]))}" if len(at) == 2 and len(mine) == 1 and {s['id'] for s in run} < set(street['block']['ids']) else text

def table(T, town, name, rows, columns, id, district, names_apart, start=1):
    """A street: its heading and its table."""
    esc, seen, body = html.escape, defaultdict(int), []
    title = T.name(name) if name else None
    there = {column(w) for r in rows for w in r['run'][0]['widths']}
    columns = [c for c in columns if c in ('sidewalk', 'road') or c in there] or columns
    for n, r in enumerate(rows, start):
        a, b = r['ends']; s = r['run'][len(r['run']) // 2]
        a, b = (a, b) if a else (b, a)
        where = beside(T, s['nameless'], r['run'], r['ends']) if 'nameless' in s else T('from_to', a=T.name(a), b=T.name(b)) if b and a != b else T('one_end', a=T.name(a)) if a else T('nth', n=n)
        seen[where] += 1
        if seen[where] > 1: where += f', {seen[where]}'
        lat, lon = r['at']; part = f'-{district[s["id"]]}' if district else ''
        apart = f' data-id="{esc(s["id"])}"' if names_apart else ''
        here = '/here' if tight(s) else ''
        cells = ''.join(f'<td>{"<br>".join(map(esc, T.cell(c, s)))}</td>' for c in columns)
        since = f'<br><span class="s since">{esc(T("rebuilt_part" if s["rebuilt_part"] == "not stated" else "rebuilt", when="/".join(reversed(s["rebuilt_by"].split("-")))))}</span>' if 'rebuilt_by' in s else ''
        body.append(f'<tr><th scope="row"><a href="/#{town}{part}/{esc(s["id"])}/{lat:.5f},{lon:.5f}{here}"{apart}>{where}</a> <span class="s">{T("length", m=max(1, round(r["length"])))}</span>{since}</th>{cells}</tr>')
    head = ''.join(f'<th scope="col">{esc(T(f"col.{c}"))}</th>' for c in ('part', *columns))
    return (f'<h2 id="s{id}">{title}</h2>' if title else '') + f'<table aria-labelledby="{f"s{id}" if title else "top"}"><thead><tr>{head}</tr></thead><tbody>\n' + '\n'.join(body) + '\n</tbody></table>'

def build(data, page, out):
    texts, maps = town_files.texts(data, page), town_files.towns(data)
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    with open(f'{page}/streets.html', encoding='utf8') as f: template = f.read()
    folding = page_folds.into(template)      # for the pages without tables: only they have folds
    words = {l: Words(texts, l) for l in LANGS}
    who = operator(data)
    def save(path, lang, title, about, content, head='', script=''):
        fill = {'LANG': lang, 'TITLE': html.escape(title), 'DESCRIPTION': html.escape(about), 'HEAD': head, 'CONTENT': content, 'SCRIPT': script}
        os.makedirs(os.path.dirname(f'{out}/{path}'), exist_ok=True)
        with open(f'{out}/{path}.html', 'w', encoding='utf8') as f: f.write(re.sub('__([A-Z]+)__', lambda m: fill[m[1]], template if '<table' in content else folding))
    global one      # a function that the processes below find by its name
    def one(town): return town, one_town(town, maps[town], index, data, out, words, who, save)
    with side_by_side.FORK.Pool() as pool: sizes = dict(pool.imap_unordered(one, sorted(index['towns'], key=lambda t: -index['towns'][t]['length_km'])))      # the largest first, so that nobody waits for it at the end

    mains = []
    for lang, T in words.items():
        esc = html.escape; name = lambda t: index['towns'][t]['name'][lang]
        def towns(which):
            return '<ul>' + ''.join(f'<li><a href="/streets/{lang}/{t}">{esc(name(t))}</a> <span class="s">{esc(T("size" if sizes[t][0] else "size_unnamed", streets=sizes[t][0], km=T.num(index["towns"][t]["length_km"])))}</span></li>'
                                    for t in sorted(sizes, key=lambda t: order(name(t))) if sizes[t][1] == which) + '</ul>'
        mains.append(f'<main lang="{lang}"{"" if lang == "en" else " hidden"}><p><a href="/">{esc(T.raw("open.back"))}</a></p><h1>{esc(T("title"))}</h1><p>{esc(T("lead"))}</p>'
                     f'<h2>{esc(T("today"))}</h2>{towns(True)}{folds(fold(esc(T("planned_only")), towns(False), figure=sum(not s[1] for s in sizes.values())))}</main>')
    en, el = (html.escape(texts['language.other'][l]) for l in LANGS)
    save('streets', 'en', texts['list.title']['en'], texts['list.lead']['en'], f'<header><button id="lang" hidden data-en="{en}" data-el="{el}"></button></header>\n' + '\n'.join(mains), script=CHOOSE)

CHOOSE = '''<script>
const b=document.getElementById('lang'),show=l=>{for(const m of document.querySelectorAll('main')){m.hidden=m.lang!==l;if(!m.hidden)document.title=m.querySelector('h1').textContent}document.documentElement.lang=l;b.textContent=b.dataset[l];b.lang=l=='el'?'en':'el';b.onclick=()=>{const n=l=='el'?'en':'el';try{localStorage.setItem('lang',n)}catch{}show(n)}};
let l=(navigator.languages||[navigator.language]).map(l=>l.slice(0,2)).find(l=>l=='el'||l=='en')||'en';try{const s=localStorage.getItem('lang');if(s=='el'||s=='en')l=s}catch{}
b.hidden=false;show(l);
</script>'''

ABOUT = 160       # characters: a search engine shows about so many of a description

def what(has, kinds):
    """Which widths a town has, as the end of a text's key."""
    if 'sidewalk' in has: return 'both' if 'road' in has else 'sidewalk'
    if 'road' in has: return 'road'
    if 'street' in has: assert 'property_lines' in kinds; return 'property'
    assert 'planned' in has; return 'planned'

def longest(T, tables, room):
    """The longest streets of a page, because those are looked for most, as many as fit."""
    names = [n for n, _ in sorted(tables, key=lambda x: (-sum(r['length'] for r in x[1]), x[0]))]
    for n in range(len(names), 0, -1):
        text = ', '.join(names[:n]); text = text if n == len(names) else T.raw('search.more', streets=text)
        if len(text) <= room or n == 1: return text

def one_town(town, t, index, data, out, words, who, save):
    """All the pages of one town. Gives the number of its street names, and whether it has any width of today."""
    esc, info = html.escape, index['towns'][town]
    S = again.read(f'{out}/data/v1/towns/{town}.json')['stretches']
    if 'names' not in t: nameless.tell(out, town, S)      # what it says of a street holds the names of others
    district = None
    if t.get('parts'):
        district = {x['properties']['id']: str(x['properties']['district']) for x in again.read(f"{data}/{t['file']}.geojson")['features']}
    crossing = defaultdict(set)
    for s in S:
        if s['street_name']:
            for e in ends(s): crossing[e].add(s['street_name'])
    has = {column(w) for s in S for w in s['widths']}
    columns = [c for c in COLUMNS if c in has]; kinds = [k for k in KINDS if k in {w['kind'] for s in S for w in s['widths']}]
    obstacles = any(w['part'] == 'sidewalk_at_obstacles' for s in S for w in s['widths'])
    apart = 'names' in t
    pages = []       # (district, number in it, first, last, tables)
    for part in t.get('parts') or [None]:
        streets = defaultdict(list)
        for s in S:
            if part is None or district[s['id']] == part: streets[s['street_name']].append(s)
        unnamed = streets.pop(None, []); made = {n: rows(x, crossing) for n, x in streets.items()}
        pages += [(part, n, *p) for n, p in enumerate(divide(made, rows(unnamed, crossing) if unnamed else []), 1)]
    path = lambda lang, p=None: f'streets/{lang}/{town}' + (f"/{p[0] + '-' if p[0] else ''}{p[1]}" if p else '')

    for lang, T in words.items():
        name = info['name'][lang]; holds = T.raw(f'search.what.{what(has, kinds)}'); own = T.raw('search.town', town=name, what=holds); other = LANGS[lang == 'en']; O = words[other]
        blank = [p for p in pages if p[2] is None]
        def span(p, mark):
            """Which streets are on a page, as HTML or as plain text."""
            show = T.name if mark else str
            if apart: return T('range', first=T('nth', n=1 + ROWS * (p[1] - 1)), last=T('nth', n=ROWS * (p[1] - 1) + len(p[4][0][1])))
            if p[2] is None: same = [q for q in blank if q[0] == p[0]]; return T('unnamed') if len(same) == 1 else T('unnamed_n', n=same.index(p) + 1)
            return show(p[2]) if p[2] == p[3] else T('range', first=show(p[2]), last=show(p[3]))
        place = lambda p: f"{T.raw('part')} {T.raw(f'part.{town}.{p[0]}')}" if p[0] else ''
        switch = lambda p=None: f'<header><a id="lang" lang="{other}" hreflang="{other}" href="/{path(other, p)}">{esc(T.raw("language.other"))}</a></header>'
        top = 'streets' if lang == 'en' else 'el/streets'
        def head(p=None, *facts):
            steps = [(T('title'), top), (own, path(lang)), *([(f"{name}{', ' + place(p) if p[0] else ''}: {span(p, False)}", path(lang, p))] if p else [])]
            return for_engines.head(path(lang, p), [(l, path(l, p)) for l in LANGS]) + for_engines.said(for_engines.trail(*steps), *facts)
        with open(f'{out}/pictures/{town}.json', encoding='utf8') as f: picture = json.load(f)[lang]
        headline = ' '.join(f"{x.rstrip('.')}." for x in (picture['band'], picture['say']) if x)
        lines = [f'<h2>{esc(T("choose"))}</h2>'] if not apart else [f'<p>{esc(T("names_apart"))}</p>']
        for part in t.get('parts') or [None]:
            links = '<ul>' + ''.join(f'<li><a href="/{path(lang, p)}">{span(p, True)}</a></li>' for p in pages if p[0] == part) + '</ul>'
            lines.append(fold(esc(place((part,))), links, 3) if part else links)
        source = lambda s: f'<li><a href="{esc(s["url"])}">{esc(s["title" if lang == "en" else "title_el"])}</a>. {esc(s["method"][lang])}</li>'
        terms = f'<p>{esc(info["terms"][lang])}' + (f' <a href="{esc(info["terms_url"])}">{esc(T.raw("open.town.terms_link"))}</a>' if info['terms_url'] else '') + f'</p><p>{esc(info["credit"][lang])}.</p>'
        missing = ''.join(f'<p>{esc(T(f"no.{c}"))}</p>' for c in ('sidewalk', 'road') if c not in columns)
        planned = f'<p>{esc(T("how.planned"))}</p>' if 'planned' in columns else ''
        how = ''.join(f'<li><b>{esc(T(f"kind.{k}"))}</b>: {esc(T(f"explain.{k}"))}</li>' for k in kinds) + (f'<li>{esc(T("explain.obstacles"))}</li>' if obstacles else '')
        sources = [index['sources'][s] for s in info['sources']]
        facts = for_engines.town(words['en'].texts, lang, own, f"{headline} {picture['note']} {info['coverage'][lang]}", info, path(lang), sources, who)
        save(path(lang), lang, own, ('' if has & {'sidewalk', 'road'} else f'{name}. ') + headline + ' ' + T.raw('search.each' if 'sidewalk' in has else 'search.no_sidewalk'),
             f'{switch()}<main><p><a href="/{top}">{esc(T("all"))}</a> · <a href="/#{town}">{esc(T("on_map", town=name))}</a></p><h1>{esc(own)}</h1><p>{esc(headline)}</p><p class="s">{esc(picture["note"])}</p><p>{esc(info["coverage"][lang])}</p>{missing}'
             + '\n'.join(lines) + folds(fold(esc(T("how")), f'<p>{esc(T("how.row"))}</p><p>{esc(T("how.unknown"))}</p>{planned}<p>{esc(T("how.clear"))}</p><ul>{how}</ul>', of='id="how"'),
                                        fold(esc(T("terms")), f'<ul>{"".join(map(source, sources))}</ul>{terms}')) + '</main>', head(None, facts))
        for i, p in enumerate(pages):
            about = name + (f', {place(p)}' if p[0] else ''); streets = span(p, False)
            title = ', '.join([streets, name, *([place(p).split(':')[0]] if p[0] else [])]) + f': {holds}'
            says = lambda x: T.raw('search.page.about', streets=x, town=name, what=holds).rstrip('.') + '.'
            told = says(longest(T, p[4], ABOUT - len(says(''))) if p[2] and not apart else f'{place(p)}. {streets}' if p[0] else streets)
            near = [f'<li><a href="/{path(lang, pages[k])}">{T(word, range=span(pages[k], True))}</a></li>' for k, word in ((i - 1, 'before'), (i + 1, 'after')) if 0 <= k < len(pages) and pages[k][0] == p[0]]
            shown = [table(T, town, n, r, columns, k, district, apart, 1 + ROWS * sum(q[2] is None and q[0] == p[0] for q in pages[:i])) for k, (n, r) in enumerate(p[4], 1)]
            save(path(lang, p), lang, title, told,
                 f'{switch(p)}<main><p><a href="/{path(lang)}">{esc(own)}</a></p><h1 id="top">{esc(about)}: {span(p, True)}</h1>'
                 f'<p><a href="/{path(lang)}#how">{esc(T("guide"))}</a></p>\n' + '\n'.join(shown)
                 + (f'<nav aria-label="{esc(T("pages"))}"><ul>{"".join(near)}</ul></nav>' if near else '') + f'<p class="s">{esc(info["credit"][lang])}.</p></main>', head(p), NAMES.replace('__FILE__', t['names']) if apart else '')
    return len({s['street_name'] for s in S} - {None}), bool(has & {'sidewalk', 'road', 'street'})
