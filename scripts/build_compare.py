"""Write the page that compares towns, <out_dir>/compare.html, from the open dataset that build_open_data.py has just written.
scripts/build_site.py runs it, so a new town is on the page by itself: ranked when it can be compared, else listed with the reason.

A town is ranked only against towns where the same thing was measured:
- its widths come from a survey, not from planned lines or from distances measured on a drawing;
- the survey covers the same kind of area: "whole" or "centre". A town's file says which in "compare", see town_files.py;
- at least LEAST km of streets were read, and at least HALF of the length of its street sides;
- its classes say on which side of the limit every width is. A class of 1.0-2.0 m says nothing about 1.5 m.
Shares are of the length of street sides that were read, never of the town. Pedestrian streets and steps need no sidewalk and are left out.
Towns that differ by MARGIN points or less share a place: read again from their own plans, the same towns differ by about 4 points.
A town that is ranked at the first limit also gets a grade from A to F: scripts/build_grades.py has the rule.
"""
import html, json, re
import again, build_grades, own_finding, page_folds, town_files
from address import SITE
from page_folds import fold, folds, tabs
from figures import figure, put

LIMITS, LEAST, HALF, MARGIN = (1.5, 1.0), 10, .5, 5
AREAS = ('whole', 'centre')

def measure(stretches):
    """Metres of street sides: all, read, without a sidewalk, and for each limit those under it and those that a class leaves open."""
    m = {'all': 0, 'read': 0, 'none': 0, 'roads': 0, 'under': dict.fromkeys(LIMITS, 0), 'open': dict.fromkeys(LIMITS, 0), 'other': 0, 'sources': set()}
    for s in stretches:
        if s['on_foot']: continue
        if any((w['part'], w['state']) == ('road', 'existing') for w in s['widths']): m['roads'] += s['length_m']
        for side in ('left', 'right'):
            n = s['length_m']; m['all'] += n
            found = [w for w in s['widths'] if (w['part'], w['side'], w['state']) == ('sidewalk', side, 'existing')]
            w = next((w for w in found if w['kind'] == 'surveyed'), None)
            if not w:
                m['other'] += n if found else 0
                continue
            m['read'] += n; m['sources'].add(w['source'])
            if w['figure'] == 'none': m['none'] += n; continue
            low, high = w['min_m'], w['max_m']
            for limit in LIMITS:
                # a class ends just below its upper end, a figure in metres is the width itself
                if high is not None and (high < limit or high == limit and w['figure'] == 'class'): m['under'][limit] += n
                elif low is None or low < limit: m['open'][limit] += n
    return m

def why_not(m, area, own):
    """Why a town is in no ranking whatever the limit: the key of a text, or None."""
    if not m['read']: return 'drawing' if m['other'] else 'roads' if m['roads'] else 'own' if own else 'planned'
    if own: return 'own'
    if area not in AREAS: return 'part'
    if m['read'] / 2000 < LEAST: return 'little'
    if m['read'] / m['all'] < HALF: return 'unread'

def places(shares):
    """A town's place is one more than the number of towns that are clearly worse."""
    return [1 + sum(other - s > MARGIN for other in shares) for s in shares]

def rank(towns):
    """(rankings, reasons). towns: by name, with "m" from measure(), "area" and "own", the town's own reason to stay out."""
    reasons = {n: why_not(t['m'], t['area'], t['own']) for n, t in towns.items()}
    fit = {n: t for n, t in towns.items() if not reasons[n]}
    lists, ranked = [], set()
    for limit in LIMITS:
        for area in AREAS:
            clear = {n: t for n, t in fit.items() if t['area'] == area and t['m']['open'][limit] < .01 * t['m']['read']}
            # the second limit is for towns that the first cannot take
            if len(clear) < 2 or limit != LIMITS[0] and set(clear) <= ranked: continue
            share = {n: 100 * (t['m']['none'] + t['m']['under'][limit]) / t['m']['read'] for n, t in clear.items()}
            order = sorted(clear, key=lambda n: (-share[n], n))
            lists.append({'limit': limit, 'area': area, 'towns': [{'town': n, 'share': share[n], 'none': 100 * clear[n]['m']['none'] / clear[n]['m']['read'], 'place': p} for n, p in zip(order, places([share[n] for n in order]))]})
            ranked |= set(clear)
    for n, t in fit.items():
        if n not in ranked: reasons[n] = 'classes' if t['m']['open'][LIMITS[0]] >= .01 * t['m']['read'] else 'alone'
    return lists, {n: r for n, r in reasons.items() if r}

def load(data, out):
    base, files = f'{out}/data/v1', town_files.files(data)
    with open(f'{base}/index.json', encoding='utf8') as f: index = json.load(f)
    towns = {}
    for n, t in files.items():
        stretches = town_files.inside(data, again.read(f'{base}/towns/{n}.json')['stretches']); m = measure(stretches)
        c = t.get('compare', {})
        towns[n] = {'m': m, 'since': town_files.works(data, stretches), 'area': c.get('area', 'whole' if t['described']['in'] == 'whole' else 'part'), 'own': c.get('why'), 'note': c.get('note'), 'finding': t.get('finding'), 'year': t['map'].get('surveyed'),
                    'name': index['towns'][n]['name'], 'coverage': index['towns'][n]['coverage'], 'sources': [index['sources'][s] for s in sorted(m['sources'])]}
    return towns, index['built_on']

def build(data, page, out, preview, worst=()):
    """worst: the towns that have a list of their worst streets, from build_worst.py."""
    towns, day = load(data, out)
    texts = town_files.texts(data, page)
    lists, reasons = rank(towns)
    given = build_grades.build(data, page, out, towns, lists, {n: {l: no_grade(texts, towns, reasons, n, l) for l in ('en', 'el')} for n in towns}, preview)
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, towns, lists, reasons, given, l, day, worst)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/compare.html', encoding='utf8') as f: template = page_folds.into(f.read())
    fill = {'TITLE': texts['compare.title']['en'], 'DESCRIPTION': texts['compare.lead']['en'], 'SITE': SITE, 'CONTENT': main,
            'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
    with open(f'{out}/compare.html', 'w', encoding='utf8') as f:
        f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]] if x[1] == 'CONTENT' else html.escape(fill[x[1]]), template))

def why(texts, towns, n, reason, lang):
    """Why a town is not ranked, in words."""
    if reason == 'own': return towns[n]['own'][lang]
    return build_grades.B.words({'why': texts['compare.why.' + reason]}, lang, 'why', {'least': LEAST, 'first': LIMITS[0]})

def no_grade(texts, towns, reasons, n, lang):
    """Why a town has no grade. One that is ranked at the second limit only has classes that do not split at the first."""
    m = towns[n]['m']
    if reasons.get(n, 'classes') == 'classes': return build_grades.between(texts, lang, m)
    return texts['grades.none'][lang].replace('{why}', why(texts, towns, n, reasons[n], lang))

def content(texts, towns, lists, reasons, given, lang, day, worst):
    esc = html.escape
    def T(key, **v): return put(texts[f'compare.{key}'][lang], lang, v)
    G = lambda key, **v: build_grades.words(texts, lang, key, **v)
    num = lambda v, d=0: figure(v, lang, d)
    name = lambda n: towns[n]['name'][lang]
    link = lambda n: f'<a href="./#{n}">{esc(name(n))}</a>'
    today = '/'.join(reversed(day.split('-'))) if lang == 'el' else day
    ranked = {t['town'] for l in lists for t in l['towns']}
    out = [f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p>{tabs("compare", texts, lang)}<h1>{esc(T("title"))}</h1><p>{esc(T("lead"))}</p><p><b>{esc(G("lead"))}</b> {esc(build_grades.rule(texts, lang))}</p>']
    second, seen, colours = '', set(), None      # colours: the limit that the last key was written for
    for l in lists:
        limit, at = num(l['limit'], 1), f"{l['area']}-{num(l['limit'], 1).replace(',', '.')}"
        out.append(f'<section><h2 id="{at}-{lang}">{esc(T(l["area"], limit=limit))}</h2>')
        if l['limit'] != LIMITS[0]:
            late = [n for n in (t['town'] for t in l['towns']) if towns[n]['m']['open'][LIMITS[0]] >= .01 * towns[n]['m']['read']]
            second = (f'<p>{esc(T("second", towns=", ".join(map(name, late)), first=num(LIMITS[0], 1), limit=limit))}</p>')
        if l['limit'] != colours: out.append(f'<p class="s key"><span><i class="none"></i>{esc(T("none"))}</span><span><i class="under"></i>{esc(T("under", limit=limit))}</span><span><i></i>{esc(T("wider", limit=limit))}</span></p>')
        colours = l['limit']; out.append('<ol>')
        for r in l['towns']:
            t = towns[r['town']]; m = t['m']; total, none = round(r['share']), round(r['none'])
            shares = T('shares', none=none, under=total - none, wider=100 - total, limit=limit)
            source = ', '.join(f'<a href="{esc(s["url"])}">{esc(s["title" if lang == "en" else "title_el"])}</a>' for s in t['sources'])
            n, g = r['town'], given[r['town']][lang]; own = '' if n in seen else f' id="{n}-{lang}"'; seen.add(n)      # a link to a town leads to the first list that has it
            graded = l['limit'] == build_grades.LIMIT; mark = f'<span class="grade" aria-label="{esc(G("grade"))} {g["grade"]}">{g["grade"]}</span>' if graded else ''
            card = '' if not graded else (f'<p><img src="/{esc(g["file"])}" width="1200" height="630" loading="lazy" alt="{esc(g["alt"])}"></p><p><a href="/{esc(g["file"].split("?")[0])}" download="{n}-grade.png">{esc(G("save"))}</a></p>')
            note = f'<p>{esc(t["note"][lang])}</p>' if graded and t['note'] else ''
            if graded: note = own_finding.line(texts, t['finding'], lang) + note
            if t['since']: note += f'<p class="since">{esc(town_files.counted(t["since"], texts, lang))}</p>'
            if not graded and 'why' in g: card = f'<p>{esc(g["why"])}</p>'
            if n in worst: card = f'<p><a href="/worst/{n}">{esc(texts["worst.link"][lang])}</a></p>{card}'
            out.append(f'<li data-town="{n}"{own}><details class="fold"><summary><span class="place">{r["place"]}</span><h3>{esc(name(r["town"]))}</h3>{mark}<b>{num(total)}%</b>'
                       f'<span class="bar" aria-hidden="true"><i class="none" style="width:{none}%"></i><i class="under" style="width:{total - none}%"></i></span></summary><div>'
                       f'<p>{esc(shares)}</p><div class="mine"></div>{note}{card}<p class="s">{esc(t["coverage"][lang])} {esc(T("read", read=num(m["read"] / 1000, 1), all=num(m["all"] / 1000, 1), share=round(100 * m["read"] / m["all"]), year=t["year"] if (t["year"] or "").isdigit() else T("undated")))} {source}</p><p><a href="./#{r["town"]}">{esc(texts["fold.map"][lang])}</a></p></div></details></li>')
        out.append('</ol>')
        if len({r['place'] for r in l['towns']}) < len(l['towns']): out.append(f'<p class="s">{esc(T("shared", n=MARGIN))}</p>')
        quote = T('quote.' + l['area'], limit=limit, towns=', '.join(f"{name(r['town'])} {round(r['share'])}% ({towns[r['town']]['year'] if (towns[r['town']]['year'] or '').isdigit() else T('undated')})" for r in l['towns']))
        out.append(fold(esc(texts['fold.quote'][lang]), f'<blockquote><p>{esc(quote)}</p><p class="s">{esc(T("credit", day=today))} {SITE}/compare</p></blockquote><button class="copy" data-done="{esc(T("copied"))}" data-failed="{esc(T("failed"))}">{esc(T("copy"))}</button>', 3, of='data-quote') + '</section>')
    read = second + '<ul>' + ''.join(f'<li>{esc(T("note." + k, n=MARGIN))}</li>' for k in ('share', 'unknown', 'clear', 'method', 'margin')) + ''.join(f'<li>{esc(G("note." + k))}</li>' for k in ('what', 'who', 'near')) + '</ul>'
    left = f'<p>{esc(T("out_lead"))}</p><div class="mine"></div><dl>'
    for n, r in reasons.items():
        if r == 'planned': continue
        left += (f'<dt>{link(n)}</dt><dd data-town="{n}">{esc(why(texts, towns, n, r, lang))} <span class="s">{esc(towns[n]["coverage"][lang])}</span></dd>')
    left += '</dl>'
    planned = [n for n, r in reasons.items() if r == 'planned']
    if planned: left += (f'<h3>{esc(T("planned"))}</h3><p>{esc(T("why.planned"))}</p><p id="planned-{lang}">{", ".join(map(link, planned))}</p>')
    out.append(folds(fold(esc(T('read_title')), f'<p>{esc(T("count", n=len(ranked), all=len(towns)))}</p>' + read), fold(esc(T('out')), left, figure=len(reasons))))
    out.append(f'<p class="s">{esc(T("built", day=today))} <a href="data">{esc(texts["compare.data"][lang])}</a></p>')
    return '\n'.join(out)
