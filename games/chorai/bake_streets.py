"""The streets that the game "Χωράει;" asks about, from the open dataset of this repository.

python3 games/chorai/bake_streets.py      writes games/chorai/public/streets.json

A street is in when at least LEAST metres of its sidewalks are read in a survey or a map outline of today. Planned, estimated and
OpenStreetMap widths stay out, and so do the towns whose terms keep them out of the common download.
For each street the file keeps the metres of sidewalk at each width that the source gives, as [from, to, metres]. A missing sidewalk is [0, 0, metres].
"""
import json, math, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import build_open_data as open_data

LEAST, SPREAD, MOST = 200, 350, 260      # metres of sidewalk read; metres between two pieces of one street; streets of one town
KINDS = {'surveyed', 'outline'}
OPEN = 99                                # stands for "or more" in a class such as "over 2 m"

def metres(a, b):
    return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111320

def pieces(stretches):
    """Streets that share a name but lie apart are different streets."""
    left, out = list(stretches), []
    while left:
        group, edge = [], [left.pop()]
        while edge:
            s = edge.pop(); group.append(s)
            near = [o for o in left if min(metres(a, b) for a in (s['line'][0], s['line'][-1]) for b in (o['line'][0], o['line'][-1])) < SPREAD]
            for o in near: left.remove(o)
            edge += near
        out.append(group)
    return out

def read(stretches):
    found = defaultdict(float)
    for s in stretches:
        for w in s['widths']:
            if (w['part'], w['state']) == ('sidewalk', 'existing') and w['kind'] in KINDS and w['confidence'] != 'low':
                high = OPEN if w['max_m'] is None else w['max_m']
                found[(w['min_m'] or 0, high)] += s['length_m']
    return found

def main():
    texts, towns, sources = open_data.load(os.path.join(ROOT, 'data'), os.path.join(ROOT, 'site'))
    out, about, seen = [], {}, 0
    for town, t in towns.items():
        if not t['in_combined_file']: continue
        streets = defaultdict(list)
        for s in t['stretches']:
            if s['street_name'] and not s['on_foot'] and any(c.isalpha() for c in s['street_name']): streets[s['street_name']].append(s)
        rows = []
        for name, S in streets.items():
            for group in pieces(S):
                widths = read(group)
                total = sum(widths.values())
                if total < LEAST: continue
                at = max((s for s in group if read([s])), key=lambda s: s['length_m'])
                lat, lon = open_data.middle(at['line'])
                rows.append((total, {'n': name, 't': town, 'id': at['id'], 'at': [lat, lon], 'm': round(sum(s['length_m'] for s in group)),
                                     'w': [[a, b, round(m)] for (a, b), m in sorted(widths.items())]}))
        rows.sort(key=lambda r: (-r[0], r[1]['n']))
        if not rows: continue
        seen += len(rows)
        out += [r for _, r in rows[:MOST if town != 'athens' else 3 * MOST]]
        about[town] = {'el': t['name']['el'], 'en': t['name']['en'], 'credit': t['credit']}
    with open(os.path.join(HERE, 'public', 'streets.json'), 'w', encoding='utf8') as f:
        f.write('{"towns":' + json.dumps(about, ensure_ascii=False) + ',\n"streets":[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in out) + '\n]}\n')
    print(f'{len(out)} of {seen} streets in {len(about)} towns')

if __name__ == '__main__': main()
