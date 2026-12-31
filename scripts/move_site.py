"""Move the site to a new address: change data/site.json and the links in README.md, CONTRIBUTING.md, docs/ and LICENSE-DATA.txt.
Usage : python scripts/move_site.py example.gr

First connect example.gr and www.example.gr to the Worker sidewalk-map in Cloudflare (Workers & Pages, sidewalk-map, Domains). Then run this, and merge the change:
scripts/deploy.sh refuses to publish it while the new address does not show the same site. The old address and www. lead to the new one (scripts/forward.py).
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

def move(root, host):
    assert re.fullmatch(r'(?!www\.)([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}', host), f'{host}: give the name alone, in Latin letters, such as example.gr'
    file = root / 'data/site.json'; site = json.loads(file.read_text(encoding='utf8')); old = site['address'].removeprefix('https://')
    assert host != old, f'the site is at {host} already'
    site['address'] = f'https://{host}'
    site['before'] = [h for h in dict.fromkeys([*site['before'], old, f'www.{host}']) if h != host]
    file.write_text(json.dumps(site, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    for f in (root / 'README.md', root / 'CONTRIBUTING.md', root / 'LICENSE-DATA.txt', *sorted((root / 'docs').rglob('*.md'))):
        text = f.read_text(encoding='utf8')
        if f'https://{old}' in text: f.write_text(text.replace(f'https://{old}', f'https://{host}'), encoding='utf8'); print(f.relative_to(root))

if __name__ == '__main__': move(ROOT, sys.argv[1])
