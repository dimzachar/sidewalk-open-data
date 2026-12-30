"""Build the Dafni-Ymittos dataset: road and sidewalk widths from the table of street sections in the municipality's mobility plan.

Usage : python scripts/build_dafni_ymittos.py <cache_dir> <data_dir>     (writes dafni-ymittos.geojson and dafni-ymittos.csv)
Downloads into <cache_dir> if missing: stage A of the plan (February 2021) and the street lines (OpenStreetMap).

Appendix II of the plan (PDF pages 169-212) has two rows for each section of a street, one for its right and one for its left side as you
walk from the first cross street to the second: length, road width, sidewalk width in metres. It has no coordinates. A section is placed
where OpenStreetMap has the same street between the same two cross streets, and the length on the map is close to the one in the table.
A section that fits nowhere, or in more than one place, is left out. So is one that lies over another section.

The plan's own map of widths was fitted to the streets by their names, to check the result: it has the same figure on the same side for
95% of the 1,902 sidewalks and 99% of the 939 roads where it could be read. The others are left blank (CONTRADICTED).

survey_road_width_m                  the road from kerb to kerb; blank where the table has two figures or a word
survey_sidewalk_left/right_min/max_m the sidewalk, one figure for the section, so both columns are the same; 0 means that there is none
survey_sidewalk_left/right_condition good, fair or poor, as the plan rates the sidewalk (3.8.2: its width, what stands on it and damage); blank without a sidewalk
survey_trees_left/right              the trees counted on that side; blank without a sidewalk
survey_illegal_parking_left/right    the vehicles that stood illegally on that side of the street when it was counted, once. The table does not say on what day, or whether
                                     they stood on the sidewalk. All three are blank where the plan's map contradicts the width of that side, because the sides may be swapped
survey_beside_left/right             what the table ticks on that side: bins, kiosk. Not how many, and not where on the sidewalk
survey_sidewalk_left/right_guide_path present where the table ticks a guide path for blind people. A blank in either says nothing: the plan does not say that a blank means none.
                                     The ticks for ramps and for poles or bollards are not used: the corner in the plan's own photo of a ramp (page 139), with bollards, has neither in the table
survey_page                          PDF page of the row
"""
import collections, difflib, heapq, json, os, re, subprocess, sys, unicodedata
from shapely.geometry import LineString, box
from shapely.strtree import STRtree
import map_layer as ml
from build_city_plan import streets

PLAN = 'https://www.dafni-ymittos.gov.gr/wp-content/uploads/ddy-old/2021/09/SBAK_DafnisYmittou_Stadio-A.pdf'
PAGES, BOX, GRID, DATE = range(169, 213), (23.722, 37.936, 23.758, 37.964), (3, 3), '2021-02'
SLACK, SHARE = 10, .25                 # how far the length on the map may be from the one in the table: metres, or this share of it
SAME = {'ΑΓΥΡΟΥΠΟΛΕΩΣ': 'ΑΡΓΥΡΟΥΠΟΛΕΩΣ', 'ΑΝΔΡΙΑΝΟΘΥΡΩΝ': 'ΑΔΡΙΑΝΟΘΥΡΩΝ', 'ΔΑΒ ΠΙΝΔΟΥ': 'ΔΑΒΑΚΗ ΠΙΝΔΟΥ', 'ΔΕΡΔΕΝΑΚΙΩΝ': 'ΔΕΡΒΕΝΑΚΙΩΝ', 'ΕΙΔΩΜΕΝΗΣ': 'ΕΙΔΟΜΕΝΗΣ',
        'ΙΩΝΙΩΝ ΝΗΣΩΝ': 'ΙΟΝΙΩΝ ΝΗΣΩΝ', 'ΙΩΑΚ ΕΦΕΣΣΟΥ': 'ΙΩΑΚΕΙΜ ΕΦΕΣΟΥ', 'ΚΑΡΔΑΜΗΛΑ': 'ΔΗΜΗΤΡΙΟΥ ΚΑΡΔΑΜΥΛΑ', 'ΚΟΝΙΤΣΑΣ': 'ΚΟΝΙΤΣΗΣ', 'ΤΡΙΠΟΛΗΣ': 'ΤΡΙΠΟΛΕΩΣ',
        'ΠΑΛΛΗΚΑΡΙΔΗ': 'ΠΑΛΗΚΑΡΙΔΗ', 'ΚΩΝΣΤΑΝΤΙΝΟΥΠΟΛΕΩ Σ': 'ΚΩΝΣΤΑΝΤΙΝΟΥΠΟΛΕΩΣ', 'ΠΕΤΡΟΥ ΠΑΥΛΟΥ': 'ΑΠΟΣΤΟΛΩΝ ΠΕΤΡΟΥ ΚΑΙ ΠΑΥΛΟΥ', 'Φ ΚΟΡΙΤΣΑΣ': 'ΦΩΤΙΟΥ ΚΟΡΥΤΣΑΣ',
        'ΚΑΡΑΟΛΗ ΔΗΜΗΤΡΙΟΥ': 'ΚΑΡΑΟΛΗ ΚΑΙ ΔΗΜΗΤΡΙΟΥ', 'ΤΣΟΤΜΠΕΛΗ': 'ΤΣΟΥΜΠΕΛΗ', 'ΘΡΑΚΗΣ': 'ΑΝΑΤΟΛΙΚΗΣ ΘΡΑΚΗΣ', 'ΘΡΑΚΗΣ ΛΕΝΤΑΚΗ': 'ΑΝΤΡΕΑ ΛΕΝΤΑΚΗ', 'ΜΕΓ ΑΛΕΞΑΝΡΟΥ': 'ΜΕΓΑΛΟΥ ΑΛΕΞΑΝΔΡΟΥ', 'ΜΕΓ ΑΛΕΞΑΝΡ ΟΥ': 'ΜΕΓΑΛΟΥ ΑΛΕΞΑΝΔΡΟΥ'}

# Widths that the plan's own map (Xartes_Stadio-A.pdf, pages 14-16) contradicts: page-row, then l or r for a sidewalk and w for the road. They stay blank.
CONTRADICTED = dict(x.split(':') for x in '''
169-13:l 169-27:l 169-33:r 169-35:r 169-39:r 169-47:l 170-63:l 170-105:l 171-129:l 171-145:r 174-313:r 175-375:r 175-383:l 175-395:r 177-499:l
178-549:r 180-637:w 180-639:w 180-661:r 180-675:l 180-685:w 180-687:r 181-695:r 181-741:l 182-767:r 182-775:r 182-787:l 182-795:l 183-855:r 184-885:l
185-975:l 186-985:l 186-1023:r 186-1029:l 187-1063:r 187-1093:r 187-1099:l 188-1131:r 189-67:lrw 189-79:lr 189-81:lr 189-83:lr 190-85:lr 190-89:lr
190-109:r 190-127:l 191-145:w 191-151:r 191-169:lr 193-291:lr 194-323:r 194-361:l 196-451:r 197-531:lr 197-533:lrw 200-679:lr 201-731:lw 201-735:l
201-737:r 201-775:lrw 202-805:l 202-809:r 202-811:lw 202-831:lr 202-837:l 204-953:l 205-973:r 205-999:l 206-1035:lr
'''.split())

def plain(name):
    """Capitals without accents or points, and without the word for avenue."""
    s = ''.join(c for c in unicodedata.normalize('NFD', (name or '').upper()) if not unicodedata.combining(c))
    s = re.sub(r'[^Α-Ω0-9]+', ' ', s).strip()
    return re.sub(r'^(Λ|ΛΕΩΦ|ΛΕΩΦΟΡΟΣ|ΛΕΩΦΟΡΟΥ|ΟΔΟΣ) (?=.)', '', s)

def fits(written, full):
    """'ΕΘΝ ΜΑΚΑΡΙΟΥ' is 'ΕΘΝΑΡΧΟΥ ΜΑΚΑΡΙΟΥ', and 'ΜΕΛΑ' is 'ΠΑΥΛΟΥ ΜΕΛΑ': every written word begins a word of the full name, in order, and the surname is whole."""
    a, b = written.split(), full.split()
    if not a or not b or len(a) > len(b) or len(a[-1]) < 4: return False
    if len(a) == 1: return a[0] in (b[0], b[-1])
    return a[-1] in b and all(any(y.startswith(x) for y in b) for x in a)

known = {}
def called(written, names):
    """The names on the map that a name in the table can mean: the same, shortened, or a letter off. The cross streets and the length decide."""
    w = plain(written); w = SAME.get(w, w)
    if w not in known: known[w] = {n for n in names if w and (n == w or fits(w, n) or fits(n, w) or len(w) > 5 and difflib.SequenceMatcher(None, w, n).ratio() > .88)}
    return known[w]

def figure(s):
    return float(s.replace(',', '.')) if re.fullmatch(r'\d+([.,]\d+)?', s) else None

STATE = {'καλή': 'good', 'καλό': 'good', 'μέτρια': 'fair', 'κακή': 'poor'}

def count(s):
    """A number of things. An empty cell stays unknown, never 0."""
    return int(figure(s)) if figure(s) is not None else None

def noted(row, w):
    """(condition, trees, illegally parked vehicles) of a side of which the width w is known."""
    if row is None or w is None: return None, None, None
    return (STATE.get(row[11]) if w else None), (count(row[12]) if w else None), count(row[10])

BESIDE = {13: 'bins', 16: 'kiosk'}
def ticked(row, w):
    """(what stands on a sidewalk, whether it has a guide path) as the table ticks it, None for a blank."""
    if row is None or not w: return None, None
    return ';'.join(x for k, x in BESIDE.items() if '√' in row[k]) or None, 'present' if '√' in row[17] else None

def table(folder):
    """The rows of appendix II: page, number, street, from, to, length, road, side, sidewalk, vehicles parked legally, illegally, condition, trees, bins, poles, goods, kiosk, guide path."""
    kept = os.path.join(folder, 'rows.json')
    if not os.path.exists(kept):
        import pymupdf
        f = os.path.join(folder, 'plan.pdf')
        if not os.path.exists(f): subprocess.run(['curl', '-sSf', '-m', '300', '-o', f, PLAN], check=True)
        doc, rows = pymupdf.open(f), []
        for n in PAGES:
            for t in doc[n - 1].find_tables().tables:
                for r in t.extract():
                    r = [' '.join((c or '').split()) for c in r]
                    if r[0].isdigit(): rows.append([n, int(r[0]), *r[2:18]])
        with open(kept, 'w', encoding='utf8') as out: json.dump(rows, out, ensure_ascii=False)
    rows = json.load(open(kept, encoding='utf8'))
    # on Κυμοθόης (page 188) the ticks of row 1120 are printed a hair above its line and are read into the cell of row 1119, which then holds two: the second is the next row's
    for a, b in zip(rows, rows[1:]):
        for k in range(13, 18):
            if a[k].count('√') == 2 and not b[k]: a[k] = b[k] = '√'
    return rows

def sections(rows):
    """Two rows that follow each other, right and left, are one section."""
    out, k = [], 0
    while k < len(rows):
        a, b = rows[k], rows[k + 1] if k + 1 < len(rows) else None
        if b and a[2:5] == b[2:5] and {a[7], b[7]} == {'Δεξιά', 'Αριστερά'}: pair = {r[7]: r for r in (a, b)}; k += 2
        else: pair = {a[7]: a}; k += 1
        out.append(dict(page=a[0], street=a[2], start=a[3], end=a[4], length=next((figure(r[5]) for r in pair.values() if figure(r[5])), None), sides=pair))
    return out

class Streets:
    def __init__(self, ways, where):
        self.ways, self.where, self.nodes, self.links = ways, where, collections.defaultdict(set), collections.defaultdict(lambda: collections.defaultdict(list))
        for way, (tags, _, nd) in ways.items():
            name, nd = plain(tags.get('name')), [n for n in nd if n in where]
            if not name: continue
            self.nodes[name] |= set(nd)
            for a, b in zip(nd, nd[1:]):
                d = ml.math.dist(where[a], where[b]); self.links[name][a].append((b, d, way)); self.links[name][b].append((a, d, way))

    def paths(self, name, start, ends):
        """The shortest way along one street from a crossing to each of the others: {end: (metres, nodes, ways)}"""
        best, heap, out = {}, [(0, start, (start,), ())], {}
        while heap:
            d, n, nd, w = heapq.heappop(heap)
            if n in best: continue
            best[n] = d
            if n in ends and n != start: out[n] = d, nd, w
            if d < 700:
                for m, e, way in self.links[name][n]:
                    if m not in best: heapq.heappush(heap, (d + e, m, nd + (m,), w + (way,)))
        return out

    def place(self, s):
        """Where a section lies: (nodes, ways), or the reason why not."""
        names = called(s['street'], self.nodes); found, crossed = [], False
        if not names: return None, 'street'
        for name in names:
            at = lambda cross: set().union(*(self.nodes[name] & self.nodes[c] for c in called(cross, self.nodes) if c != name), set())
            a, b = at(s['start']), at(s['end'])
            if a and not b and 'ΑΔΙΕΞΟΔ' in plain(s['end']): b = {n for n in self.nodes[name] if len(self.links[name][n]) == 1} - a
            crossed |= bool(a and b)
            for n in a:
                for d, nd, w in self.paths(name, n, b).values(): found.append((d, nd, w))
        if not crossed: return None, 'crossing'
        want = s['length']
        if want: found = [f for f in found if abs(f[0] - want) <= max(SLACK, SHARE * want)]
        if not found: return None, 'length'
        found.sort(key=lambda f: abs(f[0] - want) if want else f[0])
        middle = lambda f: LineString([self.where[n] for n in f[1]]).interpolate(.5, normalized=True)
        if any(middle(f).distance(middle(found[0])) > 30 for f in found[1:]): return None, 'two places'
        return found[0], None

def main(cache, data):
    os.makedirs(cache, exist_ok=True)
    ways, where = streets(cache, BOX, GRID, STRtree([box(-1e7, -1e7, 1e7, 1e7)])); town = Streets(ways, where)
    placed, why = [], collections.Counter()
    for s in sections(table(cache)):
        spot, reason = town.place(s); why[reason or 'placed'] += 1
        if spot: placed.append((s, spot))
    used = collections.Counter(frozenset(e) for _, (_, nd, _) in placed for e in zip(nd, nd[1:])); features = []
    for k, (s, (_, nd, w)) in enumerate(placed):
        if any(used[frozenset(e)] > 1 for e in zip(nd, nd[1:])): why['overlap'] += 1; continue
        way = collections.Counter(w).most_common(1)[0][0]; tags, date, _ = ways[way]; line = LineString([where[n] for n in nd])
        right, left = (s['sides'].get(x) for x in ('Δεξιά', 'Αριστερά')); words = plain(' '.join(' '.join(r[6:9]) for r in s['sides'].values()))
        on_foot, steps = 'ΠΕΖΟΔΡΟΜΟΣ' in words, 'ΣΚΑΛΙΑ' in words
        road = {figure(r[6]) for r in s['sides'].values()}; road = road.pop() if len(road) == 1 and not on_foot else None
        l, r = (None if on_foot or steps or not x else figure(x[8]) for x in (left, right))
        id = f"{s['page']}-{min(x[1] for x in s['sides'].values())}"; wrong = CONTRADICTED.get(id, '')
        l, r, road = None if 'l' in wrong else l, None if 'r' in wrong else r, None if 'w' in wrong else road
        (lc, lt, lp), (rc, rt, rp) = noted(left, l), noted(right, r); (lb, lg), (rb, rg) = ticked(left, l), ticked(right, r)
        if road is None and l is None and r is None and not on_foot and not steps: why['no figure'] += 1; continue
        features.append(ml.feature(dict(
            id=f'daf-{id}', settlement='dafni-ymittos', osm_way=way, street_name=tags.get('name'),
            road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1), left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1),
            survey_date=DATE, survey_page=s['page'], survey_pedestrian_street=True if on_foot else None, survey_steps=True if steps else None, survey_road_width_m=road or None,
            survey_sidewalk_left_min_m=l, survey_sidewalk_left_max_m=l, survey_sidewalk_right_min_m=r, survey_sidewalk_right_max_m=r,
            survey_sidewalk_left_condition=lc, survey_sidewalk_right_condition=rc, survey_trees_left=lt, survey_trees_right=rt, survey_illegal_parking_left=lp, survey_illegal_parking_right=rp,
            survey_beside_left=lb, survey_beside_right=rb, survey_sidewalk_left_guide_path=lg, survey_sidewalk_right_guide_path=rg,
            clear_passage_m=None, osm_last_edit=date, best_evidence='survey', confidence='medium'), line))
    ml.write(data, 'dafni-ymittos', features)
    km = lambda f: round(sum(p['length_m'] for p in (x['properties'] for x in features) if f(p)) / 1000, 1)
    print(dict(why)); print(len(features), 'sections,', km(lambda p: 1), 'km; road', km(lambda p: p['survey_road_width_m']), 'km; both sidewalks', km(lambda p: None not in (p['survey_sidewalk_left_min_m'], p['survey_sidewalk_right_min_m'])), 'km')
    return placed

if __name__ == '__main__': main(*sys.argv[1:3])
