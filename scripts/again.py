"""Files that many steps of the build read. The streets of the towns were parsed about fifteen times in one build, which was a third of its time.

keep(paths) parses them once, on all processors, before the steps start. read(path) then gives a copy of its own each time, which a step may change, several times faster than parsing.
A file that was not kept, or that has changed since, is parsed as usual, so read() works everywhere."""
import json, marshal, multiprocessing, os

kept = {}      # {path: (its state when it was read, its content)}. The processes that start later have it too

def _state(path): s = os.stat(path); return s.st_mtime_ns, s.st_size

def _parse(path):
    state = _state(path)
    with open(path, encoding='utf8') as f: return path, (state, marshal.dumps(json.load(f)))

def keep(paths):
    with multiprocessing.get_context('fork').Pool() as pool: kept.update(pool.imap_unordered(_parse, sorted(paths, key=os.path.getsize, reverse=True)))

def read(path):
    if path in kept and kept[path][0] == _state(path): return marshal.loads(kept[path][1])
    with open(path, encoding='utf8') as f: return json.load(f)
