"""Write the page that a parent opens for one school, <out_dir>/school.html, and what it knows of each town, <out_dir>/school/<town>.json. scripts/build_site.py runs it.
build_hospital.py makes the page of one hospital or health centre with the same rules, and build_stop.py that of a bus stop: a Kind says what differs. Their folders and addresses start with /hospital and /stop instead of /school.
site/school.js draws the picture to share and writes the letter to the municipality, in the browser, so a new town needs nothing here.

What it counts, for every school of /schools and also for those that are not on that list:
- the streets within NEAR m of the school, in a straight line from the edge of its grounds, as "Fix first" takes a school to be near a street;
- of each street only the metres inside that distance. Pieces shorter than LEAST m are left out;
- a street has no good side where both its sidewalks are surely narrow or missing. What that means, and which towns take part, is as in build_stops.py. One unknown side,
  with no good one, makes the piece unknown, and unknown metres are said beside the others;
- each carriageway of a divided road counts half its metres, because both stand for the same two sidewalks;
- pedestrian streets are drawn and not counted, and steps are left out. Planned widths never count.

school/<town>.json   {name, limit, note, usable, drawn, credit, letter, marks, sources, widths: [{en, el}], places: [...]}, each school as
  note is what the letter must say about the source, since what was built after the survey, with widths that nobody published (the letter and the sources say it, the picture has no room), and usable whether its widths are not those of the whole sidewalk
  marks is {source, year, kinds: {name: {en, el}}}, only where the survey says what hinders a wheelchair (in_the_way.py)
  finding is {en, el, url}, what the municipality's own plan says of its sidewalks, only in such a town (town_files.py)
  spots is {source, kinds: {name: {en, el}}}, only where the source marks exact places
  parked is {en, el}, the source of the vehicles counted on sidewalks, only in such a town
  ramps is {year} where the source records the ramps of crossings, and {source} where it rates ramps, only in such a town
  guide is {source, year}, only where the survey looked for the guide path for blind people, and state is [{en, el}], the name of each of CONDITIONS, only where the source rates the sidewalks
  name, at           its name or null, and its point as [lat, lon], which is what a link holds
  was                other points of the same school, only where OpenStreetMap has it in several pieces: links to them were sent before the pieces were joined, and open this school
  next               {en, el}, the municipality of a school that stands in the one next door (data/places_next_town.json). Only the streets on the town's own side count there, and the page says so
  by                 the nearest street, only where the name does not say which school it is
  stop               only of a bus stop: [name of its street or null, number in widths of what both sides are there]
  metres             [without a good side, of them without any sidewalk, with a good side, unknown]
  streets            [[name or null, metres, of them without any sidewalk, number in widths, the address of its worst piece on the map, and where something in a wheelchair's way is
                     marked: the metres of its marked sides of blocks, each side by itself and whole, and what is marked there]], the most metres first, and all without a name as one row at the end
  spots              only with the spots of the town: [[number in streets, metres from the school to the nearest and to the furthest mark on that street, [[kind, how many, or how many
                     metres of sidewalk]]]], within NEAR m in a straight line. Apart from streets, because a page that is open while a new version goes online reads those
  same               1 where the sentence on what was built since the plan (since of the town) is about other towns of the municipality
  guide, state       what the letter about a street says of the guide path for blind people and of the condition of the sidewalks (in_the_way.py), for the streets of the list that have
                     something to report: [[number in streets, metres without the path, with it on a part of the side, along the whole side]] and [[number in streets, metres of each of
                     CONDITIONS]]. They count every block of such a street near the school, also one with a good side, because a missing path is said only on a wide sidewalk. Each side
                     by itself and whole. Of streets without a name only the blocks that the list counts, because the others can be of any street
  loose              where that survey marks things that can be moved on a wide sidewalk of any street near the school: [[name or null, metres, kinds]], the most metres first. Each side by itself
                     and whole. These streets need not be in the list, because a wide sidewalk is no reason to be there, and clearing it is the quickest thing to do
  parked             where the source counted vehicles that stood illegally on the sidewalk (Chania): [[name or null, vehicles]] of any street near the school, the most first. A count is of the whole side of a block. As
                     with loose, these streets need not be in the list
  poor               where the survey that marks what is in the way also rates the condition of the sidewalks (Athens): [[number in streets, metres rated poor, all with a rating]], of the same
                     sides of blocks as the marks in streets, which then leave out serious damage on a poor side, because the rating is about that
  slopes             what the source records of the ramps where one crosses the streets of the list, within NEAR m, only where there is something to report on one of them: [[number in streets,
                     places to cross without a ramp at either end, with one at one end only, all with a ramp record, ramps in poor condition, all ramps, and both again without those that a
                     street before it has, because a ramp at a corner belongs to two]] or, where the source rates ramps, [[number in streets, not adequate, all]]
  sources            the numbers in sources of the widths that were used
  lines, ground      for the map: [state, x, y, x, y ...] in metres east and north of the school, and the outline of its grounds

Every school with something to send also has an address of its own, which people send to each other:
school/<town>/<lat>-<lon>.html            a small page as /<town>/<neighbourhood> is: apps read its preview, and a browser goes on to /school. A file, so it never starts the Worker
pictures/school/<town>/<lat>-<lon>.png    its preview, 1200 x 630, in Greek as those of the towns are
el/school/<town>/<lat>-<lon>.html         the page of the school in Greek, with its text in the file, for search engines. Only where there is enough to say, see own_pages()
When a school moves in OpenStreetMap its address changes. The page /404 then leads an old address on to /school, which looks for the school near that point.
"""
import functools, hashlib, html, json, math, multiprocessing, os, re
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from PIL import Image, ImageDraw
from shapely import make_valid
from shapely.geometry import Point, Polygon
from shapely.ops import nearest_points
import build_stops as B, build_town_pictures as P, build_worst, in_the_way, kept_pictures, nameless, near_ramps, page_folds, town_files
from address import SITE
from for_engines import NOINDEX, head
from page_folds import fold, folds
from figures import put

NEAR, LEAST = 150, 10
EDGE = 20      # metres: how far outside a block may begin that has a crossing inside. The crossing itself is measured
STREETS, METRES = 3, 100      # what a school needs for a page that search engines may show: so many streets with a name, and so many metres without a good side
REACH = 100      # metres: a school further than this from every street of the town is not on the page, as for the walking routes
STATES = ('none', 'narrow', 'fine', 'unknown', 'foot')
LANGS = ('en', 'el')
SHARED = ('source', 'drawn', 'to', 'page', 'no_address', 'copy', 'mail', 'copied', 'by_hand', 'in_english', 'private', 'body_label', 'guide_none', 'guide_part', 'guide_whole',
          'again', 'again_when', 'again_label', 'again_copy', 'again_mail', 'again_subject', 'again_about', 'again_law', 'again_ask', 'again_next', 'again_council')      # texts of "Write to the municipality"

@dataclass(frozen=True)
class Kind:
    """What the page is about."""
    name: str       # of the page and its folders. Its texts start with it, and those it has not are the ones of the school
    places: str     # the kind in data/places/
    whole: str      # the page that lists the worst of them
    those: Callable = lambda stretches, places: places      # which of the places count. A bus stop comes with "stop", its street and what its two sides are

SCHOOL = Kind('school', 'school', 'schools')

def words(texts, kind):
    """The texts of the page of this kind, by their name without its start."""
    of = lambda name: {k.removeprefix(f'{name}.'): v for k, v in texts.items() if k.startswith(f'{name}.')}
    return of('school') | of(kind.name)

def committees(texts, kind):
    """The advisory committees that every municipality must have (law 5314/2026, article 153; docs/committees.md), as the page of this kind names them: in the letter, and for a school also in a fold under it."""
    if kind.name != 'school': return {'committee': texts['committee.ask_rights']}
    return {'committee': texts['committee.ask_both'], 'who_else': texts['committee.title'], 'who_schools': texts['committee.schools'], 'who_rights': texts['committee.rights']}

def parts(shape): return [g for g in getattr(shape, 'geoms', [shape]) if g.geom_type == 'LineString' and g.length > 1]

def around(streets, ground):
    """The stretches near a school: (stretch, state, its two sides, the metres that count, which stretch and side each of the two is). Nearest first."""
    area, out = ground.buffer(NEAR), []
    for i in sorted(streets.tree.query(ground, 'dwithin', NEAR), key=lambda i: ground.distance(streets.lines[i])):
        s, line = streets.s[i], streets.lines[i]; metres = line.intersection(area).length
        if s['on_foot'] or metres < min(LEAST, line.length): continue
        at = nearest_points(line, ground)[0]; state, sides = streets.judge(i, at)
        edges = [streets.side(i, side, at) for side in B.OTHER]
        if any(j != i for j, _ in edges): metres /= 2
        out.append((s, {'listed': 'none' if all(v == 'none' for _, v, _ in sides) else 'narrow'}.get(state, state), sides, metres, [(streets.s[j]['id'], side) for j, side in edges]))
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
    outline = [round(v) for x, y in near_ramps.ring(ground, 1) for v in (x - x0, y - y0)]
    return sorted(lines), outline

def town_schools(stretches, places, kind=SCHOOL):
    limit = B.limit_of(stretches); streets = B.Streets(stretches, limit); found = []
    those = kind.those(stretches, places); stop = {tuple(p['xy']): p['stop'] for p in those if 'stop' in p}
    for school, ground in near_ramps.sites(those, kind.places):
        near = around(streets, ground)
        if not near or not len(streets.tree.query(ground, 'dwithin', REACH)): continue      # in the next town
        total = lambda *states: sum(m for _, state, _, m, _ in near if state in states); by = defaultdict(list)
        for x in near:
            if x[1] in ('none', 'narrow'): by[nameless.key(x[0])].append(x)
        reach = defaultdict(set)      # the blocks whose crossings can lie inside, also those with less than LEAST m there or that only begin at its edge
        for i in streets.tree.query(ground, 'dwithin', NEAR + EDGE):
            if not streets.s[i]['on_foot']: reach[nameless.key(streets.s[i])].add(streets.s[i]['id'])
        called = nameless.apart([x[0] for x in near])
        rows = [{'name': called[name], 'key': name or '', 'bad': sum(x[3] for x in on), 'none': sum(x[3] for x in on if x[1] == 'none'), 'widths': build_worst.said([[w for _, _, w in x[2]] for x in on]),
                 'worst': max(on, key=lambda x: (x[1] == 'none', x[3]))[0], 'edges': [e for x in on for e in x[4]], 'all': [e for x in (near if name else on) if nameless.key(x[0]) == name for e in x[4]], 'own': sorted(reach[name]) if name else [x[0]['id'] for x in on]} for name, on in by.items()]
        sides = defaultdict(list)
        for x in near: sides[nameless.key(x[0])] += x[4]
        lines, outline = drawing(streets, ground, B.to_m(*school['xy']))
        found.append({'name': school['name'], 'osm': school['osm'], 'xy': school['xy'], 'was': school.get('was', []), 'stop': stop.get(tuple(school['xy'])), 'metres': [total('none', 'narrow'), total('none'), total('fine'), total('unknown')], 'lines': lines, 'ground': outline, 'near': sides, 'called': called, 'by': next((n for n in [stop[tuple(school['xy'])]['name']] if isinstance(n, str)), None) if stop else next((s['street_name'] for s, *_ in near if s['street_name']), None),
                      'streets': sorted(rows, key=lambda r: (not isinstance(r['name'], str), -round(r['bad']), r['key'])), 'used': {(w['source'], (w.get('date') or '')[:4]) for x in near for _, _, w in x[2] if w}})
    return {'limit': limit, 'places': sorted(found, key=lambda x: (x['name'] or '~', x['xy']))}

# ---- the preview of a link
COLOUR = {'none': 'w0', 'narrow': 'w1', 'fine': 'w3', 'unknown': 'unknown', 'foot': 'ped'}
WIDE, HIGH, FOOT, SIDE, DISC, FINE = 1200, 630, 92, 40, 508, 2      # pixels: the picture, the strip below, the margin, the map, and how many times larger the map is drawn

@functools.cache
def own():
    """This file, because kept_pictures.py only knows some of those that draw."""
    with open(__file__, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

def chart(lines, ground, C):
    """The same map as on the picture of site/school.js."""
    size = DISC * FINE; image = Image.new('RGB', (size, size), C['sea']); d = ImageDraw.Draw(image); at = list(zip(ground[::2], ground[1::2])) or [(0, 0)]; xs, ys = zip(*at)
    m = size / (max(max(xs) - min(xs), max(ys) - min(ys)) + 2 * NEAR); x0, y0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2; place = lambda p: (size / 2 + (p[0] - x0) * m, size / 2 - (p[1] - y0) * m)
    area = (make_valid(Polygon(at)) if len(at) > 2 else Point(at[0])).buffer(NEAR); d.polygon([place(p) for p in area.exterior.coords], C['land'])
    for state in ('foot', 'unknown', 'fine', 'narrow', 'none'):
        for k, *v in lines:
            if STATES[k] != state: continue
            thick = (10 if state in ('narrow', 'none') else 6) * FINE; points = [place(p) for p in zip(v[::2], v[1::2])]; d.line(points, C[COLOUR[state]], thick, 'curve')
            for x, y in (points[0], points[-1]): d.ellipse((x - thick / 2, y - thick / 2, x + thick / 2, y + thick / 2), C[COLOUR[state]])
    if len(at) > 2: d.polygon([place(p) for p in at], C['ink'])
    else: x, y = place(at[0]); r = 13 * FINE; d.ellipse((x - r, y - r, x + r, y + r), C['ink'])
    return image.resize((DISC, DISC), Image.LANCZOS)

def cut(text, size, width, most):
    """A text that fits on so many lines at this size. What is cut off is marked: several schools in the same grounds have a very long name together."""
    fits = lambda t: len(lines := P.fold(t, P.font(800, size), width)) <= most and all(P.font(800, size).getlength(l) <= width for l in lines)
    if fits(text): return text
    words = text.split(' ')
    while len(words) > 1 and not fits(' '.join(words).rstrip(',') + '…'): words.pop()
    return ' '.join(words).rstrip(',') + '…'

def picture(x, lines, ground, C, host):
    image = Image.new('RGB', (WIDE, HIGH), C['sea']); d = ImageDraw.Draw(image); ink = C['ink']; low = HIGH - FOOT; width = WIDE - DISC - 20 - SIDE - 24
    image.paste(chart(lines, ground, C), (WIDE - DISC - 20, (low - DISC) // 2))
    y = P.write(d, cut(x['name'], 30, width, 2), SIDE, 20, 800, (46, 30), width, 2, ink, 1.08); y = P.write(d, x['in'], SIDE, y + 2, 600, (25, 18), width, 1, ink)
    keys = [k for k in STATES[:4] if any(STATES[l[0]] == k for l in lines)]; f = P.font(600, 18); end = low - 12 - 25 * len(keys)
    for i, k in enumerate(keys): d.rectangle((SIDE, end + 25 * i + 8, SIDE + 28, end + 25 * i + 16), C[COLOUR[k]]); d.text((SIDE + 38, end + 25 * i + 12), x['keys'][k], ink, f, anchor='lm')
    big = P.font(800, 112); say = P.fold(x['say'], P.font(800, 28), width); more = P.fold(x['none'], P.font(600, 23), width) if x['none'] else []; high = 102 + len(say) * 33 + len(more) * 28; y += max(8, (end - y - high) / 2)
    box = big.getbbox(x['big'], anchor='lt'); d.text((SIDE - box[0], y), x['big'], C['w0'], big, anchor='lt'); y += 108
    for l in say: d.text((SIDE, y + 16), l, ink, P.font(800, 28), anchor='lm'); y += 33
    for l in more: d.text((SIDE, y + 14), l, ink, P.font(600, 23), anchor='lm'); y += 28
    d.rectangle((0, low, WIDE, HIGH), C['land']); d.line((0, low, WIDE, low), ink, 2); f = P.font(800, 25); d.text((WIDE - SIDE, (low + HIGH) / 2), host, ink, f, anchor='rm')
    P.write(d, x['note'], SIDE, low + 8, 600, (16, 11), WIDE - 3 * SIDE - f.getlength(host), 4, ink, 1.2)
    return build_worst.few(image, C)

def one_page(job):
    """The picture of one school, and the version of it that its address holds."""
    file, x, lines, ground, C, host = job
    try: kept_pictures.save(file, lambda: picture(x, lines, ground, C, host), 'school', x, lines, ground, C, host, own())
    except SystemExit as e: raise RuntimeError(e) from None      # else the pool waits for ever for a picture that has no room for its text
    with open(file, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()[:8]

def in_greek(name):
    """A street as the data of a place gives it: its name, or where one without a name is (nameless.py)."""
    return name['el'] if isinstance(name, dict) else name

def at_stop(T, s, t):
    """What a bus stop itself has, as site/school.js says it."""
    street, i = s['stop']; return T('at_stop', street=in_greek(street) or T('no_name'), widths=t['widths'][i]['el']).rstrip('.') + '.'

def addresses(out, texts, towns, C, preview, kind):
    """The small page and the picture of every school with something to send. towns: {town: what its file says}"""
    host = SITE.split('://')[1]; own_words = words(texts, kind); jobs, pages = [], []
    for town, t in towns.items():
        T = lambda key, **v: put(own_words[key]['el'], 'el', {'near': NEAR, 'w': build_worst.number('el', t['limit']), **v}); place = t['name']['el']
        os.makedirs(f'{out}/{kind.name}/{town}', exist_ok=True); os.makedirs(f'{out}/pictures/{kind.name}/{town}', exist_ok=True)
        for s in t['places']:
            if not s['streets']: continue
            bad, none, _, unknown = s['metres']; name = s['name'] or texts[f'{kind.whole}.unnamed']['el']; name = T('near_street', school=name, street=s['by']) if not s['name'] and 'by' in s else name
            where = s['next']['el'] if 'next' in s else place
            note = [T('picture_next', town=place) if 'next' in s else T('picture_note'), not t['usable'] and T('whole'), unknown and T('picture_more', unknown=unknown), t['drawn'] and texts['ask-town.drawn']['el'], t['note'] and t['note']['el'], t['credit']['el'], T('osm')]
            x = {'name': name, 'in': where if 'next' in s else f"{T('school')}, {place}" if 'stop' in s else f"{place}. {T('around')}", 'big': T('m', n=bad), 'say': T('say'), 'none': ' '.join([*([T('all_none') if none == bad else T('say_none', none=none)] if none else []), *([at_stop(T, s, t)] if 'stop' in s else [])]), 'keys': {k: T(f'key.{k}') for k in STATES[:4]}, 'note': ' '.join(n.rstrip('.') + '.' for n in note if n)}
            path = f"{kind.name}/{town}/{'-'.join(map(str, s['at']))}"; jobs.append((f'{out}/pictures/{path}.png', x, s['lines'], s['ground'], C, host)); pages.append((path, f"{T('school') + ' ' if 'stop' in s and s['name'] else ''}{name}, {where}", f"{x['big']} {x['say']} {x['none']}".strip(), f"/{kind.name}#{town}/{s['at'][0]},{s['at'][1]}", [f"{kind.name}/{town}/{'-'.join(map(str, p))}" for p in s.get('was', [])]))
    with multiprocessing.get_context('fork').Pool() as pool: versions = pool.map(one_page, jobs, 8)
    esc = html.escape
    for (path, title, say, to, was), v in zip(pages, versions):
        page = f'''<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>
{NOINDEX}<meta name="description" content="{esc(say)}">
{preview(title, say, {'file': f'pictures/{path}.png?v={v}', 'alt': f'{title}. {say}'})}<script>location.replace('{to}')</script></head><body><p><a href="{to}">{esc(title)}</a></p></body></html>
'''
        for file in (path, *was):
            with open(f'{out}/{file}.html', 'w', encoding='utf8') as f: f.write(page)

def built_since(file, xy):
    """Whether since.<town> is about this point (lon, lat): where the towns of a municipality lie far apart, only in those that say "built". nearest() in site/summary.js does the same."""
    apart = file['map'].get('apart')
    return not apart or min(apart, key=lambda v: math.hypot((v['at'][1] - xy[0]) * math.cos(math.radians(xy[1])), v['at'][0] - xy[1])).get('built', False)

# ---- the page that search engines show
def own_pages(places):
    """The schools of a town with enough to say for a page of their own in search results. A name that people search for, and several streets: hundreds of pages with one line each would help nobody.
    OpenStreetMap has some schools twice, and a few share a point: of those with one name and one street nearby, or with one point, only the first has a page.
    places: what the file of the town says. All others keep their link, their picture and their letter."""
    out, seen = [], set()
    for s in places:
        keys = {(s['name'], s.get('by')), tuple(s['at'])}
        if not s['name'] or s['metres'][0] < METRES or sum(isinstance(r[0], str) for r in s['streets']) < STREETS or keys & seen: continue
        seen |= keys; out.append(s)
    return out

def found_pages(out, texts, towns, template, kind):
    """/el/<kind>/<town>/<lat>-<lon>. template: the finished page of this kind. site/school.js puts the same words in the same place, with the picture and the letter."""
    esc = html.escape; own_words = words(texts, kind); say = lambda key: own_words[key]['el']; about_all = texts[f'{kind.whole}.title']['el']
    head_, tail = re.split('<main.*</main>\n', template, maxsplit=1, flags=re.S); start = re.search('<main lang="el">.*?</main>\n', template, re.S)[0]
    for town, t in towns.items():
        T = lambda key, **v: put(own_words[key]['el'], 'el', {'near': NEAR, 'w': build_worst.number('el', t['limit']), **v}); width = lambda i: t['widths'][i]['el']
        os.makedirs(f'{out}/el/{kind.name}/{town}', exist_ok=True)
        for s in own_pages(t['places']):
            bad, none, fine, unknown = s['metres']; path = f"{kind.name}/{town}/{'-'.join(map(str, s['at']))}"; place = s.get('next', t['name'])['el']
            title = T('page_title', school=T('near_street', school=s['name'], street=s['by']) if 'by' in s else s['name'], town=place); first = T('say').rstrip('.'); named = [r[0] for r in s['streets'] if isinstance(r[0], str)]
            about = f"{T('m', n=bad)} {first}: {', '.join(named[:3])}{' κ.ά.' if len(named) > 3 else '.'} {T('page_about', school=s['name'])}"; missing = (T('all_none') if none == bad else T('say_none', none=none)) if none else ''
            where = f"{place}{'. ' + T('next', town=t['name']['el']) if 'next' in s else ''}{'. ' + at_stop(T, s, t) if 'stop' in s else ''}"
            rest = T('rest' if fine and unknown else 'rest_fine' if fine else 'rest_unknown', fine=fine, unknown=unknown) if fine or unknown else ''
            rest = f'<p class="s">{esc(rest)}</p>' if rest else ''
            rows = ''.join(f'<li><a href="/el#{esc(at)}">{esc(in_greek(name) or T("street"))}</a><br>{esc(T("row", n=m, widths=width(i)))}</li>' for name, m, _, i, at, *_ in s['streets'])
            source = ''.join(f'<li><a href="{esc(x["url"])}">{esc(x["el"])} ({x["year"] or texts["stops.undated"]["el"]})</a></li>' for x in (t['sources'][i] for i in s['sources']))
            terms = ' '.join(x for x in (t['drawn'] and texts['ask-town.drawn']['el'], t['note'] and t['note']['el'], 'since' in t and 'same' not in s and t['since']['el'], t['credit']['el'], T('osm')) if x)
            found = (f'<div class="found"><p>{esc(where)}</p><p class="big">{esc(T("m", n=bad))}</p><p>{esc(" ".join(x for x in (T("say"), missing) if x))}</p>{rest}'
                     + folds(fold(esc(T('streets')), f'<ul class="rows">{rows}</ul>'), fold(esc(T('sources')), f'<ul>{source}</ul><p class="s">{esc(terms)}</p>')) + '</div>')
            page = head_ + re.sub('<noscript>.*?</noscript>', '', start) + tail
            for a, b in ((f'<h1>{esc(say("title"))}</h1><p class="intro">', f'<h1 data-first="{esc(say("title"))}">{esc(s["name"])}</h1><p class="intro" hidden>'), ('<div class="tool"></div>', f'<div class="tool">{found}</div>')):
                assert page.count(a) == 1, (path, a); page = page.replace(a, b)
            page = re.sub('<title>.*?</title><meta name="description" content="[^"]*">', lambda m: f'<title>{esc(title)}</title><meta name="description" content="{esc(about)}">', page, count=1, flags=re.S)
            with open(f'{out}/{path}.html', encoding='utf8') as f: shown = re.search('<meta property="og:title".*?summary_large_image">', f.read(), re.S)[0]      # apps show the same for both addresses
            page, n = re.subn('<meta property="og:title".*?summary_large_image">\\s*' + re.escape(NOINDEX), lambda m: shown + head(f'el/{path}'), page, flags=re.S); assert n == 1, path
            page, n = re.subn('(<script type="application/json" id="known")>.*?</script>', lambda m: f'{m[1]} data-from="/{kind.name}/texts/known.json"></script>', page, flags=re.S); assert n == 1, path
            with open(f'{out}/el/{path}.html', 'w', encoding='utf8') as f: f.write(page)      # for_engines.py finishes it with the other Greek pages

# ---- the page
def content(texts, lang, kind=SCHOOL):
    esc = html.escape; own_words = words(texts, kind); T = lambda key: esc(own_words[key][lang].replace('{near}', str(NEAR)))
    return (f'<p><a href="/{kind.whole}">{T("back")}</a></p><h1>{T("title")}</h1><p class="intro">{T("lead")}</p><div class="tool"></div><noscript><p>{T("script")}</p></noscript>'
            + folds(fold(T('how'), '<ul>' + ''.join(f'<li>{T("note." + k)}</li>' for k in ('count', 'unknown', 'clear', 'osm', 'who')) + '</ul>')))

def build(data, page, out, preview, kind=SCHOOL):
    """Gives the schools that have a picture and a letter, as (town, lat, lon). preview: the function of build_site.py that writes what apps read."""
    texts = town_files.texts(data, page); towns, _, _, _ = B.load(data, out, kind.places, functools.partial(town_schools, kind=kind)); letters = town_files.letters(data); files = town_files.files(data); os.makedirs(f'{out}/{kind.name}', exist_ok=True); names, told = {}, {}
    with open(f'{data}/places_next_town.json', encoding='utf8') as f: border = json.load(f)['towns']
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    for town, t in towns.items():
        if not t['places']: continue
        names[town] = t['name']; says = {l: build_worst.Words(texts, l, t['limit'], False) for l in LANGS}; widths, about = {}, index['towns'][town]; rated = in_the_way.rated(data, files[town]); marks = in_the_way.told(in_the_way.marks(data, files[town]), rated); spots = in_the_way.spots(data, files[town]); guides = in_the_way.guides(data, page, files[town]); state = in_the_way.conditions(data, files[town]); ramps = in_the_way.ramps(data, files[town]); loose = in_the_way.loose(data, files[town]); parked = in_the_way.parked(data, files[town])
        by_rating, by_crossing = (f'ramps.{k}.{town}' in texts for k in ('source', 'crossings'))
        used = sorted(set().union(*(x['used'] for x in t['places']))); numbers = {s: i for i, s in enumerate(used)}; year = t['year'][:4] if (t['year'] or '')[:4].isdigit() else ''
        def width(row): return widths.setdefault(tuple(says[l].widths(row) for l in LANGS), len(widths))
        def marked(row): n, kinds = in_the_way.total(marks, row['edges']); return [n, kinds] if n else []
        def ground_of(x):
            (x0, y0), v = B.to_m(*x['xy']), x['ground']; at = [(a + x0, b + y0) for a, b in zip(v[::2], v[1::2])]; return make_valid(Polygon(at)) if len(at) > 2 else Point(x0, y0)
        def spotted(x):
            if not spots: return {}
            ground = ground_of(x)
            some = [[i, *n] for i, r in enumerate(x['streets']) if (n := in_the_way.near(spots, r['edges'], ground, NEAR))]; return {'spots': some} if some else {}
        def more(x):
            paths = [[i, *n] for i, r in enumerate(x['streets']) if any((n := in_the_way.metres(guides, r['all'], ('none', 'part', 'whole')))[:2])]
            poor = [[i, *n] for i, r in enumerate(x['streets']) if (n := in_the_way.poor(rated, r['edges']))]
            worn = [[i, *n] for i, r in enumerate(x['streets']) if any(n := in_the_way.metres(state, r['all'], in_the_way.CONDITIONS))]
            free = sorted(([x['called'][name], n, kinds] for name, on in x['near'].items() for n, kinds in [in_the_way.total(loose, on)] if n), key=lambda r: (-r[1], in_greek(r[0]) or '~'))
            stood = sorted(([x['called'][name], n] for name, on in x['near'].items() if (n := in_the_way.parked_on(parked, on))), key=lambda r: (-r[1], in_greek(r[0]) or '~'))
            slopes, seen, ground, count = [], set(), ramps and ground_of(x), in_the_way.ramps_told
            for i, r in enumerate(x['streets']) if ramps else ():
                here = in_the_way.ramps_near(ramps, r['own'], ground, NEAR); new = {k: v for k, v in here.items() if k not in seen}; seen |= set(here)
                if here: slopes.append([i, *([*count(here, 'rated'), *(count(here, 'crossings') if by_crossing else [])] if by_rating else [*count(here, 'crossings'), *count(here, 'condition'), *count(new, 'condition')])])
            if not any(n[1] or (any(n[3:5]) if by_rating else n[2] or n[4]) for n in slopes): slopes = []
            return {**({'slopes': slopes} if slopes else {}), **({'guide': paths} if paths else {}), **({'loose': free} if free else {}), **({'parked': stood} if stood else {}), **({'state': worn} if worn else {}), **({'poor': poor} if poor else {})}
        title = lambda: {'en': index['sources'][used[0][0]]['title'], 'el': index['sources'][used[0][0]]['title_el']}
        twice = Counter(x['name'] for x in t['places'])
        places = [{'name': x['name'], **next(({'next': border[town][i]} for i in x['osm'] if i in border.get(town, {})), {}), **({'by': x['by']} if x['by'] and (not x['name'] or twice[x['name']] > 1) else {}), 'at': [round(v, 5) for v in reversed(x['xy'])], **({'same': 1} if f'since.{town}' in texts and not built_since(files[town], x['xy']) else {}), **({'was': [[round(v, 5) for v in reversed(p)] for p in x['was']]} if x['was'] else {}), **({'stop': [x['stop']['name'], width(x['stop'])]} if x['stop'] else {}), 'metres': [round(m) for m in x['metres']],
                    'streets': [[r['name'], round(r['bad']), round(r['none']), width(r), B.address(town, t, r['worst']).removeprefix('./#'), *marked(r)] for r in x['streets']],
                    'sources': sorted(numbers[s] for s in x['used']), 'lines': x['lines'], 'ground': x['ground'], **spotted(x), **more(x)} for x in t['places']]
        # what sets a source apart is the first sentence of "why" in the file of its town
        note = {l: texts['school.no_none'][l] for l in LANGS} if not t['says_none'] else {l: t['why'][l].split('. ')[0] + '.' for l in LANGS} if t['why'] else None
        with open(f'{out}/{kind.name}/{town}.json', 'w', encoding='utf8') as f:
            told[town] = {'name': t['name'], 'limit': t['limit'], 'note': note, **({'since': texts[f'since.{town}']} if f'since.{town}' in texts else {}), 'usable': bool(t['why'] and t['says_none']), 'drawn': t['drawn'], 'letter': letters.get(town, {}), **({'finding': {k: files[town]['finding'][k] for k in ('en', 'el', 'url')}} if 'finding' in files[town] else {}),
                       **({'spots': {'year': year, 'source': texts[f'way.source.{town}'], 'kinds': {k: texts[f'way.{k}.{town}'] for kind in sorted({k for v in spots.values() for k, _ in v}) for k in (kind, f'{kind}.one') if f'way.{k}.{town}' in texts}}} if spots else {}),
                       **({'marks': {'source': title(), 'year': year, 'kinds': {k: texts[f'way.{k}.{town}'] for k in sorted({k for _, some in [*marks.values(), *loose.values()] for k in some})}}} if marks else {}),
                       **({'parked': texts[f'way.parked_source.{town}']} if parked else {}),
                       **({'ramps': {'year': year, **({'source': texts[f'ramps.source.{town}']} if by_rating else {}), **({'crossings': texts[f'ramps.crossings.{town}']} if by_crossing else {})}} if ramps else {}),
                       **({'guide': {'source': title(), 'year': year}} if guides else {}), **({'state': [texts[f'condition.{c}'] for c in in_the_way.CONDITIONS]} if state else {}),
                       'credit': {l: f"{about['credit'][l].rstrip('.')}.{' ' + about['licence'] + '.' if about['licence'] else ''}" for l in LANGS},
                       'sources': [{'en': index['sources'][s]['title'], 'el': index['sources'][s]['title_el'], 'url': index['sources'][s]['url'], 'year': day or year} for s, day in used],
                       'widths': [dict(zip(LANGS, w)) for w in widths], 'places': places}
            json.dump(told[town], f, ensure_ascii=False, separators=(',', ':'))
    addresses(out, texts, told, P.palette(page), preview, kind)
    own_words = words(texts, kind); said = {k: v for k, v in own_words.items() if not k.startswith('note.')} | {k: texts[f'ask-town.{k}'] for k in SHARED} | committees(texts, kind)
    said |= {'unnamed': texts[f'{kind.whole}.unnamed'], 'undated': texts['stops.undated'], 'send': texts['sharing.send'], 'save': texts['sharing.save'], 'failed': texts['sharing.failed'], 'not_sent': texts['sharing.not_sent']}
    known = json.dumps({'page': kind.name, 'whole': kind.whole, 'near': NEAR, 'towns': names, 'text': said}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    with open(f'{page}/index.html', encoding='utf8') as f: colours = ';'.join(f'--{k}:{v}' for k, v in re.findall(r'--(\w+):(light-dark\([^)]*\))', f.read()))
    with open(f'{page}/school.html', encoding='utf8') as f: template = page_folds.into(f.read())
    esc = html.escape; title, lead = (own_words[k]['el'].replace('{near}', str(NEAR)) for k in ('title', 'lead'))
    # no Greek edition and no search engine: without a school the page has nothing to say
    fill = {'TITLE': esc(title), 'DESCRIPTION': esc(lead), 'PREVIEW': preview(title, lead).strip() + NOINDEX, 'COLOURS': colours, 'KNOWN': known, 'CONTENT': ''.join(f'<main lang="{l}"{"" if l == "el" else " hidden"}>{content(texts, l, kind)}</main>\n' for l in ('el', 'en')),
            'OTHER_EN': esc(texts['language.other']['en']), 'OTHER_EL': esc(texts['language.other']['el'])}
    whole = re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]], template)
    with open(f'{out}/{kind.name}.html', 'w', encoding='utf8') as f: f.write(whole)
    os.makedirs(f'{out}/{kind.name}/texts', exist_ok=True)
    with open(f'{out}/{kind.name}/texts/known.json', 'w', encoding='utf8') as f: f.write(known)
    found_pages(out, texts, told, whole, kind)
    return {(town, *x['at']) for town in names for x in told[town]['places'] if x['streets']}
