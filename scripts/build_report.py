"""Write what the report of a town (site/report.js) says about its schools and health services, <out_dir>/<town>-<schools|health>-beside.json.

The figures and the lists are those of the pages /schools and /health: build_schools.py and build_health.py work them out once and hand them to save().
A town whose terms keep its widths from being joined with OpenStreetMap in one file is on neither page, and its file says so: {"closed": true}.

{"about": {en, el}, "rows": [{"name", "part", "streets": [[name of the street, or {en, el} saying where one without a name is, {en, el} with the widths of its two sides]]}]}
part is the district of the place, for Athens. A town where none could be judged has an empty file, {}.
"""
import json
import build_stops as B, nameless

LANGS = ('en', 'el')

def save(out, page, texts, towns, closed):
    """The file of each town for one of the two pages."""
    for town in {**towns, **closed}:
        count = town in towns and towns[town]['count']
        held = {'closed': True} if town in closed else _about(page, texts, towns[town]) if count['listed'] + count['fine'] else {}
        with open(f'{out}/{town}-{page}-beside.json', 'w', encoding='utf8') as f: json.dump(held, f, ensure_ascii=False, separators=(',', ':'))

def _said(texts, both, sides, lang):
    """The widths of the two sides of a street, said once where they are the same."""
    widths = {both([s]).split(': ', 1)[1] for s in sides}
    return f"{texts['stops.side.both'][lang]}: {widths.pop()}" if len(sides) > 1 == len(widths) else both(sides)

def _about(page, texts, t):
    count = t['count']; says = {l: B.words(texts, page, l) for l in LANGS}
    return {'about': {l: T('town', n=len(t['listed']), all=count['listed'] + count['fine'], unknown=count['unknown'], limit=num(t['limit'])) for l, (T, num, *_) in says.items()},
            'rows': [{'name': x['name'], **({'part': t['part'][x['streets'][0][0]['id']]} if 'part' in t else {}),
                      'streets': [[nameless.called(s), {l: _said(texts, both, sides, l) for l, (*_, both) in says.items()}] for s, sides in x['streets']]} for x in t['listed']]}
