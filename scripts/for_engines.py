"""What search engines need to know about a page: its own address, the same page in the other language, and what its data is.

editions() runs last in scripts/build_site.py. Most pages beside the map hold both languages in one file and show the visitor's. A search engine reads such a page
in English, so its Greek half would never be found. Each of them therefore gets a Greek edition, /el/<page>, made from the finished file. A new page has one by itself.

- /<page> stays as it is, and is the English page for a search engine. /el/<page> is only in Greek, and its links lead to the other Greek editions.
- Every page names its own address (canonical) and its other language (alternate). scripts/build_sitemap.py repeats what the pages say.
- /worst/<town> works the same way. Its Greek description stands beside the English one in data-el, because no text key has it.
- One school, hospital or bus stop has a page in Greek only, /el/school/<town>/<lat>-<lon>, and only where there is enough to say (own_pages() in scripts/build_school.py).
  Links to it from the Greek editions lead there.
- A page that holds both languages picks the visitor's in its head, before anything is drawn (from_the_start()). Its script stands at the end, and until that
  came, a Greek visitor with a slow connection saw the page in English.
- What a dataset is, and on what terms, is said in the words of schema.org, which Google Dataset Search reads. A licence is named only where the source names one,
  and planned widths are called planned there too.
"""
import html, json, os, re
from address import SITE

NOINDEX = '<meta name="robots" content="noindex">'
ODBL = 'https://opendatacommons.org/licenses/odbl/1-0/'      # of street lines and names from OpenStreetMap, beside the licence of the widths
LICENCES = {'CC-BY-4.0': 'https://creativecommons.org/licenses/by/4.0/', 'CC-BY-3.0-GR': 'https://creativecommons.org/licenses/by/3.0/gr/'}
CHOOSE = re.compile(r"const b=document\.getElementById\('lang'\),show=.*?\nb\.hidden=false;show\(l\);\n", re.S)      # the part of a page's script that picks the language
PICK = re.compile(r'(?<=\n)let l=[^\n]*\n')      # the line of it that works out which language the visitor reads
SHOWN = '<style>html[lang=en]>body>main[lang=el],html[lang=el]>body>main[lang=en]{display:none!important}html[lang=en]>body>main[lang=en],html[lang=el]>body>main[lang=el]{display:block!important}</style>'
GO = "document.getElementById('lang').onclick=()=>{try{localStorage.setItem('lang','en')}catch{}}; // the other page follows this\n"
BESIDE = re.compile(r'(<meta name="description"[^>]*?) data-el="([^"]*)"')      # the Greek description of a page whose description is no text of its own
PLACES = ('school', 'hospital', 'stop')      # the pages of one place
esc = html.escape
address = lambda path: f'{SITE}/{path}'

def head(path, versions=()):
    """The address of a page and of its other languages, as [(language, path)]. x-default is the one that follows the visitor's language."""
    return f'<link rel="canonical" href="{address(path)}">' + ''.join(f'<link rel="alternate" hreflang="{l}" href="{address(p)}">' for l, p in versions)

def both(path): return [('en', path), ('el', f'el/{path}'.rstrip('/')), ('x-default', path)]

# ---- what the data is, for programs
def said(*things):
    """Facts for programs, in the words of schema.org."""
    return ''.join('<script type="application/ld+json">' + json.dumps({'@context': 'https://schema.org', **x}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c') + '</script>' for x in things)

def site(texts, lang):
    return {'@type': 'WebSite', 'name': texts['title'][lang], 'alternateName': texts['title']['en' if lang == 'el' else 'el'], 'url': address(''), 'inLanguage': ['el', 'en']}

def trail(*steps):
    """The way to a page, as [(name, path)]."""
    return {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': n, 'name': name, 'item': address(path)} for n, (name, path) in enumerate(steps, 1)]}

def _dataset(texts, lang, operator, **own):
    return {'@type': 'Dataset', **own, 'inLanguage': lang, 'isAccessibleForFree': True, 'creator': {'@type': 'Person', 'name': operator['name'], **({'url': operator['url']} if operator['url'] else {})},
            'keywords': texts['search.keywords'][lang].split(', ')}

def _file(kind, path): return {'@type': 'DataDownload', 'encodingFormat': kind, 'contentUrl': address(f'data/v1/{path}')}

def everything(texts, lang, index, operator):
    """The open dataset of all towns, for /data."""
    path = dict(both('data'))[lang]
    return _dataset(texts, lang, operator, **{'@id': address('data')}, name=texts['open.title'][lang], description=f"{texts['open.lead'][lang]} {texts['description'][lang]}", url=address(path), version=index['version'],
                    usageInfo=address(path), spatialCoverage={'@type': 'Place', 'name': 'Greece' if lang == 'en' else 'Ελλάδα'}, distribution=[_file('application/zip', index['download']), _file('application/json', 'index.json')])

def town(texts, lang, name, about, t, path, sources, operator):
    """The dataset of one town. about: a sentence or more on what it holds."""
    (south, west), (north, east) = t['bounds']
    licence = {'license': [LICENCES[t['licence']], *([ODBL] if t['openstreetmap'] else [])]} if t['licence'] else {}      # a licence without an address stops the build here
    return _dataset(texts, lang, operator, name=name, description=about, url=address(path), **licence, usageInfo=t['terms_url'] or address(path), conditionsOfAccess=t['terms'][lang], creditText=t['credit'][lang],
                    isPartOf={'@id': address('data')}, isBasedOn=[s['url'] for s in sources],
                    spatialCoverage={'@type': 'Place', 'name': t['name'][lang], 'geo': {'@type': 'GeoShape', 'box': f'{south} {west} {north} {east}'}},
                    distribution=[_file('text/csv', t['files']['widths_csv']), _file('text/csv', t['files']['stretches_csv']), _file('application/json', t['files']['stretches'])])

# ---- the Greek edition of a page that holds both languages
def greek(path, page, texts, pages):
    """The page in Greek only. path: its address. pages: every page that has a Greek edition."""
    def once(what, new, text, flags=re.S):
        out, n = re.subn(what, lambda m: new, text, flags=flags)
        assert n == 1, f'/{path} has {n} of {what}'
        return out
    here = lambda pattern: html.unescape(re.search(pattern, page)[1])
    beside = BESIDE.search(page); page = BESIDE.sub(r'\1', page)
    title = html.unescape(re.sub('<.*?>', '', re.search(r'<main lang="el" hidden>.*?<h1[^>]*>(.*?)</h1>', page, re.S)[1])); was, about = here('<title>(.*?)</title>'), here('<meta name="description" content="([^"]*)"')
    found = {html.unescape(beside[2])} if beside else {t['el'] for t in texts.values() if t['en'] == about}
    assert len(found) == 1, f'the description of /{path} has no single Greek text'
    for a, b in ((was, title), (about, found.pop())): page = page.replace(f'content="{esc(a)}"', f'content="{esc(b)}"')
    page = once('<title>.*?</title>', f'<title>{esc(title)}</title>', page); page = once('<html lang="en">', '<html lang="el">', page)
    page = once('<main lang="en">.*?</main>\n?', '', page); page = once('<main lang="el" hidden>', '<main lang="el">', page)
    page = page.replace(f'<meta property="og:url" content="{address(path)}">', f'<meta property="og:url" content="{address("el/" + path)}">')
    return one_language(links(page, pages), path)

def one_language(page, path):
    """A page that no longer chooses its language. path: its English page, which the one link that leaves Greek leads to."""
    other = re.search('<button id="lang" hidden data-en="[^"]*" data-el="([^"]*)">', page)[1]
    page, chose = CHOOSE.subn(lambda m: GO, page); page, button = re.subn('<button id="lang"[^>]*></button>', lambda m: f'<a id="lang" lang="en" hreflang="en" href="/{path}" style="width:fit-content;padding:10px 0">{other}</a>', page)
    assert chose == button == 1, f'/{path}: {chose} scripts that choose the language, {button} buttons'
    return page

def from_the_start(page, path):
    """A page with both languages that shows only the visitor's from its first moment. The line that works the language out moves from the end of the page to its head. Without scripts the page stays in its first language."""
    chose = CHOOSE.search(page); line = chose and PICK.search(chose[0]); first = re.search('<html lang="(..)">', page)
    halves = dict(re.findall(r'<main lang="(..)"[^>]*>.*?<h1[^>]*>(.*?)</h1>', page, re.S)); assert line and first and set(halves) == {'en', 'el'}, f'/{path} does not choose its language as the other pages do'
    other = 'en' if first[1] == 'el' else 'el'; title = json.dumps(html.unescape(re.sub('<.*?>', '', halves[other])), ensure_ascii=False).replace('<', '\\u003c')
    page = page.replace(chose[0], chose[0].replace(line[0], ''), 1)
    return page.replace('</title>', f"</title><script>{line[0]}document.documentElement.lang=l;if(l=='{other}')document.title={title}</script>{SHOWN}", 1)

def links(page, pages):
    """A page of the first folder, with links that also work from /el/ and lead to the Greek editions."""
    def to(m):
        where, mark, place = html.unescape(m[1]).partition('#')
        if re.match('[a-z]+:', where) or not where: return m[0]
        where = where.removeprefix('./').removeprefix('/')
        if where in PLACES and (at := re.fullmatch(r'([a-z-]+)/([\d.]+),([\d.]+)', place)):
            one = f'{where}/{at[1]}/{float(at[2])}-{float(at[3])}'
            if one in pages: where, mark, place = one, '', ''
        if where in pages: where = f'el/{where}'.rstrip('/')
        return f'href="{esc("/" + where + mark + place)}"'
    return ''.join(x if x.startswith('<script') else re.sub('(?<= )href="([^"]*)"', to, x) for x in re.split('(<script.*?</script>)', page, flags=re.S))

def editions(out, texts, index, operator):
    """Finish every page that holds both languages, and write its Greek edition. index.html has written its own, el.html, already."""
    found = {}; files = [*sorted(os.listdir(out)), *(f'worst/{f}' for f in sorted(os.listdir(f'{out}/worst')))]
    for f in files:
        if not f.endswith('.html') or f in ('index.html', 'el.html'): continue
        with open(f'{out}/{f}', encoding='utf8') as i: page = i.read()
        if '<main lang="el" hidden>' in page and NOINDEX not in page: found[f[:-5]] = page
    os.makedirs(f'{out}/el/worst', exist_ok=True); one = {f'{kind}/{town}/{f[:-5]}' for kind in PLACES if os.path.isdir(f'{out}/el/{kind}') for town in os.listdir(f'{out}/el/{kind}') for f in os.listdir(f'{out}/el/{kind}/{town}')}
    pages = {'', *found, *one}
    def write(path, page, lang, own):
        extra = head(own, both(path)) + (said(everything(texts, lang, index, operator)) if path == 'data' else '')
        with open(f'{out}/{own}.html', 'w', encoding='utf8') as o: o.write(page.replace('<link rel="stylesheet"', extra + '\n<link rel="stylesheet"', 1))
    for path, page in found.items():
        write(path, BESIDE.sub(r'\1', page), 'en', path); write(path, greek(path, page, texts, pages), 'el', f'el/{path}')
    for path in one:
        with open(f'{out}/el/{path}.html', encoding='utf8') as i: page = i.read()
        with open(f'{out}/el/{path}.html', 'w', encoding='utf8') as o: o.write(one_language(links(page, pages), path))
    for f in files:      # after the Greek editions, which are made from the pages as they were
        if not f.endswith('.html') or f in ('index.html', 'el.html'): continue
        with open(f'{out}/{f}', encoding='utf8') as i: page = i.read()
        if page.count('<main lang=') < 2: continue
        with open(f'{out}/{f}', 'w', encoding='utf8') as o: o.write(from_the_start(page, f[:-5]))
    with open(f'{out}/el.html', encoding='utf8') as f: start = f.read()
    with open(f'{out}/el.html', 'w', encoding='utf8') as f: f.write(links(start, pages - {''}))
