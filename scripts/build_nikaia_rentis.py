"""Build the Nikaia-Rentis dataset: the planned width of each street, from the municipality's city plan.

Usage : python scripts/build_nikaia_rentis.py <cache_dir> <data_dir>     (writes nikaia-rentis.geojson and nikaia-rentis.csv)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap), and from the municipality's map server (CC BY 4.0) the legal
city blocks of Nikaia and of Agios Ioannis Rentis and the municipal boundary. Streets outside the boundary are left out.

Measured exactly as for Heraklion: scripts/build_heraklion.py explains the columns.
"""
import json, os, sys
from shapely.geometry import shape
from shapely.ops import polygonize, unary_union
from build_heraklion import build, fetch, polygons

TOWN, PREFIX, BOX, GRID = 'nikaia-rentis', 'nik', (23.608, 37.951, 23.693, 37.999), (4, 3)
LAYER = 'https://gis.nikaia-rentis.gov.gr/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&typename=geonode:{}&outputFormat=json&srsName=EPSG:2100'
BLOCKS, BOUNDARY = ('ot_polygon_NIKAIA', 'ot_polygon_RENTI'), 'orio_dimou'

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    layer = lambda name: fetch(cache, name + '.json', LAYER.format(name))
    edge = [shape(f['geometry']) for f in json.load(open(layer(BOUNDARY), encoding='utf8'))['features']]        # published as a line
    build(cache, data, TOWN, PREFIX, polygons(*map(layer, BLOCKS)), BOX, GRID, unary_union(list(polygonize(unary_union(edge)))))

if __name__ == '__main__': main(*sys.argv[1:3])
