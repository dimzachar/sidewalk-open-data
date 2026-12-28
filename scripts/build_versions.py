"""Gives every script and text file of the map an address that belongs to its content, so that a page never works with files of two versions of the site.
Usage : python scripts/build_versions.py <out_dir>      after everything that writes a script, a text file or the map page, and before scripts/build_kept.py

A new version goes online many times a day. A page that was opened before fetches its later files after it, and without this it got the new ones, which can ask for
a text or a function that it does not have.

v/<fingerprint>/<name>   a copy of <name>, which asks for the other files by such addresses too. The pages ask only for these
v/index.json             {address: null}. scripts/keep_older.py brings the files of the versions before into the build that goes online, and writes since when each is old

Which files: every script that a page names, those that such a script names, and the texts that they fetch. A name is found where it stands alone between quotes, as in
script('route.js') or import('./city.js'), so never put one together from pieces. The features are the exception: site/features.js gets their fingerprints as a list.
The pages beside the map, such as /duel, also get GUARD, which has arrived() of site/index.html and opens a page again whose first scripts are not there yet.
The rules of /embed allow no script inside the page, so it gets GUARD as a file, guard.js. That one has no version, because nothing could wait for it: without it, the page works as if every file were there.
Data, such as the streets of a town, has no version: columns are only ever added.

The copies, and the scripts inside the map page, are without comments, spaces and line breaks, which makes the first download about 12 KB smaller. Every name in them stays,
so what a fault says is in words of the code. The plain <name> beside v/ keeps the readable script. .maps/ gets what leads from a place in a small script back to the
readable one, for scripts/readable.js. It is not part of the site.
"""
import base64, hashlib, json, os, re, shutil, subprocess, sys

MAP = ('index.html', 'el.html')      # with a guard of their own, which also reports faults
NO_INLINE = ('embed.html',)      # the pages that may have no script inside
APART = ('sw.js', 'kept.js', 'guard.js')      # their addresses may never change, see site/sw.js, and the start of this file
TEXTS = re.compile(r'(later-[\w-]+|lists|my-street|[\w-]+/texts/known)\.json')
NAME = re.compile(r'''(?P<q>['"])(?P<name>(?:\.{0,2}/)?[\w-]+(?:/[\w-]+)*\.js(?:on)?)(?P=q)''')
FINGERPRINTS = 'const versions = {}'      # in site/features.js

ARRIVED = re.compile(r'(?m)^const arrived=.*$')      # in site/index.html
GUARD = '''%s
{let on=0;const n=history.state?.again||0;addEventListener('error',e=>{const u=e.target.src;if(on||n>2||e.target.async||!u?.includes('/v/'))return;on=1;
fetch(u,{method:'HEAD'}).then(r=>{if(r.ok||r.status==404)setTimeout(()=>{history.replaceState({again:n+1},'');location.reload()},1000<<n)},()=>{})},true)}'''

def fingerprint(b): return hashlib.sha256(b).hexdigest()[:8]
def address(name, b): return f'v/{fingerprint(b)}/{name}'

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
MAPS = f'{ROOT}/.maps'
INSIDE = re.compile(r'(?s)(?<=<script>).+?(?=</script>)')      # a script in a page

def small(js, name, maps=None):
    """The script without comments, spaces and line breaks. maps: the folder for what leads back to the readable one."""
    done = subprocess.run([f'{ROOT}/node_modules/.bin/esbuild', '--minify-whitespace', '--charset=utf8', '--log-level=error', '--loader=js', f'--sourcefile={name}', *(['--sourcemap=inline'] if maps else [])],
                          input=js.encode(), capture_output=True)
    if done.returncode: sys.exit(f'{name}: {done.stderr.decode()}')
    js, _, found = done.stdout.decode().partition('//# sourceMappingURL=data:application/json;base64,')
    if maps:
        at = f'{maps}/{name}.map'; os.makedirs(os.path.dirname(at), exist_ok=True)
        with open(at, 'wb') as f: f.write(base64.b64decode(found))
    return js.rstrip('\n')

def build(out, maps=None):
    made, open_ = {}, []
    def read(name):
        with open(f'{out}/{name}', encoding='utf8') as f: return f.read()
    def ours(name): return name not in APART and not name.startswith('vendor/') and (name.endswith('.js') or bool(TEXTS.fullmatch(name))) and os.path.isfile(f'{out}/{name}')
    def rewritten(text, folder=''):
        def one(m):
            name = os.path.normpath(os.path.join(folder, m['name']) if m['name'].startswith('.') else m['name'].lstrip('/'))      # import('./x.js') starts at the script itself
            return f"{m['q']}/{version(name)}{m['q']}" if ours(name) else m[0]
        return NAME.sub(one, text)
    def version(name):
        """The address of a file. Those that it asks for come first, because their addresses are part of its content."""
        if name in made: return made[name]
        if name in open_: sys.exit(f"{' > '.join([*open_, name])}: scripts that fetch each other in a circle cannot have a version")
        open_.append(name); text = read(name)
        if name.endswith('.js'):
            text = re.sub(r"(?<=['\"])\./(?=vendor/)", '/', rewritten(text, os.path.dirname(name)))
            if name == 'features.js':
                assert text.count(FINGERPRINTS) == 1; features = sorted(f[:-3] for f in os.listdir(f'{out}/features') if f.endswith('.js'))
                text = text.replace(FINGERPRINTS, 'const versions = ' + json.dumps({n: [version(f'features/{n}.{end}').split('/')[1] for end in ('js', 'json')] for n in features}, separators=(',', ':')))
            text = small(text, name, maps)
        open_.pop(); b = text.encode(); made[name] = at = address(name, b); os.makedirs(os.path.dirname(f'{out}/{at}'), exist_ok=True)
        with open(f'{out}/{at}', 'wb') as f: f.write(b)
        return at
    pages = {p: rewritten(read(p)) for p in MAP}; guard = GUARD % ARRIVED.search(pages[MAP[0]])[0]
    for p in MAP:      # a place in the page is a line and a column, so its script gets a line of its own, and its map the number of that line
        parts, end = [], 0
        for m in INSIDE.finditer(pages[p]):
            parts.append(pages[p][end:m.start()]); line = ''.join(parts).count('\n') + 2; end = m.end()
            parts.append('\n' + small(m[0], f'{p}-{line}', maps))
        pages[p] = ''.join(parts) + pages[p][end:]
    for folder, _, files in os.walk(out):
        for p in (os.path.relpath(os.path.join(folder, f), out) for f in files if f.endswith('.html')):
            if p in MAP: continue
            text = read(p); new = rewritten(text)
            if p in NO_INLINE: pages[p] = new.replace('<script src=', '<script src="guard.js"></script>\n<script src=', 1)
            elif new != text: pages[p] = new.replace('<script', f'<script>{guard}</script><script', 1)
    with open(f'{out}/guard.js', 'w', encoding='utf8') as f: f.write(guard + '\n')
    for p, text in pages.items():
        with open(f'{out}/{p}', 'w', encoding='utf8') as f: f.write(text)
    with open(f'{out}/v/index.json', 'w', encoding='utf8') as f: json.dump(dict.fromkeys(sorted(made.values())), f, separators=(',', ':'))
    return made

if __name__ == '__main__': shutil.rmtree(MAPS, ignore_errors=True); build(sys.argv[1], MAPS)
