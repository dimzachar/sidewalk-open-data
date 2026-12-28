"""Build the dataset of Irakleio in Attica: road and sidewalk widths of the main streets, from the survey in the municipality's mobility plan.

Usage : python scripts/build_irakleio.py <cache_dir> <data_dir>     (writes irakleio.geojson and irakleio.csv)
Downloads into <cache_dir> if missing: the annex and drawing A-03 of phase A of the plan (December 2019), and the street lines (OpenStreetMap).

Annex II (PDF pages 41-55) is a table of street sections: street, from, to, road width, width of the island, and the width of the sidewalk on the
left and on the right, in metres. It has no lengths and no coordinates. Drawing A-03 has the same figures, "sidewalk-road-sidewalk", written across
each street on a map at 1:3,000. The drawing was laid on OpenStreetMap by the 217 street names on it that fit best (MAP).

A section is on the map only where the two agree: OpenStreetMap has the street between the same two cross streets, and the drawing has the section's
own figures there. Where OpenStreetMap lacks one of the cross streets, but only one place on the street has these figures, the block around that place
gets them. What fits nowhere, or in two places, or lies over another section, is left out.

Nothing confirms which sidewalk is on which side. The table says left and right without saying of what. The drawing always writes the left one first,
although its figures run from left to right on the sheet whichever way the street goes, so the two contradict each other on half of the streets. So a
side is named only where both sidewalks are the same.

survey_road_width_m                  the road from kerb to kerb; blank where an island divides it, because the figure then includes the island
survey_sidewalk_left/right_min/max_m both sidewalks have this width; 0 means that there is none
survey_sidewalk_narrower_m, _wider_m the two sidewalks, where they differ
survey_sidewalk_*_condition          good, worn, or good_obstacles (good, with obstacles), as the table rates the same sidewalk. The narrower and the wider one have their own.
                                     Where both have the same width but not the same condition, it is blank, because no side can be named
survey_page                          PDF page of the row
"""
import collections, json, os, subprocess, sys
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree
import map_layer as ml
from build_city_plan import streets
from build_dafni_ymittos import Streets, called, figure, known, plain

FOLDER = 'https://drive.google.com/drive/folders/1Hp8NhZCNDqxvsHMOSb4M-rMXx6VQ9YS7'      # phase A, linked from https://iraklio.gr/el/sbak-irakleioy-attikis
FILE = 'https://drive.google.com/uc?export=download&id='
ANNEX, DRAWING = '19N6mKADRvX4aEPQclAtLzkeCVGpnqkrE', '1lb4PmSaJ6NzcdBy7z4jdtMv7wcswHDH2'
PAGES, BOX, GRID, DATE = range(41, 56), (23.735, 38.030, 23.795, 38.070), (4, 3), '2019-12'
MAP = ((.621794, -.856803, 477827.952), (.857052, .622165, 4210932.81))      # from points on the sheet (x to the right, y up from its top edge) to metres, EPSG:2100
BLUE, SHEET = 19880, 2950              # the colour of the widths; the legend is to the right of this
NEAR, SAME = 14, .11                   # metres: from a figure on the drawing to its street; between the table and the drawing

def fetch(folder, name, id):
    f = os.path.join(folder, name)
    if not os.path.exists(f): subprocess.run(['curl', '-sSfL', '-m', '300', '-o', f + '.part', FILE + id], check=True); os.replace(f + '.part', f)
    return f

def width(s):
    """A sidewalk in the table: a dash is no sidewalk, as the 0 on the drawing shows. An empty cell or two figures stay unknown."""
    return 0. if s == '-' else figure(s)

STATE = {'Κ': 'good', 'Φ': 'worn', 'ΚΕ': 'good_obstacles'}      # from the key under the table: Κ good, Φ worn, Ε with obstacles

def state(s, w):
    """The condition of a sidewalk that is w wide. The table types Κ and Ε in Latin letters too. A letter that its key does not have stays unknown."""
    return STATE.get(s.replace('K', 'Κ').replace('E', 'Ε')) if w else None

def sections(folder):
    """The rows of annex II. The first row of a section has its streets and the left sidewalk, the second the right one."""
    kept = os.path.join(folder, 'table.json')
    if not os.path.exists(kept):
        import pymupdf
        doc = pymupdf.open(fetch(folder, 'annex.pdf', ANNEX)); rows = [[n, *(' '.join((c or '').split()) for c in r)] for n in PAGES for t in doc[n - 1].find_tables().tables for r in t.extract()]
        with open(kept, 'w', encoding='utf8') as out: json.dump(rows, out, ensure_ascii=False)
    out = []
    for r in json.load(open(kept, encoding='utf8')):
        if r[13] not in ('ΑΡ.', 'ΔΕΞ.'): continue
        if r[1]: out.append(dict(page=r[0], street=r[1], start=r[2], end=r[3], road=figure(r[7]), island=figure(r[8]), walks={}, states={}))
        out[-1]['walks'][r[13]] = width(r[14]); out[-1]['states'][r[13]] = state(r[15], width(r[14]))
    return out

def spot(x, y): return tuple(a * x - b * y + c for a, b, c in MAP)

def drawn(folder):
    """The figures on the drawing: ([sidewalk, road, sidewalk], where). With an island there are five; the road then includes it, as in the table."""
    import pymupdf
    out = []
    for block in pymupdf.open(fetch(folder, 'drawing.pdf', DRAWING))[0].get_text('dict')['blocks']:
        for line in block.get('lines', []):
            (x0, y0, x1, y1), first = line['bbox'], line['spans'][0]
            v = [figure(w) for w in ''.join(s['text'] for s in line['spans']).strip().split('-')]
            if first['color'] == BLUE and x0 < SHEET and None not in v and len(v) in (3, 5): out.append(([v[0], round(sum(v[1:-1]), 2), v[-1]], Point(spot((x0 + x1) / 2, (y0 + y1) / 2))))
    return out

def alike(s, v):
    """Whether the figures on the drawing are those of the section: the road, and every sidewalk that the table states."""
    walks = [s['walks'].get(k) for k in ('ΑΡ.', 'ΔΕΞ.')]
    return s['road'] is not None and abs(s['road'] - v[1]) < SAME and walks != [None, None] and all(a is None or abs(a - b) < SAME for a, b in zip(walks, (v[0], v[2])))

class Town(Streets):
    def line(self, nd): return LineString([self.where[n] for n in nd])

    def between(self, s):
        """Every way along the street from one cross street to the other."""
        out = []
        for name in called(s['street'], self.nodes):
            at = lambda cross: set().union(*(self.nodes[name] & self.nodes[c] for c in called(cross, self.nodes) if c != name), set())
            for n in at(s['start']): out += [(nd, w) for _, nd, w in self.paths(name, n, at(s['end'])).values()]
        return out

    def blocks(self, s):
        """Every piece of the street from one junction to the next."""
        used = collections.Counter(n for _, _, nd in self.ways.values() for n in set(nd)); out = []
        for way, (tags, _, nd) in self.ways.items():
            if plain(tags.get('name')) not in called(s['street'], self.nodes): continue
            run = []
            for k, n in enumerate(m for m in nd if m in self.where):
                run.append(n)
                if len(run) > 1 and used[n] > 1: out.append((tuple(run), (way,))); run = [n]
            if len(run) > 1: out.append((tuple(run), (way,)))
        return out

def place(town, every, figures):
    """Where each section lies: [(section, nodes, ways)], and what became of the others."""
    placed, why, taken = [], collections.Counter(), set()
    def on(nd, k): line, at = town.line(nd), figures[k][1]; return line.distance(at) < NEAR and (line.length < 40 or 3 < line.project(at) < line.length - 3)
    left = []
    for s in every:
        fits = [(nd, w, k) for nd, w in town.between(s) for k, (v, _) in enumerate(figures) if alike(s, v) and on(nd, k)]
        if not fits: left.append(s); continue
        nd, w, k = min(fits, key=lambda f: town.line(f[0]).length)      # the direct way, when another goes round the block
        if len({f[2] for f in fits}) > 1 and any(figures[f[2]][1].distance(figures[k][1]) > 150 for f in fits): why['two places'] += 1; continue
        placed.append((s, nd, w)); taken.add(k); why['both cross streets'] += 1
    for s in left:
        fits = [(nd, w, k) for k, (v, _) in enumerate(figures) if k not in taken and alike(s, v) for nd, w in town.blocks(s) if on(nd, k)]
        if len({f[2] for f in fits}) != 1: why['two places' if fits else 'no place with its figures'] += 1; continue
        nd, w, k = min(fits, key=lambda f: town.line(f[0]).distance(figures[f[2]][1])); placed.append((s, nd, w)); taken.add(k); why['one block'] += 1
    return placed, why

def main(cache, data):
    os.makedirs(cache, exist_ok=True); known.clear()
    ways, where = streets(cache, BOX, GRID, STRtree([box(-1e7, -1e7, 1e7, 1e7)])); town = Town(ways, where)
    every, figures = sections(cache), drawn(cache); placed, why = place(town, every, figures)
    used = collections.Counter(frozenset(e) for _, nd, _ in placed for e in zip(nd, nd[1:])); features, number = [], collections.Counter()
    for s, nd, w in placed:
        number[s['page']] += 1
        if any(used[frozenset(e)] > 1 for e in zip(nd, nd[1:])): why['overlap'] += 1; continue
        way = collections.Counter(w).most_common(1)[0][0]; tags, date, _ = ways[way]; line = town.line(nd)
        l, r = (s['walks'].get(k) for k in ('ΑΡ.', 'ΔΕΞ.')); same, two = l if l == r else None, sorted((l, r)) if None not in (l, r) and l != r else (None, None)
        (lc, rc), (nc, wc) = (s['states'].get(k) for k in ('ΑΡ.', 'ΔΕΞ.')), (None, None)
        if two[0] is not None: nc, wc = (lc, rc) if l < r else (rc, lc)
        one = lc if same and lc == rc else None
        features.append(ml.feature(dict(
            id=f"ira-{s['page']}-{every.index(s)}", settlement='irakleio', osm_way=way, street_name=tags.get('name'), road_class=tags['highway'].removesuffix('_link'), length_m=round(line.length, 1),
            left_side_is=ml.side(line, 1), right_side_is=ml.side(line, -1), survey_date=DATE, survey_page=s['page'], survey_road_width_m=None if s['island'] else s['road'],
            survey_sidewalk_left_min_m=same, survey_sidewalk_left_max_m=same, survey_sidewalk_right_min_m=same, survey_sidewalk_right_max_m=same,
            survey_sidewalk_narrower_m=two[0], survey_sidewalk_wider_m=two[1], survey_sidewalk_left_condition=one, survey_sidewalk_right_condition=one,
            survey_sidewalk_narrower_condition=nc, survey_sidewalk_wider_condition=wc, clear_passage_m=None, osm_last_edit=date, best_evidence='survey', confidence='medium'), line))
    ml.write(data, 'irakleio', features); km = lambda f: round(sum(x['properties']['length_m'] for x in features if f(x['properties'])) / 1000, 1)
    print(len(every), 'sections in the table,', len(figures), 'on the drawing;', dict(why))
    print(len(features), 'placed,', km(lambda p: 1), 'km; road', km(lambda p: p['survey_road_width_m']), 'km; both sidewalks the same', km(lambda p: p['survey_sidewalk_left_min_m'] is not None), 'km, different', km(lambda p: p['survey_sidewalk_wider_m']), 'km')
    return every, figures, placed

if __name__ == '__main__': main(*sys.argv[1:3])
