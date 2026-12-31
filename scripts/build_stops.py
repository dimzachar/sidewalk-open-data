"""Write the page of the bus stops where the sidewalks on both sides of the street are narrow or missing, <out_dir>/stops.html.
scripts/build_site.py runs it after the open dataset, so a new town with sidewalk widths and data/places/<town>.json is on the page by itself.

A stop belongs to the nearest street within REACH m, whether that street was read or not. A street that was read further away never stands in for it.
- "narrow" is a width that is surely under the town's limit: 1.5 m, or 1.0 m where the town's own classes do not split at 1.5 m, as in Athens.
- "none" counts only where the source says that there is no sidewalk. A blank side is unknown, and a stop with one is never listed.
- On a divided road the side that faces the other carriageway is the middle of the road, so the far side of that carriageway is read instead.
  Only a line that runs alongside for BESIDE m is another carriageway, not the next block where the street makes a small step at a junction.
- At a corner, where a second street is less than TIE m further away than the first, the stop is listed only when both streets are bad.
- Stops on pedestrian streets and steps are left out. Stops with the same name within SAME m of each other are one.
A town whose terms keep it out of the common tables ("in_combined_file") is left out, because this page joins its widths to OpenStreetMap's stops.
"""
import html, json, math, os, re, urllib.parse
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import LineString, Point
import again, build_open_data, nameless, page_folds, town_files
from address import SITE
from latin import spelled
from page_folds import fold, folds, tabs
from figures import figure, put

LIMITS, REACH, TIE, SAME, ACROSS, BOTH_WAYS, BESIDE = (1.5, 1.0), 15, 5, 5, 50, 100, 12
KINDS = ('study', 'surveyed', 'outline')      # the first that a side has counts; tags and estimates never do
OTHER = {'left': 'right', 'right': 'left'}
to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform

def width(s, side):
    """The width that counts for one side of a stretch, or None when it is unknown. A street rebuilt after the recording (data/rebuilt/) is unknown today."""
    if s.get('rebuilt_by'): return None
    found = [w for w in s['widths'] if (w['part'], w['side'], w['state']) == ('sidewalk', side, 'existing') and w['kind'] in KINDS]
    return min(found, key=lambda w: KINDS.index(w['kind']), default=None)

def verdict(w, limit):
    """none, narrow or wide when the source is sure of it, else unknown."""
    if not w: return 'unknown'
    if w['figure'] == 'none': return 'none'
    low, high = w['min_m'], w['max_m']
    # a class ends just below its upper end, a figure in metres is the width itself
    if high is not None and (high < limit or high == limit and w['figure'] == 'class'): return 'narrow'
    return 'wide' if low is not None and low >= limit else 'unknown'

def limit_of(stretches):
    """1.5 m, unless one of the town's own classes lies across it."""
    classes = {(w['min_m'], w['max_m']) for s in stretches for side in OTHER for w in [width(s, side)] if w and w['figure'] == 'class'}
    return LIMITS[1] if any((low or 0) < LIMITS[0] and (high is None or high > LIMITS[0]) for low, high in classes) else LIMITS[0]

def says_none(stretches):
    """Whether the town's source says anywhere that a sidewalk is missing."""
    return any((w := width(s, side)) and w['figure'] == 'none' for s in stretches for side in OTHER)

class Streets:
    """The stretches of a town, to ask which are near a point and what lies on both sides there."""
    def __init__(self, stretches, limit):
        self.s, self.limit = stretches, limit
        self.lines = [LineString([to_m(*c) for c in s['line']]) for s in stretches]; self.tree = STRtree(self.lines)

    def near(self, point):
        return sorted((point.distance(self.lines[i]), int(i)) for i in self.tree.query(point, 'dwithin', REACH))

    def _along(self, i, point):
        """The point of line i beside this one, and the direction of the line there."""
        l = self.lines[i]; d = l.project(point); a, b = l.interpolate(max(0, d - 1)), l.interpolate(min(l.length, d + 1)); n = math.hypot(b.x - a.x, b.y - a.y) or 1
        return l.interpolate(d), ((b.x - a.x) / n, (b.y - a.y) / n)

    def _across(self, i, side, point):
        """The lines of the same street on this side of a point, running the same way: [(how far, stretch, its side that is then the edge, whether it runs alongside)]."""
        s, l = self.s[i], self.lines[i]; at, (u, v) = self._along(i, point); k = 1 if side == 'left' else -1; out = []
        ray = LineString([(at.x - 2 * k * v, at.y + 2 * k * u), (at.x - ACROSS * k * v, at.y + ACROSS * k * u)])
        for j in self.tree.query(ray, 'intersects') if s['street_name'] else ():
            if j == i or self.s[j]['street_name'] != s['street_name']: continue
            o = self.lines[j]; hit = o.intersection(ray); hit = hit if hit.geom_type == 'Point' else hit.centroid; _, (x, y) = self._along(j, hit); same = u * x + v * y
            on = [l.project(Point(c)) for c in o.coords]
            if abs(same) > .8: out.append((at.distance(hit), int(j), side if same > 0 else OTHER[side], max(on) - min(on) >= min(BESIDE, .3 * min(l.length, o.length))))
        return out

    def side(self, i, side, point):
        """(stretch, its side) that is the edge of the street on this side: of the other carriageway where the road is divided. A block that only goes on from the end of this one, a few metres
        to the side, is no other carriageway, unless this one has one beside its middle."""
        far = self._across(i, side, point); beside = [x for x in far if x[3]]
        if far and not beside and any(x[3] for x in self._across(i, side, self.lines[i].interpolate(.5, normalized=True))): beside = far
        return max(beside)[1:3] if beside else (i, side)

    def judge(self, i, point):
        """What is known of both sides of the street at this point: listed, fine or unknown, and the sides as (compass side, verdict, width)."""
        sides = []
        for side in OTHER:
            j, e = self.side(i, side, point); w = width(self.s[j], e); sides.append((self.s[j][f'{e}_faces'], verdict(w, self.limit), w))
        found = {v for _, v, _ in sides}
        return 'listed' if found <= {'none', 'narrow'} else 'fine' if 'wide' in found else 'unknown', sides

def one_each(stops):
    """Without the second entry of a stop that OpenStreetMap has twice, and without stations drawn as an area."""
    out = []
    for p in stops:
        at = Point(to_m(*p['xy']))
        if 'outline' in p or p['name'] and any(q['name'] == p['name'] and at.distance(b) <= SAME for q, b in out): continue
        out.append((p, at))
    return out

def town_stops(stretches, stops):
    """The stops listed, and how many there are of each kind."""
    limit = limit_of(stretches); streets = Streets(stretches, limit); count = dict.fromkeys(('listed', 'fine', 'unknown'), 0); listed = []
    for p, at in one_each(stops):
        near = streets.near(at)
        if not near or streets.s[near[0][1]]['on_foot']: continue
        (d, i), s = near[0], streets.s[near[0][1]]; state, sides = streets.judge(i, at)
        if state == 'listed':
            ties = {j for e, j in near if e < d + TIE and streets.s[j]['street_name'] != s['street_name'] and not streets.s[j]['on_foot']}
            if any(streets.judge(j, at)[0] != 'listed' for j in ties): state = 'unknown'
        count[state] += 1
        if state == 'listed': listed.append({'name': p['name'], 'xy': p['xy'], 'stretch': s, 'sides': sides, 'missing': sum(v == 'none' for _, v, _ in sides)})
    listed.sort(key=lambda x: (-x['missing'], x['stretch']['street_name'] or '~', x['name'] or '~', x['xy']))
    return {'limit': limit, 'count': count, 'listed': listed}

def together(listed):
    """The listed stops as (the first, all of them): those with the same name on the same street within BOTH_WAYS m are mostly the two directions of a line, and have one page of their own (build_stop.py)."""
    groups = []
    for x in listed:
        for first, all_of_them in groups:
            if (first['name'], first['stretch']['street_name']) == (x['name'], x['stretch']['street_name']) and Point(to_m(*first['xy'])).distance(Point(to_m(*x['xy']))) <= BOTH_WAYS: all_of_them.append(x); break
        else: groups.append((x, [x]))
    return groups

def load(data, out, kind='bus_stop', find=town_stops):
    """What find(stretches, places of this kind) says about each town: (towns, names of those left out for their terms, the day OpenStreetMap was read)."""
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    towns, closed, days = {}, [], set()
    for n, t in town_files.files(data).items():
        file, i = t['map'].get('file'), index['towns'][n]; path = f'{data}/places/{file}.json' if file else f'{data}/places.json'
        if 'walk' not in t['map']['views'] or not os.path.exists(path): continue
        if not i['in_combined_file']: closed.append(n); continue
        with open(path, encoding='utf8') as f: places = json.load(f)
        if file: days.add(places['read_on']); places = places['places']
        # the older file of Agios Nikolaos and Elounda gives a place without a name one of these
        places = [{'osm': None, **p, 'name': None if p['name'] in ('Bus stop', 'School or kindergarten') else p['name']} for p in places if p['kind'] == kind]
        S = again.read(f'{out}/data/v1/towns/{n}.json')['stretches']
        nameless.tell(out, n, S)
        found = {**find(S, places), 'says_none': says_none(S)}
        if t['map'].get('parts'):
            found['part'] = {x['properties']['id']: x['properties']['district'] for x in again.read(f'{data}/{file}.geojson')['features']}
        used = sorted({w['source'] for s in S for side in OTHER for w in [width(s, side)] if w})
        towns[n] = {**found, 'name': i['name'], 'year': t['map'].get('surveyed'), 'why': t.get('compare', {}).get('why'), 'drawn': any(w['kind'] == 'outline' for s in S for side in OTHER for w in [width(s, side)] if w), 'sources': [index['sources'][u] for u in used]}
    return towns, {n: index['towns'][n]['name'] for n in closed}, index['built_on'], max(days)

def address(town, t, s):
    """The stretch on the map, in the form that site/share.js reads. The lists that use this hold only narrow and missing sidewalks, so "here" puts "I can't pass here" on top of its card."""
    lat, lon = build_open_data.middle(s['line']); part = f"-{t['part'][s['id']]}" if 'part' in t else ''
    return f"./#{town}{part}/{urllib.parse.quote(s['id'], safe='')}/{lat:.5f},{lon:.5f}" + ('/here' if nameless.key(s) else '')

def build(data, page, out):
    write(page, out, 'stops', town_files.texts(data, page), content, load(data, out))

def write(page, out, name, texts, content, found):
    """<name>.html from site/stops.html, with the texts that start with the name of the page."""
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, l, *found)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/stops.html', encoding='utf8') as f: template = page_folds.into(f.read())
    fill = {'TITLE': texts[f'{name}.heading']['en'], 'DESCRIPTION': texts[f'{name}.lead']['en'], 'PAGE': name, 'SITE': SITE, 'CONTENT': main, 'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
    with open(f'{out}/{name}.html', 'w', encoding='utf8') as f:
        f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]] if x[1] == 'CONTENT' else html.escape(fill[x[1]]), template))

def words(texts, name, lang):
    """T for the texts of a page, and how it writes a number, a day and a width."""
    def T(key, **v): return put(texts[f'{name}.{key}'][lang], lang, v)
    num = lambda v, d=1: figure(v, lang, d)
    date = lambda d: '/'.join(reversed(d.split('-'))) if lang == 'el' else d
    def size(w):
        low, high = w['min_m'], w['max_m']; whole = lambda v: num(v, 2 if round(v, 1) != v else 1)
        if w['figure'] == 'none': return S('none')
        if (w['as_published'] or '').startswith('≤'): return S('up_to', w=whole(high))
        return S('under', w=whole(high)) if low is None else S('wide', w=whole(low)) if low == high else S('between', a=whole(low), b=whole(high))
    S = T if name == 'stops' else words(texts, 'stops', lang)[0]
    return T, num, date, lambda sides: ' · '.join(f'{S("side." + c)}: {size(w)}' for c, _, w in sides)

def counted(texts, page, lang, town, t):
    """How many places of a town are listed, what narrow means there and how many cannot be judged, on the pages and in the town's report. The limit itself is narrow where the town's own classes end with it ("1.5 m or less" in its headline)."""
    T, num, *_ = words(texts, page, lang); S = words(texts, 'stops', lang)[0]; n, unknown = len(t['listed']), t['count']['unknown']; judged = n + t['count']['fine']
    return ' '.join([*([T('town_one'), S('one_bad' if n else 'one_fine')] if judged == 1 else [T('town', n=n, all=judged)]),
                     S('narrow_to' if f'{t["limit"]:.1f} m wide or less' in texts[f'headline.{town}']['en'] else 'narrow', limit=num(t['limit'])), *([T('town_unknown', unknown=unknown)] if unknown else [])])

def choose(texts, one, lang):
    """The choice of a town and one of its places, which opens the page of that one (site/place-pick.js). one: that page, whose texts it takes, or those of the school."""
    T = lambda key: html.escape(texts.get(f'{one}.{key}', texts[f'school.{key}'])[lang]); empty = f'<option value="">{T("choose")}</option>'
    return (f'<div class="choose" data-of="{one}" data-from="/{one}/texts/known.json"><p>{T("lead")}</p><noscript><p>{T("script")}</p></noscript><p role="status"></p>'
            + ''.join(f'<label for="{name}-{lang}">{T(label)}</label><select id="{name}-{lang}" disabled>{empty}</select>' for name, label in (('town', 'town'), ('place', 'school'))) + '</div>')

def content(texts, lang, towns, closed, day, read_on):
    esc = html.escape; T, num, date, both = words(texts, 'stops', lang)
    link = lambda n, name: f'<a href="./#{n}">{esc(name[lang])}</a>'
    order = sorted(towns, key=lambda n: (-towns[n]['count']['listed'], towns[n]['name'][lang])); found = [n for n in order if towns[n]['listed']]
    judged = lambda t: t['count']['listed'] + t['count']['fine']
    out = [f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p>{tabs("stops", texts, lang)}<h1>{esc(T("heading"))}</h1>{choose(texts, "stop", lang)}<h2>{esc(T("title"))}</h2>',
           f'<p>{esc(T("count", n=sum(len(towns[n]["listed"]) for n in found), all=sum(judged(t) for t in towns.values()), towns=len(found)))}</p>']
    lists = []
    for n in found:
        t = towns[n]; year = t['year'] if (t['year'] or '')[:4].isdigit() else T('undated')
        source = ', '.join(f'<a href="{esc(s["url"])}">{esc(s["title" if lang == "en" else "title_el"])}</a>' for s in t['sources'])
        rows = []
        about = (f'<p>{esc(counted(texts, "stops", lang, n, t))}'
                   + (f' {esc(T("coarse", first=num(LIMITS[0]), limit=num(t["limit"])))}' if t['limit'] != LIMITS[0] else '') + (f' {esc(t["why"][lang])}' if t['why'] else '') + ('' if t['says_none'] else f' {esc(T("no_none"))}') + f'</p><p class="s">{esc(T("source", year=year))} {source}</p><p><a href="./#{n}">{esc(texts["fold.map"][lang])}</a></p>')
        page = {tuple(x['xy']): first['xy'] for first, all_of_them in together(t['listed']) for x in all_of_them}
        for x in t['listed']:
            s = x['stretch']; lon, lat = page[tuple(x['xy'])]
            rows.append(f'<li data-missing="{x["missing"]}"><a href="{esc(address(n, t, s))}"><b>{spelled(x["name"] or T("unnamed"), lang)}</b><span>{spelled(nameless.shown(s, lang) or T("street"), lang)}</span></a><p class="s">{esc(both(x['sides']))}</p><p class="s"><a href="./stop#{n}/{lat:.5f},{lon:.5f}">{esc(T("ask"))}</a></p></li>')
        lists.append(fold(esc(t['name'][lang]), f'<ul class="rows">{"".join(rows)}</ul>{about}', figure=len(rows), of=f'id="stops-{n}-{lang}" data-town="{n}"'))
    out.append(folds(*lists)); more = []
    more.append(fold(esc(T("read_title")), f'<ul class="notes"><li>{esc(T("lead"))}</li><li>{esc(T("unknown_all", unknown=sum(t["count"]["unknown"] for t in towns.values())))}</li>' + ''.join(f'<li>{esc(T("note." + k, reach=REACH, day=date(read_on)))}</li>' for k in ('osm', 'unknown', 'corner', 'clear', 'ramps')) + '</ul>'))
    rest = [n for n in order if not towns[n]['listed']]
    others = ''
    for n in rest:
        t = towns[n]
        others += (f'<dt>{link(n, t["name"])}</dt><dd data-town="{n}">{esc(T("rest_town", all=judged(t), unknown=t["count"]["unknown"], limit=num(t["limit"])))}{"" if t["says_none"] else " " + esc(T("no_none"))}{" " + esc(T("drawn")) if t["drawn"] else ""}</dd>')
    if rest: more.append(fold(esc(T("rest")), f'<p>{esc(T("rest_lead"))}</p><dl>{others}</dl>', figure=len(rest)))
    if closed: more.append(fold(esc(T("closed")), f'<p>{esc(T("closed_lead"))} {", ".join(link(n, name) for n, name in closed.items())}</p>', figure=len(closed)))
    out.append(folds(*more))
    out.append(f'<p class="s">{esc(T("built", day=date(day)))} <a href="https://www.openstreetmap.org/copyright">{esc(T("osm"))}</a>. <a href="data">{esc(texts["compare.data"][lang])}</a></p>')
    return '\n'.join(out)
