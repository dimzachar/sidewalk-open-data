"""What could be built or fixed next, worked out from the data itself, so that the list is never out of date.

Usage : python scripts/find_work.py [signals]  (reads data/, changes nothing)
        signals: the decrypted rows of scripts/signals.sh. What visitors looked for in vain in the last 7 days then comes first.

Each line is a gap that is there today, with its size: a tool or feature that only some towns have, places that were not
looked up, long streets with one side unread, and municipalities that are not on the map although something was found.
A gap is a reason to look, not a decision: CLAUDE.md, "Finding the next thing to build", says what needs a yes first.
What visitors report and which errors they meet is not in here, because it is not public: see "Signals to act on" there.
"""
import json, math, os, sys
from collections import defaultdict
import again, town_files

DATA = os.path.join(os.path.dirname(__file__), '..', 'data')
FEATURES = os.path.join(os.path.dirname(__file__), '..', 'site', 'features')
LONGER = ('summary', 'stepless')      # not lacking anywhere: every town with sidewalk widths has a summary, from site/brief.js, and stepless is for towns without such widths
SIDES = ('left', 'right')
LONG = 300      # metres of one street with exactly one side unread, from which it is worth a line
APART = 50      # metres between the two carriageways of a divided road, at most
LEADS = {'to open': 'a source was found and not opened yet', 'picture': 'the widths are in a picture',
         'unreachable': 'the source did not answer', 'summary only': 'only totals were found, no map'}

def read(path):
    with open(path, encoding='utf-8') as f: return json.load(f)

def rows(data, town, m):
    """The stretches of a town with their lines, and with the names that some towns keep in a file of their own."""
    names = read(f"{data}/{m['names']}.json") if 'names' in m else {}
    # a stretch in the next municipality counts in no list of the page either. data/streets_next_town.json says which these are
    rebuilt = town_files.rebuilt(data)      # nor does one whose sidewalks were rebuilt after the recording
    counted = lambda found: town_files.inside(data, found) if os.path.exists(f'{data}/streets_next_town.json') else found
    return [{**p, 'street_name': p.get('street_name') or names.get(p.get('id')), 'line': f['geometry']['coordinates']}
            for f in counted(again.read(f"{data}/{m.get('file', 'segments')}.geojson")['features']) if (p := f['properties']).get('settlement', town) == town and p.get('id') not in rebuilt]

def known(row, side):
    """Whether a source says anything about the sidewalk on one side, also that there is none. Planned and estimated widths are not looked at."""
    return any(v not in (None, '') and k.endswith('_m') and k.startswith(tuple(f'{source}_sidewalk_{side}_' for source in ('survey', 'existing', 'outline', 'basemap', 'visit'))) for k, v in row.items())

def pedestrian(row):
    return bool(row.get('survey_pedestrian_street') or row.get('survey_steps')) or row.get('road_class') in ('pedestrian', 'steps')

def divided(line, side, others):
    """Whether the other carriageway of a divided road lies on this side: a line of the same street beside the middle of this one, nearly
    parallel and at most APART metres away. That side is then the middle of the road, not an unread sidewalk. As Finds.divided in site/finds.js."""
    east = 111320 * math.cos(math.radians(line[0][1])); at = [(x * east, y * 110950) for x, y in line]
    rest = sum(map(math.dist, at, at[1:])) / 2
    for (px, py), (qx, qy) in zip(at, at[1:]):
        long = math.hypot(qx - px, qy - py)
        if long and long >= rest: break
        rest -= long
    if not long: return False
    u, v = (qx - px) / long, (qy - py) / long; x, y = px + u * rest, py + v * rest; turn = 1 if side == 'left' else -1
    for other in others:
        seen = [((a * east - x) * u + (b * 110950 - y) * v, ((b * 110950 - y) * u - (a * east - x) * v) * turn) for a, b in other]      # along this line, and away from it
        for (a, off), (b, off2) in zip(seen, seen[1:]):
            if a != b and a * b <= 0 and abs(b - a) > abs(off2 - off) and 2 < off - (off2 - off) * a / (b - a) <= APART: return True
    return False

def half_read(rows):
    """Metres by street where one side is known and the other was not read, as the list "Not measured yet" on the page counts them. It asks only
    whether something is known, never how wide: towns have different classes (Athens: under 1 m, 1 to 2 m, over 2 m), so no limit fits them all.
    Pedestrian streets have no sides to read. The key is the district, where a town has them, and the street. The other carriageway may be in the next district."""
    streets, everywhere, out = defaultdict(list), defaultdict(list), {}
    for r in rows:
        if r.get('street_name') and not pedestrian(r): streets[r.get('district'), r['street_name']].append(r); everywhere[r['street_name']].append(r)
    for key, street in streets.items():
        m = 0
        for r in street:
            blank = [s for s in SIDES if not known(r, s)]
            if len(blank) == 1 and not divided(r['line'], blank[0], [o['line'] for o in everywhere[key[1]] if o is not r]): m += r['length_m'] or 0
        if m >= LONG: out[key] = m
    return out

def limited(folder):
    """The features that name their towns, in the first line of their file (site/features.js explains it): {name: that line}."""
    found = {}
    for n in sorted(os.listdir(folder)):
        if not n.endswith('.js'): continue
        with open(f'{folder}/{n}', encoding='utf-8') as f: where = json.loads(f.readline().removeprefix('//'))
        if 'towns' in where: found[n[:-3]] = where
    return found

def gaps(data=DATA, features=FEATURES):
    """(kind, where, what) for each gap."""
    all_of = {n[:-5]: read(f'{data}/towns/{n}') for n in sorted(os.listdir(f'{data}/towns'))}; towns = {t: x['map'] for t, x in all_of.items()}
    walk = [t for t, m in towns.items() if 'walk' in m['views']]
    tools = sorted({tool for m in towns.values() for tool in m.get('tools', []) if tool not in LONGER})
    for tool in tools:
        without = [t for t in walk if tool not in towns[t].get('tools', []) and tool not in all_of[t].get('lacks', {})]      # `lacks` says why a town cannot have it
        have = sum(tool in towns[t].get('tools', []) for t in walk)
        if without: yield 'feature', tool, f'{have} of {len(walk)} towns with sidewalk widths have it. Not yet: {", ".join(without)}'
    for name, where in limited(features).items():
        could = [t for t, m in towns.items() if 'view' not in where or where['view'] in m['views']]; without = [t for t in could if t not in where['towns']]
        if without: yield 'feature', name, f'written for {", ".join(where["towns"])} only. Check which of these have what it reads: {", ".join(without)}'
    for town, m in towns.items():      # for the search by name in every town. Agios Nikolaos and Elounda share segments.geojson, which has its places inside
        if 'file' in m and not os.path.exists(f'{data}/places/{town}.json'): yield 'places', town, f'run scripts/fetch_town_places.py {town}'
    for town in walk:
        found = half_read(rows(data, town, towns[town]))
        if found:
            longest = max(found, key=found.get)
            yield 'unread side', town, f'{len(found)} street(s) with {LONG} m or more that have a width on one side only. Longest: {longest[1]}, {found[longest]:.0f} m'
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
