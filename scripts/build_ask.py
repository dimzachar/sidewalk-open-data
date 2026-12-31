"""What the MCP server says about the worst streets of a town and about the streets around a school, a health service or a bus stop: <out_dir>/ask/. scripts/build_site.py runs it.

Nothing is counted here. It reads the files that build_worst.py and build_school.py wrote for the pages, and leaves out what only a map needs, because the Worker has 10 ms for a question and
the file of the schools of Athens alone is 470 KB. So an answer and the page that it links to cannot disagree, and a new town needs nothing here.

ask/index.json          {site, worst: [towns with a list], unnamed: [towns with streets without a name], school, health, bus_stop: [towns with such places],
                        question: {town whose report has a question for its municipal council (build_question.py): how many of its districts have a proposal of their own (build_proposal.py), mostly 0}}
ask/worst/<town>.json   {en, el}, each the list as in embed/worst/<town>.json with links that start at the root of the site, each street with its Greek "name" and the "latin" one, "limits",
                        and "sources", ids in data/v1/index.json
ask/unnamed/<town>.json [{id of a stretch: number of its words}, [the words in English], [in Greek]], each on a line of its own: "Unnamed street between A and B". Where two streets of the town would
                        have the same words, their point stands behind
ask/<kind>/<town>.json  {page, near, limit, name, say, says_none, limits, credit, sources, widths, finds, places}. "say" follows the metres without a good side, and "says_none" is false where the
                        source does not say where a sidewalk is missing, so that nobody reads 0 m as a finding
  finds                 for each place the words to find it by, [of its Greek name, in Latin letters, of the streets beside it]: words() here, wordsOf() in worker/bad-streets.ts
  places                each on a line of its own, because the Worker reads only the lines it needs, the most metres without a good side first. As in school/<town>.json without lines and ground, and with
    latin               its name in Latin letters, as the English page writes it
    streets             [name or null, metres, of them without any sidewalk, number in widths, its address on the map]
ask/find.json, found.json, towns.json, near.json   places and towns by name, see ask_places.py
"""
import glob, json, os, re, unicodedata
import ask_places, build_hospital, build_school, build_stop, build_worst, nameless, town_files
from address import SITE
from latin import latin

LANGS = ('en', 'el')
ENDINGS = {'ο', 'η', 'α', 'οσ', 'o', 'i', 'a', 'os', 'st', 'nd', 'rd', 'th'}      # after a number: 66ο, 7η, 1st
KINDS = (build_school.SCHOOL, build_hospital.HOSPITAL, build_stop.STOP)
WORST = ('street', 'unknown', 'clear', 'who', 'fix')      # the notes that /worst/<town> has in its fold

def read(path):
    with open(path, encoding='utf8') as f: return json.load(f)

def words(text):
    """The words of a name without accents, and its numbers without their ending, so that 66ο, 66o and 66 are one."""
    plain = ''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.category(c).startswith('M')).lower().replace('ς', 'σ'); found = re.findall(r'\d+|[^\W\d_]+', plain)
    return [w for i, w in enumerate(found) if not (i and found[i - 1].isdigit() and w in ENDINGS)]

def worst(out, texts, town):
    lists = read(f'{out}/data/v1/narrowest/{town}.json')['lists']
    sources = next(x['sources'] for x in lists if (x['part'], x['state'], x['kind']) == ('sidewalk', 'existing', 'surveyed')); shown = read(f'{out}/embed/worst/{town}.json')
    return {l: {**{k: shown[l][k] for k in ('name', 'title', 'rule')}, 'measured': shown[l]['from'], 'limits': [texts[f'worst.note.{k}'][l] for k in WORST], 'sources': sources,
                'rows': [{**r, 'name': g['name'], 'latin': e['name'], 'href': r['href'].removeprefix('.')} for r, e, g in zip(shown[l]['rows'], shown['en']['rows'], shown['el']['rows'])]} for l in LANGS}

def places(out, texts, kind, town):
    t = read(f'{out}/{kind.name}/{town}.json'); own = build_school.words(texts, kind)
    def say(key, l): return re.sub(r'\{(\w+)\}', lambda m: {'near': str(build_school.NEAR), 'w': build_worst.number(l, t['limit'])}[m[1]], own[key][l])
    # where the source gives the usable width, the note about whole sidewalks would be wrong
    limits = {l: [say('note.count', l), say('note.unknown', l), say('changed' if t['usable'] else 'note.clear', l), *([t['note'][l]] if t['note'] else []), *([texts['ask-town.drawn'][l]] if t['drawn'] else []), say('note.osm', l)] for l in LANGS}
    found = [{**{k: v for k, v in p.items() if k not in ('lines', 'ground')}, 'latin': p['name'] and latin(p['name']), 'streets': [[*r[:4], r[4].removesuffix('/here')] for r in p['streets']]} for p in sorted(t['places'], key=lambda p: -p['metres'][0])]
    def finds(p): return [words(p[k] or '') for k in ('name', 'latin')] + [words(f"{p.get('by') or ''} {build_school.in_greek((p.get('stop') or [''])[0]) or ''}")]
    return {'page': kind.name, 'near': build_school.NEAR, 'limit': t['limit'], 'name': t['name'], 'say': {l: say('say', l) for l in LANGS}, 'says_none': t['usable'] or not t['note'], 'limits': limits,
            'credit': {l: say('osm', l) for l in LANGS}, 'sources': t['sources'], 'widths': t['widths'], 'finds': [finds(p) for p in found]}, found

def unnamed(out, town):
    """Where the streets without a name are, in the words of the pages (nameless.py): the number of the words for each stretch, then the words in each language."""
    rows = [{'id': i, 'street_name': None} for b in read(f'{out}/cant-pass/unnamed/{town}.json').values() for i in b['ids']]
    nameless.tell(out, town, rows); said = nameless.apart(rows); number = {spot: n for n, spot in enumerate(said)}
    return [{s['id']: number[nameless.key(s)] for s in rows}, *([x[l] for x in said.values()] for l in LANGS)]

def build(data, page, out):
    texts = town_files.texts(data, page); index = {'site': SITE, 'worst': [], 'unnamed': [], **{k.places: [] for k in KINDS}}; small = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
    def save(what, town, text):
        index[what].append(town); os.makedirs(f'{out}/ask/{what}', exist_ok=True)
        with open(f'{out}/ask/{what}/{town}.json', 'w', encoding='utf8') as f: f.write(text)
    for town in town_files.files(data):
        if os.path.exists(f'{out}/cant-pass/unnamed/{town}.json'): save('unnamed', town, '[\n' + ',\n'.join(map(small, unnamed(out, town))) + '\n]\n')
        if os.path.exists(f'{out}/embed/worst/{town}.json'): save('worst', town, small(worst(out, texts, town)))
        for kind in KINDS:
            if os.path.exists(f'{out}/{kind.name}/{town}.json'): head, found = places(out, texts, kind, town); save(kind.places, town, small(head)[:-1] + ',"places":[\n' + ',\n'.join(map(small, found)) + '\n]}\n')
    asks = lambda path: os.path.exists(path) and bool(read(path))
    index['question'] = {t: sum(map(asks, glob.glob(f'{out}/{t}-[0-9]*-question.json'))) for t in town_files.files(data) if asks(f'{out}/{t}-question.json')}
    with open(f'{out}/ask/index.json', 'w', encoding='utf8') as f: f.write(small(index))
    ask_places.build(data, page, out, texts)
