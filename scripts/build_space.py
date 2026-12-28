"""Write the page that shows how streets are shared between road and sidewalk, <out_dir>/space.html, from the open dataset that build_open_data.py has just written.
scripts/build_site.py runs it, so a new town is on the page by itself: with a figure when it has one, else in the list below.

- A stretch counts only where the road and both sidewalks have exact widths (a figure or its two ends in metres, never a class) from the same kind of source.
- Where a town's sidewalks are given in classes, the only exact ones are those that do not exist. They would make the share 0%, so that kind of source does not count.
- Pedestrian streets and steps have no road beside a sidewalk and are left out.
- The share is sidewalk surface by street surface: the sum of length times width, not the average of the streets' shares.
- Where the source gives the narrowest and widest point, the share is a range: all sidewalks at their narrowest, and all at their widest.
- "Is there room for proper sidewalks?" counts what room.py finds, over all towns together and for each town from LEAST km. There classes count too, at their worst.
- A town has a figure from LEAST km. Nothing is ranked: a survey, a survey of main streets and distances on a drawing are not alike. Towns are listed by name, by kind of source.
"""
import html, json, re, unicodedata
import page_folds, room, town_files
from address import SITE
from page_folds import fold, folds, tabs

KINDS, LEAST = ('surveyed', 'study', 'outline'), 10

def measure(stretches):
    """The town's best covered kind of source: metres of street, and surface at the low and the high end. None where no stretch has all three widths."""
    streets = [s for s in stretches if not s['on_foot']]
    best = None
    for kind in KINDS:
        widths = [[w for w in s['widths'] if (w['state'], w['kind']) == ('existing', kind)] for s in streets]
        if any(w['part'] == 'sidewalk' and w['figure'] == 'class' for found in widths for w in found): continue
        m = {'kind': kind, 'all': sum(s['length_m'] for s in streets), 'read': 0, 'walk': [0, 0], 'road': [0, 0], 'sources': set()}
        for s, found in zip(streets, widths):
            road, walk = ([w for w in found if w['part'] == part] for part in ('road', 'sidewalk'))
            if len(road) != 1 or len(walk) != 2 or any(w['figure'] == 'class' or None in (w['min_m'], w['max_m']) for w in road + walk): continue
            m['read'] += s['length_m']; m['sources'] |= {w['source'] for w in road + walk}
            for part, ws in (('road', road), ('walk', walk)):
                for i, end in enumerate(('min_m', 'max_m')): m[part][i] += s['length_m'] * sum(w[end] for w in ws)
        if m['read'] and (not best or m['read'] > best['read']): best = m
    return best

def share(m):
    """The sidewalks' part of the street's width in %, at the low and the high end."""
    return tuple(100 * m['walk'][i] / (m['walk'][i] + m['road'][1 - i]) for i in (0, 1))

def load(data, out):
    base, files = f'{out}/data/v1', town_files.files(data)
    with open(f'{base}/index.json', encoding='utf8') as f: index = json.load(f)
    towns = {}
    for n, t in files.items():
        with open(f'{base}/towns/{n}.json', encoding='utf8') as f: stretches = json.load(f)['stretches']
        m = measure(stretches)
        towns[n] = {'m': m, 'room': room.count(stretches), 'note': t.get('space', {}).get('note'), 'year': t['map'].get('surveyed') or '', 'name': index['towns'][n]['name'], 'coverage': index['towns'][n]['coverage'],
                    'sources': [index['sources'][s] for s in sorted(m['sources'])] if m else []}
    return towns, index['built_on']

def has_figure(t): return bool(t['m']) and t['m']['read'] >= LEAST * 1000

def by_name(towns, names, lang):
    plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).casefold()      # Ά sorts with Α
    return sorted(names, key=lambda n: plain(towns[n]['name'][lang]))

def build(data, page, out):
    towns, day = load(data, out)
    texts = town_files.texts(data, page)
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, towns, l, day)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/space.html', encoding='utf8') as f: template = page_folds.into(f.read())
    fill = {'TITLE': texts['space.title']['en'], 'DESCRIPTION': texts['space.lead']['en'], 'SITE': SITE, 'CONTENT': main,
            'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
    with open(f'{out}/space.html', 'w', encoding='utf8') as f:
        f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]] if x[1] == 'CONTENT' else html.escape(fill[x[1]]), template))

def room_for(towns, names=None):
    """The counts of room.py in km for these towns together, or for all. "room" is what has proper sidewalks or could have them."""
    m = {k: sum(towns[n]['room'].get(k, 0) for n in names or towns) / 1000 for k in ('all', 'read', 'divided', 'already', 'fits', 'two', 'one', 'smaller', 'unsure', 'narrow')}
    return {**m, 'room': m['already'] + m['fits']}

def room_section(T, towns, name, num, lang, today):
    esc, m = html.escape, room_for(towns); counted = [n for n, t in towns.items() if t['room'].get('read')]
    def km(v, d=0): return num(v, d) if v < 1000 else f'{v:,.0f}'.replace(',', '.' if lang == 'el' else ',')
    part = lambda v, of: num(100 * v / of)
    figures = dict(share=part(m['room'], m['read']), **{k: km(m[k]) for k in ('room', 'read', 'already', 'fits', 'two', 'one')}, of=part(m['read'], m['all']))
    biggest = max(counted, key=lambda n: towns[n]['room']['read'])
    out = [f'<section id="room-{lang}"><h2>{esc(T("room.title"))}</h2><blockquote><p>{esc(T("room.quote", **figures))}</p><p>{esc(T("room.gives", **figures))}</p><p class="s">{esc(T("room.credit", day=today, of=figures["of"], town=name(biggest)))} {SITE}/space#room</p></blockquote>',
           f'<button class="copy" data-done="{esc(T("copied"))}" data-failed="{esc(T("failed"))}">{esc(T("copy"))}</button>']
    rows, big = '', [n for n in counted if towns[n]['room']['read'] >= LEAST * 1000]
    for n in by_name(towns, big, lang):
        t = room_for(towns, [n]); rows += f'<li id="room-{n}-{lang}"><b><a href="./#{n}">{esc(name(n))}</a>: {part(t["room"], t["read"])}%.</b> ' + esc(T('room.town', **{k: km(t[k], 1) for k in ('room', 'read', 'already', 'two', 'one')}, of=part(t['read'], t['all']))) + '</li>'
    small = by_name(towns, [n for n in counted if n not in big], lang)
    rows = f'<p>{esc(T("room.towns.lead"))}</p><ul>{rows}</ul>' + (f'<p class="s">{esc(T("room.small", least=LEAST, towns=", ".join(map(name, small))))}</p>' if small else '')
    parts = ''.join(f'<li><b>{km(m[k])} {esc(T("room.km"))} ({part(m[k], m["read"])}%)</b> {esc(T("room.is." + k))}</li>' for k in ('already', 'two', 'one', 'smaller', 'unsure', 'narrow'))
    law = '<a href="https://www.elinyae.gr/ethniki-nomothesia/ya-oik-ypendmeaap12496415612022-fek-6213b-7122022">' + esc(T('room.law')) + '</a>'
    how = f'<p>{esc(T("room.how.rule"))} {law}</p><ul>{parts}</ul><p>{esc(T("room.how.lead"))}</p><ul>' + ''.join(f'<li>{esc(T("room.not." + k, **v))}</li>' for k, v in (
        ('streets', {'read': figures['read'], 'all': km(m['all']), 'of': figures['of'], 'town': name(biggest), 'most': part(towns[biggest]['room']['read'] / 1000, m['read'])}),
        ('parking', {}), ('traffic', {}), ('trees', {}), ('drawing', {}), ('divided', {'km': km(m['divided'])}))) + f'</ul><p>{esc(T("room.see"))}</p>'
    return '\n'.join(out) + folds(fold(esc(T('room.towns')), rows, 3, len(big)), fold(esc(T('room.how')), how, 3)) + '</section>'

def content(texts, towns, lang, day):
    esc = html.escape
    def T(key, **v): return re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), texts[f'space.{key}'][lang])
    num = lambda v, d=0: f'{v:.{d}f}'.replace('.', ',' if lang == 'el' else '.')
    def span(low, high, d=0):
        a, b = num(low, d), num(high, d)
        return a if a == b else f'{a}–{b}'
    name = lambda n: towns[n]['name'][lang]
    link = lambda n: f'<a href="./#{n}">{esc(name(n))}</a>'
    today = '/'.join(reversed(day.split('-'))) if lang == 'el' else day
    out = [f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p>{tabs("space", texts, lang)}<h1>{esc(T("title"))}</h1><p>{esc(T("lead"))}</p>', room_section(T, towns, name, num, lang, today), f'<h2>{esc(T("shares"))}</h2><p>{esc(T("order.short"))}</p>',
           f'<p class="s key"><span><i class="walk"></i>{esc(T("walk"))}</span><span><i></i>{esc(T("road"))}</span></p>']
    shown = [n for n, t in towns.items() if has_figure(t)]
    for kind in KINDS:
        names = by_name(towns, [n for n in shown if towns[n]['m']['kind'] == kind], lang)
        if not names: continue
        out.append(f'<section><h2>{esc(T(kind))}</h2><ol>')
        for n in names:
            t = towns[n]; m = t['m']; low, high = map(round, share(m)); km = m['read'] / 1000; part = round(100 * m['read'] / m['all'])
            walk = f'{low}' if low == high else f'{low}–{high}'
            road = f'{100 - low}' if low == high else f'{100 - high}–{100 - low}'
            source = ', '.join(f'<a href="{esc(s["url"])}">{esc(s["title" if lang == "en" else "title_el"])}</a>' for s in t['sources'])
            year = t['year'] if t['year'].isdigit() else T('undated')
            out.append(f'<li id="{n}-{lang}" data-town="{n}"><details class="fold"><summary><h3>{esc(name(n))}</h3><b>{walk}%</b><span class="bar" aria-hidden="true"><i class="walk" style="width:{(low + high) / 2:g}%"></i></span></summary><div>'
                       f'<p>{esc(T("widths", walk=span(*(v / m["read"] for v in m["walk"]), 1), road=span(*(v / m["read"] for v in m["road"]), 1)))}{" " + esc(T("span")) if low != high else ""}</p>'
                       + (f'<p>{esc(t["note"][lang])}</p>' if t['note'] else '') +
                       f'<p class="s">{esc(T("read", read=num(km), all=num(m["all"] / 1000), share=part, year=year))} {esc(t["coverage"][lang])} {esc(T("source"))} {source}</p>'
                       f'<blockquote><p>{esc(T("quote", town=name(n), read=num(km), share=part, walk=walk, road=road))}</p><p class="s">{esc(T("credit." + kind, day=today))} {SITE}/space#{n}</p></blockquote>'
                       f'<button class="copy" data-done="{esc(T("copied"))}" data-failed="{esc(T("failed"))}">{esc(T("copy"))}</button><p class="on"><a href="./#{n}">{esc(texts["fold.map"][lang])}</a></p></div></details></li>')
        out.append('</ol></section>')
    read = f'<p>{esc(T("order"))}</p><ul>' + ''.join(f'<li><b>{esc(T(k))}.</b> {esc(T(k + ".about"))}</li>' for k in KINDS if any(towns[n]['m']['kind'] == k for n in shown)) + ''.join(f'<li>{esc(T("note." + k))}</li>' for k in ('share', 'streets', 'road', 'clear')) + '</ul>'
    left = f'<p>{esc(T("out_lead"))}</p>'
    for key, names in (('little', [n for n, t in towns.items() if t['m'] and not has_figure(t)]), ('none', [n for n, t in towns.items() if not t['m']])):
        if names: left += (f'<h3>{esc(T(key))}</h3><p>{esc(T(key + ".about", least=LEAST))}</p><p>{", ".join(map(link, by_name(towns, names, lang)))}</p>')
    out.append(folds(fold(esc(T("read_title")), read), fold(esc(T("out")), left, figure=len(towns) - len(shown))) + f'<p><a href="compare">{esc(T("compare"))}</a></p>')
    out.append(f'<p class="s">{esc(T("built", day=today))} <a href="data">{esc(texts["compare.data"][lang])}</a></p>')
    return '\n'.join(out)
