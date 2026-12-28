"""Write the page that a parent opens for one school, <out_dir>/school.html, and what it knows of each town, <out_dir>/school/<town>.json. scripts/build_site.py runs it.
site/school.js draws the picture to share and writes the letter to the municipality, in the browser, so a new town needs nothing here.

What it counts, for every school of /schools and also for those that are not on that list:
- the streets within NEAR m of the school, in a straight line from the edge of its grounds, as "Fix first" takes a school to be near a street;
- of each street only the metres inside that distance. Pieces shorter than LEAST m are left out;
- a street has no good side where both its sidewalks are surely narrow or missing. What that means, and which towns take part, is as in build_stops.py. One unknown side,
  with no good one, makes the piece unknown, and unknown metres are said beside the others;
- each carriageway of a divided road counts half its metres, because both stand for the same two sidewalks;
- pedestrian streets are drawn and not counted, and steps are left out. Planned widths never count.

school/<town>.json   {name, limit, note, usable, drawn, credit, letter, sources, widths: [{en, el}], schools: [...]}, each school as
  note is what the letter must say about the source, and usable whether its widths are not those of the whole sidewalk
  name, at           its name or null, and its point as [lat, lon], which is what a link holds
  by                 the nearest street, only where the name does not say which school it is
  metres             [without a good side, of them without any sidewalk, with a good side, unknown]
  streets            [[name or null, metres, of them without any sidewalk, number in widths, the address of its worst piece on the map]], the most metres first, and all without a name as one row at the end
  sources            the numbers in sources of the widths that were used
  lines, ground      for the map: [state, x, y, x, y ...] in metres east and north of the school, and the outline of its grounds
"""
import html, json, os, re
from collections import Counter, defaultdict
from shapely.ops import nearest_points
import build_stops as B, build_worst, near_ramps, page_folds, town_files
from for_engines import NOINDEX
from page_folds import fold, folds

NEAR, LEAST = 150, 10
REACH = 100      # metres: a school further than this from every street of the town is not on the page, as for the walking routes
STATES = ('none', 'narrow', 'fine', 'unknown', 'foot')
LANGS = ('en', 'el')
SHARED = ('source', 'drawn', 'to', 'page', 'no_address', 'copy', 'mail', 'copied', 'by_hand', 'in_english', 'private', 'body_label')      # texts of "Write to the municipality"

def parts(shape): return [g for g in getattr(shape, 'geoms', [shape]) if g.geom_type == 'LineString' and g.length > 1]

def around(streets, ground):
    """The stretches near a school: (stretch, state, its two sides, the metres that count). Nearest first."""
    area, out = ground.buffer(NEAR), []
    for i in sorted(streets.tree.query(ground, 'dwithin', NEAR), key=lambda i: ground.distance(streets.lines[i])):
        s, line = streets.s[i], streets.lines[i]; metres = line.intersection(area).length
        if s['on_foot'] or metres < min(LEAST, line.length): continue
        at = nearest_points(line, ground)[0]; state, sides = streets.judge(i, at)
        if any(streets.side(i, side, at)[0] != i for side in B.OTHER): metres /= 2
        out.append((s, {'listed': 'none' if all(v == 'none' for _, v, _ in sides) else 'narrow'}.get(state, state), sides, metres))
    return out

def drawing(streets, ground, at):
    """The map of what is counted, in metres from the point of the school."""
    x0, y0 = at; frame = ground.buffer(NEAR); lines = []
    for i in streets.tree.query(frame, 'intersects'):
        s = streets.s[i]
        if s['on_foot'] == 'steps': continue
        if s['on_foot']: state = 'foot'
        else:
            state, sides = streets.judge(i, nearest_points(streets.lines[i], ground)[0])
            if state == 'listed': state = 'none' if all(v == 'none' for _, v, _ in sides) else 'narrow'
        for g in parts(streets.lines[i].intersection(frame)): lines.append([STATES.index(state), *(round(v) for x, y in g.simplify(1).coords for v in (x - x0, y - y0))])
    outline = [round(v) for x, y in ground.exterior.simplify(1).coords for v in (x - x0, y - y0)] if ground.geom_type == 'Polygon' else []
    return sorted(lines), outline

def town_schools(stretches, places):
    limit = B.limit_of(stretches); streets = B.Streets(stretches, limit); found = []
    for school, ground in near_ramps.sites(places, 'school'):
        near = around(streets, ground)
        if not near or not len(streets.tree.query(ground, 'dwithin', REACH)): continue      # in the next town
        total = lambda *states: sum(m for _, state, _, m in near if state in states); by = defaultdict(list)
        for x in near:
            if x[1] in ('none', 'narrow'): by[x[0]['street_name']].append(x)
        rows = [{'name': name, 'bad': sum(m for *_, m in on), 'none': sum(m for _, state, _, m in on if state == 'none'), 'widths': build_worst.said([[w for _, _, w in sides] for _, _, sides, _ in on]),
                 'worst': max(on, key=lambda x: (x[1] == 'none', x[3]))[0]} for name, on in by.items()]
        lines, outline = drawing(streets, ground, B.to_m(*school['xy']))
        found.append({'name': school['name'], 'xy': school['xy'], 'metres': [total('none', 'narrow'), total('none'), total('fine'), total('unknown')], 'lines': lines, 'ground': outline, 'by': next((s['street_name'] for s, *_ in near if s['street_name']), None),
                      'streets': sorted(rows, key=lambda r: (not r['name'], -round(r['bad']), r['name'])), 'used': {(w['source'], (w.get('date') or '')[:4]) for _, _, sides, _ in near for _, _, w in sides if w}})
    return {'limit': limit, 'schools': sorted(found, key=lambda x: (x['name'] or '~', x['xy']))}

def content(texts, lang):
    esc = html.escape; T = lambda key: esc(texts[f'school.{key}'][lang].replace('{near}', str(NEAR)))
    return (f'<p><a href="./schools">{T("back")}</a></p><h1>{T("title")}</h1><p class="intro">{T("lead")}</p><div class="tool"></div><noscript><p>{T("script")}</p></noscript>'
            + folds(fold(T('how'), '<ul>' + ''.join(f'<li>{T("note." + k)}</li>' for k in ('count', 'unknown', 'clear', 'osm', 'who')) + '</ul>')))

def build(data, page, out, preview):
    """Gives the schools that have a picture and a letter, as (town, lat, lon). preview: the function of build_site.py that writes what apps read."""
    texts = town_files.texts(data, page); towns, _, _, _ = B.load(data, out, 'school', town_schools); letters = town_files.letters(data); os.makedirs(f'{out}/school', exist_ok=True); names, there = {}, {}
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    for town, t in towns.items():
        if not t['schools']: continue
        names[town] = t['name']; says = {l: build_worst.Words(texts, l, t['limit'], False) for l in LANGS}; widths, about = {}, index['towns'][town]
        used = sorted(set().union(*(x['used'] for x in t['schools']))); numbers = {s: i for i, s in enumerate(used)}; year = t['year'][:4] if (t['year'] or '')[:4].isdigit() else ''
        def width(row): return widths.setdefault(tuple(says[l].widths(row) for l in LANGS), len(widths))
        twice = Counter(x['name'] for x in t['schools'])
        schools = [{'name': x['name'], **({'by': x['by']} if x['by'] and (not x['name'] or twice[x['name']] > 1) else {}), 'at': [round(v, 5) for v in reversed(x['xy'])], 'metres': [round(m) for m in x['metres']],
                    'streets': [[r['name'], round(r['bad']), round(r['none']), width(r), B.address(town, t, r['worst']).removeprefix('./#')] for r in x['streets']],
                    'sources': sorted(numbers[s] for s in x['used']), 'lines': x['lines'], 'ground': x['ground']} for x in t['schools']]
        there[town] = [x for x in schools if x['streets']]
        # what sets a source apart is the first sentence of "why" in the file of its town
        note = {l: texts['school.no_none'][l] for l in LANGS} if not t['says_none'] else {l: t['why'][l].split('. ')[0] + '.' for l in LANGS} if t['why'] else None
        with open(f'{out}/school/{town}.json', 'w', encoding='utf8') as f:
            json.dump({'name': t['name'], 'limit': t['limit'], 'note': note, 'usable': bool(t['why'] and t['says_none']), 'drawn': t['drawn'], 'letter': letters.get(town, {}),
                       'credit': {l: f"{about['credit'][l].rstrip('.')}.{' ' + about['licence'] + '.' if about['licence'] else ''}" for l in LANGS},
                       'sources': [{'en': index['sources'][s]['title'], 'el': index['sources'][s]['title_el'], 'url': index['sources'][s]['url'], 'year': day or year} for s, day in used],
                       'widths': [dict(zip(LANGS, w)) for w in widths], 'schools': schools}, f, ensure_ascii=False, separators=(',', ':'))
    words = {k.removeprefix('school.'): v for k, v in texts.items() if k.startswith('school.') and not k.startswith('school.note.')} | {k: texts[f'ask-town.{k}'] for k in SHARED}
    words |= {'unnamed': texts['schools.unnamed'], 'undated': texts['stops.undated'], 'send': texts['sharing.send'], 'save': texts['sharing.save'], 'failed': texts['sharing.failed'], 'not_sent': texts['sharing.not_sent']}
    known = json.dumps({'near': NEAR, 'towns': names, 'text': words}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    with open(f'{page}/index.html', encoding='utf8') as f: colours = ';'.join(f'--{k}:{v}' for k, v in re.findall(r'--(\w+):(light-dark\([^)]*\))', f.read()))
    with open(f'{page}/school.html', encoding='utf8') as f: template = page_folds.into(f.read())
    esc = html.escape; title, lead = (texts[f'school.{k}']['el'].replace('{near}', str(NEAR)) for k in ('title', 'lead'))
    # no Greek edition and no search engine: without a school the page has nothing to say
    fill = {'TITLE': esc(title), 'DESCRIPTION': esc(lead), 'PREVIEW': preview(title, lead).strip() + NOINDEX, 'COLOURS': colours, 'KNOWN': known, 'CONTENT': ''.join(f'<main lang="{l}"{"" if l == "el" else " hidden"}>{content(texts, l)}</main>\n' for l in ('el', 'en')),
            'OTHER_EN': esc(texts['language.other']['en']), 'OTHER_EL': esc(texts['language.other']['el'])}
    with open(f'{out}/school.html', 'w', encoding='utf8') as f: f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]], template))
    return {(town, *x['at']) for town in names for x in there[town]}
