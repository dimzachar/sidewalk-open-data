"""Files that many steps of the build read. The streets of the towns were parsed about fifteen times in one build, which was a third of its time.

keep(paths) parses them once, on all processors, before the steps start. read(path) then gives a copy of its own each time, which a step may change, several times faster than parsing.
A file that was not kept, or that has changed since, is parsed as usual, so read() works everywhere.

A street whose source left out an accent comes with the name that the site shows (accents.py). as_published=True gives the name of the source, for the open dataset."""
import json, marshal, multiprocessing, os
import accents

kept = {}      # {path: (its state when it was read, its content)}. The processes that start later have it too

def _state(path): s = os.stat(path); return s.st_mtime_ns, s.st_size

def _parse(path):
    state = _state(path)
    with open(path, encoding='utf8') as f: x = json.load(f)
    source = marshal.dumps(x)
    return path, (state, source, marshal.dumps(x) if _show(path, x) else source)

def _show(path, x):
    """Puts the names that the site shows in the files of streets, and says whether one changed. The streets that only lead on have theirs as "name"."""
    if not isinstance(x, dict): return False
    names, changed, key = accents.table(), False, 'name' if os.path.basename(os.path.dirname(path)) == 'links' else 'street_name'
    for s in x.get('stretches') or [f.get('properties') for f in x.get('features') or ()]:
        if isinstance(s, dict) and s.get(key) and s[key] in (own := names.get(s.get('settlement') or s.get('town'), {})): s[key] = own[s[key]]; changed = True
    return changed

def keep(paths):
    with multiprocessing.get_context('fork').Pool() as pool: kept.update(pool.imap_unordered(_parse, sorted(paths, key=os.path.getsize, reverse=True)))

def read(path, as_published=False):
    if path in kept and kept[path][0] == _state(path): return marshal.loads(kept[path][1 if as_published else 2])
    with open(path, encoding='utf8') as f: x = json.load(f)
    if not as_published: _show(path, x)
    return x
