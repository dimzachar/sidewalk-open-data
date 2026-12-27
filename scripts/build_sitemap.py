"""Tell search engines which pages there are: <out_dir>/sitemap.xml, named in <out_dir>/robots.txt.
Usage : python scripts/build_sitemap.py <data_dir> <out_dir>
`npm run site` runs it after build_site.py, because it lists the pages that are there then. A new page is in it by itself.

- A page that names itself in another language, as /streets/en/athens and /streets/el/athens or /compare and /el/compare do, has the same addresses here.
- Left out: /<town> and /<town>/<neighbourhood>, which only lead on to the map, and every page that asks search engines to stay out, as /404 does.
- No dates: a build does not know when a page last changed, and a wrong date is worse than none.
"""
import os, re, sys
import town_files
from xml.sax.saxutils import escape, quoteattr
from address import SITE
from for_engines import NOINDEX

MOST = 50000      # addresses that one sitemap may have

def pages(out, towns):
    """{address without the site's name: [(language, whole address)]} of all pages."""
    found = {}
    for folder, _, files in os.walk(out):
        for f in files:
            path = os.path.relpath(os.path.join(folder, f), out).replace(os.sep, '/')
            if not path.endswith('.html') or path[:-5].split('/')[0] in towns: continue
            with open(f'{out}/{path}', encoding='utf8') as page: text = page.read()
            if NOINDEX not in text: found['' if path == 'index.html' else path[:-5]] = re.findall(r'<link rel="alternate" hreflang="([\w-]+)" href="([^"]+)">', text)
    return dict(sorted(found.items()))

def build(out, towns):
    found = pages(out, set(towns))
    assert len(found) <= MOST, 'split the sitemap: one file may have 50,000 addresses'
    rows = [f'<url><loc>{escape(f"{SITE}/{p}")}</loc>' + ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href={quoteattr(a)}/>' for l, a in other) + '</url>' for p, other in found.items()]
    with open(f'{out}/sitemap.xml', 'w', encoding='utf8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + '\n'.join(rows) + '\n</urlset>\n')
    with open(f'{out}/robots.txt', 'w', encoding='utf8') as f: f.write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')

if __name__ == '__main__': build(sys.argv[2], town_files.towns(sys.argv[1]))
