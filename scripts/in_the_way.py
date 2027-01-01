"""What a survey marks as hindering a wheelchair on each side of a block, for the texts that people hand to a municipality: the page of one school, hospital or stop (build_school.py) and
the question for the council and the list of the worst streets (build_question.py, build_worst.py). Athens has it in survey_obstacles_left and survey_obstacles_right, for whole sides of blocks, and Chania in survey_marks_left and
survey_marks_right, at exact places: see "In a wheelchair's way" in README.md.

For Athens it is counted as on the card and in the letter about a street: each side by itself, and always the whole side of a block, because the survey does not say where along it the point is, or what
width is left. In Chania only what lies near the school, hospital or stop is counted (spots, near), and for a list of streets what lies on the stretches that it counts (exact). Neither ever changes which streets a list has. A town without such columns has no marks, and its texts say nothing about it.

A side that the same survey rates in poor condition (poor) is told by that rating, which is about serious damage, so "damage" is not named for it a second time: told() is marks() without it. /worst keeps all marks.

The same two facts that the letter about a street adds are here for the letters about a school, a hospital and a stop, counted by whole sides of blocks too: the guide path for blind people
(guides, with the rule of site/fit.js itself), and the condition of the sidewalks (conditions). So are the ramps that the source records (ramps), one by one: near the place, or for the question on the stretches that it counts
(ramps_said).
"""
from collections import Counter
import json, math, os, subprocess
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring
import again, town_files
from figures import figure

SIDES = ('left', 'right')
RATED = ('poor', 'fair', 'good')      # the rest is under works, or has no sidewalk
CONDITIONS = ('poor', 'worn', 'fair', 'good_obstacles')      # the worst first, as in site/features/ask-town.js. A good one is no reason to write
LOW = ('both_not_good', 'both_very_low', 'both_low', 'paving_poor', 'poor_quality', 'very_low', 'low')      # the lowest steps of a plan's map of the condition (read_quality.py), as Fit.LOW
GUIDE = "const { readFileSync } = require('fs'), [file] = process.argv.slice(1); const Fit = new Function(readFileSync(file, 'utf8') + ';return Fit')(); console.log(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map(p => ['left', 'right'].map(d => Fit.guide(p, d)))));"

def stretches(data, t):
    """The rows of a town. t: its file in data/towns/."""
    if not t['map'].get('file'): return []
    return [x['properties'] for x in again.read(f"{data}/{t['map']['file']}.geojson")['features']]

def own(data, t):
    """The rows that count in a figure of the whole town."""
    return town_files.inside(data, stretches(data, t))

def marks(data, t):
    """{(id of a stretch, its side): (metres, kinds)} of a town, only where something is marked."""
    return {(p['id'], side): (p['length_m'], p[f'survey_obstacles_{side}'].split(';')) for p in stretches(data, t) for side in SIDES if p.get(f'survey_obstacles_{side}') not in (None, 'none')}

def on_the_map(data, t):
    """What the plan's own map of obstacles says, in metres of sidewalk: {'all', 'bad', 'worst'}, or {} without one ("state": "obstacles", in Rafina, Kos and Florina), or of the condition ("state": "quality", in seven towns, where bad are the lowest steps). all: the sidewalks where it says anything. bad: those where obstacles stand, by
    marked() in site/fit.js. worst: those with the most. The map of Kos is used only for where too little is left, so there all are the sidewalks in the class of 1.5 m or more, and bad those of them with the mark. mapped() in site/report.js is the same."""
    if t['map'].get('state') == 'quality':
        said = [(p['length_m'], word) for p in stretches(data, t) for side in SIDES if (word := p[f'survey_sidewalk_{side}_quality'])]
        return {'all': math.fsum(m for m, _ in said), 'bad': math.fsum(m for m, word in said if word in LOW)}
    if t['map'].get('state') != 'obstacles': return {}
    sides = [(p['length_m'], p[f'survey_sidewalk_{side}_obstacles'], p[f'survey_sidewalk_{side}_class_m']) for p in own(data, t) for side in SIDES]
    if not any(word in ('0', 'few') for _, word, _ in sides): sides = [(m, word or '', width) for m, word, width in sides if width == '≥1.5']
    total = lambda fits: math.fsum(m for m, word, _ in sides if word is not None and fits(word))
    return {'all': total(lambda word: True), 'bad': total(lambda word: word not in ('', '0', 'few')), 'worst': total(lambda word: word in ('many', 'over_7'))}

def loose(data, t):
    """The same with only the kinds that can be moved, on the sides whose sidewalk is over 2 m wide on average: loose() in site/fit.js."""
    can = t['map'].get('loose', ())
    if not can: return {}
    wide = {(p['id'], side) for p in stretches(data, t) for side in SIDES if p.get(f'survey_sidewalk_{side}_class_m') == '>2.0'}
    return {s: (m, some) for s, (m, kinds) in marks(data, t).items() if s in wide and (some := [k for k in kinds if k in can])}

def rated(data, t):
    """{(id of a stretch, its side): (metres, 'poor', 'fair' or 'good')} of a town whose survey also marks what is in the way. A town with "state" has sentences of its own (conditions)."""
    if t['map'].get('state'): return {}
    return {(p['id'], side): (p['length_m'], v) for p in stretches(data, t) for side in SIDES if (v := p.get(f'survey_sidewalk_{side}_condition')) in RATED}

def told(found, state):
    """marks() without the serious damage on sides that are rated poor, as hindering() in site/features/ask-town.js."""
    kept = {s: (m, [k for k in kinds if k != 'damage' or state.get(s, (0, ''))[1] != 'poor']) for s, (m, kinds) in found.items()}
    return {s: v for s, v in kept.items() if v[1]}

def poor(state, sides):
    """[metres rated poor, metres with a rating] of some sides of blocks, or nothing where none is poor."""
    n = metres(state, sides, RATED); return [n[0], round(math.fsum(state[s][0] for s in set(sides) if s in state))] if n[0] else []

def guides(data, page, t):
    """{(id of a stretch, its side): (metres, 'whole', 'part' or 'none')} of a town whose survey looked for the guide path, only where the letter about a street would say it. guide() in site/fit.js decides that."""
    rows = [p for p in stretches(data, t) if any(p.get(f'survey_guide_path_{side}') for side in SIDES)]
    if not rows: return {}
    said = json.loads(subprocess.run(['node', '-e', GUIDE, os.path.abspath(f'{page}/fit.js')], input=json.dumps(rows), capture_output=True, text=True, check=True).stdout)
    return {(p['id'], side): (p['length_m'], v) for p, both in zip(rows, said, strict=True) for side, v in zip(SIDES, both) if v}

def guides_on_wide(data, page, t):
    """[metres without a guide path, all metres where the survey looked for one] on the sidewalks over 2 m wide of the whole town, each side by itself, or nothing where none is missing. guide() in site/report.js counts the same."""
    found = guides(data, page, t); wide = [(p['id'], side) for p in own(data, t) for side in SIDES if p.get(f'survey_sidewalk_{side}_class_m') == '>2.0']; n = metres(found, wide, ('none', 'part', 'whole'))
    return [n[0], sum(n)] if n[0] else []

def conditions(data, t):
    """The same with the condition of each sidewalk. Where the source does not say which side is which, the narrower one stands under 'left' and the wider under 'right': only their sum is ever said."""
    if not t['map'].get('state'): return {}
    named = {'left': 'narrower', 'right': 'wider'}
    return {(p['id'], side): (p['length_m'], v) for p in stretches(data, t) for side in SIDES if (v := p.get(f'survey_sidewalk_{side}_condition') or p.get(f'survey_sidewalk_{named[side]}_condition'))}

def metres(found, sides, values):
    """How many metres of these sides have each of the values, in their order. A side that is there twice counts once."""
    here = [found[s] for s in set(sides) if s in found]
    return [round(math.fsum(m for m, v in here if v == want)) for want in values]      # fsum: the same in any order, so that 260.5 m is never 261 m here and 260 m there

def total(found, sides):
    """(metres, the kinds with the most metres first) of some sides of blocks, given as (id, side). A side that is there twice counts once."""
    here = [found[s] for s in sorted(set(sides)) if s in found]; kinds = Counter()
    for m, some in here:
        for k in some: kinds[k] += m
    return round(sum(m for m, _ in here)), sorted(kinds, key=lambda k: (-kinds[k], k))

def parked(data, t):
    """{(id of a stretch, its side): (number of the count, vehicles)} of a town whose source counted those that stood illegally on the sidewalk. One count is of a whole side of a block, so several stretches can have the same."""
    return {(p['id'], side): (p[f'survey_parked_block_{side}'], n) for p in stretches(data, t) for side in SIDES if (n := p.get(f'survey_parked_on_sidewalk_{side}'))}

def parked_on(found, sides):
    """How many vehicles on these sides, each count once."""
    return sum(dict(found[s] for s in set(sides) if s in found).values())

NEED = .9      # metres that a wheelchair needs, as in site/features/ask-town.js
def squeezed(data, t):
    """{street: [sides of blocks, those with under NEED left at the narrowest point, those of them with nothing left, those of them where the sidewalk itself is wide enough and so can be cleared]} of a town whose source
    measured what is left there (Piraeus). A side of a block can be drawn as several stretches and counts once, as in readings() of build_town_pictures.py. Where the sidewalk itself ends (`ends`), there is nothing to clear."""
    out, seen = {}, set()
    for p in stretches(data, t):
        for side in SIDES:
            left, name, block = p.get(f'survey_at_obstacles_{side}_m'), p['street_name'], p.get(f'survey_block_{side}')
            if left is None or (name, block, side) in seen: continue
            seen.add((name, block, side)); tight = left < NEED; room = tight and (p[f'survey_sidewalk_{side}_min_m'] or 0) >= NEED and [name, block, p[f'{side}_side_is']] not in t['map'].get('ends', [])
            out[name] = [a + b for a, b in zip(out.get(name, [0] * 4), (1, tight, left == 0, room))]
    return out

def exact(data, t):
    """{(id of a stretch, its side): {kind: how many places, or how many metres where the kind is a length}} of a town whose source marks exact places, as Spots.street() in site/spots.js counts them."""
    amount = lambda at: sum(int(b) - int(a) for a, b in (x.split('-') for x in at.split('|'))) if '-' in at else len(at.split('|'))
    return {(p['id'], side): {kind: amount(at) for kind, at in (k.split(':') for k in v.split(';'))} for p in stretches(data, t) for side in SIDES if (v := p.get(f'survey_marks_{side}'))}

def named(found, sides, texts, lang, town):
    """What exact() found on some sides, in words: the places first and then the lengths, the most first, as the report of the town has them (inWay in site/report.js). Nothing where nothing is marked."""
    n = Counter()
    for s in set(sides): n.update(found.get(s, {}))
    place = lambda k: f'way.{k}.one.{town}' in texts      # a length has no text for one
    return ', '.join(texts[f'way.{k}.one.{town}' if n[k] == 1 and place(k) else f'way.{k}.{town}'][lang].replace('{n}', figure(n[k], lang)) for k in sorted(n, key=lambda k: (not place(k), -n[k], k)))

def ramps(data, t):
    """{id of a stretch: [(a crossing or a ramp in metres, what the source says of its ramps)]} of a town whose source records them: 'none', 'one_end' or 'both_ends' for a place to cross that street, 'poor',
    'good' or 'works' for a ramp at such a place, or 'adequate' or 'not_adequate' for a ramp beside it. These are the records of the view "Crossings, ramps". A crossing without a ramp record, most of them level with the street, is left out, and so is a footbridge, as in
    build_walk.py."""
    if 'access' not in t['map']: return {}
    records, out = [], {}
    for name in ('access', 'crossings'):      # a source can draw its crossings apart from the ramps that it rates
        if name not in t['map']: continue
        records += again.read(f"{data}/{t['map'][name]}.geojson")['features']
    rebuilt = town_files.rebuilt(data)
    for x in records:
        if town_files.before_works(x, rebuilt): continue
        p = x['properties']; xy = [to_m(*c) for c in (x['geometry']['coordinates'] if x['geometry']['type'] == 'LineString' else [x['geometry']['coordinates']])]
        if (v := p.get('rating') or p.get('ramps') or p.get('condition')) and p.get('place') != 'footbridge':
            for i in p['stretches']: out.setdefault(i, []).append((p['id'], LineString(xy) if len(xy) > 1 else Point(xy), v))
    return out

# what a source says of a crossing or a ramp: first what is a reason to write, the worst first, then the rest
RAMPS = {'crossings': (('none', 'one_end'), ('both_ends',)), 'condition': (('poor',), ('good', 'works')), 'rated': (('not_adequate',), ('adequate',))}

def ramps_near(found, stretches, ground, reach):
    """{number of a crossing or ramp: what the source says} for those of these stretches within so many metres of a place. One that belongs to several stretches is there once."""
    return {i: v for s in set(stretches) for i, g, v in found.get(s, ()) if ground.distance(g) <= reach}

def ramps_on(found, stretches):
    """The same for all of these stretches, wherever they are."""
    return {i: v for s in set(stretches) for i, _, v in found.get(s, ())}

def ramps_told(here, kind):
    """How many of them have each of the values of this kind (RAMPS) that are a reason to write, and how many are of the kind: [of the first, ..., all]."""
    n = Counter(here.values()); bad, rest = RAMPS[kind]; return [*(n[v] for v in bad), sum(n[v] for v in bad + rest)]

def ramps_said(here, texts, lang, on_plan=False):
    """What is a reason to write among them, in the words of the letter about a street, the worst first. Nothing where nothing is. on_plan: in the words for a plan that draws its crossings and its ramps apart."""
    (none, one, all_), (poor, built) = ramps_told(here, 'crossings'), ramps_told(here, 'condition')
    return ', '.join(texts[f'ask-town.{key}'][lang].replace('{n}', figure(n, lang)).replace('{all}', figure(of, lang)) for key, n, of in (('plan_none' if on_plan else 'ramps_none', none, all_), ('plan_one' if on_plan else 'ramps_one', one, all_), ('ramps_poor', poor, built)) if n)

to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform

def spots(data, t):
    """{(id of a stretch, its side): [(kind, a point or a line in metres)]} of a town whose source marks exact places."""
    if not t['map'].get('file'): return {}
    rows = again.read(f"{data}/{t['map']['file']}.geojson")['features']
    out = {}
    for x in rows:
        p = x['properties']
        for side in SIDES:
            if not (v := p.get(f'survey_marks_{side}')): continue
            line = LineString([to_m(*c) for c in x['geometry']['coordinates']]); here = out[p['id'], side] = []
            for k in v.split(';'):
                kind, at = k.split(':')
                for m in at.split('|'): a, _, b = m.partition('-'); here.append((kind, substring(line, float(a), float(b)) if b else line.interpolate(float(a))))
    return out

def near(found, sides, ground, reach):
    """What is marked on these sides within so many metres of a place: [the nearest, the furthest, [[kind, how many places, or how many metres where the kind is a length]]], or None."""
    area, n, far, long = ground.buffer(reach), Counter(), [], set()
    for s in sorted(set(sides)):
        for kind, g in found.get(s, ()):
            if g.geom_type == 'Point':
                if (d := ground.distance(g)) <= reach: n[kind] += 1; far.append(d)
            elif (g := g.intersection(area)).length >= 1:
                n[kind] += g.length; long.add(kind); far.append(ground.distance(g))
    return [round(min(far)), round(max(far)), [[k, round(n[k])] for k in sorted(n, key=lambda k: (k in long, -n[k], k))]] if far else None
