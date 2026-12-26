"""Build the Serres dataset: sidewalk widths from the text of the municipality's accessibility plan.

Usage : python scripts/build_serres.py <cache_dir> <data_dir>     (writes serres.geojson and serres.csv)
Downloads into <cache_dir> if missing: the street lines (OpenStreetMap).

Chapter 3 of the plan (PDF pages 14-72) describes the streets of six routes in words: from which street to which, on which side, and a class
of sidewalk width. SECTIONS below is that text, read by hand. A section is placed where OpenStreetMap has the street between the two cross
streets. The plan has no coordinates.

Left out, because the text does not give one class for a whole side: "adequate", "over 1.5 m", "1.5 m or less", "about 1.5 m", "1.4 to 2.5 m",
a side that is missing for most of its length, and a width said to be that of the passage and not of the sidewalk.

survey_sidewalk_left/right_class_m   none, <1.5, 1.5-2.05 or >2.05: the whole sidewalk, before any obstacle
survey_page                          PDF page of the text
"""
import collections, heapq, os, sys
from shapely.geometry import LineString, box
from shapely.strtree import STRtree
import map_layer as ml
from build_city_plan import streets
from build_dafni_ymittos import Streets, called, plain

PLAN = 'https://serres.gr/wp-content/uploads/2024/11/%CE%A02_%CE%A3%CE%91%CE%A0-%CE%94.-%CE%A3%CE%95%CE%A1%CE%A1%CE%A9%CE%9D_v5.pdf'
BOX, GRID, DATE = (23.525, 41.07, 23.575, 41.105), (3, 3), '2023'
NEAR = 50                              # how far a cross street may end from the street, in metres: two carriageways and junctions leave gaps
THIN, MID, WIDE = '<1.5', '1.5-2.05', '>2.05'
RENAMED = {'ΧΟΝΔΡΟΥ ΔΗΜΗΤΡΙΟΥ': 'Δημητρίου Χόνδρου', '34ΟΥ ΙΠΠΙΚΟΥ ΣΥΝΤΑΓΜΑΤΟΣ': '3ου Ιππικού Συντάγματος', 'ΡΑΚΙΤΖΗ ΓΡΗΓΟΡΙΟΥ': 'Γρηγορίου Ρακιτζή'}      # one street with two names on the map

# page, street, from, to (both blank: the whole street), and the width of both sides or of each side by the compass; names as on the map
SECTIONS = [
    (17, 'ΔΗΜΗΤΡΙΟΥ ΜΑΡΟΥΛΗ', 'ΠΟΛΕΜΗ', 'ΛΕΟΝΝΑΤΟΥ', dict(north='none', south=WIDE)),
    (18, 'ΓΕΩΡΓΙΟΥ ΚΑΦΤΑΝΤΖΗ', '', '', dict(south=THIN)),
    (19, 'ΝΕΣΤΟΡΟΣ ΦΩΚΑ', 'ΕΘΝΙΚΗΣ ΑΝΤΙΣΤΑΣΗΣ', 'ΑΡΙΣΤΟΤΕΛΟΥΣ', MID),
    (21, 'ΓΡΗΓΟΡΙΟΥ ΡΑΚΙΤΖΗ', 'ΑΝΔΡΟΝΙΚΟΥ', 'ΜΙΑΟΥΛΗ', MID),
    (21, 'ΜΙΑΟΥΛΗ', 'ΡΑΚΙΤΖΗ', 'ΚΡΕΣΝΑΣ', MID),
    (22, 'ΛΕΩΝΙΔΑ ΠΑΠΑΠΑΥΛΟΥ', 'ΕΘΝΙΚΗΣ ΑΝΤΙΣΤΑΣΗΣ', 'ΠΑΡΓΑΣ', WIDE),
    (25, 'ΠΑΡΓΑΣ', 'ΛΕΩΝΙΔΑ ΠΑΠΑΠΑΥΛΟΥ', 'ΑΝΑΣΤΑΣΙΟΥ ΧΡΥΣΑΦΗ', dict(north=MID)),
    (25, 'ΠΑΛΑΙΩΝ ΠΑΤΡΩΝ ΓΕΡΜΑΝΟΥ', 'ΕΛΕΥΘΕΡΙΟΥ ΒΕΝΙΖΕΛΟΥ', 'ΠΑΠΠΑ', MID),
    (27, 'ΕΛΕΥΘΕΡΙΟΥ ΒΕΝΙΖΕΛΟΥ', 'ΠΟΛΥΤΕΧΝΕΙΟΥ', 'ΕΡΜΟΥ', WIDE),
    (40, '3ΟΥ ΙΠΠΙΚΟΥ ΣΥΝΤΑΓΜΑΤΟΣ', '', '', dict(east=MID)),
    (40, 'ΠΡΟΥΣΗΣ', '3ΟΥ ΙΠΠΙΚΟΥ ΣΥΝΤΑΓΜΑΤΟΣ', 'ΝΙΚΟΜΗΔΕΙΑΣ', WIDE),
    (42, 'ΤΡΙΓΛΙΑΣ', '', '', MID),
    (43, 'ΝΙΚΟΜΗΔΕΙΑΣ', '3ΟΥ ΙΠΠΙΚΟΥ ΣΥΝΤΑΓΜΑΤΟΣ', 'ΠΡΟΥΣΗΣ', WIDE),
    (43, 'ΑΝΤΙΣΜΗΝΑΡΧΟΥ ΣΤΕΛΙΟΥ ΣΥΜΕΩΝΙΔΗ', '', '', dict(south=WIDE)),
    (47, 'ΜΕΡΑΡΧΙΑΣ', '', '', WIDE),
    (50, 'ΔΗΜΗΤΡΙΟΥ ΧΟΝΔΡΟΥ', 'ΜΑΚΕΔΟΝΟΜΑΧΩΝ', 'ΜΕΡΑΡΧΙΑΣ', MID),
    (51, 'ΜΑΚΕΔΟΝΟΜΑΧΩΝ', 'ΔΗΜΗΤΡΙΟΥ ΧΟΝΔΡΟΥ', 'ΚΑΙΣΑΡΕΙΑΣ', WIDE),
    (51, 'ΜΑΚΕΔΟΝΟΜΑΧΩΝ', 'ΚΑΙΣΑΡΕΙΑΣ', 'ΑΝΑΣΤΑΣΙΟΥ ΚΑΚΑΒΟΥΤΗ', dict(north='none', south=WIDE)),
    (53, 'ΔΟΡΥΛΑΙΟΥ', 'ΜΑΚΕΔΟΝΟΜΑΧΩΝ', 'ΓΑΛΔΕΜΗ', MID),
    (53, 'ΔΟΡΥΛΑΙΟΥ', 'ΓΑΛΔΕΜΗ', 'ΒΑΛΚΑΝΙΟΝΙΚΗ ΜΠΕΚΙΑΡΗ', MID),
    (53, 'ΒΑΛΚΑΝΙΟΝΙΚΗ ΜΠΕΚΙΑΡΗ', 'ΚΑΙΣΑΡΕΙΑΣ', 'ΔΟΡΥΛΑΙΟΥ', MID),
    (55, 'ΡΑΙΔΕΣΤΟΥ', 'ΒΑΛΚΑΝΙΟΝΙΚΗ ΜΠΕΚΙΑΡΗ', 'ΣΠΕΤΣΩΝ', MID),
    (55, 'ΡΑΙΔΕΣΤΟΥ', 'ΣΠΕΤΣΩΝ', 'ΑΛΕΞΑΝΔΡΙΔΗ ΚΟΣΜΑ', dict(south=MID, north=WIDE)),
    (55, 'ΡΑΙΔΕΣΤΟΥ', 'ΑΛΕΞΑΝΔΡΙΔΗ ΚΟΣΜΑ', 'ΔΟΡΥΛΑΙΟΥ', dict(south=MID, north=WIDE)),
    (57, 'ΚΕΡΑΣΟΥΝΤΟΣ', 'ΦΥΛΑΚΤΟΥ ΑΘΑΝΑΣΙΟΥ', 'ΔΥΤΙΚΗΣ ΘΡΑΚΗΣ', dict(east=MID)),
    (61, 'ΒΑΛΤΕΤΣΙΟΥ', 'ΓΚΕΝΙΟΥ', 'ΦΛΩΡΙΝΗΣ', dict(east='none', west=WIDE)),
    (63, 'ΣΤΡΥΜΩΝΟΣ', 'ΜΑΚΕΔΟΝΟΜΑΧΩΝ', 'ΓΑΛΔΕΜΗ', dict(east=MID)),
    (63, 'ΣΤΡΥΜΩΝΟΣ', 'ΓΑΛΔΕΜΗ', 'ΝΙΚΟΜΗΔΕΙΑΣ', MID),
    (66, 'ΚΙΛΚΙΣ', 'ΜΕΡΑΡΧΙΑΣ', 'ΠΑΛΑΙΟΛΟΓΟΥ', WIDE),
    (66, 'ΚΙΛΚΙΣ', 'ΠΑΛΑΙΟΛΟΓΟΥ', 'ΤΣΑΜΑΔΟΥ', MID),
    (66, 'ΚΙΛΚΙΣ', 'ΤΣΑΜΑΔΟΥ', 'ΚΟΜΝΗΝΩΝ', WIDE),
    (68, 'ΚΙΘΑΙΡΩΝΟΣ', 'ΚΙΛΚΙΣ', 'ΕΛΕΥΘΕΡΙΟΥ ΒΕΝΙΖΕΛΟΥ', MID),
    (69, 'ΟΛΥΜΠΙΟΥ', 'ΤΡΙΚΟΥΠΗ', 'ΜΕΡΑΡΧΙΑΣ', dict(north=WIDE)),
    (70, 'ΚΙΣΣΑΒΟΥ', 'ΟΛΥΜΠΙΟΥ', 'ΒΙΘΥΝΙΑΣ', dict(southeast=THIN, northwest=WIDE)),
]

def graph(town, name):
    """The street as points and links. Pieces of it that end near each other, across a junction, are joined."""
    links = {n: {m: d for m, d, _ in out} for n, out in town.links[name].items()}
    def reach(n):
        seen, todo = {n}, [n]
        while todo: todo += [m for m in links[todo.pop()] if m not in seen and not seen.add(m)]
        return seen
    while True:
        here = reach(next(iter(links))); far = [(ml.math.dist(town.where[a], town.where[b]), a, b) for a in here for b in links if b not in here]
        if not far or min(far)[0] > NEAR: return links
        d, a, b = min(far); links[a][b] = links[b][a] = d

def walk(links, start):
    """The shortest way along the street from one point to every other: {point: (metres, points)}"""
    best, heap = {}, [(0, (start,))]
    while heap:
        d, way = heapq.heappop(heap)
        if way[-1] in best: continue
        best[way[-1]] = d, way
        for m, e in links[way[-1]].items():
            if m not in best: heapq.heappush(heap, (d + e, (*way, m)))
    return best

def place(town, street, start, end):
    """(metres, points) of a section, from the first cross street to the second. With no cross streets, the whole street."""
    links = graph(town, street)
    if not start: return max((w for n in links for w in walk(links, n).values()), key=lambda w: w[0])
    def ends(cross):
        gap = {n: min(ml.math.dist(town.where[n], town.where[m]) for c in ([cross] if cross in town.nodes else called(cross, town.nodes)) for m in town.nodes[c]) for n in links}
        assert min(gap.values()) <= NEAR, (street, cross, gap)
        return [n for n in gap if gap[n] < min(gap.values()) + 1]
    b = ends(end)
    return min(w for a in ends(start) for n, w in walk(links, a).items() if n in b and n != a)

def within(line, side, compass):
    """Whether the left or right of the street is the side that the text names: less than 90 degrees from it."""
    (ax, ay), (bx, by) = line.coords[0], line.coords[-1]; sign = 1 if side == 'left' else -1
    x, y = {'north': (0, 1), 'south': (0, -1), 'east': (1, 0), 'west': (-1, 0), 'southeast': (1, -1), 'northwest': (-1, 1)}[compass]
    return sign * (x * (ay - by) + y * (bx - ax)) > 0

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    ways, where = streets(cache, BOX, GRID, STRtree([box(-1e7, -1e7, 1e7, 1e7)]))
    for tags, _, _ in ways.values(): tags['name'] = RENAMED.get(plain(tags.get('name')), tags.get('name'))
    town = Streets(ways, where); features = []
    for k, (page, street, start, end, widths) in enumerate(SECTIONS, 1):
        _, points = place(town, street, start, end); line = LineString([where[n] for n in points])
        of = {frozenset((a, b)): w for a, out in town.links[street].items() for b, _, w in out}
        way = collections.Counter(of[e] for e in map(frozenset, zip(points, points[1:])) if e in of).most_common(1)[0][0]; tags, date, _ = ways[way]
        facing = {s: ml.side(line, 1 if s == 'left' else -1) for s in ('left', 'right')}
        if isinstance(widths, str): got = dict.fromkeys(facing, widths)
        else: got = {s: next((w for c, w in widths.items() if within(line, s, c)), None) for s in facing}; assert sum(v is not None for v in got.values()) == len(widths), (street, facing)
        features.append(ml.feature(dict(
            id=f'ser-{page}-{k}', settlement='serres', osm_way=way, street_name=tags['name'], road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=facing['left'], right_side_is=facing['right'], survey_date=DATE, survey_page=page, survey_sidewalk_left_class_m=got['left'], survey_sidewalk_right_class_m=got['right'],
            clear_passage_m=None, osm_last_edit=date, best_evidence='survey', confidence='medium'), line))
    ml.write(data, 'serres', features)
    km = collections.Counter()
    for f in features:
        p = f['properties']; print(p['id'], p['street_name'], p['length_m'], p['left_side_is'], p['survey_sidewalk_left_class_m'], p['right_side_is'], p['survey_sidewalk_right_class_m'])
        for s in ('left', 'right'): km[p[f'survey_sidewalk_{s}_class_m']] += p['length_m'] / 1000
    print(len(features), 'sections,', round(sum(f['properties']['length_m'] for f in features) / 1000, 1), 'km; sides', {k: round(v, 2) for k, v in km.items()})

if __name__ == '__main__': main(*sys.argv[1:3])
