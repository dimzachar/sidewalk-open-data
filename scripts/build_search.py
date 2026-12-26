"""What the page needs to find a street by its name, or the street nearest to a visitor.

street-names.json    every street name, with the towns and districts that have it. Loaded when a visitor starts to type
street-squares.json  the web map squares that each town or district has streets in. Loaded when a visitor asks for the nearest street

Everybody gets the same two files, so neither a typed name nor a location is ever sent.
"""
import json
from build_open_data import ZOOM, tiles

class Search:
    def __init__(self): self.places, self.names, self.squares = [], {}, {}

    def add(self, town, part, features, names=None):
        """The streets of a town, or of one district. names is for a town that keeps its street names in a file of their own."""
        at = len(self.places); self.places.append([town, part] if part else [town])
        for x in features:
            name = (names or {}).get(x['properties']['id']) or x['properties'].get('street_name')
            if name: self.names.setdefault(name, {})[at] = 1
            for x, y in tiles(x['geometry']['coordinates']): self.squares.setdefault(f'{x}/{y}', {})[at] = 1

    def save(self, out):
        for name, key, found in (('street-names', 'names', self.names), ('street-squares', 'squares', self.squares)):
            with open(f'{out}/{name}.json', 'w', encoding='utf8') as f:
                json.dump({'zoom': ZOOM, 'places': self.places, key: {k: list(found[k]) for k in sorted(found)}}, f, ensure_ascii=False, separators=(',', ':'))
