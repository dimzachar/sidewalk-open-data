"""The question about a town's sidewalks that any councillor can hand in to the municipal council, <out_dir>/<town>-question.json: {el, en}, each the
paragraphs of a plain text in the order of PARTS. scripts/build_worst.py runs it.

It counts nothing itself: the headline and what it covers are those of the town's picture (build_town_pictures.py), the streets the first FIRST of /worst/<town>. So it has the same limits: only
surveyed widths, and only towns that have such a list. Any other town has an empty file, {}, and the page shows no question there.

It always speaks of the whole town, also where a district of Athens is open, because there is one council. It asks who is responsible for a street and does not say it, because no source here does,
and it claims neither costs nor room for a wider sidewalk.
"""
import json, re
from address import SITE

PARTS = ('subject', 'headline', 'streets', 'ask', 'sources', 'sign')      # site/question.js joins them, and site/report.js leaves out the sources, which the report has at its end

def words(texts, lang, key, **v): return re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), texts[f'question.text.{key}'][lang])

def text(texts, lang, town, told, x, limit, upto):
    """told: what the town's picture says. x: what its list says in this language. limit: the width in metres, written in this language."""
    W = lambda key, **v: words(texts, lang, key, **v); numbered = lambda lines: [f'{n}. {line}' for n, line in enumerate(lines, 1)]
    return [W('subject', name=x['name']), f"{told['say'].rstrip('.')}.", '\n'.join([W('up_to' if upto else 'under', w=limit), *numbered(f"{r['name']}: {r['bad']} {x['m']}" for r in x['rows'])]),
            '\n'.join([W('ask'), *numbered(W(k) for k in ('since', 'plan', 'unread'))]), '\n'.join([W('sources', note=f"{told['note']} {x['note']}"), W('list', url=f'{SITE}/worst/{town}')]), W('sign')]

def save(out, town, found):
    with open(f'{out}/{town}-question.json', 'w', encoding='utf8') as f: json.dump(found, f, ensure_ascii=False, separators=(',', ':'))
