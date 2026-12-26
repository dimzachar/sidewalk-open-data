"""What could be built or fixed next, worked out from the data itself, so that the list is never out of date.

Usage : python scripts/find_work.py [signals]  (reads data/, changes nothing)
        signals: the decrypted rows of scripts/signals.sh. What visitors looked for in vain in the last 7 days then comes first.

Each line is a gap that is there today, with its size: a view that a town has the data for but does not show, places that were
not looked up, long streets with one side unread, and municipalities that are not on
the map although something was found.
A gap is a reason to look, not a decision: CLAUDE.md, "Finding the next thing to build", says what needs a yes first.
What visitors report and which errors they meet is not in here, because it is not public: see "Signals to act on" there.
"""
import csv, json, os, sys
from collections import defaultdict

DATA = os.path.join(os.path.dirname(__file__), '..', 'data')
SIDES = ('left', 'right')
LONG = 300      # metres of one street with exactly one side unread, from which it is worth a line
LEADS = {'to open': 'a source was found and not opened yet', 'picture': 'the widths are in a picture',
         'unreachable': 'the source did not answer', 'summary only': 'only totals were found, no map'}

def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f: return json.load(f) if path.endswith('.json') else list(csv.DictReader(f))

def widths(row, side):
    """What the source says about the sidewalk on one side. Planned and estimated widths are not looked at."""
    return [v for k, v in row.items() if v and k.startswith((f'survey_sidewalk_{side}_', f'basemap_sidewalk_{side}_')) and k.endswith('_m')]

def pedestrian(row):
    return bool(row.get('survey_pedestrian_street')) or row.get('road_class') in ('pedestrian', 'steps')

def half_read(rows):
    """Metres by street where one side has a width and the other was not read. It asks only whether there is a width, never how wide:
    towns have different classes (Athens: under 1 m, 1 to 2 m, over 2 m), so no limit fits them all. Pedestrian streets have no sides to read."""
    out = defaultdict(float)
    for r in rows:
        if r.get('street_name') and not pedestrian(r) and sum(bool(widths(r, s)) for s in SIDES) == 1: out[r['street_name']] += float(r['length_m'] or 0)
    return {name: m for name, m in out.items() if m >= LONG}

def gaps(data=DATA):
    """(kind, where, what) for each gap."""
    towns = {n[:-5]: read(f'{data}/towns/{n}')['map'] for n in sorted(os.listdir(f'{data}/towns'))}
    walk = [t for t, m in towns.items() if 'walk' in m['views']]
    tools = sorted({tool for m in towns.values() for tool in m.get('tools', [])})
    for tool in tools:
        without = [t for t in walk if tool not in towns[t].get('tools', [])]
        if without: yield 'feature', tool, f'{len(walk) - len(without)} of {len(walk)} towns with sidewalk widths have it. Not yet: {", ".join(without)}'
    for town in walk:
        name = towns[town].get('file')
        if not name: continue      # Agios Nikolaos and Elounda share segments.csv, which has its places inside
        if not os.path.exists(f'{data}/places/{town}.json'): yield 'places', town, f'run scripts/fetch_town_places.py {town}'
        found = half_read(read(f'{data}/{name}.csv'))
        if found:
            longest = max(found, key=found.get)
            yield 'unread side', town, f'{len(found)} street(s) with {LONG} m or more that have a width on one side only. Longest: {longest}, {found[longest]:.0f} m'
    leads, there = defaultdict(list), set(towns)
    for n in sorted(os.listdir(f'{data}/inventory')):
        for t in read(f'{data}/inventory/{n}'):
            name = t['municipality'].lower().replace(' ', '-')
            if not any(name == town or name.startswith(town + '-') for town in there): leads[t['status']].append(t['municipality'])
    for status, why in LEADS.items():
        if leads[status]: yield 'source', status, f'{why}: {", ".join(sorted(leads[status]))}'

MISSES = {'town': 'searched for, and not on the map', 'search': 'searches here that found nothing', 'route': 'routes here that no mapped street allows'}

def wanted(signals):
    """(kind, where, what) for each total of what visitors looked for in vain, the largest first. Nothing else in the signals is shown."""
    rows = [r for answer in read(signals) for r in answer['results'] if r.get('kind') in MISSES and 'place' in r]
    for r in sorted(rows, key=lambda r: -r['count']): yield 'in vain', r['place'], f"{r['count']} time(s) on {r['days']} day(s): {MISSES[r['kind']]}"

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    for kind, where, what in [*(wanted(sys.argv[1]) if len(sys.argv) > 1 else ()), *gaps()]: print(f'{kind:12}{where}: {what}')
