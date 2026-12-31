"""Street names with an accent that OpenStreetMap or a town's own file left out: "Σιδηρας Μεραρχιας" is shown as "Σιδηράς Μεραρχίας", because the names stand in letters to municipalities.

Usage : python scripts/accents.py          (writes data/accents.csv and data/accents_open.csv; run it after adding a town)

data/accents.csv       town, source, shown and seen: a street's name as its source has it, the name that the site shows, and the names elsewhere in the data that have the same words with their accents.
data/accents_open.csv  town, source and words: the names that still have a word without its accent, because nothing here says where it goes. Nobody guesses them.

Only accents change, and a Latin-looking end such as "Ιεραπετρασ" gets its ς. A misspelled name stays as it is. A word gets its accent when
- the same name, or the word beside the same neighbour, stands in the data with its accents, in only one way, or
- the words of that name have one accented spelling in the street names, which at least two names have, or one that differs by a first name only, or
- several spellings are there, of the name, of the two words or of the word, and one is on nearly all streets: MOSTLY in 100, of at least MANY.
A word that is cut short stays, as in "Γεωρ. Σεφέρη", and so does a name in capitals. UNSURE are words that the rules would change and that can be another name.

The files of data/ and the open dataset keep the name of the source. again.read() gives every step of the build the shown one. The presses on "I can't pass here" go to it (one_alphabet.read_moved).
"""
import csv, functools, glob, json, os, re, unicodedata
from collections import Counter, defaultdict

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
WORD, ACCENTS = re.compile('[\u0370-\u03ff\u1f00-\u1fff]+'), '\u0300\u0301\u0342'
MOSTLY, MANY = 95, 20
UNSURE = {'Ανασταση', 'Γιαν', 'Δουνια', 'Λαγου', 'Λατα', 'Μουστα', 'Νερη', 'Παπα', 'Φιλιου', 'Χαρα'}      # Αναστάση or Ανάσταση, Φίλιου or Φιλίου. Παπα- before a first name has no accent

def bare(s): return unicodedata.normalize('NFC', ''.join(c for c in unicodedata.normalize('NFD', s) if c not in ACCENTS))
def key(s): return bare(s).lower().replace('ς', 'σ')
def accented(s): return bare(s) != unicodedata.normalize('NFC', s)
def syllables(w): return len(re.findall('[αεηιουωϊϋ]', re.sub('αι|ει|οι|υι|ου|αυ|ευ|ηυ', 'α', bare(w).lower())))

def lacking(name):
    """The words that should have an accent and have none, as matches."""
    return [m for m in WORD.finditer(name) if syllables(m[0]) > 1 and not m[0].isupper() and not accented(m[0]) and name[m.end():m.end() + 1] not in ('.', '/')]

def like(word, accent):
    """The accented spelling, with the capitals of the word."""
    return ''.join(a.upper() if w.isupper() else a for w, a in zip(word, accent)) if len(word) == len(accent) else word

@functools.cache
def table(data=DATA):
    """{town: {name in the source: name that is shown}}"""
    out = defaultdict(dict); at = f'{data}/accents.csv'
    if os.path.exists(at):
        with open(at, encoding='utf8') as f:
            for r in csv.DictReader(f): out[r['town']][r['source']] = r['shown']
    return dict(out)

def names(data=DATA):
    """{name: {town: metres}} of all streets, as their sources have them."""
    out = defaultdict(Counter)
    for path in glob.glob(f'{data}/towns/*.json'):
        town = os.path.basename(path)[:-5]
        with open(path, encoding='utf8') as f: t = json.load(f)['map']
        with open(f"{data}/{t.get('file', 'segments')}.geojson", encoding='utf8') as f: rows = [x['properties'] for x in json.load(f)['features']]
        own = {}
        if 'names' in t:
            with open(f"{data}/{t['names']}.json", encoding='utf8') as f: own = json.load(f)
        for p in rows:
            if p['settlement'] == town and (n := p.get('street_name') or own.get(p['id'])): out[n][town] += p['length_m']
        if os.path.exists(at := f'{data}/links/{town}.geojson'):      # the streets that only lead on, which the walking routes name
            with open(at, encoding='utf8') as f:
                for x in json.load(f)['features']:
                    if n := x['properties'].get('name'): out[n][town] += 0
    return out

def places(data=DATA):
    """The names of neighbourhoods and squares, which help to tell how a word is written."""
    with open(f'{data}/neighbourhoods.csv', encoding='utf8') as f: found = {r['name'] for r in csv.DictReader(f)}
    with open(f'{data}/second_names.csv', encoding='utf8') as f: return found | {r['name'] for r in csv.DictReader(f)}

def words(name): return frozenset(key(w) for w in WORD.findall(name) if syllables(w) > 1)
def first_name_only(a, b):
    """Whether one of two names has all the words of the other."""
    return bool(a and b) and (a <= b or b <= a)

def find(streets, others=()):
    """({(town, source): (shown, seen)}, {(town, source): words still without an accent})"""
    whole, beside, spelled = (defaultdict(lambda: defaultdict(Counter)) for _ in range(3))      # {key: {accented spelling: {name: number of towns}}}, of the names, of a word beside another one, and of the words
    for n, count in [*((n, len(t)) for n, t in streets.items()), *((n, 1) for n in others)]:
        if not lacking(n): whole[key(n)][n.lower()][n] += count
        W = [m[0] for m in WORD.finditer(n)]
        for i, w in enumerate(W):
            if not accented(w): continue
            form = unicodedata.normalize('NFC', w).lower(); spelled[key(w)][form][n] += count
            for side, at in ((-1, i - 1), (1, i + 1)):
                if 0 <= at < len(W) and syllables(W[at]) > 1: beside[key(w), side, key(W[at])][form][n] += count
    def one(forms):
        """The only spelling, or the one that nearly all have, with the names that have it."""
        if not forms: return None
        form, by = max(forms.items(), key=lambda x: sum(x[1].values())); every = sum(sum(c.values()) for c in forms.values())
        return (form, by) if len(forms) == 1 or every >= MANY and sum(by.values()) * 100 >= MOSTLY * every else None
    done, left = {}, {}
    for name, towns in streets.items():
        gaps = lacking(name)
        if not gaps: continue
        new, seen, W = name, [], [(m.start(), m[0]) for m in WORD.finditer(name)]
        for m in gaps:
            w, found = m[0], None
            if w not in UNSURE:
                i = W.index((m.start(), w)); near = [one(beside.get((key(w), side, key(W[at][1])))) for side, at in ((-1, i - 1), (1, i + 1)) if 0 <= at < len(W)]
                if same := one(whole.get(key(name))): found = same[0][m.start():m.end()], same[1]
                elif near := [x for x in near if x]: found = near[0] if len({x[0] for x in near}) == 1 else None
                elif any_ := one(spelled.get(key(w))):
                    by = any_[1]; on_streets = [n for n in by if n in streets]
                    if on_streets and (len(by) > 1 or first_name_only(words(on_streets[0]), words(name))): found = any_
            if found and accented(found[0]): new = new[:m.start()] + like(w, found[0]) + new[m.end():]; seen.append(max(found[1], key=lambda n: (found[1][n], n)))
        for town in towns:
            if new != name: done[town, name] = new, ' / '.join(dict.fromkeys(seen))
            if rest := [m[0] for m in lacking(new)]: left[town, name] = ' '.join(rest)
    return done, left

def main(data=DATA):
    done, left = find(names(data), places(data))
    for file, head, rows in (('accents', ['town', 'source', 'shown', 'seen'], [[*k, *v] for k, v in done.items()]), ('accents_open', ['town', 'source', 'words'], [[*k, v] for k, v in left.items()])):
        with open(f'{data}/{file}.csv', 'w', encoding='utf8', newline='') as f: w = csv.writer(f, lineterminator='\n'); w.writerow(head); w.writerows(sorted(rows))
        print(len(rows), f'names in data/{file}.csv')

if __name__ == '__main__': main()
