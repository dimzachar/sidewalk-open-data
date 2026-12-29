"""Build the Larissa dataset from the street layer of the municipality's own map server.

Usage : python scripts/build_larissa.py <cache_dir> <data_dir>     (writes larissa.geojson and larissa.csv)
Downloads the layer «ΟΔΟΙ» (streets), a thousand pieces at a time. It has no description and no survey date, so this is how it was read:

  pavement_width        «ΠΛΑΤΟΣ ΟΔΟΣΤΡΩΜΑΤΟΣ», the road. Together with both sidewalks it is within 0.5 m of the distance between the legal
                        blocks on 54% of 3,563 pieces, and it has values such as 4.7 m, so it was read as the street today and not the plan
  sidewalk_width_1, _2  the two sidewalks. NOTHING SAYS WHICH IS LEFT AND WHICH IS RIGHT. Compared with the distance from the street line to
                        the block on each side, 1 is the left one in 52% of 201 pieces with clearly different sides, no better than a coin.
                        Equal widths go to both sides. Different ones go to survey_sidewalk_narrower_m and _wider_m, which name no side
  sidewalk_material     7, «ΔΕΝ ΥΠΑΡΧΕΙ» (does not exist): no sidewalk where no width is given. With a width the two contradict each other

Left blank, and counted when this runs: that contradiction; zeros; sidewalks of 10 m or more and roads over 25 m, which look like metres
typed without the decimal point. They are not corrected. Streets the layer marks as not opened are left out.
Not used: category_width (a list of standard cross-sections, filled on 157 pieces) and road_width (nothing says what it measures).

city_plan_street_width_m comes from another service of the same server, the city plan: the distance between the facing blocks («Ο.Τ.»), the whole
street, sidewalks included, AS PLANNED. It is read along the same street lines by the rules of build_city_plan.py. Blank where the street lies
outside the areas for which the server names an approved plan, beside a block without a number, beside a block whose list of changes («ΤΡΟΠΟΠΟΙΗΣΕΙΣ»)
has one that was annulled or rejected, where the road alone is wider than the planned street: then the plan or the road is wrong here, and where
the plan gives one piece two widths, such as 17 m and then 7 m past a traffic island: neither is true of the whole piece.
It is never compared with the widths above. Nothing dates those, and some are exactly a standard cross-section, so they may be the plan themselves.
"""
import json, os, re, subprocess, sys
from collections import Counter
from shapely import make_valid
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree
import build_city_plan as plans, map_layer as ml

LAYER = 'https://gis.larissa-dimos.gr/server/rest/services/poleod/Roads/MapServer/2'
PLAN = 'https://gis.larissa-dimos.gr/server/rest/services/poleod/topo/MapServer/'
BLOCKS, CHANGES, APPROVED = PLAN + '7', PLAN + '10', PLAN + '18'      # whole city blocks, the changes made to each, the areas with an approved plan
UNDONE, NOT_STREETS = re.compile(r'[άα]κ[υύ]ρ[ωώ]|απορρ[ιί]', re.I), re.compile('[ύυ]ψου', re.I)      # a change annulled or rejected, unless it was about the height of buildings
PAGE, MISSING = 1000, 7                # pieces in each answer; the material that says there is no sidewalk
WIDEST_ROAD, WIDEST_WALK = 25, 10      # metres
KIND = {1: 'primary', 2: 'secondary', 3: 'tertiary', 4: 'tertiary', 6: 'pedestrian', 7: 'residential', 8: 'pedestrian', 25: 'pedestrian'}      # the layer's street categories
TWO_WIDTHS, STEADY = 1.5, .2             # metres: a second width differs by more than this from the first, and stays within this from one reading to the next
CLOSE = 60                             # metres: a street without widths is listed as unknown when streets with widths lie all around it

def download(folder, layer=LAYER, name='streets', shapes=True):
    """Everything in a layer. Stops if the server holds another number than it sent."""
    os.makedirs(folder, exist_ok=True)
    def ask(part, query):
        f = f'{folder}/{part}.json'
        if not os.path.exists(f):
            subprocess.run(['curl', '-sSf', '-m', '120', '-o', f + '.part', f'{layer}/query?where=1%3D1&f=json&{query}'], check=True); os.replace(f + '.part', f)
        with open(f, encoding='utf8') as r: return json.load(r)
    count = ask('count' if layer == LAYER else f'{name}_count', 'returnCountOnly=true')['count']; found = []
    for at in range(0, count, PAGE):
        found += ask(f'{name}_{at}', f'outFields=*&outSR=2100&orderByFields=objectid&resultOffset={at}&resultRecordCount={PAGE}' + ('' if shapes else '&returnGeometry=false'))['features']
    if len({f['attributes']['objectid'] for f in found}) != count: raise SystemExit(f'the server holds {count} {name} and sent {len(found)}')
    return found

def area(f):
    """The shape of a block or an area. Its holes are rings inside the first one. One block has no shape."""
    rings = [Polygon(r) for r in (f.get('geometry') or {}).get('rings', []) if len(r) > 3]; shape = Polygon()
    for r in rings: shape = shape.symmetric_difference(make_valid(r))
    return shape

def undone(change):
    """Was this change to the plan annulled or rejected later? Then nothing says which version the block is drawn in."""
    said = ' '.join(change[k] or '' for k in ('fek', 'descr', 'hints', 'comments'))
    return bool(UNDONE.search(said)) and not NOT_STREETS.search(said)

def two_widths(v, w):
    """Do these readings hold a second width beside w, as steady as a planned one? A street that only opens towards its corner has none."""
    return any(max(some) - min(some) <= STEADY and min(abs(x - w) for x in some) > TWO_WIDTHS for some in zip(*(v[k:] for k in range(plans.FEWEST))))

class CityPlan:
    """Planned widths, read between the blocks of the city plan along any of the street lines."""
    def __init__(self, cache, lines):
        found = [(f['attributes'], area(f)) for f in download(cache, BLOCKS, 'blocks')]; found = [(p, b) for p, b in found if not b.is_empty]
        again = {f['attributes']['ot_id'] for f in download(cache, CHANGES, 'changes', False) if undone(f['attributes'])}
        self.approved = unary_union([area(f) for f in download(cache, APPROVED, 'approved')])
        self.blocks = [b for _, b in found]; self.tree = STRtree(self.blocks)
        self.unsure = STRtree([b for p, b in found if not (p['ot_num'] or '').strip() or p['ot_id'] in again])
        self.edges = [LineString(c) for b in self.blocks for g in getattr(b, 'geoms', [b]) if g.geom_type == 'Polygon' for r in (g.exterior, *g.interiors) for c in zip(r.coords, r.coords[1:]) if c[0] != c[1]]
        self.legal, self.lines, self.network = STRtree(self.edges), lines, STRtree(lines)

    def width(self, me, road):
        """(planned width, readings, why it is blank) of one line, whose road is this wide."""
        line = self.lines[me]; v, tried = plans.readings(line, me, self.lines, self.network, self.edges, self.legal, self.blocks, self.tree); w, n = plans.settle(v, tried)
        if w is None: return None, None, 'plan: no blocks facing each other along the street'
        why = ('outside the approved plan' if not self.approved.contains(line.interpolate(.5, normalized=True)) else
               'beside a block without a number or with an annulled change' if len(self.unsure.query(line.buffer(w, cap_style='flat'), 'intersects')) else
               'the road alone is wider' if road and road > w else 'two widths along one piece' if two_widths(v, w) else None)
        return (None, None, 'plan: ' + why) if why else (w, n, None)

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
    rows, blank, seen, every = [], Counter(), set(), []
    for f in download(cache):
        p = f['attributes']; every += [LineString([c[:2] for c in path]) for path in (f.get('geometry') or {}).get('paths', []) if len(path) > 1]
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
                survey_road_width_m=w, **widths, clear_passage_m=None, city_plan_street_width_m=None, plan_state=None, plan_readings=None, best_evidence='survey' if known else 'unknown', confidence='medium' if known else None)))
    measured = [l for _, l, r in rows if r['survey_road_width_m'] is not None or r['survey_sidewalk_left_min_m'] is not None or r['survey_sidewalk_narrower_m'] is not None]
    area = unary_union([l.buffer(CLOSE) for l in measured]).buffer(5 - CLOSE)
    kept = [(l, r) for _, l, r in rows if area.contains(l)]
    city, at = CityPlan(cache, every), {l.wkb: i for i, l in enumerate(every)}      # with the streets that are not kept: a reading must not run across one
    for line, r in kept:
        w, n, why = city.width(at[line.wkb], r['survey_road_width_m'])
        if why: blank[why] += 1
        else: r.update(city_plan_street_width_m=w, plan_readings=n, plan_state='pedestrian' if r['survey_pedestrian_street'] else 'unknown')
    ml.write(data, 'larissa', [ml.feature(r, l) for l, r in kept])
    km = lambda test: round(sum(r['length_m'] for _, r in kept if test(r)) / 1000, 1)
    print(len(kept), 'stretches,', km(lambda r: 1), 'km; road width', km(lambda r: r['survey_road_width_m']), 'km; both sidewalks the same', km(lambda r: r['survey_sidewalk_left_min_m'] is not None),
          'km, of which none', km(lambda r: r['survey_sidewalk_left_min_m'] == 0), 'km; two different ones', km(lambda r: r['survey_sidewalk_narrower_m'] is not None), 'km; pedestrian', km(lambda r: r['survey_pedestrian_street']), 'km; planned width', km(lambda r: r['city_plan_street_width_m']), 'km')
    for why, n in blank.most_common(): print(f'{n:5} {why}')

if __name__ == '__main__': main(*sys.argv[1:3])
