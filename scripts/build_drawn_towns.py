"""Build towns whose own map server draws kerbs, walls and buildings: Kalamaria, and Stavroupoli in Pavlos Melas.

Usage : python scripts/build_drawn_towns.py <town> <cache_dir> <data_dir>     (writes <town>.geojson and <town>.csv)
Downloads into <cache_dir> if missing: the lines of the town's map server and the street lines (OpenStreetMap).

The maps have no width numbers. The widths are measured as in build_thessaloniki.py: every 4 m along a street, the road from kerb to kerb and
each sidewalk from the kerb to the first wall, fence or building. A building ends a sidewalk only where it stands on the line of its city block,
as the town's own layer of blocks draws it. Any other building may have an open yard in front of it, so nothing is read there.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from shapely import make_valid
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree
import map_layer as ml
from build_city_plan import pieces, streets
from build_thessaloniki import HOUSE, KERB, NARROWEST, OTHER, ROAD_SPREAD, WALL, edges_of, front, readings, settle

BLOCK, SET_BACK, ON_LINE = 'block', 'set back', .6      # a building this close to the line of its block, in metres, stands on it
THROUGH = 15.0                                    # metres of a city block on the way to a kerb: it is the kerb of the street behind. The plan's blocks reach some metres into real streets
KALAMARIA = 'https://services8.arcgis.com/5IrPMaiHYysccvch/arcgis/rest/services/'
MELAS = 'https://services3.arcgis.com/sMRN1skMfkslexa0/arcgis/rest/services/'
FIELD, HIDDEN = 'Eidos', 'Koinopoiisi'         # Kalamaria's kind of line, and whether the municipality publishes it
KINDS = {'Κράσπεδο': KERB, **dict.fromkeys(('Μανδρότοιχος', 'Συρματοπερίφραξη', 'Περίφραξη', 'Τοιχίο', 'Περίφραξη τοίχος', 'Περίφραξη σύρμα'), WALL), 'Κτίριο': HOUSE,
         **dict.fromkeys(('Φρύδι πρανούς', 'Πόδι πρανούς', 'Σκάλες', 'Πρανή', 'Βράχοι', 'Γέφυρα', 'Πεζόδρομος', 'Πεζόδρομος Σκρα'), OTHER)}
TOWNS = {
    'kalamaria': dict(key='kma', box=(22.930, 40.555, 22.980, 40.598), grid=(4, 4), layers=[
        (KALAMARIA + quote('Τοπογραφικό_Υπόβαθρο') + '/FeatureServer/1', None), (KALAMARIA + quote('Κτίριο') + '/FeatureServer/1', HOUSE),
        (KALAMARIA + quote('Οικοδομικά_Τετράγωνα') + '/FeatureServer/0', BLOCK)]),
    'stavroupoli': dict(key='sta', box=(22.918, 40.654, 22.946, 40.690), grid=(3, 4), layers=[
        (MELAS + 'stayrgen/FeatureServer/21', KERB), (MELAS + 'stayrgen/FeatureServer/22', WALL), (MELAS + 'stayrgen/FeatureServer/17', HOUSE), (MELAS + 'stayrpol/FeatureServer/3', BLOCK)]),
}
# Sides left blank after a look at the drawing, on 2026-12-30: the stretch and L or R. The roadway itself was read there: the only kerb
# belongs to the sidewalk across the street, and the street line lies on that kerb or behind it.
NOT_WALKS = {'sta-612777002-0R', 'sta-568574158-0L', 'kma-18139215-6L'}
PAGE, NEAR = 1000, 15          # rows in one answer; metres from a block of the municipality, within which a street belongs to the town

def ask(url):
    return json.loads(subprocess.run(['curl', '-sSf', '--retry', '3', '-m', '60', url], capture_output=True, text=True, check=True).stdout)

def layer(folder, n, url):
    """All features of one layer, in metres."""
    kept = os.path.join(folder, f'layer_{n}.json')
    if not os.path.exists(kept):
        key, count = ask(f'{url}?f=json')['objectIdField'], ask(f'{url}/query?where=1%3D1&returnCountOnly=true&f=json')['count']
        page = lambda at: ask(f'{url}/query?where=1%3D1&outFields=*&outSR=2100&orderByFields={key}&resultOffset={at}&resultRecordCount={PAGE}&f=json')['features']
        with ThreadPoolExecutor(4) as pool: rows = [f for part in pool.map(page, range(0, count, PAGE)) for f in part]
        assert len(rows) == count, url
        with open(kept, 'w', encoding='utf8') as out: json.dump(rows, out, ensure_ascii=False)
    return json.load(open(kept, encoding='utf8'))

def drawing(folder, layers):
    """The lines of the map by kind."""
    found = {k: [] for k in (KERB, WALL, HOUSE, OTHER, BLOCK)}
    for n, (url, kind) in enumerate(layers):
        for f in layer(folder, n, url):
            k, g = kind or KINDS.get(f['attributes'][FIELD]), f.get('geometry') or {}
            if not k or f['attributes'].get(HIDDEN) == 'Όχι': continue
            for line in g.get('paths') or g.get('rings') or []:
                line = [p[:2] for p in line]
                if len(line) > 1 and line[0] != line[1]: found[k].append(LineString(line))
    return found

def known_fronts(found):
    """Every straight piece of the drawing with its kind. A building away from the line of its block is not the end of a sidewalk."""
    edges, kinds = edges_of(found); blocks = STRtree(found[BLOCK])
    on = lambda e: any(all(found[BLOCK][i].distance(e.interpolate(x, normalized=True)) <= ON_LINE for x in (0, .5, 1)) for i in blocks.query(e, 'dwithin', ON_LINE))
    return edges, [SET_BACK if k == HOUSE and not on(e) else k for e, k in zip(edges, kinds)]

def measure(cut, found):
    """For each stretch of street: ((road, readings), (left, readings, end), (right, readings, end)), or None outside the drawn part of the town."""
    edges, kinds = known_fronts(found); tree, land = STRtree(edges), [make_valid(Polygon(b.coords)) for b in found[BLOCK] if len(b.coords) > 3]; blocks = STRtree(land); lines = [c[4] for c in cut]; network, read = STRtree(lines), {}
    through = lambda way: any(land[i].intersection(way).length > THROUGH for i in blocks.query(way, 'intersects'))
    for i, (way, t, _, k, line) in enumerate(cut):
        if not len(blocks.query(line.interpolate(line.length / 2).buffer(NEAR), 'intersects')): continue
        read[way, k] = ([], {1: [], -1: []}, 0) if t['highway'] in ('pedestrian', 'steps') else readings(line, i, lines, network, edges, kinds, tree, through)
    out = []
    for way, t, _, k, _ in cut:
        if (way, k) not in read: out.append(None); continue
        road, fronts, n = read[way, k]; sides = []
        for s in (1, -1):
            sides.append(front(fronts[s], n, [f for j in (k - 1, k + 1) if (way, j) in read for f in read[way, j][1][s]]))
        w, m = settle(road, n, ROAD_SPREAD)
        out.append(((w, m) if w is not None and w >= NARROWEST else (None, None), *sides))
    return out

def main(name, cache, data):
    town = TOWNS[name]; os.makedirs(cache, exist_ok=True); found = drawing(cache, town['layers'])
    cut = list(pieces(*streets(cache, town['box'], town['grid'], STRtree([box(-1e7, -1e7, 1e7, 1e7)])))); features = []
    for (way, t, date, k, line), got in zip(cut, measure(cut, found)):
        if got is None: continue
        (w, m), (l, lm, lk), (r, rm, rk) = (got[0], *((None, None, None) if f"{town['key']}-{way}-{k}{z}" in NOT_WALKS else side for z, side in zip('LR', got[1:]))); known = any(v is not None for v in (w, l, r))
        features.append(ml.feature(dict(
            id=f"{town['key']}-{way}-{k}", settlement=name, osm_way=way, street_name=t.get('name'), road_class=t['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1), basemap_road_width_m=w, basemap_road_readings=m,
            basemap_sidewalk_left_m=l, basemap_sidewalk_left_readings=lm, basemap_sidewalk_left_to=lk, basemap_sidewalk_right_m=r, basemap_sidewalk_right_readings=rm, basemap_sidewalk_right_to=rk,
            clear_passage_m=None, osm_last_edit=date, best_evidence='basemap' if known else 'unknown', confidence='medium' if known else None), line))
    ml.write(data, name, features)
    km = lambda key: round(sum(f['properties']['length_m'] for f in features if key is None or f['properties'][key] is not None) / 1000, 1)
    print(len(features), 'stretches', km(None), 'km; road', km('basemap_road_width_m'), 'km; left', km('basemap_sidewalk_left_m'), 'km; right', km('basemap_sidewalk_right_m'), 'km')

if __name__ == '__main__': main(*sys.argv[1:4])
