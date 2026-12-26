"""The data files of the page, made small: a phone downloads and reads them several times faster than one object per stretch.

n      how many rows there are
cols   for each property either its value in every row, or "of", its different values, and "at", which of them each row has.
       null and 0 mean that the row does not have the property
lines  for each line, such as "xy": "n", its number of points in every row, and "d", longitude and latitude in millionths of a degree.
       A point is the step from the one before it. A row's xy starts from the end of the row before, and its other lines from the start of its xy

site/data.js turns this back into rows with exactly the same values.
"""
LINES = ('xy', 'xl', 'xr')

def _column(values):
    values = [int(v) if isinstance(v, float) and v.is_integer() else v for v in values]
    key = lambda v: str(v) if isinstance(v, (list, dict)) else (type(v) is bool, v)
    seen = {}
    for v in values:
        if v is not None: seen.setdefault(key(v), (len(seen) + 1, v))
    if len(seen) * 3 > len(values): return values
    return {'of': [v for _, v in seen.values()], 'at': [0 if v is None else seen[key(v)][0] for v in values]}

def _micro(c):
    out = [round(v * 1e6) for v in c]
    assert [v / 1e6 for v in out] == list(c), f'{c} has more than six decimals'
    return out

def steps(line, x, y):
    """The line's points, each as the step from the one before it, the first from x, y. Also where it ends."""
    out = []
    for c in line:
        a, b = _micro(c); out += [a - x, b - y]; x, y = a, b
    return out, x, y

def rows(rows):
    lines = {k: {'n': [], 'd': []} for k in LINES}; x = y = 0
    for r in rows:
        start = _micro(r['xy'][0])
        for k in LINES:
            d, *end = steps(r.get(k, ()), *((x, y) if k == 'xy' else start))
            lines[k]['n'].append(len(d) // 2); lines[k]['d'] += d
            if k == 'xy': x, y = end
    names = dict.fromkeys(k for r in rows for k in r if k not in LINES)
    return {'n': len(rows), 'cols': {k: _column([r.get(k) for r in rows]) for k in names}, 'lines': lines}

def shapes(shapes):
    """Buildings and water: every ring of every shape, one after the other."""
    out = []; x = y = 0
    for s in shapes:
        n, d = [], []
        for polygon in s['g']['coordinates'] if s['g']['type'] == 'MultiPolygon' else [s['g']['coordinates']]:
            for ring in polygon:
                r, x, y = steps(ring[:-1] if ring[0] == ring[-1] else ring, x, y); n.append(len(r) // 2); d += r
        out.append({'k': s['k'], 'n': n, 'd': d})
    return {'shapes': out}
