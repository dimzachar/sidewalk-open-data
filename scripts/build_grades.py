"""The grade of a town's sidewalks, A to F, and its picture. scripts/build_compare.py runs it with every build, so a new town needs nothing here.

The rule, the same for every town: the share of the measured street sides that have no sidewalk, or one under LIMIT m, as /compare ranks it.
A is up to 10%, B up to 25%, C up to 50%, D up to 75% and F above that. The share is rounded first, so that anyone can check the grade with the figure beside it.

- A town gets a grade only when /compare could rank it at LIMIT: a survey of today's widths, of the whole town or its centre, long enough, in classes that split at LIMIT.
  Every other town gets the reason and no letter. Never bend the rule so that the grades come out more evenly, or so that a well-known town gets one.
- The grade is about widths. It says nothing about obstacles, about the state of the paving, or about who is to blame.

It writes  pictures/<town>-grade.json        {language: {grade, file, say, alt, own, note}}, or {language: {why}}, for site/features/town-grade.js
           pictures/<town>-grade-<el|en>.png  the picture
           grade/<town>.html                  the address to send to people: apps read its picture, and a browser goes on to the town's place on /compare
"""
import hashlib, html, json, os
import build_town_pictures as B, kept_pictures, own_finding, town_files
from address import SITE
from for_engines import NOINDEX

LIMIT, SCALE = 1.5, (('A', 10), ('B', 25), ('C', 50), ('D', 75), ('F', 100))      # metres, and the largest share in percent that still gets the letter

def letter(share): return next(l for l, most in SCALE if round(share) <= most)

def shares(m):
    """The smallest and the largest share that the survey allows, in percent. They differ where a class lies on both sides of the limit."""
    low = m['none'] + m['under'][LIMIT]
    return 100 * low / m['read'], 100 * (low + m['open'][LIMIT]) / m['read']

def grades(towns, lists):
    """{town: (grade, share)} of the towns that are ranked at LIMIT."""
    return {r['town']: (letter(r['share']), r['share']) for l in lists if l['limit'] == LIMIT for r in l['towns']}

def words(T, lang, key, **values): return B.words(T, lang, f'grades.{key}', values)

def rule(T, lang): return words(T, lang, 'rule', w=LIMIT, **{l: most for l, most in SCALE})

def between(T, lang, m):
    """Why a town whose classes do not split at LIMIT has no grade."""
    low, high = shares(m)
    return words(T, lang, 'classes', w=LIMIT, low=round(low), high=round(high), best=letter(low), worst=letter(high))

def card(T, lang, town, t, grade, share, m, credit):
    """What the picture says. t: the town as build_compare.load() gives it, m: its map from build_town_pictures.measure()."""
    year = words(T, lang, 'year', y=t['year']) if (t['year'] or '').isdigit() else words(T, lang, 'undated')
    known = words(T, lang, 'known', read=('km', t['m']['read'] / 1000), all=('km', t['m']['all'] / 1000), year=year)
    return {'name': t['name'][lang], 'in': words(T, lang, t['area']), 'figure': grade, 'say': words(T, lang, 'say', n=round(share), w=LIMIT), 'band': '',
            'scale': [(l, f'≤ {most}%' if l != 'F' else f'> {SCALE[-2][1]}%') for l, most in SCALE], 'keys': B.said(T, lang, town, m, '')['keys'], 'note': f"{known} {words(T, lang, 'about')}", 'credit': credit}

def build(data, page, out, towns, lists, reasons, preview):
    """reasons: {town: {language: why it has no grade}}. preview: the function of build_site.py that writes what apps read. Gives {town: what its .json says}."""
    T, C, files, told = town_files.texts(data, page), B.palette(page), town_files.towns(data), {}
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: about = json.load(f)['towns']
    units = {k: T[k] for k in ('km', 'm')}; host = SITE.split('://')[1]; os.makedirs(f'{out}/grade', exist_ok=True); os.makedirs(f'{out}/pictures', exist_ok=True)
    for town, (grade, share) in grades(towns, lists).items():
        with open(f'{out}/data/v1/towns/{town}.json', encoding='utf8') as f: m = B.measure(town, files[town], town_files.inside(data, json.load(f)['stretches']))
        a = about[town]; told[town] = {}; own = towns[town]['finding']
        for lang in B.LANGS:
            x = card(T, lang, town, towns[town], grade, share, m, f"{a['credit'][lang].rstrip('.')}.{' ' + a['licence'] + '.' if a['licence'] else ''}"); file = f'pictures/{town}-grade-{lang}.png'
            kept_pictures.save(f'{out}/{file}', lambda: B.picture(x, *B.chart(m['lines'], C), C, units, lang, host), x, m['lines'], C, units, lang, host)
            with open(f'{out}/{file}', 'rb') as f: version = hashlib.sha256(f.read()).hexdigest()[:8]
            title = words(T, lang, 'title', town=x['name'], grade=grade)
            told[town][lang] = {'grade': grade, 'file': f'{file}?v={version}', 'say': f"{title}. {x['say'].rstrip('.')}.", 'alt': f"{title}. {x['in']}. {x['say'].rstrip('.')}. {rule(T, lang)} {x['note']} {x['credit']}", **({'own': own_finding.said(own, lang)} if own else {}), **({'note': towns[town]['note'][lang]} if towns[town]['note'] else {})}
        x, title, to = told[town]['el'], words(T, 'el', 'title', town=towns[town]['name']['el'], grade=grade), f'../compare#{town}'
        with open(f'{out}/grade/{town}.html', 'w', encoding='utf8') as o: o.write(f'''<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>{NOINDEX}
<meta name="description" content="{html.escape(x['say'])}">
{preview(title, ' '.join([x['say'], *([x['own']] if own else [])]), x)}<script>location.replace('{to}')</script></head><body><p><a href="{to}">{T['grades.open']['el']} / {T['grades.open']['en']}</a></p></body></html>
''')
    for town in towns:
        told.setdefault(town, {lang: {'why': reasons.get(town, {}).get(lang)} for lang in B.LANGS})
        with open(f'{out}/pictures/{town}-grade.json', 'w', encoding='utf8') as f: json.dump(told[town], f, ensure_ascii=False, separators=(',', ':'))
    return told
