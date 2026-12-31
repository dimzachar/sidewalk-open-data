"""Rank the streets of a town by width, for data/v1/narrowest/<town>.json. scripts/build_open_data.py runs it, and the MCP server reads the result.

One list for each part of the street, state and kind of source, so a survey, a map outline and a plan are never ranked together.
- A street stands where its typical width puts it: half of the metres read are as narrow or narrower. It is always a width or class that the source gives.
- Streets with the same typical width share a place. The one with more metres that narrow comes first. A range is placed by its lower end.
- A missing sidewalk has no width. Its metres are in missing_m, apart from unread_m, where this source says nothing.
- Left out: streets rebuilt after the recording (rebuilt_by), pedestrian streets and steps, streets without a name, those with under LEAST metres read, estimates, OpenStreetMap and figures of low confidence.
"""
from collections import Counter
from math import fsum

LEAST, LONGEST = 100, 200                     # metres read of a street, and streets in a list
KINDS = ('surveyed', 'study', 'outline', 'city_plan', 'proposal')
PARTS = ('sidewalk', 'road', 'street')

size = lambda w: (w['min_m'] or 0, float('inf') if w['max_m'] is None else w['max_m'])
ends = lambda w: {'min_m': w['min_m'], 'max_m': w['max_m']}

def street(stretches, wanted, sides):
    """What one source kind says about one street, or None when it read too little."""
    read, missing, unread = [], [], []
    for s in stretches:
        found = [w for w in s['widths'] if (w['part'], w['state'], w['kind']) == wanted and w['confidence'] != 'low']
        read += [(size(w), s['length_m'], w, s) for w in found if w['figure'] != 'none']
        missing.append(s['length_m'] * sum(w['figure'] == 'none' for w in found))
        unread.append(s['length_m'] * max(0, sides - len(found)))
    metres = fsum(m for _, m, *_ in read)
    out = {'read_m': round(metres), 'missing_m': round(fsum(missing)), 'unread_m': round(fsum(unread))}
    if metres < LEAST: return out, None
    read.sort(key=lambda r: r[0])
    so_far = 0
    for typical, m, w, _ in read:
        so_far += m
        if so_far >= metres / 2: break
    longest = max((r for r in read if r[0] == typical), key=lambda r: r[1])[3]
    return {'typical': ends(w), 'narrowest': ends(read[0][2]), 'as_narrow_m': round(fsum(r[1] for r in read if r[0] <= typical)), **out}, longest

def rank(stretches, names, middle):
    """The lists of one town. names: street names that must not be stored with the widths, by stretch id."""
    streets = {}
    for s in stretches:
        name = s['street_name'] or (names or {}).get(s['id'])
        if name and not s['on_foot']: streets.setdefault(name, []).append(s)
    there = {(w['part'], w['state'], w['kind']) for s in stretches for w in s['widths']}
    lists = []
    for wanted in sorted((x for x in there if x[0] in PARTS and x[2] in KINDS), key=lambda x: (PARTS.index(x[0]), KINDS.index(x[2]))):
        rows, bare = [], 0
        for name, S in streets.items():
            row, at = street(S, wanted, 2 if wanted[0] == 'sidewalk' else 1)
            if at:
                lat, lon = middle(at['line'])
                rows.append({'street_name': name if at['street_name'] else None, 'id': at['id'], **row, 'lat': lat, 'lon': lon})
            elif row['missing_m'] >= LEAST and not row['read_m']: bare += 1
        if not rows and not bare: continue
        rows.sort(key=lambda r: (size(r['typical']), -r['as_narrow_m'], r['id']))
        same = Counter(size(r['typical']) for r in rows)
        places, before = {}, 0
        for r in rows:
            if size(r['typical']) not in places: places[size(r['typical'])] = before + 1
            before += 1
        used = [w for s in stretches for w in s['widths'] if (w['part'], w['state'], w['kind']) == wanted and w['confidence'] != 'low']
        classes = {size(w): ends(w) for w in used if w['figure'] == 'class'}
        lists.append({
            **dict(zip(('part', 'state', 'kind'), wanted)), 'sources': sorted({w['source'] for w in used}), 'streets_ranked': len(rows), 'streets_only_missing': bare,
            'classes': [{**classes[c], 'streets': same[c]} for c in sorted(classes)],
            'streets': [{'place': places[size(r['typical'])], **r} for r in rows[:LONGEST]]})
    return {'least_read_m': LEAST, 'lists': lists}
