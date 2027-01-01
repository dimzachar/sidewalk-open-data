"""Everything the site and the open dataset say about a town is in one file, data/towns/<town>.json. This puts the files together.

A new town adds its own file and changes no shared one, so two towns can be added at the same time.

map        what the page does with the town: where it starts, which views it has data for, which file it loads (see README, "Adding a town")
           state: its survey also rates each sidewalk, and the letter to the municipality says so: "rated", "counted" where it counts trees and illegally parked vehicles too, "surveyed" where it records ramps and the guide path, "obstacles" where it marks obstacles (read_obstacles.py), or "quality" where a second map of the plan rates the sidewalks (read_quality.py)
           loose: the kinds of obstacle in its survey that can be moved without building work, such as shop stands. Letters ask to clear them first where the sidewalk is wide (loose in site/fit.js).
                  Not poles, utility boxes, kiosks or trees, and no kind of which the source does not say what it is
           plan_alone: planned widths are shown by themselves although the town has sidewalk widths too, because nothing says how wide the whole street is today
           apart: the towns and villages of a municipality that lie so far apart that one map of them shows no streets: the name in both languages and "at", latitude and longitude. A street belongs to the nearest.
                  The printed report then gives each a frame of its own (site/report.js). "built" where since.<town>, in "text", is about it: letters about the others leave that sentence out
           plan_source: the document of those planned widths, by its name in "sources", when it is not the one in source
text       its texts in both languages. Every key holds the town's name, as in area.<town> and headline.<town>
           when.<town>, for a town with recorded widths: when they were recorded, as in "in 2025". Only "by January 2022" where the source gives no more than the date of its plan.
           It stands on every street's card, beside the colours and under the pictures (site/text/real.json), so a year that the source does not give has no place in it
also_called  other names that find the town in the search, once they are typed whole: "Salonica", or the island it is on, as "Crete". Every town of an island has the island's name
about      the texts below the map, by key: "from" for where the widths come from, "read" for how to read them. "small" lists those in small print.
           Left out when the town shares the section of another, as map.about says: "crete" and "planned" are in site/index.html
sources    the documents the page links to, by the name that map.source uses
open_data  what the open dataset says about it: coverage, terms, credit, and which source each kind of width comes from; and those sources
compare    how the page that ranks towns takes it (scripts/build_compare.py). "area" is what the survey covers, "whole" or "centre"; "why" in both languages keeps the
           town out of the ranking. Without it, a town "described" as "whole" counts as whole, and any other is listed as measured in part.
           "note" in both languages is shown beside the town's figure and grade: what its municipality would hold against them, such as another share in its own plan
lacks      why the town cannot have a tool that others have, by the tool, so that scripts/find_work.py stops listing it. For people who work on the map only
space      "note" in both languages: what a reader of the page /space must know about the town's figure (scripts/build_space.py)
municipality  the name in data/inventory/ of the municipality the town is in, only when the two names differ, as for Stavroupoli in Pavlos Melas. The page
           that says which towns are here (scripts/build_coverage.py) would otherwise list that municipality as missing
pages      the web pages to check every night, by the name of the check. Renaming one starts its history anew
unchecked  why the nightly checks cannot open one of those pages although a reader can, by the name of the check. They then say so instead of reporting an outage
letter     where "Write to the municipality" goes (site/features/ask-town.js): "email", the general address or that of the protocol office, only from the municipality's own
           website, "page", where it stands there, and "seen", the day it was read. Without "email" the page is one where the municipality itself takes requests.
           Never the address of a person. Without "letter" visitors are told to look for it
finding    what the municipality's own plan says about its sidewalks, for the letters, the report of the town and the question for its council: "en" and "el", one sentence that names the plan and the
           page, "url", the plan at that page, and "why", only where the figure differs from the town's headline, one short sentence that says what each counts. The page is the one printed in
           the plan, or "of the file" where it prints none. Only where the terms or Dim's yes cover it (docs/findings.md)
           "town_hall", only where the plan's own map shows narrow or missing sidewalks on both sides of every street around today's town hall: one sentence in both languages for the report
           and the question, and "stretches", the ids it speaks of, which tests/test_findings.py holds against the data. Look at the building on the plan's map, and at its address on the municipality's site, first
finding_about  the same finding for the open dataset, so that others can cite the municipality: "plan" in both languages, "page", "published", the year or month, "published_from", "plan" where the plan prints it
           or "file" where only its file has a date, and "counts" in both languages, what the figure is a share of. A town in the common tables needs it (scripts/build_open_data.py).
           "kept_apart", only where the terms of the plan do not fit those of the dataset: these terms. The dataset then leaves the finding out
access_plan  what is known of the municipality's accessibility plan (Σ.Α.Π.), for the question for the council, and for the letters about a street in a town without sidewalk widths: "approved", whether a source says so, "online", only where the plan itself can be read at "url", "report", only where the address is a news report: the sentence then says so, and an approval is asked about, "en" and "el", one sentence with
           the date or the number of the decision, "url", where that stands, and "seen", the day it was read. "recorded", only where the municipality itself says that data on the streets were taken for the plan and
           they are not online: "en" and "el", what it says, and "url", where. The question then asks for them. Without access_plan the question asks whether there is such a plan (docs/accessibility-plans.md)
in_question  the figure for the whole town that opens a question for the council without a list of streets, only where it is fair to quote: "headline", or "none", the kilometres without a sidewalk on either side, with its words in question.text.no_sidewalk.<town> (of_the_town() in scripts/build_question.py)
access_plan_about  the same for the open dataset, for every town: "state", the furthest stage that the source speaks of (PLAN_STATES), "source", whose page it is: "municipality", "news_report" (where access_plan has "report"), "municipalities_union" (ΚΕΔΕ) or "other",
           and "read", "page", "title" where only the title could be read, "earlier_copy", or "not_opened_again" where a second check could not open it. A town without access_plan has "seen", the day it was searched, or, as Lamia, "en", "el" and "url" of its own.
           "nothing_found" says that nobody found a source, never that there is no plan
order      where the town stands in lists: "list" and "described". Without it, a town goes last, by name
described  its place in the description of the open dataset for search engines (scripts/for_engines.py): in is "whole", "part", "crete" or "planned", and the words in both languages
"""
import functools, html, json, os, re, sys
import regions

def _json(path):
    def once(pairs):
        d = dict(pairs)
        if len(d) != len(pairs): sys.exit(f'{path} has a key twice: {[k for k, _ in pairs if [p for p, _ in pairs].count(k) > 1][0]}')
        return d
    with open(path, encoding='utf8') as f: return json.load(f, object_pairs_hook=once)

def files(data):
    """Every town's file by town, in the order of the lists."""
    found = {n[:-5]: _json(f'{data}/towns/{n}') for n in sorted(os.listdir(f'{data}/towns')) if n.endswith('.json')}
    for town, t in found.items():
        for part in ('map', 'text', 'described', 'open_data'):
            if part not in t: sys.exit(f'data/towns/{town}.json has no "{part}".')
        stray = [k for k in t['text'] if not re.search(rf'(^|[._]){re.escape(town)}($|[._])', k)]
        if stray: sys.exit(f'data/towns/{town}.json has a text without the name of the town in its key: {stray[0]}')
        if 'file' in t['map'] and 'walk' in t['map']['views']: t['text'].update(_brief(town, t['open_data']))
    return {town: found[town] for town in _by(found, 'list')}

def cited(data):
    """The findings that the open dataset may pass on, by town: the sentence, where it stands and what it counts. Not those of a town whose terms keep it out of the common tables, or whose plan has terms that do not fit the dataset's."""
    out = {}
    for town, t in files(data).items():
        if 'finding' not in t or not t['open_data']['town']['in_combined_file']: continue
        if 'finding_about' not in t: sys.exit(f'data/towns/{town}.json has a "finding" and no "finding_about": the open dataset has to say what it counts.')
        if 'kept_apart' in t['finding_about']: continue
        out[town] = {'statement': {k: t['finding'][k] for k in ('en', 'el')}, **t['finding_about'], 'url': t['finding']['url']}
    return out

PLAN_STATES = ('approved', 'drafted', 'consultation', 'preparation', 'funding', 'unconfirmed', 'nothing_found')      # the last two have no source

def plan_states(data):
    """What the open dataset says of each municipality's accessibility plan, by town: a plain fact with its address, so it is there for every town, whatever the terms of its widths."""
    out = {}
    for town, t in files(data).items():
        about = t.get('access_plan_about'); known = t.get('access_plan') or (about if about and 'url' in about else None)
        if not about or about['state'] not in PLAN_STATES or (known is None) != (about['state'] in PLAN_STATES[-2:]) or ('access_plan' in t and t['access_plan']['approved'] != (about['state'] == 'approved')) or bool(t.get('access_plan', {}).get('report')) != (about.get('source') == 'news_report'):
            sys.exit(f'data/towns/{town}.json needs an "access_plan_about" with a state and source that fit its access_plan, also where nothing was found (docs/accessibility-plans.md).')
        out[town] = {'state': about['state'], 'known': {k: known[k] for k in ('en', 'el')} if known else None, 'source_kind': about.get('source'), 'source_read': about.get('read'), 'url': known['url'] if known else None, 'seen': (known or about)['seen']}
    return out

def shows(on_map):
    """What the previews of links to a town promise: "today", "planned", "property" (widths between property lines, which are no plan) or "roads"."""
    views = on_map['views']
    return 'today' if 'walk' in views else 'property' if on_map.get('property_lines') else 'planned' if 'plan' in views else 'roads'

def _brief(town, o):
    """What the summary of a town (site/brief.js) says about its source: the words of the open dataset, so nobody writes them twice."""
    used = o['town']['sources']; source = o.get('sources', {}).get(used.get('survey') or used.get('outline'))
    return {f'brief.covers.{town}': o['town']['coverage'], f'brief.method.{town}': source['method']} if source else {}      # build_open_data.py stops without it

def _by(found, which):
    return sorted(found, key=lambda town: (found[town].get('order', {}).get(which, 10**6), town))

def _joined(shared, parts, what):
    out = dict(shared)
    for town, part in parts:
        for k, v in part.items():
            if k in out: sys.exit(f'data/towns/{town}.json has the {what} {k}, which is somewhere else too.')
            out[k] = v
    return out

def _sources(town, t):
    """The documents of a town. One with planned widths only may name its document in open_data alone: the card of a street, the letter to the municipality and the open dataset then name the same one."""
    own = t['open_data']; plan = own.get('sources', {}).get(own['town']['sources'].get('city_plan'), {})
    if 'source' in t['map'] or 'walk' in t['map']['views'] or 'title' not in plan: return t.get('sources', {})
    return {**t.get('sources', {}), f'{town}-plan': {k: plan[k] for k in ('title', 'title_el', 'url')}}

def towns(data):
    """The places on the map, as the page reads them. A town with sidewalk widths of its own also gets the view "Fix first", with the places around it if they were fetched, and the streets that link its measured ones for the walking routes."""
    def page(town, t):
        m = t['map']; own = {k for k in _sources(town, t) if k not in t.get('sources', {})}
        if own: m = {**m, 'source': own.pop()}
        if 'file' in m and os.path.exists(f"{data}/links/{m['file']}.geojson") and {'routes', 'stepless'} & {*m['tools']}: m = {**m, 'links': m['file'] + '-links'}
        if 'file' not in m or 'walk' not in m['views']: return m
        after = m['views'].index('walk') + 1; found = f"places/{m['file']}"
        return {**m, 'views': [*m['views'][:after], 'fix', *m['views'][after:]], **({'places': m['file'] + '-places'} if os.path.exists(f'{data}/{found}.json') else {})}
    return {town: page(town, t) for town, t in files(data).items()}

def every_town(data, texts):
    """all-towns.json: what the search and the map of Greece need of all towns, which is their names, those of their parts, where their mark goes, what kind of widths they have and in which regions they are (regions.py).
    The mark is where the map of the town starts, or the middle of its parts."""
    def at(t):
        c = [p[0] for p in t['parts'].values()] if 'parts' in t else [t['start'][0]]
        return [round(sum(p[i] for p in c) / len(c), 4) for i in (0, 1)]
    T, F = towns(data), files(data)
    return {'towns': {n: {'at': at(t), 'widths': 'today' if shows(t) == 'roads' else shows(t), **({'also': F[n]['also_called']} if 'also_called' in F[n] else {}), 'in': regions.of(data, n, F[n].get('municipality'))} for n, t in T.items()},
            'text': {k: v for k, v in texts.items() if k.startswith(('area.', 'part.'))}}

def known_at_once(data):
    """What the page itself says of each town, as JavaScript: only which files to fetch. Those of nearly every town have its name, so such a town costs no more than its name.
    "walk" says whether the scripts for sidewalk widths are among them. A star after the name says that they are not."""
    plain = lambda n: {'file': n, 'download': n, 'about': n}
    T = towns(data); walk = {n: 'walk' in t['views'] for n, t in T.items()}
    own = {n: {k: t[k] for k in ('file', 'download', 'about', 'names', 'parts') if k in t} for n, t in T.items()}
    odd = {n: t for n, t in own.items() if {**t, 'about': n} != plain(n)}
    return f"Object.assign(Object.fromEntries('{' '.join(n + '*' * (not walk[n]) for n in own)}'.split(' ').map(s=>{{const n=s.replace('*','');return[n,{{file:n,download:n,about:n,walk:n===s}}]}})),{json.dumps({n: {**t, 'walk': walk[n]} for n, t in odd.items()}, separators=(',', ':'))})"

def with_entries(data, about, only, texts):
    """Adds to the texts that come with a town what the page must know of it: its entry, its name, its sources and, for Agios Nikolaos and Elounda, which share one file, the widths found in text sources.
    only: {feature: the towns it is for}, for the features that name their towns."""
    F, T, shared, beside = files(data), towns(data), _json(f'{data}/published_widths.json'), across(data)[1]
    for name, x in about.items():
        here = [name] if name in T else [n for n in T if 'file' not in T[n]]
        x['towns'] = {n: {**T[n], **({'only': own} if (own := [f for f, towns_of in only.items() if n in towns_of]) else {}), **({'beside': beside[n]} if n in beside else {})} for n in here}
        if set(here) & set(beside): x['text'].update({k: v for k, v in texts.items() if k.startswith('lies.')})
        x['text'].update({f'area.{n}': texts[f'area.{n}'] for n in here})
        x['text'].update({f"rebuilt.{w['town']}.{w['n']}": {l: finished(w, texts, l) for l in ('en', 'el')} for w in rebuilt(data).values() if w['town'] in here})
        if any(w['town'] in here for w in rebuilt(data).values()): x['text'].update({k: texts[k] for k in ('rebuilt.unknown', 'rebuilt.counted', 'rebuilt.counted_one')})
        x['text'].update({f'changed.{what}': texts[f'changed.{what}'] for town, what in changed(data).values() if town in here})
        x['sources'] = {k: v for n in here for k, v in _sources(n, F[n]).items()}
        if name not in T: x['sources'].update(shared['sources']); x['widths'] = shared['widths']
        lost = [n for n in here for k in ('source', 'road_source', 'plan_source') if k in T[n] and T[n][k] not in x['sources']]
        if lost: sys.exit(f'data/towns/{lost[0]}.json names a source that it does not have.')

def published(data):
    """The figures found in text sources, with the documents of every town. "undated" are those that only open_data names, because nothing says when they were published."""
    shared = _json(f'{data}/published_widths.json'); F = files(data)
    return {**shared, 'sources': _joined(shared['sources'], ((n, t.get('sources', {})) for n, t in F.items()), 'source'),
            'undated': {k: v for n, t in F.items() for k, v in _sources(n, t).items() if k not in t.get('sources', {})}}

def open_data(data):
    F, shared = files(data), _json(f'{data}/open_data_sources.json')
    return {'sources': _joined(shared, ((n, t['open_data'].get('sources', {})) for n, t in F.items()), 'source'), 'towns': {n: t['open_data']['town'] for n, t in F.items()}}

def pages(data):
    """The pages that the nightly checks open for the towns."""
    return _joined({}, ((n, t.get('pages', {})) for n, t in files(data).items()), 'page')

def across(data):
    """The stretches of each town that lie in the next municipality or along the boundary with it (fetch_next_towns.py): {stretch: ("next_town" or "edge_town", number of the municipality)},
    and for each town what those municipalities are called, {number: {el, en, and town where it is on the map}}."""
    d = _json(f'{data}/streets_next_town.json'); told = {}
    for town, x in d['towns'].items():
        told[town] = {n: d['municipalities'][n] for k in x.values() for n in k}
    return {i: (f"{'next' if k == 'in' else 'edge'}_town", n) for x in d['towns'].values() for k, v in x.items() for n, ids in v.items() for i in ids}, told

def inside(data, rows):
    """The stretches that count for the town: without those that lie in the next municipality. rows: stretches of the town's file or of the open dataset."""
    out = _outside(data)
    return [x for x in rows if (x['id'] if 'id' in x else x['properties']['id']) not in out]

@functools.cache
def _outside(data): return {i for i, (kind, _) in across(data)[0].items() if kind == 'next_town'}

@functools.cache
def rebuilt(data):
    """The stretches where a dated source says that works on the sidewalks ended after the town's widths were recorded (data/rebuilt/<town>.json, see README, "Rebuilt since"): {stretch: its work}.
    Their widths stay as they were recorded, and no list of what to fix first, no ranking of the worst and no letter counts them. "n" is the number of the work in its town, from 1, and "town" its file."""
    out = {}
    for name in sorted(os.listdir(f'{data}/rebuilt')) if os.path.isdir(f'{data}/rebuilt') else ():
        for n, work in enumerate(_json(f'{data}/rebuilt/{name}')['works'], 1):
            for i in work['ids']:
                if i in out: sys.exit(f'data/rebuilt/{name} has the stretch {i} twice.')
                out[i] = {**work, 'town': name[:-5], 'n': n}
    return out

@functools.cache
def changed(data):
    """The stretches where works began or the traffic changed after the widths were recorded, and no source says that new sidewalks are finished (data/changed/<town>.json): {stretch: (town, what)}.
    The card says what changed, in the text changed.<what>. Unlike rebuilt(), this takes the stretch out of no list and changes no width."""
    out = {}
    for name in sorted(os.listdir(f'{data}/changed')):
        for what, ids in _json(f'{data}/changed/{name}').items():
            for i in ids:
                if i in out: sys.exit(f'data/changed/{name} has the stretch {i} twice.')
                out[i] = (name[:-5], what)
    return out

def before_works(record, rebuilt):
    """Whether this crossing or ramp is at a stretch that was rebuilt since (rebuilt() above), also at the corner of another street. Its ramps may be new by now, so no letter, list or route counts them."""
    return any(i in rebuilt for i in record['properties']['stretches'])

def finished(work, texts, lang):
    """The sentence about a work for the card of a street, with a link to its source."""
    year, month = work['done'].split('-')
    link = lambda url, name: f'<a href="{html.escape(url)}">{html.escape(name)}</a>'; named = work.get('named')
    return (texts['rebuilt.' + ('part' if work['part'] else 'here')][lang].replace('{when}', f"{texts['rebuilt.month.' + month][lang]} {year}").replace('{source}', link(work['url'], work['source'][lang]))
            + (' ' + texts['rebuilt.named'][lang].replace('{source}', link(named['url'], named[lang])) if named else ''))

def works(data, stretches):
    """How many works on sidewalks after the recording lie on these stretches: the streets of data/rebuilt/."""
    return len({(w['town'], w['n']) for s in stretches if (w := rebuilt(data).get(s['id']))})

def counted(n, texts, lang):
    """n: from works(). What stands beside a share that still counts streets rebuilt after the recording, or nothing where there are none. Fit.since() in site/fit.js says the same."""
    return texts['rebuilt.counted' if n > 1 else 'rebuilt.counted_one'][lang].replace('{n}', str(n)) if n else ''

def letters(data):
    """Where the letter to the municipality goes, for each town that has it."""
    return {n: t['letter'] for n, t in files(data).items() if 'letter' in t}

def findings(data):
    """What the municipality's own plan says about its sidewalks, for each town that has it."""
    return {n: t['finding'] for n, t in files(data).items() if 'finding' in t}

def access_plans(data):
    """What is known of the municipality's accessibility plan, for each town that has it: what the page needs of it."""
    return {n: {k: t['access_plan'][k] for k in ('approved', 'report', 'en', 'el', 'url') if k in t['access_plan']} for n, t in files(data).items() if 'access_plan' in t}

def unchecked(data):
    """Those of the pages that no program can open, and why."""
    found = _joined({}, ((n, t.get('unchecked', {})) for n, t in files(data).items()), 'unchecked page'); stray = sorted(set(found) - set(pages(data)))
    if stray: sys.exit(f'"unchecked" names a page that no town has: {stray[0]}')
    return found

def municipality_id(name): return re.sub('[^a-z]+', '-', name.lower()).strip('-')

def municipalities(data):
    """The names, in English and Greek, of every municipality whose sources were looked for (data/inventory/), on the map or not."""
    found = {}
    for n in sorted(os.listdir(f'{data}/inventory')):
        if not n.endswith('.json'): continue
        for m in _json(f'{data}/inventory/{n}'):
            town = municipality_id(m['municipality'])
            if town in found: sys.exit(f'data/inventory/ has {m["municipality"]} twice.')
            found[town] = [m['municipality'], m['municipality_el']]
    return found

def all_municipalities(data):
    """The names, in English and Greek, of all municipalities of Greece that a visitor can miss. Athens and Heraklion are on the map without a line in data/inventory/, so they are left out."""
    found, here = municipalities(data), files(data)
    for n, m in _json(f'{data}/municipalities.json')['municipalities'].items():
        if n not in here: found.setdefault(n, [m['en'], m['el']])
    return found

def _features(page):
    """The texts of each feature that has a file of its own, site/text/<feature>.json. Every key starts with the feature's name, so two features never use the same one."""
    found = {}
    for n in sorted(os.listdir(f'{page}/text')) if os.path.isdir(f'{page}/text') else []:
        if not n.endswith('.json'): continue
        T = _json(f'{page}/text/{n}'); stray = [k for k in T if not k.startswith(n[:-5] + '.')]
        if stray: sys.exit(f'site/text/{n} has a text that does not start with "{n[:-5]}.": {stray[0]}')
        found.update(T)
    return found

def features(data, page):
    """The features in site/features/, by name, as the first line of each file describes them (see site/features.js), and the texts of each."""
    found, words = {}, _features(page); known = files(data); views = {v for t in towns(data).values() for v in t['views']}
    for n in sorted(os.listdir(f'{page}/features')) if os.path.isdir(f'{page}/features') else []:
        name, where = n[:-3], f'site/features/{n}'
        if not n.endswith('.js'): sys.exit(f'{where} is not a script.')
        with open(f'{page}/features/{n}', encoding='utf8') as f: first = f.readline()
        try: f = json.loads(first.removeprefix('//'))
        except ValueError: f = None
        if not isinstance(f, dict) or not first.startswith('//'): sys.exit(f'{where} does not say in its first line where it belongs. The start of site/features.js explains it.')
        if set(f) - {'on', 'view', 'towns', 'needs', 'first', 'open', 'act'} or not isinstance(f.get('on'), list) or not f['on'] or set(f['on']) - {'problem', 'map', 'town', 'area', 'street'}: sys.exit(f'{where} has a first line that site/features.js does not know: {first.strip()}')
        if 'view' in f and f['view'] not in views: sys.exit(f'{where} asks for the view {f["view"]}, which no town has.')
        if 'towns' in f and (not isinstance(f['towns'], list) or set(f['towns']) - set(known)): sys.exit(f'{where} names a town that is not on the map.')
        if 'needs' in f and f['needs'] != 'offline' and (f['needs'] not in ('narrow', 'doubt', 'measured', 'checked') or f['on'] != ['street'] and not (f['needs'] == 'checked' and 'street' in f['on'])): sys.exit(f'{where} may only need "offline", or "narrow", "doubt", "measured" or "checked", and those only under a street.')
        text = {k: v for k, v in words.items() if k.startswith(name + '.')}; titles = [name + {'problem': '.title', 'map': '.map', 'town': '.title', 'area': '.title', 'street': '.street'}[on] for on in f['on']]
        for k in titles:
            if k not in text: sys.exit(f'{where} needs the text {k} in site/text/{name}.json.')
        found[name] = {**f, 'text': {k: text[k] for k in titles}}, {k: v for k, v in text.items() if k not in titles}
    return dict(sorted(found.items(), key=lambda x: not x[1][0].pop('first', False)))

def texts(data, page):
    """All the page's texts. The description of the open dataset names every town, and the start page counts them."""
    shared = _json(f'{page}/text.json'); own = _features(page); twice = sorted(set(shared) & set(own))
    if twice: sys.exit(f'site/text.json and site/text/ both have the text {twice[0]}.')
    F = files(data); T = _joined({**shared, **own}, ((n, t['text']) for n, t in F.items()), 'text')
    groups = {g: [F[n]['described'] for n in _by(F, 'described') if F[n]['described']['in'] == g] for g in ('whole', 'part', 'crete', 'planned')}
    def names(group, lang):
        found = [d[lang] for d in groups[group]]
        if group == 'whole' or len(found) < 2: return ', '.join(found)
        return ', '.join(found[:-1]) + {'en': ' and ', 'el': ' και '}[lang] + found[-1]
    fill = lambda key, words: {lang: re.sub(r'\{(\w+)\}', lambda m: words(m[1], lang), t) for lang, t in T[key].items()}
    T['description'] = fill('description', names)
    for key in ('start.lead', 'search.description'):
        if key in T: T[key] = fill(key, lambda _, lang: str(len(F)))
    return T

def _section(town, about):
    small = about.get('small', []); line = lambda k: f'<p{" class=" + chr(34) + "s" + chr(34) if k in small else ""} data-t="{k}"></p>'
    return f'<div id="about-{town}" hidden>' + '\n'.join(x for part in ('from', 'read') for x in [f'<h2 data-t="{part}.title"></h2>', *map(line, about[part])]) + '</div>\n'

def _html(page_dir, sections):
    with open(f'{page_dir}/index.html', encoding='utf8') as f: html = f.read()
    assert html.count('<!-- towns -->\n') == 1
    return html.replace('<!-- towns -->\n', sections)

def page(data, page_dir):
    """index.html with the section about each town in its place."""
    return _html(page_dir, ''.join(_section(n, t['about']) for n, t in files(data).items() if 'about' in t))

def split(data, page_dir):
    """index.html without what only one town needs, and that for each town: its texts and its section. The page fetches them with the town."""
    F = files(data); T = texts(data, page_dir); shared = _json(f'{page_dir}/text.json'); own = {}
    for town, t in F.items():
        if 'file' not in t['map']: continue            # the page opens with these
        about = t['map']['about']; html = _section(about, F[about]['about']) if about in F and 'about' in F[about] else ''
        keys = {k for n in {town, about} & set(F) for k in F[n]['text']} | set(re.findall('data-t="([^"]+)"', html))
        if 'walk' in t['map']['views']: keys |= {k for k in T if re.fullmatch(r'brief\.\w+', k)}      # the words of site/brief.js, which comes with the town too
        if 'visits' in t['map']: keys |= {k for k in T if re.fullmatch(r'visits\.\w+|fit\.(squeezed\w*|wide\w*|note_part)', k)}      # what a plan's text says after visits, on the cards of this town only
        if t['map'].get('state') == 'obstacles': keys |= {k for k in T if k.startswith('state.obstacles_')}      # the same for a plan's map of obstacles
        if t['map'].get('state') == 'quality': keys |= {k for k in T if k.startswith('state.quality_')}      # and for its map of the condition
        if t['map'].get('state') == 'surveyed': keys.add('state.obstacles_furniture')      # and for the one word of the survey of Orestiada
        if {'state', 'visits'} & set(t['map']) or 'obstacles' in t['map']['views'] or any(k.startswith('way.') for k in F[town]['text']): keys |= {k for k in T if re.fullmatch(r'fit\.(squeezed\w*|wide|note_part|note_marked)', k)}      # a source marks what is in the way on a sidewalk (inWay in site/fit.js)
        own[town] = {'about': about, 'html': html, 'text': {k: T[k] for k in sorted(keys - set(shared))}}
    return _html(page_dir, ''), own
