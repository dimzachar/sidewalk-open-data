"""The proposal about the sidewalks of one district of Athens that its own council can adopt, <out_dir>/<file>-<district>-question.json: {el, en}, each the paragraphs of a plain text. scripts/build_worst.py runs it.

It stands in the report of the district, in the place of the question for the municipal council, which is in the report of the whole city (site/question.js, site/report.js).
Law 5314/2026, read in the official text on 30 December 2026 with its changes up to law 5371/2026, gives a member of a district council no question of their own: article 167 does not take over article 150. But

164 par. 2 c  the council proposes, on its own initiative, about the upkeep of the municipality's streets and of all public spaces
166           it decides nothing about them, unless the municipal council has handed it that power
170           a proposal goes to the mayor within eight days from the decision, and the municipality has to study it and answer within one month. The law does not say from which day that month counts, so no text here does, nor that the answer is in writing, so the proposal asks for it
368 par. 2    the mayor draws up the next budget by the end of September, with an annex of the works that concern the districts (read on 31 December 2026)
150 par. 3    the president can also put a topic to the municipality's accountability session. At most two such topics are discussed, and more go to a draw

Law 5354/2026, article 387, changed article 164 only in par. 1 (small payments in cash). The official site does not show that change.

The streets are the first FIRST of the list "The streets to look at first" of the same report, in its order, with its metres, and the schools and health services beside those metres (passes_by.py): city_lists.fix() on the streets of the district alone. tests/test_proposal.py compares them.
"""
import json
import again, build_districts, city_lists, passes_by, town_files
from address import SITE
from build_question import city_check, words
from figures import figure
from latin import latin

FIRST = 5

def ranked(rows):
    """The rows of city_lists.fix() in the order of the report: the mean of the points along the judged metres. A main road does not count, because the survey does not tell which are."""
    points = lambda c: c and c // 8 + 2 * (c & 1) + (c & 2) + (c >> 2 & 1)
    mean = lambda r: round(sum(points(c) * m for c, m in r[8].items()) / sum(r[8].values()), 6)
    return sorted((r for r in rows if mean(r) > 0), key=lambda r: (-mean(r), -r[1]))

def along(row, W):
    """What the list says of a street: the metres without a sidewalk, and those with less than 1 m, on the better side."""
    m = {n: round(sum(v for c, v in row[8].items() if c // 8 == n)) for n in (3, 2)}
    return ', '.join(W(k, n=m[n]) for n, k in ((3, 'none'), (2, 'thin')) if m[n])

def beside(row, rows, places, rebuilt):
    """The schools and health services beside the metres that along() gives. places: what named() in passes_by.py found."""
    return passes_by.along(places, [p['id'] for p in rows if p['street_name'] == row[0] and p['id'] not in rebuilt and not (p['survey_pedestrian_street'] or p['survey_steps']) and city_lists.need(p) in (2, 3)])

def proposal(data, texts, town, t, part, features, near, about, places):
    rebuilt = town_files.rebuilt(data); rows = [x['properties'] for x in features]; sides = [(p['length_m'], w) for p in rows if not (p['survey_pedestrian_street'] or p['survey_steps']) for w in city_lists.widths(p)]
    share = int(build_districts.by_side(rows) + .5); first, out = ranked(city_lists.fix(features, near, rebuilt)['rows'])[:FIRST], {}; by = [beside(r, rows, places, rebuilt) for r in first]
    for lang in ('el', 'en'):
        checked, source = city_check(texts, lang, t, part)      # what the city's own draft plan finds in this district
        W = lambda key, **v: words(texts, lang, f'part.{key}', **v); km = lambda every: figure(sum(m for m, w in sides if every or w) / 1000, lang, 1)
        out[lang] = [W('subject', n=part), '\n'.join([f"{texts[f'headline.{town}'][lang].replace('{part}', part).replace('{n}', str(share))}.", *checked]),
                     '\n'.join([W('streets'), *(passes_by.line(f"{i}. {r[0] if lang == 'el' else latin(r[0])}: {along(r, W)}", b, lambda k, **v: words(texts, lang, k, **v), lang) for i, (r, b) in enumerate(zip(first, by), 1))]),
                     '\n'.join([W('ask'), *(f'{i}. {W(k)}' for i, k in enumerate(('whose', 'plan', 'ramps', 'answer'), 1))]) + f"\n{W('sent')}",
                     '\n'.join([W('sources', share=share, read=km(False), all=km(True), year=t['map']['surveyed'], credit=about['credit'][lang].rstrip('.')), *([words(texts, lang, 'beside_source')] if any(by) else []), *source, W('map', url=f'{SITE}/{town}?part={part}' + ('&lang=el' if lang == 'el' else ''))]), W('sign')]
    return out

def build(data, texts, town, t, about, out, places):
    """One file for each district of a town that has them."""
    import build_health      # here, because it reads build_school.py, which reads build_worst.py and so this file
    file = t['map']['file']
    features = town_files.inside(data, again.read(f'{data}/{file}.geojson')['features'])
    with open(f'{data}/places/{file}.json', encoding='utf8') as f: near = json.load(f)
    near = {**near, 'places': build_health.without_practices(near['places'])}
    for part in t['map']['parts']:
        mine = [x for x in features if str(x['properties']['district']) == part]
        with open(f'{out}/{file}-{part}-question.json', 'w', encoding='utf8') as f: json.dump(proposal(data, texts, town, t, part, mine, near, about, places), f, ensure_ascii=False, separators=(',', ':'))
