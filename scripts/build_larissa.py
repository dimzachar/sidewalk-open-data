"""Build the Larissa dataset from the street layer of the municipality's own map server.

Usage : python scripts/build_larissa.py <cache_dir> <data_dir>     (writes larissa.geojson and larissa.csv)
Downloads one layer, «ΟΔΟΙ» (streets), a thousand pieces at a time. It has no description and no survey date, so this is how it was read:

  pavement_width        «ΠΛΑΤΟΣ ΟΔΟΣΤΡΩΜΑΤΟΣ», the road. Together with both sidewalks it is within 0.5 m of the distance between the legal
                        blocks on 54% of 3,563 pieces, and it has values such as 4.7 m, so it was read as the street today and not the plan
  sidewalk_width_1, _2  the two sidewalks. NOTHING SAYS WHICH IS LEFT AND WHICH IS RIGHT. Compared with the distance from the street line to
                        the block on each side, 1 is the left one in 52% of 201 pieces with clearly different sides, no better than a coin.
                        Equal widths go to both sides. Different ones go to survey_sidewalk_narrower_m and _wider_m, which name no side
  sidewalk_material     7, «ΔΕΝ ΥΠΑΡΧΕΙ» (does not exist): no sidewalk where no width is given. With a width the two contradict each other

Left blank, and counted when this runs: that contradiction; zeros; sidewalks of 10 m or more and roads over 25 m, which look like metres
typed without the decimal point. They are not corrected. Streets the layer marks as not opened are left out.
Not used: category_width (a list of standard cross-sections, filled on 157 pieces) and road_width (nothing says what it measures).
"""
import json, os, subprocess, sys
from collections import Counter
from shapely.geometry import LineString
from shapely.ops import unary_union
import map_layer as ml

LAYER = 'https://gis.larissa-dimos.gr/server/rest/services/poleod/Roads/MapServer/2'
PAGE, MISSING = 1000, 7                # pieces in each answer; the material that says there is no sidewalk
WIDEST_ROAD, WIDEST_WALK = 25, 10      # metres
KIND = {1: 'primary', 2: 'secondary', 3: 'tertiary', 4: 'tertiary', 6: 'pedestrian', 7: 'residential', 8: 'pedestrian', 25: 'pedestrian'}      # the layer's street categories
CLOSE = 60                             # metres: a street without widths is listed as unknown when streets with widths lie all around it

def download(folder):
    """Every piece of the layer. Stops if the server holds another number than it sent."""
    os.makedirs(folder, exist_ok=True)
    def ask(name, query):
        f = f'{folder}/{name}.json'
        if not os.path.exists(f):
            subprocess.run(['curl', '-sSf', '-m', '120', '-o', f + '.part', f'{LAYER}/query?where=1%3D1&f=json&{query}'], check=True); os.replace(f + '.part', f)
        with open(f, encoding='utf8') as r: return json.load(r)
    count = ask('count', 'returnCountOnly=true')['count']; found = []
    for at in range(0, count, PAGE):
        found += ask(f'streets_{at}', f'outFields=*&outSR=2100&orderByFields=objectid&resultOffset={at}&resultRecordCount={PAGE}')['features']
    if len({f['attributes']['objectid'] for f in found}) != count: raise SystemExit(f'the server holds {count} streets and sent {len(found)}')
    return found

def road(w):
    """(width, why it is blank)"""
    if w is None: return None, None
    return (round(w, 2), None) if 0 < w <= WIDEST_ROAD else (None, 'road: zero' if w == 0 else 'road: impossible width')

def walk(w, material):
    """(width, why it is blank) of one sidewalk. 0 is a sidewalk that the layer says is not there."""
    if material == MISSING: return (0, None) if not w else (None, 'sidewalk: a width, but marked as missing')
    if w is None: return None, None
    return (round(w, 2), None) if 0 < w < WIDEST_WALK else (None, 'sidewalk: zero' if w == 0 else 'sidewalk: impossible width')

def place(a, b):
    """The columns of two sidewalks whose sides are not known."""
    sides, pair = [None] * 4, [None] * 2
    if a is not None and a == b: sides = [a] * 4
    elif None not in (a, b): pair = sorted((a, b))
    return dict(zip(('survey_sidewalk_left_min_m', 'survey_sidewalk_left_max_m', 'survey_sidewalk_right_min_m', 'survey_sidewalk_right_max_m',
                     'survey_sidewalk_narrower_m', 'survey_sidewalk_wider_m'), sides + pair))

def main(cache, data):
    rows, blank, seen = [], Counter(), set()
    for f in download(cache):
        p = f['attributes']
        if p['open_'] in (0, -1): blank['street not opened'] += 1; continue
        for n, path in enumerate((f.get('geometry') or {}).get('paths', [])):
            line = LineString([c[:2] for c in path])
            if line.length < 3 or line.wkb in seen: continue
            seen.add(line.wkb); w, why = road(p['pavement_width']); walks = []
            for k in (1, 2):
                got, reason = walk(p[f'sidewalk_width_{k}'], p[f'sidewalk_material_{k}']); walks.append(got)
                if reason: blank[reason] += 1
            if why: blank[why] += 1
            if None in walks and walks != [None, None]: blank['only one sidewalk known, side not stated'] += 1
            kind = KIND.get(p['categoty_km']); on_foot = kind == 'pedestrian'; widths = place(*walks)
            known = on_foot or w is not None or any(v is not None for v in widths.values()); name = (p['road_name'] or '').strip()
            rows.append((known, line, dict(
                id=f"lar-{p['objectid']}" + (f'-{n}' if n else ''), settlement='larissa', street_name=name or None, road_class=kind, length_m=round(line.length, 1),
                left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1), survey_date=None, survey_pedestrian_street=True if on_foot else None,
                survey_road_width_m=w, **widths, clear_passage_m=None, best_evidence='survey' if known else 'unknown', confidence='medium' if known else None)))
    measured = [l for _, l, r in rows if r['survey_road_width_m'] is not None or r['survey_sidewalk_left_min_m'] is not None or r['survey_sidewalk_narrower_m'] is not None]
    area = unary_union([l.buffer(CLOSE) for l in measured]).buffer(5 - CLOSE)
    kept = [(l, r) for _, l, r in rows if area.contains(l)]
    ml.write(data, 'larissa', [ml.feature(r, l) for l, r in kept])
    km = lambda test: round(sum(r['length_m'] for _, r in kept if test(r)) / 1000, 1)
    print(len(kept), 'stretches,', km(lambda r: 1), 'km; road width', km(lambda r: r['survey_road_width_m']), 'km; both sidewalks the same', km(lambda r: r['survey_sidewalk_left_min_m'] is not None),
          'km, of which none', km(lambda r: r['survey_sidewalk_left_min_m'] == 0), 'km; two different ones', km(lambda r: r['survey_sidewalk_narrower_m'] is not None), 'km; pedestrian', km(lambda r: r['survey_pedestrian_street']), 'km')
    for why, n in blank.most_common(): print(f'{n:5} {why}')

if __name__ == '__main__': main(*sys.argv[1:3])
