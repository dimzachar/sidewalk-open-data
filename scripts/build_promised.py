"""What the page needs of data/promised/<town>.json for the list "Promised, not built" (site/features/promised.js): one entry for each street, <file of the town>-promised.json.
scripts/build_site.py runs it.

data/promised/<town>.json
plan      the plan that promises: its title in both languages, address, date, pages of the works, and the page that gives the years they may take
approved  the year the plan was approved, and where that is said
later     what was said about single streets after the time was up: "narrow" with the width in cm and between which points, or "nearly" with the share of the works that is done.
          A street that is not there is shown as "not checked". Our own widths never put a street there, because they are as old as the plan
sections  [page, route, street, side, from, to, metres] for every sidewalk that the plan widens, or builds to a stated width (scripts/read_lamia_plan.py)
"""
import json, os

def load(data, town):
    path = f'{data}/promised/{town}.json'
    if not os.path.exists(path): return None
    with open(path, encoding='utf8') as f: return json.load(f)

def build(data, town):
    """{plan, approved, later, streets: [{name, m: [least, most], sections, is, ...}]}, in the order of the plan, or None for a town without such a plan."""
    d = load(data, town)
    if not d: return None
    streets = {}
    for _, _, name, _, _, _, m in d['sections']: streets.setdefault(name, []).append(m)
    said = d['later']['streets']; assert set(said) <= set(streets), 'a street that the plan does not promise anything for'
    assert d['later']['published'][:4] > str(d['approved']['year'] + d['plan']['years']), 'said before the time was up'
    return {'plan': d['plan'], 'approved': d['approved'], 'later': {k: d['later'][k] for k in ('url', 'published')},
            'streets': [{'name': n, 'm': [min(m), max(m)], 'sections': len(m), **said.get(n, {})} for n, m in streets.items()]}
