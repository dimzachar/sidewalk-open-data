"""Write the page that says which towns are on the map and why the others are not, <out_dir>/coverage.html,
and the names of those that are not, with the reason in one sentence, <out_dir>/missing-towns.json, so that the search box
can say so at once (site/find.js). /coverage#<id of a missing municipality> opens the page at that one.
It has the main towns of all municipalities too (data/municipalities.json, see fetch_municipalities.py), so that a town that is missing is not taken for a street of that name.
scripts/build_site.py runs it after the open dataset, so the page is right again with every build.

The unit is the municipality. All of Greece's are in data/inventory/, but Athens and Heraklion. The page and the search box both read them there, so a new find is written there once. A town on the map belongs to
- the municipality that its file names in "municipality" (Stavroupoli is in Pavlos Melas), or
- the one with the same name, or the only one whose name holds all its words (nikaia-rentis: Nikaia-Agios Ioannis Rentis).
A town that belongs to none, such as Athens, stands for a municipality of its own.

What a town has is read from its widths, never from a note: a volunteer's tag in OpenStreetMap or an estimate does not count.
Why a town is missing comes from "status" in data/inventory/, in plain words. The notes and terms there stay off the page.
"""
import html, json, os, re, unicodedata
from shapely import STRtree
from shapely.geometry import LineString, Point, box
import again, page_folds, town_files
from address import SITE
from page_folds import fold, folds
from figures import put
from latin import latin

EXACT = 'other-municipalities.json'      # in data/inventory/. The search takes these only by their whole name, because several are named after a person, as many streets are: Εμμανουήλ Παππάς, Νικόλαος Σκουφάς
HAVE = ('sidewalk', 'road', 'street', 'planned')      # a municipality stands under the first that it has
REASONS = {'found': ('ready', 'to be decided'), 'plan': ('planned only',), 'picture': ('picture',), 'terms': ('official data found, reuse not allowed',),
           'totals': ('summary only',), 'closed': ('unreachable', 'to open'), 'nothing': ('nothing found',)}

def plain(name):
    """Small letters without accents, for sorting."""
    return ''.join(c for c in unicodedata.normalize('NFD', name.lower()) if not unicodedata.combining(c))

def words(name): return set(re.findall(r'[a-z]+', plain(name)))

def home(town, named, names):
    """The municipality of a town, or None."""
    if named:
        assert named in names, f'data/towns/{town}.json names the municipality {named}, which is not in data/inventory/'
        return named
    same = [n for n in names if words(n) == words(town)]
    holds = same or [n for n in names if words(town) <= words(n)]
    return holds[0] if len(holds) == 1 else None

def has(stretches):
    """Which kinds of width a town has, in the order of HAVE."""
    found = set()
    for s in stretches:
        for w in s['widths']:
            if w['kind'] in ('openstreetmap', 'estimated'): continue
            if w['state'] == 'planned': found.add('planned')
            elif w['part'].startswith('sidewalk'): found.add('sidewalk')
            elif w['part'] in HAVE: found.add(w['part'])
    return [k for k in HAVE if k in found]

METRES, LAT_AS_LON = 87000, 1.27      # a degree of longitude in Greece, and how many of them a degree of latitude is as long as
NEAR = 250      # metres. A place of a municipality on the map that has a mapped street this near is there, as a neighbourhood (build_neighbourhoods.py)

def reason(status): return next(r for r, statuses in REASONS.items() if status in statuses)

def join(inventory, towns):
    """Every municipality once: its names, its towns on the map, and the reason if it has none. towns: by id, with "name", "has", "coverage" and "municipality"."""
    names = [m['municipality'] for m in inventory]; at = {n: home(n, t.get('municipality'), names) for n, t in towns.items()}
    out = [{'name': {'en': m['municipality'], 'el': m['municipality_el']}, 'also': m['regional_unit'], 'towns': [n for n in towns if at[n] == m['municipality']]} for m in inventory]
    for m, x in zip(inventory, out): x['reason'] = None if x['towns'] else reason(m['status'])
    return out + [{'name': t['name'], 'also': '', 'towns': [n], 'reason': None} for n, t in towns.items() if not at[n]]

def group(m, towns):
    """The heading a municipality stands under."""
    if m['reason']: return m['reason']
    return next((k for k in HAVE if any(k in towns[n]['has'] for n in m['towns'])), 'planned')

def load(data, out):
    base = f'{out}/data/v1'
    with open(f'{base}/index.json', encoding='utf8') as f: index = json.load(f)
    towns = {}
    for n, t in town_files.files(data).items():
        found = has(again.read(f'{base}/towns/{n}.json')['stretches'])
        towns[n] = {'name': index['towns'][n]['name'], 'coverage': index['towns'][n]['coverage'], 'has': found, 'municipality': t.get('municipality')}
    files = {n: again.read(f'{data}/inventory/{n}') for n in sorted(os.listdir(f'{data}/inventory'))}; exact = {m['municipality'] for m in files[EXACT]}
    return [{**m, 'exact': m['name']['en'] in exact} for m in join(sum(files.values(), []), towns)], towns, index['built_on']

def build(data, page, out):
    places, towns, day = load(data, out)
    texts = town_files.texts(data, page); official = {m['inventory']: m['el'] for m in again.read(f'{data}/municipalities.json')['municipalities'].values() if 'inventory' in m}
    with open(f'{out}/missing-towns.json', 'w', encoding='utf8') as f: json.dump({**missing(texts, places), 'more': more(data, texts, places)}, f, ensure_ascii=False, separators=(',', ':'))
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, places, towns, official, l, day)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/coverage.html', encoding='utf8') as f: template = page_folds.into(f.read())
    fill = {'TITLE': texts['coverage.title']['en'], 'DESCRIPTION': texts['coverage.lead']['en'], 'SITE': SITE, 'CONTENT': main,
            'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
    with open(f'{out}/coverage.html', 'w', encoding='utf8') as f:
        f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]] if x[1] == 'CONTENT' else html.escape(fill[x[1]]), template))

def missing(texts, places):
    """What the search box needs: the reason of each missing municipality, by id, each reason in one sentence, and the names of those that count when typed in part. more() has the others."""
    gone = {town_files.municipality_id(m['name']['en']): m for m in places if m['reason']}
    return {'names': {n: [m['name']['en'], m['name']['el']] for n, m in gone.items() if not m['exact']}, 'reason': {n: m['reason'] for n, m in gone.items()},
            'why': {r: [texts[f'coverage.{r}.short'][l] for l in ('en', 'el')] for r in REASONS}}

def more(data, texts, places):
    """The places that the search box says are not on the map, beside the municipalities of missing(): the main towns and islands of all, and the municipalities of EXACT.
    of      {id: [[name of the municipality in English, in Greek], [why, in English, in Greek], one of its towns that is on the map, or left out]}
    places  [English name, Greek name, id, 1 when its municipality has the same name and need not be said]
    called  {what a municipality is called in Greek, as Δήμος Πατρέων: its towns that are on the map, or its id when it is in missing()}. The others are in places"""
    with open(f'{data}/municipalities.json', encoding='utf8') as f: greece = json.load(f)
    towns, files = town_files.towns(data), town_files.files(data); by_name = {m['name']['en']: m for m in places}; own = {t: {plain(n) for n in (*texts[f'area.{t}'].values(), *files[t].get('also_called', ()))} for t in towns}; lines = {}
    for file in dict.fromkeys(t.get('file') for t in towns.values()):
        for x in again.read(f'{data}/{file or "segments"}.geojson')['features']: lines.setdefault(x['properties']['settlement'], []).append(LineString(x['geometry']['coordinates']))
    lat = lambda y: y * LAT_AS_LON; trees = {t: STRtree([LineString([(x, lat(y)) for x, y in l.coords]) for l in ls]) for t, ls in lines.items()}
    of, found, called = {}, [], {}; text = lambda key, **v: [put(texts[key][l], l, {k: x[l] for k, x in v.items()}) for l in ('en', 'el')]
    for n, m in greece['municipalities'].items():
        listed = by_name.get(m.get('inventory')); mapped = listed['towns'] if listed else [n] if n in towns else []
        name = {l: ' / '.join(texts[f'area.{t}'][l] for t in mapped) for l in ('en', 'el')}
        of[n] = [[m['en'], m['el']], text('coverage.part.short', towns=name) if mapped else text(f'coverage.{listed["reason"]}.short'), *mapped[:1]]
        if mapped or not listed['exact']: called[m['el']] = mapped or n
        else: found.append([m['en'].removeprefix('Municipality of '), m['el'], n, 1])
    for el, en, n, _, *at in greece['places']:
        mapped = of[n][2:]; m = greece['municipalities'][n]; listed = by_name.get(m.get('inventory'))
        if mapped:
            all_of = listed['towns'] if listed else mapped; spot = box(at[0], lat(at[1]), at[2], lat(at[3])) if len(at) == 4 else Point(at[0], lat(at[1])).buffer(NEAR / METRES)
            if any({plain(el), plain(en)} & own[t] or plain(el) in re.split('[- ]+', plain(texts[f'area.{t}']['el'])) and '-' in texts[f'area.{t}']['el'] or len(trees[t].query(spot, 'intersects')) for t in all_of): continue
        elif not listed['exact'] and el == listed['name']['el']: continue      # missing() has it
        found.append([en or latin(el), el, n, *([1] if words(en or latin(el)) == words(m['en'].removeprefix('Municipality of ')) else [])])
    used = {x[2] for x in found}
    found.sort(key=lambda x: x[1] == greece['municipalities'][x[2]]['el'])      # a town goes before its municipality, whose name would be shown in its place: Σκιάθος, and not Δήμος Σκιάθου
    return {'of': {n: v for n, v in of.items() if n in used}, 'places': found, 'called': called}

def content(texts, places, towns, official, lang, day):
    esc = html.escape
    def T(key, **v): return put(texts[f'coverage.{key}'][lang], lang, v)
    def find(m): return esc(' '.join([*m['name'].values(), official.get(m['name']['en'], ''), *(v for n in m['towns'] for v in towns[n]['name'].values())])) + (f'" data-unit="{esc(m["also"])}' if m['also'] else '')      # a visitor may type any of its names, or its regional unit
    link = lambda n: f'<a href="./#{n}">{esc(towns[n]["name"][lang])}</a>'
    today = '/'.join(reversed(day.split('-'))) if lang == 'el' else day
    here = sum(not m['reason'] for m in places)
    label = lambda m: m['name'][lang] if m['reason'] else towns[m['towns'][0]]['name'][lang]
    groups = {}
    for m in sorted(places, key=lambda m: plain(label(m))): groups.setdefault(group(m, towns), []).append(m)
    out = [f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p><h1>{esc(T("title"))}</h1><p>{esc(T("lead"))}</p>',
           f'<p>{esc(T("count", here=here, all=len(places), missing=len(places) - here, towns=sum(len(m["towns"]) for m in places)))}</p>',
           f'<label for="find-{lang}">{esc(T("find"))}</label><input id="find-{lang}" type="search" autocomplete="off" spellcheck="false"><p class="none" role="status" data-none="{esc(T("none"))}"></p>']
    def section(k, rows):
        head, title = f'<p>{esc(T(k + ".text"))}</p>', esc(T(k))
        whole = lambda body: f'<section data-group="{k}">' + fold(title, head + body, 3, f'<span class="n">{len(rows)}</span>') + '</section>'
        if k in REASONS: return whole('<ul>' + ''.join(f'<li data-find="{find(m)}" data-id="{town_files.municipality_id(m["name"]["en"])}">{esc(m["name"][lang])}</li>' for m in rows) + '</ul>')
        if k == 'planned': return whole('<ul>' + ''.join(f'<li data-find="{find(m)}">{", ".join(map(link, m["towns"]))}</li>' for m in rows) + '</ul>')
        return whole('<dl>' + ''.join(f'<div data-find="{find(m)}">' + ''.join(
            f'<dt>{link(n)}</dt><dd>{esc(towns[n]["coverage"][lang])} <span class="s">{esc(T("has"))} {esc(", ".join(T("has." + h) for h in towns[n]["has"]))}</span></dd>' for n in m['towns']) + '</div>' for m in rows) + '</dl>')
    for title, kinds in (('here', HAVE), ('missing', REASONS)):
        out.append(f'<div class="part"><h2>{esc(T(title))}</h2>' + ''.join(section(k, groups[k]) for k in kinds if k in groups) + '</div>')
    out.append(folds(fold(esc(T('about')), f'<p>{esc(T("scope", all=len(places)))}</p><p>{esc(T("change"))}</p><p class="s">{esc(T("built", day=today))}</p>')))
    return '\n'.join(out)
