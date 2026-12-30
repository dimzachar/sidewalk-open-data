"""Write the page of one bus stop, <out_dir>/stop.html, with a picture to share and a letter to the municipality. scripts/build_site.py runs it.

It counts and draws the streets around the stop as the page of one school does: the rules and the files are at the start of build_school.py, with /stop in place of /school.
Only the stops of /stops are there (build_stops.py), where the sidewalks on both sides of the street are surely narrow or missing. Nearly every stop has such a street
somewhere around it, so that alone would be no reason to write. The page says first what the two sides at the stop are.
Its texts are in site/text/stop.json, and what is not there is said as for a school.
"""
import build_school, build_stops, build_worst, nameless

def listed(stretches, places):
    """The stops of the list, those of the two directions as one, each with its street and the widths there."""
    return [{'kind': 'bus_stop', 'osm': None, 'name': first['name'], 'xy': first['xy'],
             'stop': {'name': nameless.called(first['stretch']), 'widths': build_worst.said([[w for _, _, w in x['sides']] for x in both])}} for first, both in build_stops.together(build_stops.town_stops(stretches, places)['listed'])]

STOP = build_school.Kind('stop', 'bus_stop', 'stops', listed)

def build(data, page, out, preview): return build_school.build(data, page, out, preview, STOP)
