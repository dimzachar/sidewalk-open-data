"""Brings the scripts and texts of the versions before into the build that goes online, so that a page which is still open can fetch the rest of its own version.
Usage : python scripts/keep_older.py <address of the site> <folder of files that goes online>      scripts/deploy.sh runs it

scripts/build_versions.py explains the addresses. The list v/index.json of the site that is online says which files it has, and since when each older one is old.
Without that list, or with a file that does not come, the new version goes online all the same: a page that is open then says that something did not load.
"""
import concurrent.futures, datetime, json, os, re, sys, urllib.request
from build_versions import fingerprint

DAYS = 3       # how long a page may stay open and still find its files
MOST = 2000    # files. Cloudflare's free plan takes 20,000 for the whole site, and tests/test_streets.py keeps the site itself under 15,000
ADDRESS = re.compile(r'v/([0-9a-f]{8})/(?:[\w-]+/){0,2}[\w-]+\.js(?:on)?')

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as r: return r.read()

def keep(site, out, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    with open(f'{out}/v/index.json', encoding='utf8') as f: files = json.load(f)
    try: online = json.loads(get(f'{site}/v/index.json'))
    except urllib.error.HTTPError as e:
        if e.code != 404: raise
        return 0      # the first version that has such a list
    old = {a: datetime.datetime.fromisoformat(since) if since else now for a, since in online.items() if a not in files and ADDRESS.fullmatch(a)}
    wanted = sorted((a for a, since in old.items() if now - since < datetime.timedelta(days=DAYS)), key=old.get, reverse=True)[:MOST]
    def bring(a):
        try: b = get(f'{site}/{a}')
        except OSError as e: return a, e
        if fingerprint(b) != ADDRESS.fullmatch(a)[1]: return a, 'not the file of that address'
        os.makedirs(os.path.dirname(f'{out}/{a}'), exist_ok=True)
        with open(f'{out}/{a}', 'wb') as f: f.write(b)
        files[a] = old[a].isoformat(timespec='seconds')
    with concurrent.futures.ThreadPoolExecutor(16) as many: lost = [x for x in many.map(bring, wanted) if x]
    for a, why in lost[:5]: print(f'::warning::{a} is not kept: {why}')
    with open(f'{out}/v/index.json', 'w', encoding='utf8') as f: json.dump(files, f, separators=(',', ':'))
    return len(wanted) - len(lost)

if __name__ == '__main__': print(f'Kept {keep(*sys.argv[1:3])} files of the versions before')
