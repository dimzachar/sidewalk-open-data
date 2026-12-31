"""Greek names in Greek letters only. "Kύκνων" with a Latin K looks like "Κύκνων" and is another word for a computer: another street in the search, the lists and the letters.

Usage : python scripts/one_alphabet.py          (corrects the names in data/ and adds each street that got another name to data/renamed_streets.csv; run it after adding a town)

What changes:
- a word that has Greek letters already: Latin letters that look like Greek ones, and the micro sign for μ. A word with any other Latin letter stays, because it may be a brand, as in "Δiagnosis"
- in a name that is Greek otherwise, a single capital as in "Νικολάου K.", "Πάροδος A'" or "1H Πάροδος"
- in the English name of a neighbourhood the other way round: Greek letters that look like Latin ones

data/renamed_streets.csv keeps the old names, because the presses on "I can't pass here" are stored under the name of the street (build_cant_pass.py). Links and printed codes have the id and the place of a stretch, and do not change.
tests/test_one_alphabet.py finds a name that this has not been run on.
"""
import csv, json, os, re
import accents, town_files

DATA = os.path.join(os.path.dirname(__file__), '..', 'data')
LOOKS = dict(zip('ABEZHIKMNOPTYXaeikopuvxyoóíáéύúµ', 'ΑΒΕΖΗΙΚΜΝΟΡΤΥΧαεικορυνχγοόίάέύύμ'))
GREEK, LATIN = '\u0370-\u03ff\u1f00-\u1fff', 'A-Za-zµ\u00c0-\u024f'
HALF = re.compile(rf'(?=\w*[{GREEK}])(?=\w*[{LATIN}])\w+')
ALONE = re.compile(r"(?<![\w&])\d*([ABEZHIKMNOPTYX])(?=\.|'|’|΄|\d*$|(?<=\d[A-Z])\b)")

def greek(name):
    """The name with its Greek words in Greek letters. A name without a Greek letter stays."""
    if not name or not re.search(f'[{GREEK}]', name): return name
    name = HALF.sub(lambda m: m[0] if re.search(f'[{LATIN}]', out := ''.join(LOOKS.get(c, c) for c in m[0])) else out, name)
    return ALONE.sub(lambda m: m[0][:-1] + LOOKS[m[1]], name)

def english(name):
    """The same for an English name."""
    back = {g: l for l, g in LOOKS.items() if l != 'µ'}
    return HALF.sub(lambda m: m[0] if re.search(f'[{GREEK}]', out := ''.join(back.get(c, c) for c in m[0])) else out, name)

def read_renamed(data=DATA):
    """{town: {old name of a street in data/: its name there now}}"""
    out = {}
    if not os.path.exists(f'{data}/renamed_streets.csv'): return out
    with open(f'{data}/renamed_streets.csv', encoding='utf8') as f:
        for r in csv.DictReader(f): out.setdefault(r['town'], {})[r['old']] = r['new']
    return out

def read_moved(data=DATA):
    """{town: {a name that a street had on the site: the one it has now}}: those of read_renamed(), and the names that got their accents (accents.py)"""
    shown, old = accents.table(data), read_renamed(data)
    return {t: {**{was: shown.get(t, {}).get(now, now) for was, now in old.get(t, {}).items()}, **shown.get(t, {})} for t in sorted({*old, *shown})}

def _change(path, find, to):
    """Writes only the names anew, so that everything else in the file stays as it is."""
    with open(path, encoding='utf8', newline='') as f: text = f.read()
    new = re.sub(find, to, text)
    if new != text:
        with open(path, 'w', encoding='utf8', newline='') as f: f.write(new)
        print(os.path.relpath(path, DATA))

def _csv(path, **columns):
    """columns: what makes the names of each of these columns right."""
    with open(path, encoding='utf8', newline='') as f: rows = list(csv.DictReader(f))
    new = {r[c]: to(r[c]) for c, to in columns.items() for r in rows if r.get(c) and to(r[c]) != r[c]}
    if new: _change(path, rf'(?m)(?<![^,"\n])({"|".join(re.escape(n) for n in sorted(new, key=len, reverse=True))})(?=[,"\r\n]|\Z)', lambda m: new[m[1]])

def main():
    towns = town_files.towns(DATA); renamed = read_renamed(); json_name = lambda m: m[1] + greek(m[2]) + '"'
    files = {town: t.get('file', 'segments') for town, t in towns.items()}
    for town, t in towns.items():
        with open(f'{DATA}/{files[town]}.geojson', encoding='utf8') as f: own = {p['id']: p.get('street_name') for p in (x['properties'] for x in json.load(f)['features']) if p['settlement'] == town}
        if 'names' in t:
            with open(f"{DATA}/{t['names']}.json", encoding='utf8') as f: names = json.load(f)
            own = {i: n or names.get(i) for i, n in own.items()}
        for old in {n for n in own.values() if n and greek(n) != n}: renamed.setdefault(town, {})[old] = greek(old)
    # first the old names, because they cannot be found again once the files are right
    with open(f'{DATA}/renamed_streets.csv', 'w', encoding='utf8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['town', 'old', 'new']); w.writerows([town, old, new] for town in sorted(renamed) for old, new in sorted(renamed[town].items()))
    text = r'((?:[^"\\]|\\.)*)"'
    for t in towns.values():
        if 'names' in t: _change(f"{DATA}/{t['names']}.json", r'(": ?")' + text, json_name)
    for file in dict.fromkeys(files.values()):
        _change(f'{DATA}/{file}.geojson', r'("street_name": ?")' + text, json_name); _csv(f'{DATA}/{file}.csv', street_name=greek)
        for beside in (f'places/{file}.json', f'links/{file}.geojson'):
            if os.path.exists(f'{DATA}/{beside}'): _change(f'{DATA}/{beside}', r'("(?:street_)?name": ?")' + text, json_name)
    _csv(f'{DATA}/neighbourhoods.csv', name=greek, name_en=english); _csv(f'{DATA}/second_names.csv', street=greek, name=greek)

if __name__ == '__main__': main()
