"""The question about a town's sidewalks that any councillor can hand in to the municipal council, <out_dir>/<town>-question.json: {el, en}, each the
paragraphs of a plain text in the order of PARTS. scripts/build_worst.py runs it.

It counts nothing itself: the headline and what it covers are those of the town's picture (build_town_pictures.py), the streets the first FIRST of /worst/<town>. So it has the same limits: only
surveyed widths, and only towns that have such a list. A town without a list whose plan promised
wider sidewalks has a question about that instead, from scripts/build_promised.py. A town with neither, whose own plan finds something about its sidewalks (docs/findings.md), has a short question
about that finding: about_finding(). It names no street and no figure of the map, but those around the town hall where the plan shows them narrow (town_hall). Piraeus, whose source measured the width left at obstacles, has one about those points: at_obstacles(). A town without sidewalk widths has one that says nothing about its sidewalks, and asks whether they were measured and about its accessibility plan: about_measuring(). A town with widths and none of these has one about its accessibility plan: about_plan_only(). Where that is fair it opens with a figure for the whole town: of_the_town().
What is known of that plan stands in the other questions too, as one line with the question about it: about_plan(). Lamia's speaks of its plan already.
A town with widths and no list whose survey also rated whole sidewalks ("found" in the map of its file, Orestiada) has one about what that found: about_survey().
Any other town has an empty file, {}, and the page shows no question there.

It always speaks of the whole town, because there is one municipal council. Each district of Athens also has a council of its own, and a proposal for that one: scripts/build_proposal.py. It asks who is responsible for a street and does not say it, because no source here does,
and it claims neither costs nor room for a wider sidewalk.
Where the survey marks what hinders a wheelchair (in_the_way.py), it says for how many metres of the sidewalks of those same stretches, and what. Where a source marks exact places instead, it says how many of each kind. Where a source counted the vehicles parked illegally on the sidewalks, it says how many, each count once. None of this ever changes which streets are there.
Beside a street it names the schools and health services that its metres pass (passes_by.py). They do not change the order either.
Where works on sidewalks of the town were finished after the recording (data/rebuilt/), it names those streets, with the month and the source, and asks how streets are chosen and when the others follow: works_done().
Where a source records ramps, it says how many places to cross those stretches lack one and how many ramps there are in poor condition, or how many ramps beside them are rated not adequate, counted as in the letters.
"""
import json, os, re
import build_proposed, in_the_way, passes_by, town_files
from address import SITE
from build_town_pictures import sidewalks
from figures import figure, put
from latin import latin

# as the subject of a sentence. Greek dates elsewhere have the other form (build_news.py)
MONTHS = {'en': 'January February March April May June July August September October November December'.split(),
          'el': 'Ιανουάριος Φεβρουάριος Μάρτιος Απρίλιος Μάιος Ιούνιος Ιούλιος Αύγουστος Σεπτέμβριος Οκτώβριος Νοέμβριος Δεκέμβριος'.split()}

PARTS = ('subject', 'headline', 'streets', 'marked', 'ramps', 'ask', 'sources', 'sign')      # "marked" and "ramps" only where a source has something to report on these stretches. site/question.js joins them, and site/report.js leaves out the sources, which the report has at its end

LONGEST = 5      # streets in the question about what is left at obstacles
NEWEST = 3      # finished works that are named, and how many more there are: Chalkida's report has no line to spare on its four pages
MOST = 3      # kinds of obstacle that are named, those with the most metres, as in the letters: /worst/<town> has them all

def words(texts, lang, key, **v): return put(texts[f'question.text.{key}'][lang], lang, v)

def planned(W, key):
    """The question what is planned, and whether it is in the municipality's budget or will be in the next draft. Law 5314/2026, article 368 par. 2, read in the official text on 31 December 2026: the mayor draws up the draft by the end of September. The council votes on it by 15 November (par. 5). No text names a cost."""
    return f"{W(key)} {W('budget')}"

def finding(own, lang, why=True): return ' '.join([own[lang], *([own['why'][lang]] if why and 'why' in own else [])])

def put_right(texts, town, km):
    """What the question asks about that map: only the map of obstacles has 'worst', the one of the condition has not. A plan that rates in low steps, and has no class that it calls poor, has its own words: question.text.mend.<town> in data/towns/<town>.json."""
    return 'clear' if 'worst' in km else f'mend.{town}' if f'question.text.mend.{town}' in texts else 'mend'

def mapped(texts, lang, town, km):
    """The line on what the plan's own map of obstacles or of the condition says, as a list, empty without one. km: what on_the_map() in in_the_way.py gives."""
    return [put(texts[f'obstacles.{town}'][lang], lang, {k: figure(m / 1000, lang, 1) for k, m in km.items()})] if km else []

def asked(known, read=False):
    """The key of the question about a plan that is known (access_plan): what was built since its approval, and where the plan can be read unless read, or whether it was approved. An approval that only a news report tells of is asked about too."""
    return 'measure.approved' if not known['approved'] else f"measure.works{'_read' if read else ''}{'_reported' if known.get('report') else ''}"

def about_plan(texts, lang, t, more=()):
    """What is known of the municipality's accessibility plan (access_plan in data/towns/<town>.json) and the question about it, as one line for the list of questions, and its address for the sources: ([line], [address]), both empty where nothing is known.
    It asks what was built since an approval, and otherwise whether there was one: a source that does not speak of an approval does not say that there is none.
    more: other lines about the same plan, which follow."""
    known = t.get('access_plan')
    if not known: return [], []
    return [f"{known[lang]} {words(texts, lang, asked(known, True))}", *more], [words(texts, lang, 'measure.plan_source', url=known['url'])]

def city_check(texts, lang, t, part='all'):
    """How many of the sidewalk sides that the city checked for the draft of its own plan have less than 1.50 m free of obstacles, in the whole city or one district ("city_check" in the map of its file, Athens), and where that is
    from: ([line], [source]). Both empty in every other town."""
    if 'city_check' not in t['map']: return [], []
    n, under = t['map']['city_check'][part]
    return [words(texts, lang, 'city_check' if part == 'all' else 'part.city_check', all=n, n=under)], [words(texts, lang, 'city_check_source')]

def about_works(data, texts, lang, town):
    """What the final proposal of the municipality's accessibility plan would build (data/works/<town>.json, Irakleio), with the question what became of it, as one line for the list of questions: [line], or [] in every other town."""
    if not os.path.exists(at := f'{data}/works/{town}.json'): return []
    with open(at, encoding='utf8') as f: d = json.load(f)
    if 'points' not in d: return []      # Papagou-Cholargos: the map shows its works, and the question says nothing of them
    return [words(texts, lang, f'works.{town}', **d['plan']['metres'], ramps=len(d['points']['ramp']))]

def works_done(data, texts, town, listed):
    """{el, en} about the works on sidewalks that a source calls finished (data/rebuilt/<town>.json), the newest first and at most NEWEST by name (more only when the newest month alone has more), each ([line for the list of questions], [its sources]), both empty in a town without any. A line says no more than
    that works on sidewalks of these streets were finished by that month, and who says so: not how much was built, nor how wide it is now. listed: whether the question has a list of streets, which it then asks about."""
    works = {(w['street'], w['done']): w for w in town_files.rebuilt(data).values() if w['town'] == town}; groups, out = {}, {}
    for w in sorted(works.values(), key=lambda w: (w['done'], -w['n']), reverse=True): groups.setdefault((w['done'], w['source']['en']), []).append(w)
    while sum(map(len, groups.values())) > NEWEST and len(groups) > 1: groups.popitem()
    rest = len(works) - sum(map(len, groups.values()))
    urls = dict.fromkeys(u for some in groups.values() for w in some for u in (w['url'], *([w['named']['url']] if 'named' in w else [])))
    for lang in ('el', 'en'):
        W = lambda key, **v: words(texts, lang, f'done.{key}', **v); name = lambda n: n if lang == 'el' else latin(n)
        said = [W('street', names=', '.join(name(w['street']) for w in some), when=f"{texts['rebuilt.month.' + done[5:]][lang]} {done[:4]}", source=some[0]['source'][lang]) for (done, _), some in groups.items()] + ([W('more', n=rest)] if rest else [])
        out[lang] = ([W('listed' if listed else 'others', works={'el': '· ', 'en': '; '}[lang].join(said))], [W('source', urls=' '.join(urls))]) if groups else ([], [])
    return out

def text(texts, lang, town, told, x, limit, upto, marked=(0, []), year='', spots='', ramps=None, poor=(), own=None, parked=0, path=(), access=([], []), blocked=None, checked=([], []), done=([], []), since=''):
    """told: what the town's picture says. x: what its list says in this language, with the names of what is beside each street ("beside"). limit: the width in metres, written in this language.
    marked: the metres of the sides of these stretches with something in a wheelchair's way, and what it is. year: that of the survey.
    poor: [metres of those sides in poor condition, all with a rating], or nothing. It stands in the same paragraph, and marked then has no serious damage on those sides (told in in_the_way.py).
    spots: what a source marks there at exact places, in words of this language. Its address then stands with the sources.
    own: what the municipality's own plan says of its sidewalks (finding in data/towns/<town>.json), under the headline, with why the two differ. Its address then stands with the sources.
    parked: how many vehicles the source counted illegally on those sidewalks (parked_on in in_the_way.py). They stand with the marks, and the question then asks what will be done about it.
    path: [kilometres of the town's sidewalks over 2 m wide without a guide path for blind people, all kilometres of them], or nothing. The streets of the list have no wide side, so this is of the whole town and stands under the headline.
    It then asks about that, in place of the streets that are still unknown.
    access: what about_plan() gives. Its lines, too, take the place of the streets that are still unknown.
    blocked: what the plan's own map of obstacles or of the condition says of the whole town (on_the_map in in_the_way.py). It stands under the finding, and the question then asks when this will be put right.
    done: what works_done() gives in this language.
    since: what counted() in town_files.py says of the share in the headline. It stands with the sources.
    checked: what city_check() gives. Its line stands under the finding.
    ramps: what the source records of the ramps there (ramps_on in in_the_way.py), or None."""
    W = lambda key, **v: words(texts, lang, key, **v); numbered = lambda lines: [f'{n}. {line}' for n, line in enumerate(lines, 1)]
    rated = f'ramps.source.{town}' in texts; bad, every = in_the_way.ramps_told(ramps or {}, 'rated'); said = in_the_way.ramps_said(ramps or {}, texts, lang, rated)
    named = lambda kinds: ', '.join([texts[f'way.{k}.{town}'][lang] for k in kinds[:MOST]] + ([texts['school.marked_more'][lang].replace('{n}', str(len(kinds) - MOST))] if len(kinds) > MOST else []))
    state = [*([W('poor', year=year, n=poor[0], all=poor[1])] if poor else []), *([W('marked_also' if poor else 'marked', year=year, n=marked[0], kinds=named(marked[1]))] if marked[0] else [])]
    slopes = ' '.join([*([W('crossings', year=year, all=said)] if said else []), *([W('ramps_rated', year=year, bad=bad, all=every)] if bad else [])]) if rated else W('ramps', year=year, all=said) if said else ''
    there = ' '.join([*([W('spots', year=year, all=spots).replace('..', '.')] if spots else []), *([W('parked', year=year, n=parked)] if parked else [])])
    return [W('subject', name=x['name']), '\n'.join([f"{told['say'].rstrip('.')}.", *([finding(own, lang)] if own else []), *checked[0], *mapped(texts, lang, town, blocked), *([W('guide', year=year, n=path[0], all=path[1])] if path else [])]), '\n'.join([W('up_to' if upto else 'under', w=limit), *numbered(passes_by.line(f"{r['name']}: {r['metres']} {x['m']}", r.get('beside'), W, lang) for r in x['rows'])]), *([' '.join(state)] if state else []), *([there] if there else []), *([slopes] if slopes else []),
            '\n'.join([W('ask'), *numbered([W('since'), planned(W, 'plan_ramps' if slopes else 'plan'), *(W(k) for k in (*(['stop_parking'] if parked else []), *([put_right(texts, town, blocked)] if blocked else []), *(['plan_guide'] if path else [] if access[0] else ['unread']))), *done[0], *access[0]])]), '\n'.join([W('sources', note=' '.join(filter(None, (told['note'], since, x['note'])))), *([W('beside_source')] if any(r.get('beside') for r in x['rows']) else []), *([W('guide_source')] if path else []), *([W('spots_source', source=texts[f'way.source.{town}'][lang])] if spots else []), *([W('parked_source', source=texts[f'way.parked_source.{town}'][lang])] if parked else []), *([W('ramps_source', source='; '.join(texts[f'ramps.{k}.{town}'][lang] for k, on in (('source', bad), ('crossings', said)) if on))] if slopes and rated else []), *([W('own_source', url=own['url'])] if own else []), *done[1], *checked[1], *([W(f'clear_source.{town}')] if blocked else []), *access[1], W('list', url=f'{SITE}/worst/{town}')]), W('sign')]

def at_obstacles(data, texts, town, t, told, about):
    """{el, en} for a town whose source measured the width left at the narrowest point of each side of a block, on routes that it had chosen (Piraeus). It asks first to clear what can be cleared: never where the sidewalk
    itself is too narrow or ends. told: what the town's picture says. about: its entry in the open dataset, for the credit. It gives measurements only, and no sentence of the plan, because its terms do not cover that."""
    found = in_the_way.squeezed(data, t); _, tight, none, room = (sum(v) for v in zip(*found.values())); first = sorted(((v[1], v[0], n) for n, v in found.items() if v[1]), key=lambda x: (-x[0], x[2]))
    first, out = [x for x in first if x[0] >= first[min(LONGEST, len(first)) - 1][0]], {}      # a street with as many as the last one is there too
    for lang in ('el', 'en'):
        W = lambda key, **v: words(texts, lang, key, **v); line, address = about_plan(texts, lang, t); need = figure(in_the_way.NEED, lang)
        out[lang] = [W('subject', name=texts[f'area.{town}'][lang]), '\n'.join([f"{told[lang]['say'].rstrip('.')}.", W('left', n=tight, none=none, room=room, w=need, year=t['map']['surveyed'])]),
                     '\n'.join([W('left_streets'), *(f"{i}. {n if lang == 'el' else latin(n)}: {W('left_of', n=a, all=b)}" for i, (a, b, n) in enumerate(first, 1))]),
                     '\n'.join([W('ask'), *(f'{i}. {x}' for i, x in enumerate([W('left_since'), W('left_clear'), planned(W, 'left_plan'), *(line or [W('left_rest')])], 1))]),
                     '\n'.join([W('sources', note=f"{about['credit'][lang].rstrip('.')}."), t['sources'][town]['url'], *(address if t.get('access_plan', {}).get('url') != t['sources'][town]['url'] else []), W('left_map', url=f'{SITE}/{town}')]), W('sign')]
    return out

def about_finding(texts, town, t, blocked=None, done=None):
    """{el, en} for a town without a list and without a promise: what its own plan finds, with the page and the date, and what has been done since. {} without such a finding.
    A town whose finding is not about narrow sidewalks has its own words for what is planned: question.text.finding.plan.<town> in data/towns/<town>.json, and finding.others.<town> where the last question would not fit either.
    What was built since the plan stands under the finding: question.text.built.<town>, with its addresses in built_source.<town> (Paionia).
    blocked: as in text(). done: what works_done() gives."""
    if 'finding' not in t: return {}
    own, about, out = t['finding'], t['finding_about'], {}
    for lang in ('el', 'en'):
        W = lambda key, **v: words(texts, lang, key, **v); line, address = about_plan(texts, lang, t); own_words = lambda k: f'{k}.{town}' if f'question.text.{k}.{town}' in texts else k
        year, month = about['published'].split('-') if about['published_from'] == 'file' else ('', '')      # a date that the plan prints is in the finding itself
        out[lang] = [W('subject', name=texts[f'area.{town}'][lang]), '\n'.join([finding(own, lang, False), *mapped(texts, lang, town, blocked), *([W('finding.dated', month=f'{MONTHS[lang][int(month) - 1]} {year}')] if month else []), *([own['town_hall'][lang]] if 'town_hall' in own else []), *([W(f'built.{town}')] if f'question.text.built.{town}' in texts else [])]),
                     '\n'.join([W('ask'), *(f'{n}. {x}' for n, x in enumerate([W(own_words('finding.since')), planned(W, own_words('finding.plan')), *(W(k) for k in (own_words('finding.others'), *([put_right(texts, town, blocked)] if blocked else []))), *(done[lang][0] if done else []), *line], 1))]), '\n'.join([W('own_source', url=own['url']), *([W(f'clear_source.{town}')] if blocked else []), *([W(f'built_source.{town}')] if f'question.text.built.{town}' in texts else []), *(done[lang][1] if done else []), *address]), W('sign')]
    return out

def of_the_town(texts, town, t, told, rows, lang):
    """One paragraph's first lines about a town that has widths and no list of streets: a figure for the whole town, what it covers and how it was read. [] unless its file asks for one ("in_question"):
    "headline" is the headline of the town's picture, with its note without the date ("counted") and the note that a drawing gave the widths. "none" is the kilometres of streets without a sidewalk on either side, as in the town's report, where the
    share of the headline would mislead because streets with two different sides could not be read (Chalandri). Serres, whose plan mostly picked wide sidewalks, and Eleousa, whose terms are the strictest, have none."""
    kind, W = t.get('in_question'), lambda key, **v: words(texts, lang, key, **v)
    if not kind: return []
    if kind == 'headline': return [f"{told[lang]['say'].rstrip('.')}.", told[lang]['counted'], W('drawn')]
    cars = [(s['length_m'], sidewalks(s)) for s in rows if not s['on_foot']]; km = lambda f: figure(sum(m for m, pair in cars if f(pair)) / 1000, lang, 1)
    return [W(f'no_sidewalk.{town}', n=km(lambda p: all(w and w['figure'] == 'none' for w in p)), read=km(all), all=km(lambda p: True))]

def about_plan_only(texts, town, t, told, rows, about, done):
    """{el, en} for a town that has sidewalk widths and none of the other questions: a figure for the whole town where of_the_town() has one, what is known of its accessibility plan, and what is planned. It names no street. Where the plan's
    text gives the width left at the narrowest point of whole parts of streets ("parts_left" in the map of its file, Chalandri), it says on how many parts that is too little, and asks to clear these points. With a figure
    it also asks when the unknown streets will be measured. Where the municipal council gave works on sidewalks more time, it asks whether they are finished and how wide the new sidewalks are: question.text.extended.<town> in data/towns/<town>.json, with its addresses in extended_source.<town> (Corinth). It does not say that they are late.
    told: what the town's picture says. rows: its stretches in the open dataset. about: its entry there, for the credit. done: what works_done() gives. {} where nothing is known of the plan."""
    if 'access_plan' not in t: return {}
    out, parts, extended = {}, t['map'].get('parts_left'), f'question.text.extended.{town}' in texts
    for lang in ('el', 'en'):
        W = lambda key, **v: words(texts, lang, key, **v); known = t['access_plan']; first = of_the_town(texts, town, t, told, rows, lang)
        out[lang] = [W('subject', name=texts[f'area.{town}'][lang]), '\n'.join([*first, *([W('parts', w=figure(in_the_way.NEED, lang), **parts)] if parts else []), W('measure.law'), known[lang]]),
                     '\n'.join([W('ask'), *(f'{n}. {x}' for n, x in enumerate((W(asked(known)), *([W('parts_clear')] if parts else []), planned(W, 'measure.next'), *([W(f'extended.{town}')] if extended else []), *done[lang][0], *([W('unread')] if first else [])), 1))]),
                     '\n'.join([W('measure.sources', url=DEADLINE), W('measure.plan_source', url=known['url']), *([W(f'extended_source.{town}')] if extended else []), *done[lang][1], *([f"{about['credit'][lang].rstrip('.')}.", t['sources'][t['map']['source']]['url'], W('left_map', url=f'{SITE}/{town}')] if first else [])]), W('sign')]
    return out

def about_survey(texts, town, t, told, about):
    """{el, en} for a town without a list whose survey counted, beside the widths, the sidewalks with poor paving, without ramps and without a guide path. told: what the town's picture says. about: its entry in the open dataset, for the credit. {} without such counts."""
    if 'found' not in t['map']: return {}
    out = {}
    for lang in ('el', 'en'):
        W = lambda key, **v: words(texts, lang, key, **v); line, address = about_plan(texts, lang, t)
        out[lang] = [W('subject', name=texts[f'area.{town}'][lang]), '\n'.join([f"{told[lang]['say'].rstrip('.')}.", W('survey', **t['map']['found'])]),
                     '\n'.join([W('ask'), *(f'{n}. {x}' for n, x in enumerate([W('survey_since'), planned(W, 'survey_plan'), *(line or [W('measure.approved')])], 1))]),
                     '\n'.join([W('sources', note=f"{told[lang]['counted']} {about['credit'][lang].rstrip('.')}."), t['sources'][t['map']['source']]['url'], *address, W('left_map', url=f'{SITE}/{town}')]), W('sign')]
    return out

DEADLINE = 'https://prasinotameio.gr/paratasi-prothesmias-tis-drasis-schedia-astikis-prosvasimotitas-s-a-p-eos-31-dekemvriou-2025/'      # who says the date (docs/accessibility-plans.md)

def about_measuring(data, texts, town, t):
    """{el, en} for a town whose sidewalks no source here gives a width for. It claims nothing about them: it asks whether they were measured, about the accessibility plan that law 4819/2021 asks for, and what is planned.
    access_plan in data/towns/<town>.json is what is known of that plan. The question then does not ask whether there is one: it asks whether it was approved, or, where that is known too, what was done since. It opens with the law and the plan, because a municipality has to answer for these, and what this map lacks comes last. Where the municipality says that data on the streets were recorded for the plan (`recorded`), the first question asks it to publish them. Where the public maps of the plan propose works (build_proposed.py), it gives their sums and asks which are done. {} for a town with sidewalk widths."""
    if {'walk', 'obstacles'} & {*t['map']['views']}: return {}
    known, out = t.get('access_plan'), {}; held = (known or {}).get('recorded'); works = build_proposed.load(data, town); plan = 'measure.works_proposed' if works else 'measure.plan' if not known else asked(known, known.get('online'))
    for lang in ('el', 'en'):
        W = lambda key, **v: words(texts, lang, key, **v)
        out[lang] = [W('subject', name=texts[f'area.{town}'][lang]), '\n'.join([W('measure.law'), *([known[lang]] if known else []), *([W('measure.proposed', **build_proposed.said(works, lang))] if works else []), *([held[lang]] if held else []), W('measure.none', url=SITE)]),
                     '\n'.join([W('ask'), *(f'{n}. {x}' for n, x in enumerate((W('measure.recorded' if held else 'measure.data'), W(plan), planned(W, 'measure.next')), 1))]),
                     '\n'.join([W('measure.sources', url=DEADLINE), *([W('measure.plan_source', url=known['url'])] if known else []), *([W('measure.proposed_source', url=works['plan']['page'])] if works else []), *([W('measure.recorded_source', url=held['url'])] if held else [])]), W('sign')]
    return out

def save(out, town, found):
    with open(f'{out}/{town}-question.json', 'w', encoding='utf8') as f: json.dump(found, f, ensure_ascii=False, separators=(',', ':'))
