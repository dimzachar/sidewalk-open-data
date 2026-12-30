"""Build Orestiada from the street survey of its accessibility plan, which the plan's authors share as a map with one line per surveyed sidewalk.

The lines run beside the streets, about 5 m from the middle, so the side of the street that a line lies on is the side it was surveyed on.
Streets come from OpenStreetMap. A side gets the class of the line that runs along it.

Usage : python scripts/build_orestiada.py <cache_dir> <data_dir>
        <cache_dir> keeps the survey and the OpenStreetMap streets, so that a second run downloads nothing.
Output: orestiada.csv and .geojson. Prints how much of the survey found its street.
"""
import html, math, os, subprocess, sys, xml.etree.ElementTree as ET
from collections import Counter
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
import map_layer as ml

TOWN, BOX = 'orestiada', (26.505, 41.475, 26.555, 41.520)
MAP = 'https://www.google.com/maps/d/viewer?mid=16Zj2Gfn9KU84yRUWigO7kAsCkukde7I'
SURVEY = MAP.replace('viewer', 'kml') + '&forcekml=1'
PLAN = 'https://old.orestiada.gr/wp-content/uploads/2023/08/ParousiasiDiktyouProsvasimotitas.pdf'
CLASSES = {'0': 'none', '0-1,00': '<1.0', '0-1,0': '<1.0', '1,0-1,65': '1.0-1.65', '1,65-2,05': '1.65-2.05', '>2,05': '>2.05'}
# what the survey says of a sidewalk beside its width, by the start of the field's name: the column, and the words of the map. A word that is not here stops the build
BESIDE = {'Δάπεδ': ('condition', {'Καλή': 'good', 'Μέτρια': 'fair', 'Κακή': 'poor', 'Εμποδίζει': None}),      # one line has the word of the field for street furniture here
          'Ράμπε': ('ramps', {'ΟΧΙ': 'none', 'ΝΑΙ': 'present', 'Με αποκλίσεις': 'not_to_standard', 'Με αποκλίεσεις': 'not_to_standard', 'Σύμφωνα με προδιαγραφές': 'to_standard', 'Δε χρειάζεται': None}),      # two lines need none
          'Όδευσ': ('guide_path', {'ΟΧΙ': 'none', 'ΝΑΙ': 'present'}),
          # street furniture. "Does not get in the way" and "none" stay blank: nobody says that nothing else stands there
          'Αστικ': ('obstacles', {'Εμποδίζει': 'furniture', 'Εμπιδίζει': 'furniture', 'Δεν εμποδίζει': None, 'ΟΧΙ': None})}
LATIN = str.maketrans('NAIOXι', 'ΝΑΙΟΧΙ')      # some words are typed with Latin letters
VAGUE = {'<1,65'}                      # one line of 131 m: spans two of the other classes, so it stays blank
NEAR, FAR, EVERY = 1.5, 13.0, 2.0      # metres from the middle of a street to a line whose side is clear; between readings
COVER, AGREE, FEWEST = .5, .8, 4       # share of the places with a line, share of those that agree, places

def survey(folder):
    """(class, line in metres, {column: word or None}) of each surveyed sidewalk that has a width."""
    f = f'{folder}/survey.kml'; os.makedirs(folder, exist_ok=True)
    if not os.path.exists(f):
        subprocess.run(['curl', '-sSfL', '-m', '120', '-o', f + '.part', SURVEY], check=True); os.replace(f + '.part', f)
    n, out = '{http://www.opengis.net/kml/2.2}', []
    for p in ET.parse(f).getroot().iter(n + 'Placemark'):
        line = p.find(f'{n}LineString/{n}coordinates')
        if line is None: continue
        fields = {d.get('name'): html.unescape(d.findtext(n + 'value') or '').strip() for d in p.iter(n + 'Data')}; said = fields['Πλάτο']
        if not said or said in VAGUE: continue
        out.append((CLASSES[said], LineString([ml.to_metres(*map(float, c.split(',')[:2])) for c in line.text.split()]), noted(fields)))
    return out

def noted(fields):
    """{column: word} for one line. An empty field is unknown."""
    word = lambda said, words: None if not said else words[said if said in words else said.translate(LATIN)]
    return {column: word(fields[start], words) for start, (column, words) in BESIDE.items()}

def tally(found):
    """"found" in the map of data/towns/orestiada.json: of the sidewalks that are there, how many have what."""
    there = [(c, more) for c, _, more in found if c != 'none']; wide = [more for c, more in there if c == '>2.05']; n = lambda some, k, v: sum(more[k] == v for more in some); every = [more for _, more in there]
    return {'sidewalks': len(there), 'poor': n(every, 'condition', 'poor'), 'no_ramps': n(every, 'ramps', 'none'), 'ramps_off': n(every, 'ramps', 'not_to_standard'), 'wide': len(wide), 'no_path': n(wide, 'guide_path', 'none'), 'furniture': n(every, 'obstacles', 'furniture')}

def along(line, ux, uy):
    (x1, y1), (x2, y2) = line.coords[0], line.coords[-1]
    return abs((x2 - x1) * ux + (y2 - y1) * uy) >= math.cos(math.radians(ml.PARALLEL)) * math.hypot(x2 - x1, y2 - y1)

def beside(line, me, streets, network, walks, tree):
    """{1: left, -1: right}, each the lines met square to the street, one or None for each place."""
    got, places = {1: [], -1: []}, max(1, round(line.length / EVERY))
    for k in range(places):
        d = (k + .5) * line.length / places
        p, a, b = line.interpolate(d), line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1)); h = math.hypot(b.x - a.x, b.y - a.y)
        ux, uy = (b.x - a.x) / h, (b.y - a.y) / h
        for s in got:
            ray = LineString([(p.x - s * uy * r, p.y + s * ux * r) for r in (NEAR, FAR)]); hits = []
            for i in tree.query(ray, 'intersects'):
                if along(walks[i], ux, uy): hits.append((walks[i].intersection(ray).distance(p), int(i)))
            hit = min(hits, default=None)
            if hit:                    # not when it runs closer to another street beside this one, or beyond it
                q = Point(p.x - s * uy * hit[0], p.y + s * ux * hit[0])
                if any(j != me and streets[j].distance(q) < hit[0] and along(streets[j], ux, uy) for j in network.query(q.buffer(hit[0]))): hit = None
                elif any(j != me and streets[j].distance(p) > .5 for j in network.query(LineString([p, q]), 'intersects')): hit = None
            got[s].append(hit and hit[1])
    return got

def settle(classes):
    """One class out of the readings of a side, or None when they are too few or do not agree."""
    n = Counter(c for c in classes if c)
    if sum(n.values()) < max(FEWEST, COVER * len(classes)): return None
    name, most = n.most_common(1)[0]
    return name if most >= AGREE * sum(n.values()) else None

def main(cache, data):
    folder = f'{cache}/{TOWN}'; found = survey(folder); print('found:', tally(found)); walks = [l for _, l, _ in found]; tree = STRtree(walks)
    S = ml.osm_streets(folder, BOX); streets = [s[4] for s in S]; network = STRtree(streets); rows, used = [], set()
    for me, (way, tags, edited, count, line) in enumerate(S):
        met = beside(line, me, streets, network, walks, tree); got = {s: settle([None if i is None else found[i][0] for i in met[s]]) for s in met}
        if not any(got.values()): continue
        # of a sidewalk that is missing, or whose width is unknown, nothing else is said
        more = {f'survey_sidewalk_{side}_{column}': settle([None if i is None else found[i][2][column] for i in met[s]]) if got[s] not in (None, 'none') else None for column, _ in BESIDE.values() for s, side in ((1, 'left'), (-1, 'right'))}
        used |= {i for s in met if got[s] for i in met[s] if i is not None}
        rows.append(ml.feature(dict(
            id=f'ore-{way}-{count}', settlement=TOWN, osm_way=int(way), street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1), survey_date=None,
            survey_sidewalk_left_class_m=got[1], survey_sidewalk_right_class_m=got[-1], **more, clear_passage_m=None, osm_last_edit=edited,
            best_evidence='survey', confidence='medium'), line))
    ml.write(data, TOWN, rows); km, source = Counter(), Counter()
    for r in rows:
        for k in ('left', 'right'): km[r['properties'][f'survey_sidewalk_{k}_class_m']] += r['properties']['length_m'] / 1000
    for c, l, _ in found: source[c] += l.length / 1000
    del km[None]
    print(f'{len(found)} surveyed sidewalks, {sum(source.values()):.1f} km:', {k: round(v, 2) for k, v in source.items()})
    print(f'{len(used)} of them on {len(rows)} stretches, {sum(km.values()):.1f} km:', {k: round(v, 2) for k, v in km.items()})
    for column, _ in BESIDE.values(): print(column, Counter(v for r in rows for side in ('left', 'right') if (v := r['properties'][f'survey_sidewalk_{side}_{column}'])))
    for i, (c, l, _) in enumerate(found):
        if i not in used: print('  no street for', c, round(l.length), 'm', [round(v, 5) for v in ml.to_degrees(*l.centroid.coords[0])])

if __name__ == '__main__': main(*sys.argv[1:3])
