"""Read which sidewalks the accessibility plan of Lamia (Σ.Α.Π.), deliverable Π.2, September 2023, says are to be widened, or built to a stated width.

Usage : python scripts/read_lamia_plan.py <deliverable 2.pdf> data/promised/lamia.json
        the PDF: "plan.url" in that file

It writes the "sections" of that file and leaves the rest: [page, route, street, side, from, to, metres], from the tables of pages 21 to 90. The page is that of the PDF, which is
also the one printed at its foot. A street has the name that the map uses (MAP). from and to are as the plan has them. Nothing here says whether the work was done.

A row of the table goes from one rule across the page to the next, and one that starts a page without a street belongs to the last row of the page before.
"""
import json, re, sys
import pymupdf

PAGES = range(21, 91)
COLUMNS = (72, 148, 224, 294, 365, 523)      # the same on every page, in points
OTHER = 232                                  # a column that only the tables of criteria have, which come before those of the works
# the width belongs to the widening only when no other work of the list comes between them. The bullets are left out, because some stand after the first word of their line
WORK = re.compile(r'(?:Διαπλάτυνση|Κατασκευή)(?:(?!Τοποθέτηση|Επανατοποθέτηση|Βελτίωση|Δημιουργία|Εξασφάλιση|Ορισμός).)*?(\d,\d\d) ?μ')

def rules(page):
    """The heights of the lines that cross the whole table, and every upright line as (x, top, end)."""
    across, down = [], []
    for d in page.get_drawings():
        for item in d['items']:
            r = item[1] if item[0] == 're' else pymupdf.Rect(item[1], item[2]).normalize() if item[0] == 'l' else None
            if r is None: continue
            if r.height < 2: across.append((r.y0, r.x0, r.x1))
            elif r.width < 2: down.append((r.x0, r.y0, r.y1))
    ys = []
    for y in sorted(y for y, _, _ in across):
        if not ys or y - ys[-1] > 3: ys.append(y)
    return [y for y in ys if sum(b - a for v, a, b in across if abs(v - y) < 3) > 400], down

def rows(doc):
    """[page, street, side, from, to, work] of every row of every table with five columns."""
    out = []
    for n in PAGES:
        page = doc[n - 1]; ys, down = rules(page); words = [w for w in page.get_text('words') if w[4] not in '▪\uf0a7']
        for top, end in zip(ys, ys[1:]):
            middle = (top + end) / 2; cuts = [x for x, a, b in down if a <= middle <= b]
            if not any(abs(x - COLUMNS[1]) < 3 for x in cuts) or any(abs(x - OTHER) < 3 for x in cuts): continue
            here = [w for w in words if top - 1 < (w[1] + w[3]) / 2 < end + 1]
            cells = [' '.join(w[4] for w in sorted((w for w in here if a <= (w[0] + w[2]) / 2 < b), key=lambda w: (round(w[1]), w[0]))) for a, b in zip(COLUMNS, COLUMNS[1:])]
            if cells[0].startswith('Όνομα'): continue
            if not any(cells[:4]):
                if out: out[-1][5] += ' ' + cells[4]
            else: out.append([n, *cells])
    return out

# the plan's spelling of a street where the map has another. The rest are the same in both
MAP = {'Μακρόπουλου': 'Ιωάννου Μακροπούλου', 'Σκληβανιωτού': 'Σκληβανιώτου', 'Χατζόπουλου': 'Χατζοπούλου', 'Αθανασίου Διάκου': 'Διάκου', 'Πλ. Ελευθερίας': 'Πλατεία Ελευθερίας', 'Πλ. Πάρκου': 'Πλατεία Πάρκου'}
ROUTES = (21, 29, 39, 47, 56, 64, 76)        # the page where the table of each route starts
broken = lambda s: re.sub(r'(?<=[α-ωά-ώ]) (?=(?:ου|υ|ας|ύλου|λου|υς|πόλεως|υπόλεως)(?: |$))', '', s)      # a word that a narrow column cut in two

def sections(found):
    out = []
    for page, street, side, start, end, work in found:
        m = WORK.search(work)
        if m: out.append([page, sum(page >= p for p in ROUTES), MAP.get(broken(street), broken(street)), side, broken(start), broken(end), float(m[1].replace(',', '.'))])
    return out

if __name__ == '__main__':
    with open(sys.argv[2], encoding='utf8') as f: kept = json.load(f)
    kept['sections'] = sections(rows(pymupdf.open(sys.argv[1])))
    text = json.dumps({**kept, 'sections': None}, ensure_ascii=False, indent=1)
    with open(sys.argv[2], 'w', encoding='utf8') as f:
        f.write(text.replace('"sections": null', '"sections": [\n  ' + ',\n  '.join(json.dumps(x, ensure_ascii=False) for x in kept['sections']) + '\n ]') + '\n')
    print(len(kept['sections']), 'sections on', len({x[2] for x in kept['sections']}), 'streets and squares')
