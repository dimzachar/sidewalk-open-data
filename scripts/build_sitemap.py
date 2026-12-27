"""Tell search engines which pages there are: <out_dir>/sitemap.xml, named in <out_dir>/robots.txt.
Usage : python scripts/build_sitemap.py <data_dir> <out_dir>
`npm run site` runs it after build_site.py, because it lists the pages that are there then. A new page is in it by itself.

- A page with a file for each language, as /streets/en/athens and /streets/el/athens, names both. Pages that hold both languages in one file name none.
- Left out: /<town> and /<town>/<neighbourhood>, which only lead on to the map, and every page that asks search engines to stay out, as /404 does.
- No dates: a build does not know when a page last changed, and a wrong date is worse than none.
"""
import os, sys
import town_files
from xml.sax.saxutils import escape, quoteattr

SITE = 'https://sidewalk-map.q2wz0v.workers.dev'
LANGS = ('en', 'el')
NOINDEX = '<meta name="robots" content="noindex">'
MOST = 50000      # addresses that one sitemap may have

def pages(out, towns):
    """The addresses of all pages, without the site's name."""
    found = []
    for folder, _, files in os.walk(out):
        for f in files:
            path = os.path.relpath(os.path.join(folder, f), out).replace(os.sep, '/')
            if not path.endswith('.html') or path[:-5].split('/')[0] in towns: continue
            with open(f'{out}/{path}', encoding='utf8') as page:
                if NOINDEX not in page.read(): found.append('' if path == 'index.html' else path[:-5])
    return sorted(found)

def versions(path, known):
    """The same page in each language, as [(language, address)], when there is one for each."""
    parts = path.split('/')
    k = next((k for k, p in enumerate(parts) if p in LANGS), None)
    if k is None: return []
    same = [(l, '/'.join([*parts[:k], l, *parts[k + 1:]])) for l in LANGS]
    return same if all(p in known for _, p in same) else []

def build(out, towns):
    found = pages(out, set(towns)); known = set(found)
    assert len(found) <= MOST, 'split the sitemap: one file may have 50,000 addresses'
    rows = []
    for p in found:
        other = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href={quoteattr(f"{SITE}/{v}")}/>' for l, v in versions(p, known))
        rows.append(f'<url><loc>{escape(f"{SITE}/{p}")}</loc>{other}</url>')
    with open(f'{out}/sitemap.xml', 'w', encoding='utf8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + '\n'.join(rows) + '\n</urlset>\n')
    with open(f'{out}/robots.txt', 'w', encoding='utf8') as f: f.write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')

if __name__ == '__main__': build(sys.argv[2], town_files.towns(sys.argv[1]))
