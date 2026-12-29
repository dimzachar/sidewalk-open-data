"""The question about a town's sidewalks that any councillor can hand in to the municipal council, <out_dir>/<town>-question.json: {el, en}, each the
paragraphs of a plain text in the order of PARTS. scripts/build_worst.py runs it.

It counts nothing itself: the headline and what it covers are those of the town's picture (build_town_pictures.py), the streets the first FIRST of /worst/<town>. So it has the same limits: only
surveyed widths, and only towns that have such a list. A town without a list whose plan promised
wider sidewalks has a question about that instead, from scripts/build_promised.py. Any other town has an empty file, {}, and the page shows no question there.

It always speaks of the whole town, also where a district of Athens is open, because there is one council. It asks who is responsible for a street and does not say it, because no source here does,
and it claims neither costs nor room for a wider sidewalk.
Where the survey marks what hinders a wheelchair (in_the_way.py), it says for how many metres of the sidewalks of those same stretches, and what. Where a source marks exact places instead, it says how many of each kind. Where a source counted the vehicles parked illegally on the sidewalks, it says how many, each count once. None of this ever changes which streets are there.
Where a source records ramps, it says how many places to cross those stretches lack one and how many ramps there are in poor condition, or how many ramps beside them are rated not adequate, counted as in the letters.
"""
import json, re
import in_the_way
from address import SITE

PARTS = ('subject', 'headline', 'streets', 'marked', 'ramps', 'ask', 'sources', 'sign')      # "marked" and "ramps" only where a source has something to report on these stretches. site/question.js joins them, and site/report.js leaves out the sources, which the report has at its end

MOST = 3      # kinds of obstacle that are named, those with the most metres, as in the letters: /worst/<town> has them all

def words(texts, lang, key, **v): return re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), texts[f'question.text.{key}'][lang])

def finding(own, lang, why=True): return ' '.join([own[lang], *([own['why'][lang]] if why and 'why' in own else [])])

def text(texts, lang, town, told, x, limit, upto, marked=(0, []), year='', spots='', ramps=None, poor=(), own=None, parked=0):
    """told: what the town's picture says. x: what its list says in this language. limit: the width in metres, written in this language.
    marked: the metres of the sides of these stretches with something in a wheelchair's way, and what it is. year: that of the survey.
    poor: [metres of those sides in poor condition, all with a rating], or nothing. It stands in the same paragraph, and marked then has no serious damage on those sides (told in in_the_way.py).
    spots: what a source marks there at exact places, in words of this language. Its address then stands with the sources.
    own: what the municipality's own plan says of its sidewalks (finding in data/towns/<town>.json), under the headline, with why the two differ. Its address then stands with the sources.
    parked: how many vehicles the source counted illegally on those sidewalks (parked_on in in_the_way.py). They stand with the marks, and the question then asks what will be done about it.
    ramps: what the source records of the ramps there (ramps_on in in_the_way.py), or None."""
    W = lambda key, **v: words(texts, lang, key, **v); numbered = lambda lines: [f'{n}. {line}' for n, line in enumerate(lines, 1)]
    rated = f'ramps.source.{town}' in texts; bad, every = in_the_way.ramps_told(ramps or {}, 'rated'); said = in_the_way.ramps_said(ramps or {}, texts, lang, rated)
    named = lambda kinds: ', '.join([texts[f'way.{k}.{town}'][lang] for k in kinds[:MOST]] + ([texts['school.marked_more'][lang].replace('{n}', str(len(kinds) - MOST))] if len(kinds) > MOST else []))
    state = [*([W('poor', year=year, n=poor[0], all=poor[1])] if poor else []), *([W('marked_also' if poor else 'marked', year=year, n=marked[0], kinds=named(marked[1]))] if marked[0] else [])]
    slopes = ' '.join([*([W('crossings', year=year, all=said)] if said else []), *([W('ramps_rated', year=year, bad=bad, all=every)] if bad else [])]) if rated else W('ramps', year=year, all=said) if said else ''
    there = ' '.join([*([W('spots', year=year, all=spots).replace('..', '.')] if spots else []), *([W('parked', year=year, n=parked)] if parked else [])])
    return [W('subject', name=x['name']), '\n'.join([f"{told['say'].rstrip('.')}.", *([finding(own, lang)] if own else [])]), '\n'.join([W('up_to' if upto else 'under', w=limit), *numbered(f"{r['name']}: {r['bad']} {x['m']}" for r in x['rows'])]), *([' '.join(state)] if state else []), *([there] if there else []), *([slopes] if slopes else []),
            '\n'.join([W('ask'), *numbered(W(k) for k in ('since', 'plan_ramps' if slopes else 'plan', *(['stop_parking'] if parked else []), 'unread'))]), '\n'.join([W('sources', note=f"{told['note']} {x['note']}"), *([W('spots_source', source=texts[f'way.source.{town}'][lang])] if spots else []), *([W('parked_source', source=texts[f'way.parked_source.{town}'][lang])] if parked else []), *([W('ramps_source', source='; '.join(texts[f'ramps.{k}.{town}'][lang] for k, on in (('source', bad), ('crossings', said)) if on))] if slopes and rated else []), *([W('own_source', url=own['url'])] if own else []), W('list', url=f'{SITE}/worst/{town}')]), W('sign')]

def save(out, town, found):
    with open(f'{out}/{town}-question.json', 'w', encoding='utf8') as f: json.dump(found, f, ensure_ascii=False, separators=(',', ':'))
