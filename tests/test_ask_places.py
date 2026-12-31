"""The MCP server finds by name what the search box finds: scripts/ask_places.py copies its files. The answers are tested in tests/worker/places.test.ts."""
import json, math
from collections import Counter
from pathlib import Path
import accents, again, ask_places as A
from shapely import STRtree
from shapely.geometry import LineString, Point
from near_ramps import metres

SITE = Path(__file__).parent.parent / '_site'
read = lambda path: json.loads((SITE / path).read_text(encoding='utf8'))
FIND, FOUND, GONE = read('ask/find.json'), read('ask/found.json'), read('ask/towns.json')
PLACES = [(town, kind) for town, kind, n in FIND['groups'] for _ in range(n)]

def test_every_place_of_the_search_box_is_there():
    marks, hoods, named = read('landmarks.json'), read('neighbourhoods.json'), read('named-places.json')
    assert len(FOUND) == len(PLACES) == len(FIND['names']) == sum(map(len, (marks['named'], hoods['named'], named['named'], named['outside'])))
    kinds = Counter(k for _, k in PLACES); assert kinds['neighbourhood'] == len(hoods['named']) and set(kinds) <= set(FIND['kinds']) and {t for t, _ in PLACES} <= set(read('data/v1/index.json')['towns'])
    there = Counter((t, r[0], r[2], r[3]) for (t, _), r in zip(PLACES, FOUND))
    for f in (marks, hoods): assert not Counter((f['places'][r[3]][0], r[0], r[5], r[4]) for r in f['named']) - there

def test_a_place_is_told_with_its_distance_to_the_nearest_mapped_street():
    """Worked out again from the towns' own files, for some places near and all that are far."""
    lines = [metres(LineString(s['line'])) for t in read('data/v1/index.json')['towns'] for s in again.read(f'{SITE}/data/v1/towns/{t}.json')['stretches']]; tree = STRtree(lines)
    some = [r for n, r in enumerate(FOUND) if r[4] > 225 or n % 50 == 0]; assert sum(r[4] > 225 for r in some) > 100
    for name, _, lat, lon, away, (there_lat, there_lon), *_ in some:
        at, there = metres(Point(lon, lat)), metres(Point(there_lon, there_lat))
        assert abs(lines[tree.nearest(at)].distance(at) - away) <= 1 and abs(at.distance(there) - away) <= 3 and tree.query_nearest(there, return_distance=True)[1][0] < 3, name

def test_names_sound_as_on_the_page(visit):
    names = sorted({w for r in FOUND for n in r[:2] for w in A.words(n)}); page = visit(town='')
    assert len(names) > 3000 and page.evaluate('names => names.map(Towns.sound)', names) == [A.sound(n) for n in names]

def test_every_missing_town_of_the_search_box_has_its_reason_and_none_is_on_the_map():
    towns, gone = read('data/v1/index.json')['towns'], read('missing-towns.json')
    for names in (*gone['names'].values(), *(p[:2] for p in gone['more']['places'])):
        for n in names: assert A.key(n) in GONE['missing'] or A.key(n) in GONE['known'], n
    for key, town in GONE['known'].items(): assert set(town) <= set(towns) and key not in GONE['missing']
    for town, t in towns.items():
        for n in t['name'].values(): assert town in GONE['known'][A.key(n)]
    assert {i for at in GONE['missing'].values() for i in at} <= set(range(len(GONE['places']))) and all(p[2] in GONE['of'] for p in GONE['places'])
    assert GONE['of']['vyronas'][1] == gone['why'][gone['reason']['vyronas']]

def test_the_small_squares_are_those_that_a_street_touches():
    first, *rows = read('ask/near.json'); cells = set()
    for n, steps in enumerate(rows):
        x = 0
        for step in steps: x += step; cells.add((first + n, x))
    for town in ('athens', 'lamia', 'kos'):
        for s in again.read(f'{SITE}/data/v1/towns/{town}.json')['stretches'][::20]:
            for lon, lat in s['line']: assert (int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** A.ZOOM), int((lon + 180) / 360 * 2 ** A.ZOOM)) in cells

def test_each_place_and_each_row_stands_on_a_line_of_its_own():
    """The Worker reads only the lines it needs, within the 10 ms of the free plan."""
    assert len((SITE / 'ask/found.json').read_text(encoding='utf8').splitlines()) == len(FOUND) + 2 and (SITE / 'ask/find.json').stat().st_size < 400_000 and (SITE / 'ask/towns.json').stat().st_size < 200_000

def test_every_street_can_be_asked_for_by_name_and_only_those_that_have_one():
    """The names of the tool that reads the widths, and the second ones of the search box."""
    also = {(t, n, s) for t, n, s in read('street-names.json')['also']}; seen = set(); now = lambda town, name: accents.table().get(town, {}).get(name, name)      # the search box has the name with its accent, and this the one of the dataset
    for town in read('data/v1/index.json')['towns']:
        file = read(f'ask/streets/{town}.json'); known = set(read(f'data/v1/streets/{town}.json'))
        assert {r[0] for r in file['streets'] if len(r) == 6} == known, town
        for name, latin, words, heard, long, cut, *second in file['streets']:
            assert name in known and long > 0 and len(words.split()) == len(heard.split()) > max(cut, default=0); seen |= {(town, now(town, name), s) for s in second}
    assert seen == also and A.spelled('Ελ. Βενιζέλου') == (['ελ', 'βενιζελου'], [0]) and A.spelled('Λεωφόρος Αλεξάνδρας') == (['αλεξανδρασ'], [])

def test_the_words_for_slips_are_those_of_the_names_and_towns_that_sound_the_same_are_told_apart():
    words = read('ask/words.json'); there = {w for n in FIND['names'] for w in n.replace(',', ' ').replace('|', ' ').split()} | {w for part in ('kinds', 'towns') for own in FIND[part].values() for w in own}
    assert set(words) == there and all(A.sound(w) == h for h, own in words.items() for w in own.split()) and (SITE / 'ask/words.json').stat().st_size < 250_000
    names = {t: {A.plain(n) for n in x['name'].values()} for t, x in read('data/v1/index.json')['towns'].items()}
    assert 'Πυλί' in {GONE['places'][i][1] for i in GONE['beside'][A.key('Πύλη')]}
    for k, at in GONE['beside'].items():
        for i in at: assert A.key(GONE['places'][i][1]) == k and not any(A.plain(GONE['places'][i][1]) in names[t] for t in GONE['known'][k])
