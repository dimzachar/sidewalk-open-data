"""What the page needs to find a street by its name, or the street nearest to a visitor.

street-names.json    every street name, with the towns and districts that have it, each followed by the street's length there in hundreds of metres,
                     and km, the length of all streets of a town. The page puts the longest streets of the largest towns first. Loaded when a visitor starts to type
street-squares.json  the web map squares that each town or district has streets in. Loaded when a visitor asks for the nearest street

Everybody gets the same two files, so neither a typed name nor a location is ever sent.
"""
import json
from build_open_data import ZOOM, tiles

class Search:
    def __init__(self): self.places, self.names, self.squares, self.metres = [], {}, {}, {}

    def add(self, town, part, features, names=None):
        """The streets of a town, or of one district. names is for a town that keeps its street names in a file of their own."""
        at = len(self.places); self.places.append([town, part] if part else [town])
        for x in features:
            name = (names or {}).get(x['properties']['id']) or x['properties'].get('street_name')
            long = x['properties']['length_m']; self.metres[town] = self.metres.get(town, 0) + long
            if name: on = self.names.setdefault(name, {}); on[at] = on.get(at, 0) + long
            for x, y in tiles(x['geometry']['coordinates']): self.squares.setdefault(f'{x}/{y}', {})[at] = 1

    def save(self, out):
        names = {n: [v for at, long in self.names[n].items() for v in (at, max(1, round(long / 100)))] for n in sorted(self.names)}
        squares = {k: list(self.squares[k]) for k in sorted(self.squares)}
        km = {town: max(1, round(m / 1000)) for town, m in self.metres.items()}
        for name, found in (('street-names', {'km': km, 'names': names}), ('street-squares', {'squares': squares})):
            with open(f'{out}/{name}.json', 'w', encoding='utf8') as f:
                json.dump({'zoom': ZOOM, 'places': self.places, **found}, f, ensure_ascii=False, separators=(',', ':'))
