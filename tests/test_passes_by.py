"""The schools and health services that the question to the municipal council and the proposals of the districts name beside a street: measured again here, without the code that wrote them."""
import json, math, re
from pathlib import Path
import pytest
from shapely.geometry import LineString, Point, Polygon
import town_files

ROOT = Path(__file__).parent.parent
FILES = town_files.files(ROOT / 'data')
NAMED = re.compile(r'^\d\. (.*?): .*?(?:Σχολεί[οα]|Μονάδ(?:α|ες) υγείας) δίπλα: ', re.M)
KINDS = {'school': r'Σχολεί[οα] δίπλα: (.*?)(?=\. Μονάδ|$)', 'health': r'Μονάδ(?:α|ες) υγείας δίπλα: (.*)$'}
read = lambda path: json.loads((ROOT / path).read_text(encoding='utf8'))
QUESTIONS = {p.name.removesuffix('-question.json'): q for p in sorted((ROOT / '_site').glob('*-question.json')) if (q := read(p))}
WITH = [n for n, q in QUESTIONS.items() if NAMED.search('\n'.join(q['el']))]

def test_towns_and_districts_name_what_their_streets_pass(): assert {'athens', 'chaidari', 'dafni-ymittos', 'lykovrysi-pefki', 'athens-5'} <= {*WITH}

@pytest.mark.parametrize('name', WITH)
def test_each_named_place_is_at_most_25_m_from_a_stretch_of_that_street_without_a_wide_enough_side(name):
    town = name if name in FILES else name.rsplit('-', 1)[0]; most = 1 if town == 'athens' else 1.5; rows = read(f'_site/data/v1/towns/{town}.json')['stretches']; text = '\n'.join(QUESTIONS[name]['el'])
    k = math.cos(math.radians(rows[0]['line'][0][1])) * 111320; flat = lambda line: [(x * k, y * 110950) for x, y in line]
    places = read(f"data/places/{FILES[town]['map']['file']}.json")['places']; shape = lambda p: Polygon(flat(p['outline'])).buffer(0) if 'outline' in p else Point(flat([p['xy']])[0])
    drawn = [(p['kind'], shape(p)) for p in places if 'outline' in p]; ground = lambda p: [g for kind, g in drawn if kind == p['kind'] and g.distance(shape(p)) <= 1] or [shape(p)]      # a school is often a point in grounds that have no name
    for said in filter(NAMED.match, text.split('\n')):
        street = NAMED.match(said)[1]; on = [LineString(flat(s['line'])) for s in rows if s['street_name'] == street and not s['on_foot'] and not s.get('rebuilt_by') and {'left', 'right'} == {w['side'] for w in s['widths'] if w['part'] == 'sidewalk' and w['state'] == 'existing' and (w['figure'] == 'none' or (w['min_m'] or 0) < most)}]
        assert on, said
        for kind, pattern in KINDS.items():
            for listed in re.findall(pattern, said):
                here = [p for p in places if p['kind'] == kind and p['name'] and p['name'] in listed]; assert here, said
                assert min(line.distance(g) for p in here for g in ground(p) for line in on) <= 25.5, said
                rest = listed      # nothing stands there that is not the name of a place
                for p in sorted(here, key=lambda p: -len(p['name'])): rest = rest.replace(p['name'], '')
                assert not re.search(r'\w', rest), said

def test_the_source_stands_with_the_names_and_only_there():
    for name, q in QUESTIONS.items():
        for lang, said in (('el', 'που αναφέρονται απέχουν έως 25 μ.'), ('en', 'named are at most 25 m')): assert (said in '\n'.join(q[lang])) == (name in WITH), name
        assert len(NAMED.findall('\n'.join(q['el']))) == len(re.findall(r'^\d\. .*(?:Schools?|Health services?) beside it: ', '\n'.join(q['en']), re.M)), name
