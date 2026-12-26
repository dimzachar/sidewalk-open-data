"""Build the Chalandri dataset: sidewalk widths in Kato Chalandri, from the municipality's own map of its sidewalks.

Usage : python scripts/build_chalandri.py <cache_dir> <data_dir>     (writes chalandri.geojson and chalandri.csv)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap) and the sidewalk outlines (layer sw_walkability, "Βαδισιμότητα",
of the municipality's map server). The layer covers 53 city blocks of Kato Chalandri. It gives no survey date and does not say how the
outlines were drawn. Every other street of the municipality is unknown, and is not in the dataset.

outline_sidewalk_*_width_m  usual width: median of readings every 2 m, square to the street, across the sidewalk outline.
                            Kept only where at least 3 readings and half of the stretch have one.
outline_sidewalk_*_widest_m the layer's own figure (a2_width_m), the largest where several outlines lie along the stretch. It equals the
                            widest circle that fits in the outline, so it is the width at the widest point and not the usual width.
A side with no outline beside it is left blank: the layer does not say that there is no sidewalk.
"""
import statistics as st, sys
from shapely import maximum_inscribed_circle
from shapely.geometry import shape
from shapely.strtree import STRtree
import map_layer as ml

SERVER, LAYER, BOX = 'https://services.chalandri.gr/geoserver/ows', 'Dimos_Chalandriou:sw_walkability', (23.7885, 38.0095, 23.8025, 38.0192)

def main(cache, data):
    outlines = [f for f in ml.download(SERVER, LAYER, cache) if f['properties']['a1_has_sidewalk']]         # two outlines are marked as not being a sidewalk
    walks, widest = [shape(f['geometry']) for f in outlines], [f['properties']['a2_width_m'] for f in outlines]; tree = STRtree(walks)
    as_circle = sum(abs(2 * maximum_inscribed_circle(w, tolerance=.01).length - a) < .05 for w, a in zip(walks, widest))
    if as_circle < .95 * len(walks): raise SystemExit('the layer\'s width is no longer the width at the widest point')
    cut = ml.osm_streets(cache, BOX); lines = [c[4] for c in cut]; network = STRtree(lines); features, met = [], set()
    for me, (way, tags, date, k, line) in enumerate(cut):
        got, tried = ml.across(line, me, lines, network, walks, widest, tree); kind = tags['highway'].removesuffix('_link')
        if not any(got.values()): continue
        on_foot = kind in ('pedestrian', 'steps')          # a pedestrian street has no sidewalk to judge
        kept = {s: None if on_foot or len(v) < max(ml.FEWEST, tried / 2) else v for s, v in got.items()}
        met |= {i for v in kept.values() for _, i in v or []}
        usual = {s: v and round(st.median(w for w, _ in v), 2) for s, v in kept.items()}
        most = {s: v and max(widest[i] for _, i in v) for s, v in kept.items()}
        known = any(usual.values())
        features.append(ml.feature(dict(
            id=f'chal-{way}-{k}', settlement='chalandri', osm_way=way, street_name=tags.get('name'), road_class=kind, length_m=round(line.length, 1),
            oneway={'yes': 'forward', '-1': 'backward'}.get(tags.get('oneway')), left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1),
            outline_sidewalk_left_width_m=usual[1], outline_sidewalk_right_width_m=usual[-1],
            outline_sidewalk_left_widest_m=most[1], outline_sidewalk_right_widest_m=most[-1],
            clear_passage_m=None, osm_last_edit=date, best_evidence='outline' if known else 'unknown', confidence='medium' if known else None), line))
    ml.write(data, 'chalandri', features)
    rows = [f['properties'] for f in features]; km = lambda test: round(sum(p['length_m'] for p in rows if test(p)) / 1000, 2)
    L, R = 'outline_sidewalk_left_width_m', 'outline_sidewalk_right_width_m'
    print(f'{len(walks)} outlines, {as_circle} with the widest circle as their width; {len(met)} read beside a street')
    print(len(rows), 'stretches,', km(lambda p: 1), 'km; both sidewalks', km(lambda p: p[L] and p[R]), 'km, one', km(lambda p: bool(p[L]) != bool(p[R])), 'km')

if __name__ == '__main__': main(*sys.argv[1:3])
