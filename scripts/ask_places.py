"""Lets the MCP server find what the search box of the site finds by name: the well-known places, neighbourhoods, schools and health services of all towns, and the towns that are not on the map.
scripts/build_ask.py runs it, after the files of the search box are there. It copies those files and only adds how far each place is from the nearest mapped street.

Names are written here as they sound, by the rules of sound() in site/towns.js, so that Χανιά, Chania and Hania are one name. The Worker does the same with what is asked (worker/places.ts),
and has only 10 ms for a question, so the files are read by lines and all that can be worked out before is.

ask/find.json    {kinds: {kind: words that mean it}, towns: {town: words of its names, also in "of the town"}, groups: [[town, kind, how many places]], names: [...]}, "names" with one place on each line, by group:
                 " word word, word word| word" are its names, each word after a space, and behind the line other words that may be typed with them. The larger towns come first
ask/found.json   the same places in the same order, one on each line: [name, English name or in Latin letters, lat, lon, metres to the nearest mapped street, [lat, lon] there, district or 0, {en, el} of the municipality or 0]
ask/words.json   {every word of find.json as it sounds: the ways it is written}, for a name with a slip (worker/nearest.ts)
ask/towns.json   {known: {name: [towns]}, missing: {name: [numbers in places]}, beside: {name of a town with data: [numbers of places that sound the same and are spelt another way, as Πυλί beside Πύλη]}, places: [[English name, Greek name, id in of]], of: {id: [[municipality, en, el], [why it is not on the map, en, el], page, its town on the map or left out]}, regions: [[words of a region as they sound, [its towns with data]]]}
ask/streets/<town>.json   {town: words of its names as they sound, regions: the same of its regions (regions.py), areas: names of its neighbourhoods as they sound, streets: [[name, in Latin letters, its words, the same as they sound, hundreds of metres in the town, numbers of the words that are cut short, second name or left out]]}.
                 A street with a second name (data/second_names.csv) is there once more under that one. worker/streets.ts looks in it, by the rules of site/find.js and site/guess.js
ask/near.json    on the first line the number of the first row, and then the squares of ZOOM that a mapped street touches, one row on each line, each square as the step from the one before
"""
import json, math, os, re, unicodedata
from collections import defaultdict
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points
import accents, again, regions, town_files
from build_landmarks import to_ll
from latin import latin
from near_ramps import metres

ZOOM = 18      # squares of about 120 m
GREEK, LATIN = 'αβγδεζηικλμνξοπρστυφω', 'avgdeziiklmnxoprstyfo'
STEPS = [(r'ch', 'h'), (r'c', 'k'), (r'ph', 'f'), (r'ks', 'x'), (r'o[uy]', 'u'), (r'([ae])[uy]', r'\1v'), (r'ai', 'e'), (r'[eo]i', 'i'), (r'y', 'i'), (r'nt', 'd'), (r'mp', 'b'), (r'n(?=[gxh])', 'g'), (r'gk', 'g'), (r'w', 'o'), (r'v', 'f'), (r'([a-z])\1+', r'\1')]
ENDS = {'ο', 'η', 'α', 'οσ', 'οι', 'o', 'i', 'a', 'os', 'st', 'nd', 'rd', 'th'}      # after a number, as in build_ask.py
KINDS = {'metro': 'metro_station', 'train': 'train_station', 'old_train': 'former_train_station', 'bus': 'coach_station'}      # those that the tool calls by a clearer name than landmarks.json
SCHOOLS = {'γυμνασιο': 'gymnasium high school secondary', 'λυκειο': 'lyceum high school secondary', 'δημοτικο': 'primary elementary school', 'νηπιαγωγειο': 'kindergarten', 'παιδικοσ': 'nursery kindergarten', 'νοσοκομειο': 'hospital', 'κεντρο': 'center centre', 'υγειασ': 'health'}      # as ENGLISH and EITHER in site/find.js
OWN = {'school': 'σχολειο school', 'health': 'νοσοκομειο κλινικη ιατρειο hospital clinic health', 'neighbourhood': 'συνοικια γειτονια neighbourhood neighborhood area district'}

SHORT = [(re.compile(a), b) for a, b in ((r'(?<![α-ω])θεσσ?[/.\s]+νικη', 'θεσσαλονικη'), (r'(?<![a-z])thess?[/.\s]+niki', 'thessaloniki'), (r'(?<![α-ω])αλεξ[/.\s]+πολη', 'αλεξανδρουπολη'), (r'(?<![α-ω])κων[/.\s]+νου(?![α-ω])', 'κωνσταντινου'), (r'(?<![α-ω])κων[/.\s]+πολ(?=[εη])', 'κωνσταντινουπολ'),
    (r'(?<![a-z])kon[/.\s]+nou(?![a-z])', 'konstantinou'), (r'(?<![a-z])kon[/.\s]+pol(?=[ei])', 'konstantinoupol'), (r'(?<![α-ω])κων/(ν?ο?|πο?λ?)$', 'κωνσταντιν'), (r'(?<![a-z])kon/(n?o?|po?l?)$', 'konstantin'))]      # as in site/towns.js
def plain(s):
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if not 0x300 <= ord(c) <= 0x36f).lower().replace('ς', 'σ')
    for a, b in SHORT: s = a.sub(b, s)
    return s
def sound(s):
    s = plain(s).replace('θ', 'th').replace('χ', 'h').replace('ψ', 'ps'); s = ''.join(LATIN[GREEK.index(c)] if c in GREEK else c for c in s)
    for a, b in STEPS: s = re.sub(a, b, s)
    return s
def words(s):
    found = re.findall(r'\d+|[^\W\d_]+', plain(s)); return [w for i, w in enumerate(found) if not (i and found[i - 1].isdigit() and w in ENDS)]
def heard(s): return [sound(w) for w in words(s)]
def belongs(w):
    """As in site/find.js: what the word of a town becomes in "of the town". And "του Πειραιά"."""
    stem = re.sub(r'(ασ|ησ|οσ|εσ|ωσ|οι|α|η|ο)$', '', w); return [w] if stem == w or len(stem) < 3 else [w, *(stem + e for e in ('ασ', 'ησ', 'ου', 'ων', 'ωσ', 'α', 'η'))]
def small(x): return json.dumps(x, ensure_ascii=False, separators=(',', ':'))
def key(name): return ' '.join(sorted(set(heard(name))))

def called(page):
    """What each kind of place is called: CALLED in site/landmarks.js, so that both know the same words."""
    with open(f'{page}/landmarks.js', encoding='utf8') as f: found = dict(re.findall(r"(\w+): '([^']*)'", re.search(r'const CALLED = \{(.*?)\n  \};', f.read(), re.S)[1]))
    return {**{KINDS.get(k, k): v for k, v in found.items()}, **OWN}

def places(out):
    """Every place of the search box: (town, kind, name, name in Latin letters, all its names, lat, lon, district, municipality, other words)."""
    def read(name):
        with open(f'{out}/{name}.json', encoding='utf8') as f: return json.load(f)
    def full(row, n): return [*row, *[0] * (n - len(row))]
    marks, hoods, named = read('landmarks'), read('neighbourhoods'), read('named-places')
    for row in marks['named']:
        name, en, kind, at, lon, lat, also, _, beside, _ = full(row, 10); town, part = full(marks['places'][at], 2)
        yield town, KINDS.get(marks['kinds'][kind], marks['kinds'][kind]), name, en or latin(name), [name, en, *(also or [])], lat, lon, part, beside, list((beside or {}).values())
    for row in hoods['named']:
        name, en, _, at, lon, lat, _, beside = full(row, 8); town, part = full(hoods['places'][at], 2); yield town, 'neighbourhood', name, en or latin(name), [name, en], lat, lon, part, beside, list((beside or {}).values())
    english = lambda name: [SCHOOLS[w] for w in words(name) if w in SCHOOLS]
    for n, (name, kind, at, lon, lat, *_) in enumerate(named['named']):
        town, part = full(named['places'][at], 2); beside = named['next'].get(str(n)); beside = 0 if beside is None else dict(zip(('en', 'el'), named['towns'][beside]))
        yield town, named['kinds'][kind], name, latin(name), name.split(', '), lat, lon, part, beside, [*english(name), *(beside or {}).values()]
    for name, at, lon, lat, _, _, others, near in named['outside']:
        town, part = full(named['places'][at], 2); yield town, 'health', name, latin(name), [name, *others], lat, lon, part, 0, [*english(name), *(a for n in near for a in belongs(named['places'][n][0]))]

EXTRA = {'οδοσ', 'odos', 'street', 'road', 'rd', 'λεωφοροσ', 'λεωφ', 'leoforos', 'leof', 'avenue', 'ave', 'av', 'boulevard', 'blvd'}      # as in site/find.js, and LONGEST_CUT too
LONGEST_CUT = 6

def spelled(name):
    """The words of a street's name without "street" or "avenue", and which of them a full stop cuts short, as in "Ελ. Βενιζέλου". As read() and cuts() in site/find.js, which writes numbers as they are."""
    found = re.findall(r'([^\W_]+)(\.?)', plain(name)); own = [x for x in found if x[0] not in EXTRA] or found
    return [w for w, _ in own], [i for i, (w, dot) in enumerate(own) if dot and len(w) <= LONGEST_CUT and not re.search(r'\d', w)]

def streets(out, names, within):
    towned = {sound(b) for t in names for n in names[t] if len(words(n)) == 1 for b in belongs(plain(n))}      # "Εγνατίας Θεσσαλονίκη" means the town, and not its regional unit
    """The streets of each town, with their names in every way that they can be asked for. A name is that of the open dataset, whose files the Worker opens by it, also where the site shows an accent that the source left out (accents.py)."""
    with open(f'{out}/street-names.json', encoding='utf8') as f: file = json.load(f)
    found = defaultdict(list); long = defaultdict(int)
    def add(town, name, second=None):
        own, cut = spelled(second or name); found[town].append([name, latin(name), ' '.join(own), ' '.join(map(sound, own)), long[town, name], cut, *([second] if second else [])])
    for name, at in file['names'].items():
        for i, n in zip(at[::2], at[1::2]): long[file['places'][i][0], name] += n
    with open(f'{out}/neighbourhoods.json', encoding='utf8') as f: hoods = json.load(f)
    areas = defaultdict(set)
    for el, en, _, at, *_ in hoods['named']: areas[hoods['places'][at][0]].update(' '.join(w for w in heard(n) if w != 'sinikia') for n in (el, en) if n)
    published = {}
    def named(town, name):
        if not (old := [was for was, now in accents.table().get(town, {}).items() if now == name]): return [name]
        if town not in published:
            with open(f'{out}/data/v1/streets/{town}.json', encoding='utf8') as f: published[town] = set(json.load(f))
        return [n for n in (name, *old) if n in published[town]]
    for town, shown in [*long]:
        for name in named(town, shown): long[town, name] = long[town, shown]; add(town, name)
    for town, shown, second in file['also']:
        for name in named(town, shown): add(town, name, second)
    return {t: {'town': sorted({sound(b) for n in names[t] for w in words(n) for b in belongs(w)}), 'regions': sorted(within[t] - towned), 'areas': sorted(areas[t] - {''}), 'streets': found[t]} for t in names if found[t]}

def squares(line):
    """The squares of ZOOM that a line touches, by points that lie closer than a tenth of a square."""
    at = [((lon + 180) / 360 * 2 ** ZOOM, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** ZOOM) for lon, lat in line]
    for (ax, ay), (bx, by) in zip(at, at[1:]):
        n = int(max(abs(bx - ax), abs(by - ay)) * 10) + 1
        for i in range(n + 1): yield int(ay + (by - ay) * i / n), int(ax + (bx - ax) * i / n)

def missing(data, out, towns, within):
    with open(f'{out}/missing-towns.json', encoding='utf8') as f: gone = json.load(f)
    known, lost, beside, rows, of = defaultdict(list), defaultdict(list), defaultdict(list), [], {}
    def name(town, n):
        if key(n) and town not in known[key(n)]: known[key(n)].append(town)
    for town, names in towns.items():
        for n in names: name(town, n)
    def lose(names, ident, also=()):
        rows.append([*names, ident])
        for k in dict.fromkeys(key(n) for n in (*names, *also)):
            if k and k not in known: lost[k].append(len(rows) - 1)
        k = key(names[1])
        if k in known and not any(plain(n) == plain(names[1]) for t in known[k] for n in towns[t]): beside[k].append(len(rows) - 1)
    more = gone['more']
    for n, called_ in more['called'].items():
        if isinstance(called_, list):
            for town in called_: name(town, n)
    for ident, names in gone['names'].items():
        of[ident] = [['Municipality of ' + names[0], next((el for el, x in more['called'].items() if x == ident), names[1])], gone['why'][gone['reason'][ident]], ident]; lose(names, ident, [of[ident][0][1]])
    for ident, (name_, why, *town) in more['of'].items(): of.setdefault(ident, [name_, why, ident if ident in gone['names'] else name_[1], *town])
    for en, el, ident, *same in more['places']: lose([en, el], ident, [more['of'][ident][0][1]] if same else [])
    # "Αρτέμιδα" is enough for Σπάτα-Αρτέμιδα, when no other place has the word
    whole = defaultdict(set)
    for k in (*known, *lost):
        for w in k.split(): whole[w].add(k)
    for i, (en, el, ident) in enumerate(rows):
        if ident in gone['names']:
            for w in {w for n in (en, el) for w in heard(n) if len(w) > 3}:
                if w not in known and w not in lost and {j for k in whole[w] for j in lost.get(k, (-1,))} <= {i}: lost[w].append(i)
    # "Ηράκλειο Κρήτης" is the one in Crete: the towns behind each set of words, because the regions of a town are the same for its neighbours
    behind = defaultdict(list)
    for w in sorted({w for t in towns for w in within[t]}): behind[tuple(t for t in towns if w in within[t])].append(w)
    return {'known': {k: v for k, v in known.items() if v}, 'missing': dict(lost), 'beside': dict(beside), 'places': rows, 'of': {i: v for i, v in of.items() if any(r[2] == i for r in rows)}, 'regions': [[' '.join(w), list(t)] for t, w in behind.items()]}

def build(data, page, out, texts):
    files = town_files.files(data); names = {t: [*texts[f'area.{t}'].values(), *f.get('also_called', ())] for t, f in files.items()}
    within = {t: {sound(b) for n in regions.of(data, t, f.get('municipality')) for w in words(n) for b in belongs(w)} for t, f in files.items()}
    with open(f'{out}/street-names.json', encoding='utf8') as f: km = json.load(f)['km']
    lines, cells = [], defaultdict(set)
    for town in files:
        for s in again.read(f'{out}/data/v1/towns/{town}.json')['stretches']:
            lines.append(metres(LineString(s['line'])))
            for y, x in squares(s['line']): cells[y].add(x)
    tree, kinds = STRtree(lines), called(page); order = {k: i for i, k in enumerate(kinds)}; groups = defaultdict(list); written = defaultdict(dict); spelt = []
    def note(texts):
        for w in (w for t in texts if t for w in words(t)): written[sound(w)][w] = 1
    note(kinds.values()); note(b for t in names for n in names[t] for w in words(n) for b in belongs(w))
    for town, kind, name, latin_, all_names, lat, lon, part, beside, other in places(out):
        at = metres(Point(lon, lat)); line = lines[tree.nearest(at)]; there = nearest_points(line, at)[0]; there = to_ll(there.x, there.y)
        note([*all_names, *other]); spelt.append(latin_); heard_as = dict.fromkeys(' '.join(heard(n)) for n in all_names if n); extra = dict.fromkeys(w for o in other for w in heard(o))
        text = ','.join(' ' + n for n in heard_as if n) + ('| ' + ' '.join(extra) if extra else '')
        groups[town, kind].append((text, [name, latin_, lat, lon, round(line.distance(at)), [round(there[1], 5), round(there[0], 5)], int(part) if part else 0, beside or 0]))
    found = sorted(groups, key=lambda g: (-km.get(g[0], 0), g[0], order[g[1]]))
    head = {'kinds': {k: sorted(set(heard(v))) for k, v in kinds.items()}, 'towns': {t: sorted({sound(b) for n in names[t] for w in words(n) for b in belongs(w)}) for t in names}, 'groups': [[*g, len(groups[g])] for g in found]}
    def save(name, text):
        with open(f'{out}/ask/{name}.json', 'w', encoding='utf8') as f: f.write(text)
    save('find', small(head)[:-1] + ',"names":[\n' + ',\n'.join(small(text) for g in found for text, _ in groups[g]) + '\n]}\n')
    save('found', '[\n' + ',\n'.join(small(row) for g in found for _, row in groups[g]) + '\n]\n')
    for w in {w for t in spelt for w in words(t)}:
        if (h := sound(w)) in written: written[h][w] = 1
    save('words', small({h: ' '.join(sorted(w)) for h, w in sorted(written.items())}))
    save('towns', small(missing(data, out, names, within)))
    def steps(row): return [b - a for a, b in zip([0, *row], row)]
    first = min(cells); save('near', f'[{first},\n' + ',\n'.join(small(steps(sorted(cells.get(y, ())))) for y in range(first, max(cells) + 1)) + '\n]\n')
    os.makedirs(f'{out}/ask/streets', exist_ok=True)
    for town, file in streets(out, names, within).items(): save(f'streets/{town}', small(file))
