"""What a visitor can keep on the device, to use a town without a connection (site/sw.js, site/features/offline.js).
Usage : python scripts/build_kept.py <data_dir> <page_dir> <out_dir>      one of the last steps of `npm run site`, because it takes the fingerprint of every finished file

kept/index.json    {"towns": {town: {"v": the fingerprint of its list, "kb": kilobytes to download}}}. Each visit of somebody who keeps a town compares this with the copy
kept/<town>.json   {path: fingerprint} of every file that the map of the town needs, with the page itself
sw.js, kept.js     with their texts
app-<lang>.webmanifest   the name and the icon for the home screen

To withdraw the copies of all visitors, put "on": false in data/offline.json and publish. sw.js is then site/sw-off.js, which deletes the copies and itself at the next visit
with a connection, and the page offers nothing to keep. Never delete /sw.js instead: a browser keeps the old one when the new one is not found.

A file that belongs to a town is found by its name, <file>.json or <file>-<anything>.json. A shared file that the map starts to fetch goes in SHARED: tests/test_offline.py
opens everything without a connection, and finds what is missing.
"""
import gzip, hashlib, html, json, os, re, sys
import town_files
from address import BEFORE, SITE

SHARED = ('all-towns.json', 'published_widths.json', 'greece.json', 'street-names.json', 'missing-towns.json', 'named-places.json', 'neighbourhoods.json', 'landmarks.json', 'street-squares.json', 'letter-to.json', 'findings.json', 'access-plans.json')
CRETE = ('segments.json', 'about-crete.json', 'places.json', 'access.geojson', 'footpaths.geojson', 'base.json')      # Agios Nikolaos and Elounda
NOT_KEPT = ('picture.js', 'later-picture.json')      # what needs a connection anyway

def on(data):
    with open(f'{data}/offline.json', encoding='utf8') as f: return json.load(f)['on']

def bytes_of(out, path):
    with open(f"{out}/{path or 'index'}{'' if '.' in path.split('/')[-1] else '.html'}", 'rb') as f: return f.read()
def fingerprint(b): return hashlib.sha256(b).hexdigest()[:20]

def shared(out):
    """What the map needs in every town. '' is the page itself."""
    with open(f'{out}/v/index.json', encoding='utf8') as f: left = [a for a in json.load(f) if a.split('/', 2)[2] not in NOT_KEPT]
    # the scripts of the map and their texts: those whose fingerprint is in the page, or in a script that is (scripts/build_versions.py). The rest are of other pages
    scripts, texts = [], [bytes_of(out, '')]
    while texts:
        text = texts.pop(); found = [a for a in left if a.split('/')[1].encode() in text]; left = [a for a in left if a not in found]; scripts += found; texts += [bytes_of(out, a) for a in found]
    inside = [os.path.relpath(os.path.join(d, f), out) for d, _, files in os.walk(f'{out}/vendor') for f in files if not f.endswith('.txt') and f != 'LICENSE']
    return ['', 'el', *SHARED, 'kept.js', *scripts, *inside, 'icons/app-180.png', 'icons/app-192.png', 'app-en.webmanifest', 'app-el.webmanifest']

def own(out, town, t, files):
    """What only this town needs. files: the names in out. Another town may have a name that starts the same, so the longest one that fits wins."""
    names = [town, f'cant-pass/{town}.json', f'cant-pass/unnamed/{town}.json', f'{town}-schools.json', f'{town}-schools-beside.json', f'{town}-health-beside.json', f'{town}-question.json', *(CRETE if 'file' not in t else [f'about-{town}.json', *(f"{t[k]}.json" for k in ('names', 'places', 'links') if k in t)])]
    if 'file' in t: names += [f for f in files[t['file']]]
    return [n for n in names if os.path.isfile(f"{out}/{n}{'' if '.' in n else '.html'}")]

def by_file(out, towns):
    """{file of a town: the data files that start with its name}"""
    known = sorted({t['file'] for t in towns.values() if 'file' in t}, key=len, reverse=True); found = {k: [] for k in known}
    for f in sorted(os.listdir(out)):
        k = next((k for k in known if re.fullmatch(re.escape(k) + r'(-.*)?\.json', f)), None)
        if k: found[k].append(f)
    return found

def none(texts):
    """The page for an address that is not kept, in both languages, because nothing else can be fetched for it."""
    T = lambda k, l: html.escape(texts[f'offline.{k}'][l])
    return ('<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + ' / '.join(T('none', l) for l in ('el', 'en')) + '</title><style>'
            ':root{color-scheme:light dark}body{margin:0 auto;max-width:600px;padding:24px 22px;background:light-dark(#fbfbf2,#0d1c24);color:light-dark(#13242e,#eaf2f0);font:16px/1.5 system-ui,sans-serif}'
            'h1{font-size:26px;line-height:1.15}a{display:inline-flex;align-items:center;min-height:44px;color:inherit}</style></head><body>'
            + ''.join(f'<section lang="{l}"><h1>{T("none", l)}</h1><p>{T("none_text", l)}</p><p><a href="/">{T("none_map", l)}</a></p></section>' for l in ('el', 'en')) + '</body></html>')

def build(data, page, out, live=None):
    live = on(data) if live is None else live
    if os.path.exists(f'{out}/sw-off.js'): os.remove(f'{out}/sw-off.js')
    if not live:
        with open(f'{page}/sw-off.js', encoding='utf8') as i, open(f'{out}/sw.js', 'w', encoding='utf8') as o: o.write(i.read())
        os.remove(f'{out}/kept.js'); return
    texts, towns = town_files.texts(data, page), town_files.towns(data)
    dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
    def write(name, text):
        with open(f'{out}/{name}', 'w', encoding='utf8') as f: f.write(text)
    def fill(name, gaps):
        with open(f'{page}/{name}', encoding='utf8') as f: text = f.read()
        for k, v in gaps.items(): assert text.count(k) == 1, k; text = text.replace(k, dump(v))
        write(name, text)
    fill('sw.js', {'__NONE__': none(texts)})
    fill('kept.js', {'__TEXTS__': {k: texts[k] for k in ('offline.line', 'offline.not_kept', 'offline.back', 'offline.reload', 'offline.moved')}, '__SITE__': SITE, '__BEFORE__': BEFORE})
    for l in ('en', 'el'):
        write(f'app-{l}.webmanifest', dump({'id': '/', 'name': texts['offline.app_name'][l], 'short_name': texts['offline.app_name'][l], 'lang': l, 'start_url': '/', 'scope': '/', 'display': 'standalone',
            'background_color': '#fbfbf2', 'theme_color': '#fbfbf2', 'icons': [*({'src': f'icons/app-{n}.png', 'sizes': f'{n}x{n}', 'type': 'image/png'} for n in (192, 512)),
                                                                             {'src': 'icons/app-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}]}))
    os.makedirs(f'{out}/kept', exist_ok=True); files, marks, index = by_file(out, towns), {}, {}
    def mark(path):
        if path not in marks: b = bytes_of(out, path); marks[path] = fingerprint(b), len(b if path.endswith(('.png', '.woff2')) else gzip.compress(b, 6))
        return marks[path]
    every = shared(out)
    for town, t in towns.items():
        paths = sorted({*every, *own(out, town, t, files)}); text = dump({p: mark(p)[0] for p in paths}); write(f'kept/{town}.json', text)
        index[town] = {'v': fingerprint(text.encode()), 'kb': round(sum(mark(p)[1] for p in paths) / 1000)}
    write('kept/index.json', dump({'towns': index}))

if __name__ == '__main__': build(*sys.argv[1:4])
