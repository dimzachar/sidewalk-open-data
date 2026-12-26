"""Build the Corfu town dataset: the width of each street between the properties on its two sides, from the municipality's map server.

Usage : python scripts/build_corfu.py <cache_dir> <data_dir>     (writes corfu.geojson and corfu.csv)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap) and 906 block outlines, «Περιγράμματα ΟΤ».

The blocks are read as CADASTRAL ones, not as the city plan. Nothing on the server says so, but their only field with a meaning,
ENOT_CODE, is the first nine digits of the land registry number (KAEK) of the properties inside: true for 1,892 of the 1,897
properties compared in the middle of town (`python scripts/build_corfu.py check <cache_dir>`). So a width here is not a planned one.

property_line_street_width_m  distance between the property lines on the two sides: the whole street with its sidewalks, and any
                              other public strip beside it. Median of readings every 4 m, by the rules of build_city_plan.py
property_line_readings        how many readings that is
Nothing gives the road or the sidewalks separately, so best_evidence stays unknown.
"""
import json, os, sys
from collections import Counter
from shapely.geometry import LineString, shape
from shapely.strtree import STRtree
from build_city_plan import NEAR, WFS, fetch, legal_blocks, pieces, readings, settle, streets
from map_layer import feature, side, write

SERVER = 'https://services.opendatacorfu.gr' + WFS + 'corfu:'
BLOCKS, PROPERTIES = SERVER + 'BLOCKS_CORFU', SERVER + 'cad_pol_ktimatologio&bbox=149000,4393300,149900,4394300,EPSG:2100'
AREA, GRID = (19.840, 39.585, 19.945, 39.650), (8, 7)      # Corfu town and the suburbs next to it

def check(cache):
    """Compare the code of each block with the land registry numbers of the properties inside it."""
    read = lambda name, url: json.load(open(fetch(cache, name, url), encoding='utf8'))['features']
    blocks = read('blocks', BLOCKS); tree = STRtree([shape(f['geometry']) for f in blocks]); same = Counter()
    for f in read('properties', PROPERTIES):
        inside = tree.query(shape(f['geometry']).representative_point(), 'intersects')
        if len(inside): same[f['properties']['kaek'].startswith(blocks[inside[0]]['properties']['ENOT_CODE'])] += 1
    print(same[True], 'of', sum(same.values()), 'properties have the code of their block')

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    blocks = legal_blocks(fetch(cache, 'blocks', BLOCKS)); btree = STRtree(blocks)
    rings = [r for b in blocks for g in getattr(b, 'geoms', [b]) if g.geom_type == 'Polygon' for r in (g.exterior, *g.interiors)]
    edges = [LineString(c) for r in rings for c in zip(r.coords, r.coords[1:]) if c[0] != c[1]]; tree = STRtree(edges)
    cut = list(pieces(*streets(cache, AREA, GRID, btree))); lines = [c[4] for c in cut]; network = STRtree(lines); feats = []
    for i, (way, t, date, k, line) in enumerate(cut):
        if not len(btree.query(line.interpolate(line.length / 2).buffer(NEAR), 'intersects')): continue
        width, n = settle(*readings(line, i, lines, network, edges, tree, blocks, btree))
        feats.append(feature(dict(
            id=f'cor-{way}-{k}', settlement='corfu', osm_way=way, street_name=t.get('name'), road_class=t['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(t.get('oneway')), left_side_is=side(line, 1), right_side_is=side(line, -1), survey_date=None,
            clear_passage_m=None, property_line_street_width_m=width, property_line_readings=n, osm_last_edit=date, best_evidence='unknown', confidence=None), line))
    write(data, 'corfu', feats)
    km = lambda test: round(sum(f['properties']['length_m'] for f in feats if test(f['properties'])) / 1000, 1)
    print(len(feats), 'stretches', km(lambda p: 1), 'km, a width for', km(lambda p: p['property_line_street_width_m']), 'km')

if __name__ == '__main__': check(sys.argv[2]) if sys.argv[1] == 'check' else main(*sys.argv[1:3])
