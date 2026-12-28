"""What a survey marks as hindering a wheelchair on each side of a block, for the texts that people hand to a municipality: the page of one school, hospital or stop (build_school.py) and
the question for the council (build_question.py). Only Athens has it today, in survey_obstacles_left and survey_obstacles_right: see "In a wheelchair's way" in README.md.

It is counted as on the card and in the letter about a street: each side by itself, and always the whole side of a block, because the survey does not say where along it the point is, or what
width is left. It never changes which streets a list has. A town without such columns has no marks, and its texts say nothing about it.
"""
from collections import Counter
import json

SIDES = ('left', 'right')

def marks(data, t):
    """{(id of a stretch, its side): (metres, kinds)} of a town, only where something is marked. t: its file in data/towns/."""
    if not t['map'].get('file'): return {}
    with open(f"{data}/{t['map']['file']}.geojson", encoding='utf8') as f: rows = [x['properties'] for x in json.load(f)['features']]
    return {(p['id'], side): (p['length_m'], p[f'survey_obstacles_{side}'].split(';')) for p in rows for side in SIDES if p.get(f'survey_obstacles_{side}') not in (None, 'none')}

def total(found, sides):
    """(metres, the kinds with the most metres first) of some sides of blocks, given as (id, side). A side that is there twice counts once."""
    here = [found[s] for s in sorted(set(sides)) if s in found]; kinds = Counter()
    for m, some in here:
        for k in some: kinds[k] += m
    return round(sum(m for m, _ in here)), sorted(kinds, key=lambda k: (-kinds[k], k))
