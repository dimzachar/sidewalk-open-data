"""After a move to a new address: the pages at an old address lead to the new one.
Usage : python scripts/forward.py <out_dir>       the last step of `npm run site`

The same files answer at every address, and a file cannot redirect by its host without starting the Worker for each visit, which the free plan counts.
So each page asks the browser where it is, and goes on to the same page, street and route at the new address. Without an old address in data/site.json nothing is added.
A copy that a visitor kept on the device (site/sw.js sets KEPT) opens where it is, because it is there for when nothing can be reached. It says that the map has moved.
/embed stays where it is, because it stands in other people's articles. Data files, pictures, /api and /mcp keep answering at the old address too.
"""
import json, os, sys
from address import BEFORE, SITE

def script(site=SITE, before=BEFORE):
    # a new host keeps the path, the query and the place. Not location.replace(): that marks the pages that only lead on to the map, which the tests and search engines leave out
    return f'<script>if(!self.KEPT&&{json.dumps(before)}.includes(location.hostname))location.host={json.dumps(site.removeprefix('https://'))}</script>'

def build(out, site=SITE, before=BEFORE):
    if not before: return
    mark, go = '<meta charset="utf-8">', script(site, before)
    for folder, _, files in os.walk(out):
        for f in files:
            path = os.path.join(folder, f)
            if not f.endswith('.html') or os.path.relpath(path, out) == 'embed.html': continue
            with open(path, encoding='utf8') as i: page = i.read()
            assert page.count(mark) == 1, f'{path} has no single {mark}'
            with open(path, 'w', encoding='utf8') as o: o.write(page.replace(mark, mark + go))

if __name__ == '__main__': build(sys.argv[1])
