"""Puts the pages with the tables of /streets several in one file, because Cloudflare's free plan takes 20,000 files for the whole site, and these were 2,254 of them.
Usage : python scripts/pack_tables.py <out_dir>      the last step of `npm run site`, because the steps before read or change the finished pages

tables/<town>/<n>.txt          pages PAGES * n + 1 to PAGES * n + PAGES of the town, in both languages. In a town with "parts", as Athens, <part>-<n>.txt.
                               First a line of JSON, {"<language>/<page>": [where it starts after that line, how long it is]} in bytes, then the pages one after the other

The Worker answers /streets/<en|el>/<town>/<page> from them, with exactly the page that build_streets.py made (worker/tables.ts, which knows PAGES too).
/streets/<en|el>/<town> stays a file: searches and shared links lead there, and a file costs none of the 100,000 requests a day.
"""
import json, re, sys
from pathlib import Path

PAGES = 5      # with more, a file takes longer to read. With fewer, there are more files

def pack(out):
    out, files = Path(out), {}
    for f in sorted((out / 'streets').glob('*/*/*.html')):
        part, n = re.fullmatch(r'(\d+-)?(\d+)', f.stem).groups(default='')
        files.setdefault(f'{f.parent.name}/{part}{(int(n) - 1) // PAGES}', []).append(f)
    for name, pages in files.items():
        where, body = {}, b''
        for f in pages:
            b = f.read_bytes(); where[f'{f.parent.parent.name}/{f.stem}'] = [len(body), len(b)]; body += b
        to = out / f'tables/{name}.txt'; to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(json.dumps(where, separators=(',', ':')).encode() + b'\n' + body)
        for f in pages: f.unlink()
    for folder in (out / 'streets').glob('*/*/'): folder.rmdir()

def unpack(out):
    """{address: page} of all the pages in these files, for the tests."""
    found = {}
    for f in sorted((Path(out) / 'tables').glob('*/*.txt')):
        head, body = f.read_bytes().split(b'\n', 1)
        for name, (start, length) in json.loads(head).items(): lang, page = name.split('/'); found[f'streets/{lang}/{f.parent.name}/{page}'] = body[start:start + length].decode('utf8')
    return found

if __name__ == '__main__': pack(sys.argv[1])
