"""What a survey marks as hindering a wheelchair on each side of a block, for the texts that people hand to a municipality: the page of one school, hospital or stop (build_school.py) and
the question for the council (build_question.py). Athens has it in survey_obstacles_left and survey_obstacles_right, for whole sides of blocks, and Chania in survey_marks_left and
survey_marks_right, at exact places: see "In a wheelchair's way" in README.md.

For Athens it is counted as on the card and in the letter about a street: each side by itself, and always the whole side of a block, because the survey does not say where along it the point is, or what
width is left. In Chania only what lies near the school, hospital or stop is counted (spots, near). Neither ever changes which streets a list has. A town without such columns has no marks, and its texts say nothing about it.

The same two facts that the letter about a street adds are here for the letters about a school, a hospital and a stop, counted by whole sides of blocks too: the guide path for blind people
(guides, with the rule of site/fit.js itself), and the condition of the sidewalks (conditions).
"""
from collections import Counter
import json, os, subprocess
from pyproj import Transformer
from shapely.geometry import LineString
from shapely.ops import substring

SIDES = ('left', 'right')
CONDITIONS = ('poor', 'worn', 'fair', 'good_obstacles')      # the worst first, as in site/features/ask-town.js. A good one is no reason to write
GUIDE = "const { readFileSync } = require('fs'), [file] = process.argv.slice(1); const Fit = new Function(readFileSync(file, 'utf8') + ';return Fit')(); console.log(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map(p => ['left', 'right'].map(d => Fit.guide(p, d)))));"

def stretches(data, t):
    """The rows of a town. t: its file in data/towns/."""
    if not t['map'].get('file'): return []
    with open(f"{data}/{t['map']['file']}.geojson", encoding='utf8') as f: return [x['properties'] for x in json.load(f)['features']]

def marks(data, t):
    """{(id of a stretch, its side): (metres, kinds)} of a town, only where something is marked."""
    return {(p['id'], side): (p['length_m'], p[f'survey_obstacles_{side}'].split(';')) for p in stretches(data, t) for side in SIDES if p.get(f'survey_obstacles_{side}') not in (None, 'none')}

def guides(data, page, t):
    """{(id of a stretch, its side): (metres, 'whole', 'part' or 'none')} of a town whose survey looked for the guide path, only where the letter about a street would say it. guide() in site/fit.js decides that."""
    rows = [p for p in stretches(data, t) if any(p.get(f'survey_guide_path_{side}') for side in SIDES)]
    if not rows: return {}
    said = json.loads(subprocess.run(['node', '-e', GUIDE, os.path.abspath(f'{page}/fit.js')], input=json.dumps(rows), capture_output=True, text=True, check=True).stdout)
    return {(p['id'], side): (p['length_m'], v) for p, both in zip(rows, said, strict=True) for side, v in zip(SIDES, both) if v}

def conditions(data, t):
    """The same with the condition of each sidewalk. Where the source does not say which side is which, the narrower one stands under 'left' and the wider under 'right': only their sum is ever said."""
    if not t['map'].get('state'): return {}
    named = {'left': 'narrower', 'right': 'wider'}
    return {(p['id'], side): (p['length_m'], v) for p in stretches(data, t) for side in SIDES if (v := p.get(f'survey_sidewalk_{side}_condition') or p.get(f'survey_sidewalk_{named[side]}_condition'))}

def metres(found, sides, values):
    """How many metres of these sides have each of the values, in their order. A side that is there twice counts once."""
    n = Counter()
    for m, v in (found[s] for s in set(sides) if s in found): n[v] += m
    return [round(n[v]) for v in values]

def total(found, sides):
    """(metres, the kinds with the most metres first) of some sides of blocks, given as (id, side). A side that is there twice counts once."""
    here = [found[s] for s in sorted(set(sides)) if s in found]; kinds = Counter()
    for m, some in here:
        for k in some: kinds[k] += m
    return round(sum(m for m, _ in here)), sorted(kinds, key=lambda k: (-kinds[k], k))

to_m = Transformer.from_crs(4326, 2100, always_xy=True).transform

def spots(data, t):
    """{(id of a stretch, its side): [(kind, a point or a line in metres)]} of a town whose source marks exact places."""
    if not t['map'].get('file'): return {}
    with open(f"{data}/{t['map']['file']}.geojson", encoding='utf8') as f: rows = json.load(f)['features']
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
