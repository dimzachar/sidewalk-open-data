"""Write the page that compares the sidewalks around two homes, <out_dir>/homes.html, and what it reads, <out_dir>/homes/. scripts/build_site.py runs it after the open dataset.

The page itself does the comparing, in site/homes.js, so what a visitor types stays in the browser. A new town needs nothing here.

homes/<town>.json        the streets and their widths, from the open dataset, in the lines and words of that town's own terms:
    how         "survey", "drawing" for widths measured on a drawing, or null for a town where today's sidewalks are not measured
    limit       what the headline of the town calls narrow, in metres. reach says how it is worded: under, up_to or usually, as in site/features/around-here.js
    marks       whether the source says anywhere that a sidewalk is missing
    own         why the widths mean something else than elsewhere ("compare" in data/towns/<town>.json), in both languages, or null
    alike       whether the source was read only where both sides of a street are alike ("alike_only" in the map of the town's file). Then no share is given around a place
    widths      [figure, least, most] of each different width. rows point into it, and 0 is unknown
    names       street names. rows point into it, and 0 is a street without a name
    rows        [id, name, district or 0, metres, left, right, 1 for a pedestrian street or 2 for steps, line], and the line is in millionths of a degree: the first point, then each step. A 1 after it
                where the sidewalks were rebuilt after the recording (data/rebuilt/): the share around a place counts these widths, and nothing about the street itself does
    sources, credit, year
homes/<town>-near.json   what OpenStreetMap adds, apart from the widths because some towns do not allow them in one file:
    places      [0 for a school or 1 for a health service, name or null, longitude, latitude], as for the walks to school
    paths       footpaths: [id, "path", "steps" or "pedestrian", joins, line], and links: streets that only lead from one measured street to the next: [id, kind, joins, line]
    stairs      lines of steps that are neither a street nor a footpath of the routes
    looked      whether footpaths were looked up in this town. Elsewhere only streets that are steps are known
"""
import html, json, os, re
import again, build_health, build_town_pictures as B, build_to_school, build_walk, page_folds, regions, town_files
from address import SITE
from page_folds import fold, folds, tabs

EXAMPLE = ('athens', 'Παγκράτι', 'Κυψέλη')
FOOT = {None: 0, 'pedestrian street': 1, 'steps': 2}

def steps(line):
    whole = [[round(v * 1e6) for v in c] for c in line]
    return whole[0] + [b[k] - a[k] for a, b in zip(whole, whole[1:]) for k in (0, 1)]

def streets(town, t, rows, lines, districts, headline, about, sources):
    """The file of a town's streets. rows: its stretches in the open dataset, lines: their lines, headline: the English text of its figure."""
    names, widths, out = {None: 0}, {None: 0}, []
    def width(w): return 0 if not w else widths.setdefault(('none', 0, 0) if w['figure'] == 'none' else (w['figure'], w['min_m'], w['max_m']), len(widths))
    kinds, used = set(), set()
    for s, line in zip(rows, lines):
        pair = [None, None] if s['on_foot'] else B.sidewalks(s)
        for w in pair:
            if w: kinds.add(w['kind']); used.add(w['source'])
        out.append([s['id'], names.setdefault(s['street_name'], len(names)), int(districts.get(s['id'], 0)), round(s['length_m'], 1), *map(width, pair), FOOT[s['on_foot']], steps(line), *([1] if 'rebuilt_by' in s else [])])
    how = 'survey' if 'surveyed' in kinds else 'drawing' if kinds else None; upto = 'or less' in headline
    return {'how': how, 'limit': B.LIMITS.get(t['map'].get('walk_classes'), 1.5), 'reach': 'up_to' if upto else 'usually' if 'outline' in kinds else 'under',
            'marks': any(w and w[0] == 'none' for w in widths), 'own': t.get('compare', {}).get('why'), 'alike': t['map'].get('alike_only', False), 'year': t['map'].get('surveyed'),
            'widths': [w and list(w) for w in widths], 'names': list(names), 'rows': out,
            'sources': [{k: sources[u][k] for k in ('title', 'title_el', 'url')} for u in sorted(used)],
            'credit': {l: f"{about['credit'][l].rstrip('.')}.{' ' + about['licence'] + '.' if about['licence'] else ''}" for l in B.LANGS}}

def around(data, town, t, features):
    """The file of what OpenStreetMap adds."""
    def load(path):
        if not os.path.exists(path): return []
        with open(path, encoding='utf8') as f: return json.load(f)
    file = t['map'].get('file'); places = load(f'{data}/places/{file}.json' if file else f'{data}/places.json')
    if file: places = places['places'] if places else []
    found = [[kind, *p[:3]] for kind, name in enumerate(('school', 'health')) for p in build_to_school.schools(build_health.services([{'osm': None, **p} for p in places]), features, name)] if places else []
    own = lambda path: [x for x in (load(path) or {'features': []})['features'] if x['properties']['settlement'] == town]
    paths = own(f'{data}/footpaths/{town}.geojson' if file else f'{data}/footpaths.geojson'); links = own(f'{data}/links/{town}.geojson') if 'links' in t['map'] else []
    stairs = [] if file else [x['geometry'] for x in own(f'{data}/access.geojson') if x['properties']['kind'] == 'steps']
    flat = lambda g: g['coordinates'] if g['type'] == 'MultiLineString' else [g['coordinates']] if g['type'] == 'LineString' else [[g['coordinates']]]
    row = lambda x: [x['properties']['id'], x['properties']['kind'], x['properties'].get('joins') or 0, steps(x['geometry']['coordinates'])]
    return {'places': found, 'paths': [row(x) for x in paths], 'links': [row(x) for x in links], 'stairs': [steps(l) for g in stairs for l in flat(g)], 'looked': bool(paths)}

def example(out):
    """The end of the address of a comparison to look at first, or nothing when OpenStreetMap has other names by now."""
    with open(f'{out}/neighbourhoods.json', encoding='utf8') as f: file = json.load(f)
    at = {n[0]: f'{EXAMPLE[0]},n,{n[5]:.5f},{n[4]:.5f}' for n in file['named'] if file['places'][n[3]][0] == EXAMPLE[0]}
    return f'#a={at[EXAMPLE[1]]}&b={at[EXAMPLE[2]]}' if set(EXAMPLE[1:]) <= set(at) else ''

def content(texts, lang, shown):
    esc = html.escape; T = lambda key: esc(texts[f'homes.{key}'][lang])
    look = f'<p id="example-{lang}"><a href="{esc(shown)}">{T("example")}</a></p>' if shown else ''
    notes = ''.join(f'<li>{T("note." + k)}</li>' for k in ('circle', 'share', 'rebuilt', 'fair', 'clear', 'way', 'places', 'steps', 'private'))
    return (f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p>{tabs("homes", texts, lang)}<h1>{T("title")}</h1><p>{T("lead")}</p><div class="tool"></div>{look}<noscript><p>{T("script")}</p></noscript>'
            + folds(fold(T('how'), f'<ul>{notes}</ul>')))

def files(data, page, out):
    """Write homes/, and give what the page has to know about each town: its name, its districts, and the file with its street names where that is apart."""
    texts, towns = town_files.texts(data, page), town_files.files(data); os.makedirs(f'{out}/homes', exist_ok=True); known, loaded = {}, {}
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    for town, t in towns.items():
        file = t['map'].get('file') or 'segments'
        if file not in loaded:
            loaded = {file: again.read(f'{data}/{file}.geojson')['features']}
        features = [x for x in loaded[file] if x['properties']['settlement'] == town]; parts = t['map'].get('parts')
        rows = again.read(f'{out}/data/v1/towns/{town}.json')['stretches']
        # the streets of a town with districts meet where one has no drawn point, see build_walk.py
        line = dict(zip((x['properties']['id'] for x in features), build_walk.joined(features) if parts else (x['geometry']['coordinates'] for x in features)))
        districts = {x['properties']['id']: x['properties']['district'] for x in features} if parts else {}
        for name, x in ((town, streets(town, t, rows, [line[s['id']] for s in rows], districts, texts.get(f'headline.{town}', {'en': ''})['en'], index['towns'][town], index['sources'])),
                        (f'{town}-near', around(data, town, t, features))):
            with open(f'{out}/homes/{name}.json', 'w', encoding='utf8') as f: json.dump(x, f, ensure_ascii=False, separators=(',', ':'))
        known[town] = {'name': index['towns'][town]['name'], 'in': regions.of(data, town, t.get('municipality')), **({'parts': {p: texts[f'part.{town}.{p}'] for p in parts}} if parts else {}), **({'names': f"{t['map']['names']}.json"} if 'names' in t['map'] else {})}
    return texts, known

def build(data, page, out):
    """Write everything, and give what files() knows about each town, for build_duel.py."""
    texts, known = files(data, page, out); shown = example(out)
    with open(f'{page}/index.html', encoding='utf8') as f: colours = ';'.join(f'--{k}:{v}' for k, v in re.findall(r'--(w0|w1|w3|unknown|ped|land|sea|ink|soft|line|planned):(light-dark\([^)]*\))', f.read()))
    script = json.dumps({'towns': known, 'text': {k.removeprefix('homes.'): v for k, v in texts.items() if k.startswith('homes.')}}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, l, shown)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/homes.html', encoding='utf8') as f: template = page_folds.into(f.read())
    esc = html.escape
    fill = {'TITLE': esc(texts['homes.title']['en']), 'DESCRIPTION': esc(texts['homes.lead']['en']), 'SITE': SITE, 'CONTENT': main, 'KNOWN': script, 'COLOURS': colours,
            'OTHER_EN': esc(texts['language.other']['en']), 'OTHER_EL': esc(texts['language.other']['el'])}
    with open(f'{out}/homes.html', 'w', encoding='utf8') as f: f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]], template))
    return known
