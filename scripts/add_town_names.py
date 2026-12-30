"""Give streets that OpenStreetMap has without a name the one that the municipality itself writes on its map. Run it after the script that builds the town.

Usage : python scripts/add_town_names.py <town> <cache_dir> <data_dir>     (rewrites <town>.geojson and <town>.csv; the towns are in LAYERS, and Eleousa)
Downloads into <cache_dir> if missing: the municipality's layer of streets, from the server its city blocks come from, or for Eleousa the drawing its widths come from.

street_name          stays as OpenStreetMap has it wherever it has one. Only an empty one is filled
street_name_source   "municipality" for a name from here, otherwise blank

A name from a layer is taken only where it clearly belongs to the stretch:
- a line of the municipality with that name runs along at least SHARE of the stretch, at most NEAR metres away, and no line with another name, or without one, within twice that;
- on the streets around it that have a name in OpenStreetMap, both agree. Where they do not, one of the two is out of date or drawn off its place;
- where the same name stands beside named streets elsewhere in the town, both agree there too. In the towns in KNOWN_ONLY, whose layer often differs from OpenStreetMap,
  it must stand beside such a street, so a name that only the municipality has is left out.
On Eleousa's drawing a name is written along the middle of its street. It counts for the stretch under it and for those that go on straight in the same way of OpenStreetMap,
up to where another name begins.
A name of a street that OpenStreetMap names too, elsewhere along it, is written as there. Any other stays as the municipality writes it, mostly in capitals.

A stretch that would move the place under which "I can't pass here" counts another street (scripts/build_cant_pass.py) stays without a name, so that no press is lost.
"""
import difflib, json, math, os, re, sys, unicodedata
from collections import Counter, defaultdict
from shapely.geometry import LineString, Point, shape
from shapely.ops import transform
from shapely.strtree import STRtree
import build_cant_pass, map_layer as ml

WFS = '/geoserver/wfs'
# town: its server, and the layers of streets with the field that has the name
LAYERS = {'agrinio': ('https://gis.agrinio.gov.gr', [('agriniovec:roa_lin_odiko_diktyo_agrinio', 'name_gr'), ('agriniovec:v_roa_lin_odiko_diktyo_agios_konstantinos', 'name_gr')]),
          'kalamata': ('https://gis.kalamata.gr', [('klmtvec:roa_lin_roads_messinia', 'name_gr')]),
          'heraklion': ('http://services.heraklion.gr', [('herakliovect:map_lin_odiko', 'namegrk')]),
          'maroussi': ('https://gis.maroussi.gr', [('maroussi:inf_roads', 'nameg')]),
          'messolonghi': ('https://gis.messolonghi.gov.gr', [('mesvec:roa_lin_odiko_diktyo', 'streetname')]),
          'keratsini-drapetsona': ('https://services.keratsini-drapetsona.gr', [('vec:ty_lin_roads_gis2009', 'onoma'), ('vec:roa_lin_roads_drapetsona', 'onomasia')])}
KNOWN_ONLY = {'messolonghi'}
# one street that the municipality writes in two ways
ONE_STREET = {'agrinio': {'ΝΤΕΝΤΟΠΟΥΛΟΥ ΘΕΩΔΩΡΟΥ': 'ΝΤΕΝΤΟΠΟΥΛΟΥ ΘΕΟΔΩΡΟΥ'}}
NEAR, SHARE, STEP, SHORT = 5.0, .9, 4.0, 8.0      # metres to the line, share of the stretch, metres between the places looked at, a stretch too short to tell
AROUND, AGREE = 300.0, .8                         # metres for the streets around, and the share of their length that must agree
TURN, BEND = 15, 45                               # degrees a line may turn from the stretch, and a street may turn where its name goes on
NOT_A_NAME = re.compile(r'[^\W\d]\d[^\W\d]|ανων|αγνωστ|^τ\.?κ|^t\.?k|^\W*$|^none|^unk|πλατεια|εισοδ|εξοδ|παιδικη χαρα|πρασινο|εκπαιδευση|κεντρο|γυμνασιο|σχολειο|παρκο|προνοια|διοικηση', re.I)
WRITTEN, ALONG = 5.0, 8                           # Eleousa: metres from a name to the middle of its street, and degrees it may turn from it
plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).upper()
words = lambda s: re.findall(r'[^\W_]+', plain(s))

def same(a, b):
    """Do two spellings mean one street? "ΤΡΙΚΟΥΠΗ ΧΑΡΙΛΑΟΥ" is "Χαρ. Τρικούπη"."""
    a, b = words(a), words(b); long = lambda v: [w for w in v if len(w) > 2]
    return sorted(a) == sorted(b) or any(difflib.SequenceMatcher(None, x, y).ratio() >= .75 or len(x) > 3 and y.startswith(x[:4]) for x in long(a) for y in long(b))

def angle(a, b):
    h = math.hypot(*a) * math.hypot(*b)
    return math.degrees(math.acos(min(1, abs(a[0] * b[0] + a[1] * b[1]) / h))) if h else 90
def heading(line, d):
    a, b = line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); return b.x - a.x, b.y - a.y

def beside(line, lines, names, tree):
    """The name of the municipality's line that runs along this stretch, or None."""
    if line.length < SHORT: return None
    tried, found = max(1, round(line.length / STEP)), Counter()
    for i in range(tried):
        d = (i + .5) * line.length / tried; p, there = line.interpolate(d), {}
        for j in tree.query(p, 'dwithin', 2 * NEAR):
            if angle(heading(line, d), heading(lines[j], lines[j].project(p))) <= TURN: there[names[j]] = min(there.get(names[j], 99), lines[j].distance(p))
        if len(there) == 1 and min(there.values()) <= NEAR: found[next(iter(there))] += 1
    name, n = found.most_common(1)[0] if found else (None, 0)
    return name if n >= SHARE * tried else None

def from_layers(town, cache, rows, stretches):
    """{id: name} for the stretches without a name."""
    server, layers = LAYERS[town]; lines, names = [], []
    for layer, field in layers:
        for f in ml.download(server + WFS, layer, cache):
            said = ' '.join((f['properties'][field] or '').split()); g = shape(f['geometry']) if f['geometry'] else LineString()
            for part in getattr(g, 'geoms', [g]):
                if part.geom_type == 'LineString' and part.length: lines.append(part); names.append(None if NOT_A_NAME.search(plain(said)) else said)
    tree = STRtree(lines); read = [(p, l, beside(l, lines, names, tree)) for p, l in zip(rows, stretches)]
    both = [(p['length_m'], same(p['street_name'], n), p['street_name'], n) for p, _, n in read if p['street_name'] and n]
    near = STRtree([l.centroid for p, l, n in read if p['street_name'] and n]); known = defaultdict(list)
    for m, ok, own, n in both: known[n].append((m, ok, own))
    town_names = sorted({p['street_name'] for p in rows if p['street_name']})
    agree = lambda v: sum(m for m, ok, *_ in v if ok) >= AGREE * sum(m for m, *_ in v)
    out = {}
    for p, l, n in read:
        if p['street_name'] or not n or not agree(known[n]) or town in KNOWN_ONLY and not known[n]: continue
        around = [both[i] for i in near.query(l.centroid, 'dwithin', AROUND)]
        if around and agree(around): out[p['id']] = spelled(n, [(m, own) for m, ok, own in known[n] if ok], town_names)
    return out

def spelled(name, beside, town):
    """As OpenStreetMap writes the same street, so that it does not become two: from the streets where both names stand (with their metres), or else where it has the same words."""
    count = Counter()
    for m, own in beside: count[own] += m
    return count.most_common(1)[0][0] if count else next((o for o in town if sorted(words(o)) == sorted(words(name))), name)

def labels(file):
    """[(name, its middle in EPSG:2100, its direction)] of what is written on Eleousa's drawing."""
    import pymupdf, build_eleousa as e
    page = pymupdf.open(file)[e.PAGE]; turn = page.rotation_matrix
    def at(x, y): q = pymupdf.Point(x, y) * turn; return e.AT[0] + (q.x - e.CROSS[0]) * e.METRES, e.AT[1] - (q.y - e.CROSS[1]) * e.METRES
    zero = at(0, 0)
    for line in (l for b in page.get_text('dict')['blocks'] for l in b.get('lines', [])):
        said = ' '.join(''.join(s['text'] for s in line['spans']).split()); x0, y0, x1, y1 = line['bbox']; place = at((x0 + x1) / 2, (y0 + y1) / 2); to = at(*line['dir'])
        if place[0] < e.EDGE and len(re.findall(r'[^\W\d_]', said)) > 3 and not NOT_A_NAME.search(plain(said)): yield said, place, (to[0] - zero[0], to[1] - zero[1])

def along(rows, stretches, written):
    """{id: name}: each name for the stretch it is written on and those that go on from there in the same way."""
    tree, on, ways, out = STRtree(stretches), defaultdict(set), defaultdict(list), {}
    for said, place, way in written:
        p = Point(place); hits = [(stretches[i].distance(p), i) for i in tree.query(p, 'dwithin', WRITTEN) if angle(way, heading(stretches[i], stretches[i].project(p))) <= ALONG]
        if hits: on[min(hits)[1]].add(said)
    for i, p in enumerate(rows): ways[p['osm_way']].append(i)
    for run in ways.values():
        run.sort(key=lambda i: int(rows[i]['id'].rsplit('-', 1)[1])); reach = defaultdict(set)
        def straight(a, b):
            """Does the street go on from stretch a to the next one, b, without a gap or a sharp bend?"""
            a, b = stretches[a], stretches[b]; (x1, y1), (x2, y2), (x3, y3), (x4, y4) = *a.coords[-2:], *b.coords[:2]
            u, v = (x2 - x1, y2 - y1), (x4 - x3, y4 - y3)
            return math.hypot(x3 - x2, y3 - y2) < 1 and math.hypot(*u) and math.hypot(*v) and (u[0] * v[0] + u[1] * v[1]) / math.hypot(*u) / math.hypot(*v) >= math.cos(math.radians(BEND))
        for k, i in enumerate(run):
            for said in on.get(i, ()):
                reach[i].add(said)
                for step in (1, -1):
                    j = k
                    while 0 <= j + step < len(run) and straight(run[min(j, j + step)], run[max(j, j + step)]) and not on.get(run[j + step], {said}) - {said}: j += step; reach[run[j]].add(said)
        out |= {rows[i]['id']: next(iter(names)) for i, names in reach.items() if len(names) == 1 and not rows[i]['street_name']}
    return out

def without_moving_a_count(features, names):
    """The names that leave every place where "I can't pass here" is counted today as it is."""
    row = lambda f, more: (f['properties']['id'], f['properties']['street_name'] or more.get(f['properties']['id']), f['geometry']['coordinates'])
    before, after = (build_cant_pass.streets([row(f, more) for f in features]) for more in ({}, names))
    moved = {n for n, spots in before.items() if not set(spots) <= set(after[n])}
    return {i: n for i, n in names.items() if n not in moved}, moved

def main(town, cache, data):
    os.makedirs(cache, exist_ok=True)
    with open(f'{data}/{town}.geojson', encoding='utf8') as f: features = json.load(f)['features']
    for f in features:      # a second run starts from what OpenStreetMap has
        p = f['properties']
        if p.pop('street_name_source', None): p['street_name'] = None
    rows = [f['properties'] for f in features]; stretches = [transform(ml.to_metres, LineString(f['geometry']['coordinates'])) for f in features]
    if town in LAYERS: names = from_layers(town, cache, rows, stretches)
    else:
        import build_eleousa, subprocess
        file = os.path.join(cache, 'drawings.pdf')
        if not os.path.exists(file): subprocess.run(['curl', '-sSf', '-m', '300', '-o', file, build_eleousa.URL], check=True)
        own = sorted({p['street_name'] for p in rows if p['street_name']})
        names = {i: spelled(n, [], own) for i, n in along(rows, stretches, list(labels(file))).items()}
    names = {i: ONE_STREET.get(town, {}).get(n, n) for i, n in names.items()}
    names, moved = without_moving_a_count(features, names)
    for f in features:
        p, out = f['properties'], {}
        for k, v in p.items():
            out[k] = v or names.get(p['id']) if k == 'street_name' else v
            if k == 'street_name': out['street_name_source'] = 'municipality' if p['id'] in names else None
        f['properties'] = out
    ml.write(data, town, features)
    km = lambda test: sum(p['length_m'] for p in rows if test(p)) / 1000
    print(f"{town}: {km(lambda p: not p['street_name']):.1f} of {km(lambda p: 1):.1f} km had no name, {km(lambda p: p['id'] in names):.1f} km ({len(names)} stretches) got one, {len(set(names.values()))} names; left out for a count: {sorted(moved)}")

if __name__ == '__main__': main(*sys.argv[1:4])
