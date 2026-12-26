"""Build the dataset of Eleousa (Municipality of Zitsa), from a drawing in the municipality's traffic study.

Usage : python scripts/build_eleousa.py <cache_dir> <data_dir>     (writes eleousa.geojson and eleousa.csv)
Downloads into <cache_dir> if missing: the drawings of phase C of the study (PDF, July 2021) and the street lines (OpenStreetMap).
Sheet Γ-02, on page 2, is a vector drawing at 1:2000 with named layers. A grid cross gives its place in EPSG:2100.

city_plan_street_width_m    distance between the facing street lines (ρυμοτομικές γραμμές, layers ΠΕ-ΡΓ and ΠΕ-ΟΡΓ): the whole street, sidewalks
                            included, AS PLANNED. Read like the other planned widths, by the rules of build_city_plan.py.
outline_sidewalk_*_width_m  usual width: median of readings every 2 m, square to the street, across the outline of a sidewalk (layer
                            ΥΚ-ΠΕΖΟΔΡΟΜΙΑ). Kept only where at least 3 readings and half of the stretch have one.
outline_sidewalk_*_widest_m the widest circle that fits in those outlines, in their part beside the stretch
The drawing's legend does not explain the layer of the sidewalks: that they are the ones that exist is read from its name and its content.
The base map was drawn from aerial photographs. An outline counts only beside a city block, because the layer also holds traffic islands.
A side with no outline is left blank: the drawing does not say that there is no sidewalk.
"""
import os, statistics as st, subprocess, sys
from collections import defaultdict
import pymupdf
from shapely import maximum_inscribed_circle
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree
import build_city_plan as plans, map_layer as ml

URL = 'https://www.zitsa.gov.gr/files/kikloforiaki_meleti/C_FASI_KIKLOFORIAKI_MELETI.pdf'
AREA, TILES = (20.7805, 39.6945, 20.8085, 39.7135), (3, 3)
PAGE, CROSS, AT = 1, (309.2, 94.5), (224200, 4400400)      # the sheet, a cross of its grid on the page, and what is written beside it
METRES = 200 / 283.4646                                    # one point of the page at 1:2000. The next cross of the grid is 283.46 points away
STREET_LINES, WALKS = ('ΠΕ-ΡΓ', 'ΠΕ-ΟΡΓ'), 'ΥΚ-ΠΕΖΟΔΡΟΜΙΑ'
EDGE = 226200                                              # east of this the sheet has its title and its legend
REACH = 15.0                                               # metres looked for a sidewalk on each side of a street
BY_BLOCK = 1.0                                             # metres from a city block for an outline to be a sidewalk and not an island
ASTRAY = .1                                                # share of a street's line that may lie on an outline, before the outline is not read from it

def drawing(file):
    """{layer: lines in EPSG:2100} of the sheet."""
    page = pymupdf.open(file)[PAGE]; turn, out = page.rotation_matrix, defaultdict(list)
    def at(point):
        q = pymupdf.Point(point) * turn
        return AT[0] + (q.x - CROSS[0]) * METRES, AT[1] - (q.y - CROSS[1]) * METRES
    for path in page.get_drawings():
        run, runs = [], []
        for kind, *v in path['items']:
            if kind == 'l': part = v[:2]
            elif kind == 'c': part = [v[0], v[3]]
            else: q = v[0] if kind == 'qu' else v[0].quad; part = [q.ul, q.ur, q.lr, q.ll, q.ul]
            part = [at(p) for p in part]
            if run and run[-1] == part[0]: run += part[1:]
            else: runs.append(run); run = part
        out[path['layer']] += [LineString(r) for r in [*runs, run] if len(set(r)) > 1 and max(x for x, _ in r) < EDGE]
    return out

def circle(shape):
    """The diameter of the widest circle that fits in it."""
    return max((2 * maximum_inscribed_circle(g, tolerance=.01).length for g in getattr(shape, 'geoms', [shape]) if g.geom_type == 'Polygon'), default=0.)

def main(cache, data):
    os.makedirs(cache, exist_ok=True); file = os.path.join(cache, 'drawings.pdf')
    if not os.path.exists(file): subprocess.run(['curl', '-sSf', '-m', '300', '-o', file, URL], check=True)
    drawn = drawing(file); legal = [l for k in STREET_LINES for l in drawn[k]]
    if not legal or not drawn[WALKS]: raise SystemExit('the drawing no longer has its layers')
    blocks = list(polygonize(unary_union(legal))); btree = STRtree(blocks)
    outlines = [Polygon(l.coords).buffer(0) for l in drawn[WALKS] if l.is_closed and len(l.coords) > 3]
    walks = [o for o in outlines if len(btree.query(o, 'dwithin', BY_BLOCK))]; wtree = STRtree(walks)
    edges = [LineString(c) for l in legal for c in zip(l.coords, l.coords[1:]) if c[0] != c[1]]; etree = STRtree(edges)
    cut = list(plans.pieces(*plans.streets(cache, AREA, TILES, btree))); lines = [c[4] for c in cut]; network = STRtree(lines); features = []
    for me, (way, tags, date, k, line) in enumerate(cut):
        kind = tags['highway'].removesuffix('_link'); on_foot = kind in ('pedestrian', 'steps')
        strip = line.buffer(REACH, cap_style='flat'); widest = defaultdict(float, {int(i): circle(walks[i].intersection(strip)) for i in wtree.query(strip, 'intersects')})
        got, tried = ml.across(line, me, lines, network, walks, widest, wtree, REACH)
        under = {int(i) for i in wtree.query(line, 'intersects') if walks[i].intersection(line).length > ASTRAY * line.length}       # the line of the street is off its middle
        got = {s: [r for r in v if r[1] not in under] for s, v in got.items()}
        kept = {s: None if on_foot or len(v) < max(ml.FEWEST, tried / 2) else v for s, v in got.items()}
        if not len(btree.query(line.interpolate(line.length / 2).buffer(plans.NEAR), 'intersects')) and not any(kept.values()): continue
        plan, n = plans.settle(*plans.readings(line, me, lines, network, edges, etree, blocks, btree))
        usual = {s: v and round(st.median(w for w, _ in v), 2) for s, v in kept.items()}
        most = {s: v and round(max(widest[i] for _, i in v), 2) for s, v in kept.items()}
        known = any(usual.values())
        features.append(ml.feature(dict(
            id=f'ele-{way}-{k}', settlement='eleousa', osm_way=way, street_name=tags.get('name'), road_class=kind, length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(tags.get('oneway')), left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1),
            outline_sidewalk_left_width_m=usual[1], outline_sidewalk_right_width_m=usual[-1],
            outline_sidewalk_left_widest_m=most[1], outline_sidewalk_right_widest_m=most[-1],
            clear_passage_m=None, city_plan_street_width_m=plan, plan_state=None if plan is None else 'pedestrian' if on_foot else 'unknown',
            plan_readings=n, osm_last_edit=date, best_evidence='outline' if known else 'unknown', confidence='medium' if known else None), line))
    ml.write(data, 'eleousa', features)
    rows = [f['properties'] for f in features]; km = lambda test: round(sum(p['length_m'] for p in rows if test(p)) / 1000, 2)
    L, R = 'outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m'
    print(f'{len(blocks)} city blocks; {len(outlines)} outlines, {len(walks)} of them beside a block')
    print(len(rows), 'stretches,', km(lambda p: 1), 'km; planned width', km(lambda p: p['city_plan_street_width_m']), 'km; both sidewalks', km(lambda p: p[L] and p[R]),
          'km, one', km(lambda p: bool(p[L]) != bool(p[R])), 'km')

if __name__ == '__main__': main(*sys.argv[1:3])
