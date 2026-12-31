"""The schools and health services beside a stretch, by name, for the question to the municipal council (build_question.py), the lists of the worst streets (build_worst.py) and the proposals of the districts of Athens (build_proposal.py).

"Beside" and which places count are as on /schools and /health (build_schools.py, build_health.py), so nothing is further than build_schools.REACH m. A place without a name in OpenStreetMap is left out,
so a street without a place in the text can still have one. Whether a gate opens on that street is not known, and no text says it.
"""
import json
from latin import latin

def named(data, t, rows):
    """{id of a stretch: (kind, name) of the schools and then of the health services beside it}. t: the file of the town. rows: its stretches in the open dataset."""
    import build_health, build_schools, build_stops, near_ramps      # here, because build_health.py reads build_school.py, which reads build_worst.py and so this file
    file = t['map'].get('file')
    with open(f'{data}/places/{file}.json' if file else f'{data}/places.json', encoding='utf8') as f: places = json.load(f)
    # the older file of Agios Nikolaos and Elounda gives a place without a name one of these (build_stops.py)
    places = [{'osm': None, **p, 'name': None if p['name'] in ('Bus stop', 'School or kindergarten') else p['name']} for p in (places['places'] if file else places)]
    streets, out = build_stops.Streets(rows, 0), {}
    for kind, some in (('school', places), ('health', build_health.services(places))):
        for place, ground in near_ramps.sites(some, kind):
            for i in build_schools.beside(streets, ground) if place['name'] else (): out.setdefault(rows[i]['id'], []).append((kind, place['name']))
    return out

def along(found, ids): return list(dict.fromkeys(n for i in ids for n in found.get(i, [])))

def line(said, places, W, lang):
    """A street of the list with what is beside it. said: the street and its metres. places: what along() gives. W: gives a text of the question in this language."""
    for kind in ('school', 'health'):
        names = [n if lang == 'el' else latin(n) for k, n in places or () if k == kind]
        if names: said = f"{said.rstrip('.')}. {W(f'beside.{kind}' + ('' if len(names) == 1 and ',' not in names[0] else 's'), places=', '.join(names))}"      # schools in the same grounds are one place, with a comma between their names
    return said
