"""The works that a town's accessibility plan proposes, from data/proposed/<town>.json, for the fold-out "Works that the town's plan proposes" (site/features/proposed.js), the letter about a street
(site/features/ask-town.js) and the question for the municipal council (build_question.py). scripts/read_xanthi_plan.py makes the data and says what is in it. scripts/build_site.py runs this.

They are proposals. No source here says what was built, so no text says "built" or "not built": the letter and the question ask. They are in no file of the open dataset, because the terms allow no altered version.
"""
import json, math, os
import town_files

def metres(xy):
    """The length of a line in degrees, for Greece's north: Xanthi lies at 41.13."""
    q = [(x * 111320 * math.cos(math.radians(41.13)), y * 111050) for x, y in xy]; return sum(math.dist(a, b) for a, b in zip(q, q[1:]))

def load(data, town):
    path = f'{data}/proposed/{town}.json'
    if not os.path.exists(path): return None
    with open(path, encoding='utf8') as f: return json.load(f)

def figures(d):
    """{kind: kilometres of its lines, or the number of its points}"""
    return {**{k: round(sum(metres(x['xy']) for x in d['lines'] if x['k'] == k) / 1000, 1) for k in d['kinds'] if k not in d['points']}, **{k: len(v) for k, v in d['points'].items()}}

def letter(d, texts, street, lang):
    """What the letter about this street says of the works that the maps show along it."""
    # a semicolon is the Greek question mark
    T = lambda key: texts[f'proposed.{key}'][lang]; low = lambda s: s[0].lower() + s[1:]; works = [low(T(k)) for k in street['kinds']] + ([T('ramps').replace('{n}', str(street['ramps']))] if street['ramps'] else [])
    return T('letter').replace('{works}', (' · ' if lang == 'el' else '; ').join(works)).replace('{url}', d['plan']['page'])

def said(d, lang):
    """The figures of the question for the council, as its text wants them."""
    n = figures(d); comma = lambda v: f'{v:g}'.replace('.', ',') if lang == 'el' else f'{v:g}'
    return {'new': comma(n['new']), 'improve': comma(n['improve']), 'ramps': n['ramp']}

def build(data, page, town):
    d = load(data, town)
    if not d: return None
    texts, n = town_files.texts(data, page), figures(d)
    return {'plan': d['plan'], 'kinds': {k: {'colour': x['colour'], 'n': n[k]} for k, x in d['kinds'].items()}, 'lines': d['lines'], 'points': d['points'],
            'streets': [{'name': s, **x, 'letter': {lang: letter(d, texts, x, lang) for lang in ('el', 'en')}} for s, x in d['streets'].items()]}
