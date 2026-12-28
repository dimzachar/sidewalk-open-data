"""What the MCP server says about the worst streets of a town and about the streets around a school, a health service or a bus stop: <out_dir>/ask/. scripts/build_site.py runs it.

Nothing is counted here. It reads the files that build_worst.py and build_school.py wrote for the pages, and leaves out what only a map needs, because the Worker has 10 ms for a question and
the file of the schools of Athens alone is 470 KB. So an answer and the page that it links to cannot disagree, and a new town needs nothing here.

ask/index.json          {site, worst: [towns with a list], school, health, bus_stop: [towns with such places]}
ask/<town>.json         {worst, school, health, bus_stop}, each only where the town has it:
  worst                 {en, el}, each the list as in embed/worst/<town>.json with links that start at the root of the site, each street with its Greek "name" and the "latin" one, "limits", and "sources", ids in data/v1/index.json
  school, ...           {page, near, limit, name, say, says_none, limits, credit, sources, widths, places}. "say" follows the metres without a good side, and "says_none" is false
                        where the source does not say where a sidewalk is missing, so that nobody reads 0 m as a finding. Each place as in school/<town>.json without lines and ground, and with
    latin               its name in Latin letters, as the English page writes it
    streets             [name or null, metres, of them without any sidewalk, number in widths, its address on the map]
"""
import json, os, re
import build_hospital, build_school, build_stop, build_worst, town_files
from address import SITE
from latin import latin

LANGS = ('en', 'el')
KINDS = (build_school.SCHOOL, build_hospital.HOSPITAL, build_stop.STOP)
WORST = ('street', 'unknown', 'clear', 'who', 'fix')      # the notes that /worst/<town> has in its fold

def read(path):
    with open(path, encoding='utf8') as f: return json.load(f)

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
    return {'page': kind.name, 'near': build_school.NEAR, 'limit': t['limit'], 'name': t['name'], 'say': {l: say('say', l) for l in LANGS}, 'says_none': t['usable'] or not t['note'], 'limits': limits,
            'credit': {l: say('osm', l) for l in LANGS}, 'sources': t['sources'], 'widths': t['widths'],
            'places': [{**{k: v for k, v in p.items() if k not in ('lines', 'ground')}, 'latin': p['name'] and latin(p['name']), 'streets': [[*r[:4], r[4].removesuffix('/here')] for r in p['streets']]} for p in t['places']]}

def build(data, page, out):
    texts = town_files.texts(data, page); os.makedirs(f'{out}/ask', exist_ok=True); index = {'site': SITE, 'worst': [], **{k.places: [] for k in KINDS}}
    for town in town_files.files(data):
        told = {}
        if os.path.exists(f'{out}/embed/worst/{town}.json'): told['worst'] = worst(out, texts, town)
        for kind in KINDS:
            if os.path.exists(f'{out}/{kind.name}/{town}.json'): told[kind.places] = places(out, texts, kind, town)
        for what in told: index[what].append(town)
        if told:
            with open(f'{out}/ask/{town}.json', 'w', encoding='utf8') as f: json.dump(told, f, ensure_ascii=False, separators=(',', ':'))
    with open(f'{out}/ask/index.json', 'w', encoding='utf8') as f: json.dump(index, f, ensure_ascii=False, separators=(',', ':'))
