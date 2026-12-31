"""What the page needs of data/promised/<town>.json for the list "Promised, not built" (site/features/promised.js): one entry for each street, <file of the town>-promised.json.
scripts/build_site.py runs it. A street that is still not built also has "letter", what the letter to the municipality says about the promise (site/features/ask-town.js).

question() is the question for the municipal council of such a town, when it has no list of its worst streets to make one from (scripts/build_worst.py). It uses only the plan and what was
said later, never the widths of the map, so it joins nothing that the terms of a source keep apart.

A text that is not the same in every town has the name of the town at its end, in data/towns/<town>.json.

Neither text says that the time is over without its condition: the year of the approval is known from an article or an announcement only, and both ask the municipality for the decision.

data/promised/<town>.json
plan      the plan that promises: its title in both languages, address, date, pages of the works, and the page that gives the years they may take
approved  the year the plan was approved, and where that is said
later     what was said about single streets after the time was up: "narrow" with the width in cm and between which points, or "nearly" with the share of the works that is done,
          "study" where the sidewalk was still a study, or "built" with a source and date of its own. "study" beside "url" is the address of that study.
          A street that is not there is shown as "not checked". Our own widths never put a street there, because they are as old as the plan
ways      the numbers in OpenStreetMap of the ways that are meant, by street, only where the plan means one part of it or the town has the name twice
sections  [page, route, street, side, from, to, metres] for every sidewalk that the plan widens, or builds to a stated width (scripts/read_lamia_plan.py; Rafina's were typed from its table). null: the plan names neither a route nor a side
"""
import json, os
import town_files
from build_question import finding, planned, words
from figures import figure

def load(data, town):
    path = f'{data}/promised/{town}.json'
    if not os.path.exists(path): return None
    with open(path, encoding='utf8') as f: return json.load(f)

def _figures(d, lang):
    """The figures and sources that both texts name, written in this language."""
    comma = lambda m: figure(m, lang)
    def day(s): y, m, n = s.split('-'); return f'{int(n)}/{int(m)}/{y}' if lang == 'el' else f'{int(n)} {MONTHS[int(m) - 1]} {y}'
    site = lambda url: url.split('/')[2].removeprefix('www.')
    def street(name):
        on = [s for s in d['sections'] if s[2] == name]; w, pages = sorted({s[6] for s in on}), sorted({s[0] for s in on}); said = d['later']['streets'][name]
        return {'street': name, 'n': len(on), 'w': comma(w[0]) if len(w) == 1 else f'{comma(w[0])}–{comma(w[-1])}', 'pages': '–'.join(str(p) for p in dict.fromkeys((pages[0], pages[-1]))), 'between': said['between'][lang][0].lower() + said['between'][lang][1:], **(dict(zip('ab', said['cm'])) if 'cm' in said else {})}
    plan, approved, later = d['plan'], d['approved'], d['later']
    return street, {'plan': plan['title_el'] if lang == 'el' else plan['title'][0].lower() + plan['title'][1:], 'from': plan['pages'][0], 'to': plan['pages'][1], 'page': plan['deadline_page'], 'years': plan['years'], 'plan_url': plan['url'],
                    'year': approved['year'], 'due': approved['year'] + plan['years'], 'article': site(approved['url']), 'article_day': day(approved['published']), 'article_url': approved['url'],
                    'interview': site(later['url']), 'day': day(later['published']), 'interview_url': later['url']}

MONTHS = 'January February March April May June July August September October November December'.split()
not_built = lambda d: [n for n in dict.fromkeys(s[2] for s in d['sections']) if d['later']['streets'].get(n, {}).get('is') in ('narrow', 'study')]

def letter(d, texts, town, name):
    """What the letter about this street says about the promise, {el, en}."""
    out = {}; own = lambda k: f'{k}.{town}' if f'question.text.{k}.{town}' in texts else k
    for lang in ('el', 'en'):
        street, v = _figures(d, lang); v = {**v, **street(name)}
        out[lang] = '\n'.join(words(texts, lang, own(f'promise.{k}'), **v) for k in ('letter_plan', 'letter_approved', 'letter_said', 'letter_ask'))
    return out

def question(data, texts, town):
    """{el, en}, each the paragraphs in the order of PARTS in build_question.py, without the marks of a survey. {} for a town without such a plan."""
    d = load(data, town); out = {}
    if not d: return out
    own = town_files.files(data)[town].get('finding')      # without why it differs from the headline, which is not in this question
    for lang in ('el', 'en'):
        street, v = _figures(d, lang); W = lambda k, **more: words(texts, lang, k, **v, **more); numbered = lambda lines: [f'{n}. {x}' for n, x in enumerate(lines, 1)]
        names = {s[2] for s in d['sections']}; squares = sum(n.startswith('Πλατεία') for n in names); done = [n for n, x in d['later']['streets'].items() if x['is'] == 'nearly']; nearly = {d['later']['streets'][n]['percent'] for n in done}; assert len(nearly) == 1
        cm = {tuple(d['later']['streets'][n]['cm']) for n in not_built(d)}; assert len(cm) == 1; a, b = cm.pop()
        out[lang] = [W('subject', name=texts[f'area.{town}'][lang]), '\n'.join([*([finding(own, lang, False)] if own else []), W('promise.plan', streets=len(names) - squares, squares=squares)]),
                     '\n'.join([W('promise.approved'), '', W('promise.said', a=a, b=b), *numbered(words(texts, lang, 'promise.street', **street(n)) for n in not_built(d)), W('promise.nearly', streets=(' και ' if lang == 'el' else ' and ').join(done), n=nearly.pop())]),
                     '\n'.join([W('ask'), *numbered([W('promise.when'), W('promise.which'), planned(W, 'promise.money')])]), '\n'.join([W('promise.sources'), *([W('own_source', url=own['url'])] if own else [])]), W('sign')]
    return out

def build(data, page, town):
    """{plan, approved, later, streets: [{name, m: [least, most], sections, is, ...}]}, in the order of the plan, or None for a town without such a plan."""
    d = load(data, town)
    if not d: return None
    streets, texts = {}, town_files.texts(data, page)
    for _, _, name, _, _, _, m in d['sections']: streets.setdefault(name, []).append(m)
    said = d['later']['streets']; assert set(said) <= set(streets), 'a street that the plan does not promise anything for'
    assert d['later']['published'][:4] > str(d['approved']['year'] + d['plan']['years']), 'said before the time was up'
    return {'plan': d['plan'], 'approved': d['approved'], 'later': {k: v for k, v in d['later'].items() if k != 'streets'},
            'streets': [{'name': n, 'm': [min(m), max(m)], 'sections': len(m), **said.get(n, {}), **({'ways': d['ways'][n]} if n in d.get('ways', {}) else {}), **({'letter': letter(d, texts, town, n)} if n in not_built(d) else {})} for n, m in streets.items()]}
