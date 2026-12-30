"""Write the page of the schools that have only narrow or missing sidewalks around them, <out_dir>/schools.html.
scripts/build_site.py runs it after the open dataset. What narrow, missing and unknown mean, and which towns take part, is as in build_stops.py.

A school often lies between several streets, and nobody recorded where its gate is. So every street beside it counts, not the nearest alone:
- beside it is a street that runs for ALONG m or more within BESIDE m of the school, or that is at most TIE m further than the nearest one. None is further than REACH m;
- the school is listed only when all of them have a narrow or missing sidewalk on both sides;
- one side that is wide enough, or a pedestrian street, is enough to leave it out. Otherwise one unknown street makes the school unknown. Steps are not looked at.
The distance is from the edge of the grounds, or from the school's point where OpenStreetMap draws no grounds. Schools in the same grounds are one (near_ramps.py).
build_health.py makes the page of the health services with the same rules.
"""
import functools, html, json, os
from shapely.ops import nearest_points
import build_report, build_school, build_stops as B, build_to_school, nameless, near_ramps, town_files
from latin import greek, latin
from page_folds import fold, folds, tabs

REACH, BESIDE, TIE, ALONG = 25, 15, 5, 15

def beside(streets, ground):
    """The stretches beside a school, the nearest first."""
    near = sorted((ground.distance(streets.lines[i]), int(i)) for i in streets.tree.query(ground, 'dwithin', REACH) if streets.s[i]['on_foot'] != 'steps')
    if not near: return []
    reach = max(near[0][0] + TIE, BESIDE); area = ground.buffer(reach)
    along = [i for d, i in near if d <= reach and streets.lines[i].intersection(area).length >= ALONG]
    return along or [near[0][1]]

def town_schools(stretches, places, kind='school'):
    """The schools, or places of another kind, that are listed, each with its streets, and how many there are of each kind."""
    limit = B.limit_of(stretches); streets = B.Streets(stretches, limit); count = dict.fromkeys(('listed', 'fine', 'unknown'), 0); listed = []
    for school, ground in near_ramps.sites(places, kind):
        found = beside(streets, ground)
        if not found: continue
        judged = [(streets.s[i], *(('fine', []) if streets.s[i]['on_foot'] else streets.judge(i, nearest_points(streets.lines[i], ground)[0]))) for i in found]
        states = {state for _, state, _ in judged}; state = 'fine' if 'fine' in states else 'unknown' if 'unknown' in states else 'listed'
        count[state] += 1
        if state != 'listed': continue
        rows = {}      # several stretches of one street with the same widths are one row
        for s, _, sides in judged: rows.setdefault((nameless.key(s), tuple(sorted(str((w['min_m'], w['max_m'])) for _, _, w in sides))), (s, sides))
        listed.append({'name': school['name'], 'xy': school['xy'], 'streets': list(rows.values()), 'missing': any(v == 'none' for _, sides in rows.values() for _, v, _ in sides)})
    listed.sort(key=lambda x: (not x['missing'], x['name'] or '~', x['xy']))
    return {'limit': limit, 'count': count, 'listed': listed}

def load(data, out): return B.load(data, out, 'school', town_schools)

def build(data, page, out):
    texts, found = town_files.texts(data, page), load(data, out); build_report.save(out, 'schools', texts, *found[:2])
    B.write(page, out, 'schools', texts, functools.partial(content, walks=build_to_school.towns(out)), found)

def walk_to(town, t, school):
    """The walking routes on the map with this school as their end, in the form that site/index.html reads."""
    part = f"-{t['part'][school['streets'][0][0]['id']]}" if 'part' in t else ''
    return f"./#{town}{part}/to-school/{school['xy'][1]},{school['xy'][0]}"

ONE = {'schools': 'school', 'health': 'hospital'}      # the page with a picture and a letter about one of them (build_school.py, build_hospital.py)

EVERY = ('schools', 'health')      # /stops lists all of its places already
EVERY_ONE = {l: f'<!-- every place {l} -->' for l in build_school.LANGS}

def every_one(out, texts):
    """Fill the fold with every place that has a page of its own in search results, by town. It runs after build_school.py and build_hospital.py. In the Greek edition scripts/for_engines.py
    turns the links into those of the Greek pages, and that is how a search engine gets to them."""
    esc = html.escape
    for page in EVERY:
        one, found = ONE[page], {}
        for f in sorted(os.listdir(f'{out}/{one}')):
            if not f.endswith('.json'): continue
            with open(f'{out}/{one}/{f}', encoding='utf8') as i: t = json.load(i)
            if there := build_school.own_pages(t['places']): found[f[:-5]] = (t['name'], there)
        with open(f'{out}/{page}.html', encoding='utf8') as i: whole = i.read()
        for lang, mark in EVERY_ONE.items():
            T = B.words(texts, page, lang)[0]; name = lambda s: s['name'] if lang == 'el' else latin(s['name']); link = lambda town, s: f'<li><a href="./{one}#{town}/{s["at"][0]},{s["at"][1]}">{esc(name(s))}</a></li>'
            body = ''.join(f'<h3>{esc(t[lang])}</h3><ul>{"".join(link(town, s) for s in sorted(there, key=name))}</ul>' for town, (t, there) in sorted(found.items(), key=lambda x: (-len(x[1][1]), x[1][0][lang])))
            assert whole.count(mark) == 1, page; whole = whole.replace(mark, fold(esc(T('every')), f'<p>{esc(T("every_lead", near=build_school.NEAR))}</p>{body}', figure=sum(len(x[1]) for x in found.values()), of=f'id="every-{lang}"'))
        with open(f'{out}/{page}.html', 'w', encoding='utf8') as o: o.write(whole)

def ask_for(page, town, school):
    return f"./{ONE[page]}#{town}/{school['xy'][1]:.5f},{school['xy'][0]:.5f}"

def related(texts, lang):
    esc = html.escape; T = B.words(texts, 'schools', lang)[0]
    return [f'{esc(T("near.fix"))} <a href="./">{esc(T("near.map"))}</a>', f'{esc(T("near.ramps"))} <a href="./#athens">{esc(T("near.athens"))}</a>',
            *(f'<a href="{p}">{esc(texts[p + ".title"][lang])}</a>' for p in ('health', 'stops'))]

def content(texts, lang, towns, closed, day, read_on, page='schools', related=related, walks=()):
    """walks: the towns where the map has walking routes to a school."""
    esc = html.escape; T, num, date, both = B.words(texts, page, lang); S = B.words(texts, 'stops', lang)[0]
    link = lambda n, name: f'<a href="./#{n}">{esc(name[lang])}</a>'
    order = sorted((n for n in towns if sum(towns[n]['count'].values())), key=lambda n: (-towns[n]['count']['listed'], towns[n]['name'][lang])); found = [n for n in order if towns[n]['listed']]
    judged = lambda t: t['count']['listed'] + t['count']['fine']; total = lambda k: sum(towns[n]['count'][k] for n in order)
    said = lambda t: ('' if t['says_none'] else f' {esc(T("no_none"))}') + (f' {esc(S("drawn"))}' if t['drawn'] else '')
    out = [f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p>{tabs(page, texts, lang)}<h1>{esc(T("heading"))}</h1>{B.choose(texts, ONE[page], lang)}<h2>{esc(T("title"))}</h2>',
           f'<p>{esc(T("count", n=total("listed"), all=total("listed") + total("fine"), towns=len(found)))}</p>']
    lists = []
    for n in found:
        t = towns[n]; year = t['year'] if (t['year'] or '')[:4].isdigit() else S('undated')
        source = ', '.join(f'<a href="{esc(s["url"])}">{esc(s["title" if lang == "en" else "title_el"])}</a>' for s in t['sources'])
        coarse = f' {esc(S("coarse", first=num(B.LIMITS[0]), limit=num(t["limit"])))}' if t['limit'] != B.LIMITS[0] else ''
        rows = []
        about = (f'<p>{esc(T("town", n=len(t["listed"]), all=judged(t), unknown=t["count"]["unknown"], limit=num(t["limit"])))}{coarse}{f" {esc(t["why"][lang])}" if t["why"] else ""}{said(t)}</p>'
                 f'<p class="s">{esc(S("source", year=year))} {source}</p><p><a href="./#{n}">{esc(texts["fold.map"][lang])}</a></p>')
        for x in t['listed']:
            streets = ''.join(f'<p class="s"><a href="{esc(B.address(n, t, s))}"{greek(s["street_name"] or "", lang)}>{esc(nameless.shown(s, lang) or S("street"))}</a> {esc(both(sides))}</p>' for s, sides in x['streets'])
            walk = f'<p class="s"><a href="{esc(walk_to(n, t, x))}">{esc(T("walk_here"))}</a></p>' if n in walks else ''
            ask = f'<p class="s"><a href="{esc(ask_for(page, n, x))}">{esc(T("ask"))}</a></p>'
            rows.append(f'<li data-missing="{int(x["missing"])}"><b{greek(x["name"] or "", lang)}>{esc(x["name"] or T("unnamed"))}</b>{streets}{ask}{walk}</li>')
        lists.append(fold(esc(t['name'][lang]), f'<ul class="rows">{"".join(rows)}</ul>{about}', figure=len(rows), of=f'id="{page}-{n}-{lang}" data-town="{n}"'))
    out.append(folds(*lists)); more = []
    if walks:
        to = sorted((texts[f'area.{n}'][lang], n) for n in walks)
        more.append(fold(esc(T('walk')), f'<p>{esc(T("walk_lead"))}</p><p>{", ".join(f'<a href="./#{n}/to-school">{esc(name)}</a>' for name, n in to)}</p>'))
    more.append(fold(esc(S("read_title")), f'<ul class="notes"><li>{esc(T("lead"))}</li><li>{esc(T("unknown_all", unknown=total("unknown")))}</li>' + ''.join(f'<li>{esc(T("note." + k, beside=BESIDE, day=date(read_on)))}</li>' for k in ('streets', 'osm', 'unknown', 'clear')) + '</ul>'))
    near = fold(esc(T('near')), '<ul class="notes">' + ''.join(f'<li>{x}</li>' for x in related(texts, lang)) + '</ul>')
    if page in EVERY: more.append(EVERY_ONE[lang])
    rest = [n for n in order if not towns[n]['listed']]
    others = ''
    for n in rest:
        t = towns[n]; others += (f'<dt>{link(n, t["name"])}</dt><dd data-town="{n}">{esc(T("rest_town", all=judged(t), unknown=t["count"]["unknown"], limit=num(t["limit"])))}{said(t)}</dd>')
    if rest: more.append(fold(esc(T("rest")), f'<p>{esc(T("rest_lead"))}</p><dl>{others}</dl>', figure=len(rest)))
    if closed: more.append(fold(esc(S("closed")), f'<p>{esc(S("closed_lead"))} {", ".join(link(n, name) for n, name in closed.items())}</p>', figure=len(closed)))
    out.append(folds(*more, near))
    out.append(f'<p class="s">{esc(T("built", day=date(day)))} <a href="https://www.openstreetmap.org/copyright">{esc(S("osm"))}</a>. <a href="data">{esc(texts["compare.data"][lang])}</a></p>')
    return '\n'.join(out)
