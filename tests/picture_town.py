"""What every town read from a picture must hold. Used by the tests of those towns."""
import csv, json, re
from collections import Counter
from pathlib import Path
import again, town_files
from conftest import choose
from test_map import colours, english, ready

ROOT = Path(__file__).parent.parent
WALKS, ROADS = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m'), ('survey_road_class_m',)

class Town:
    def __init__(self, name):
        self.name = name; self.file = json.loads((ROOT / f'data/towns/{name}.json').read_text(encoding='utf8'))
        self.features = again.read(ROOT / f'data/{name}.geojson')['features']; self.rows = [f['properties'] for f in self.features]

    def metres(self, columns, street=None, rows=None):
        m = Counter()
        for p in self.rows if rows is None else rows:
            if street in (None, p['street_name']):
                for k in columns: m[p[k]] += p['length_m']
        return m

    def share(self, columns, *classes, rows=None):
        m = self.metres(columns, rows=rows); del m[None]
        return 100 * sum(m[c] for c in classes) / sum(m.values())

    def narrow(self, *classes):
        """The share in a headline about sidewalks, which leaves out pedestrian streets and steps, as the page says under it."""
        return self.share(WALKS, *classes, rows=[p for p in self.rows if p['road_class'] not in ('pedestrian', 'steps')])

    def main_class(self, columns, street):
        m = self.metres(columns, street); del m[None]
        return m.most_common(1)[0][0]

    def check_data(self, classes):
        """classes: the columns with widths, and the classes that the plan prints for each."""
        with open(ROOT / f'data/{self.name}.csv', encoding='utf-8-sig', newline='') as f:
            assert list(csv.DictReader(f)) == [{k: '' if v is None else str(v) for k, v in f['properties'].items()} for f in again.read(ROOT / f'data/{self.name}.geojson', as_published=True)['features']]
        ids = [p['id'] for p in self.rows]; assert len(set(ids)) == len(ids) and max(map(len, ids)) <= 20
        assert {k for p in self.rows for k in p if k.endswith('_m')} == {'length_m', *classes, 'clear_passage_m'}
        for k, v in classes.items(): assert {p[k] for p in self.rows} == set(v) | {None}, k
        for p in self.rows:
            known = any(p[k] for k in classes)
            assert p['clear_passage_m'] is None and (p['best_evidence'], p['confidence']) == (('survey', 'medium') if known else ('unknown', None)), p['id']
            assert bool(p['survey_date'] or p.get('survey_road_date')) == known, p['id']
        (south, west), (north, east) = self.file['map']['bounds']
        assert not [f['properties']['id'] for f in self.features if f['properties']['best_evidence'] != 'unknown' for x, y in f['geometry']['coordinates'] if not (west < x < east and south < y < north)]

    def check_source(self, name, site, page):
        s = self.file['sources'][name]; assert s['url'].startswith(site) and re.search(rf'PDF pages? (\d+, |\d+ and )*{page}\b', s['title'])

    def visit(self, visit, percent):
        page = ready(visit()); choose(page, self.name); page.wait_for_function(f"document.getElementById('town').dataset.town == '{self.name}' && !document.getElementById('msg').dataset.t"); ready(page)
        assert f'{round(percent)}%' in page.inner_text('#ttl') and colours(page) > 2 and page.locator(f'#about-{self.name}').is_visible() and not page.problems
        return page

    def check_greek(self, visit, allowed=()):
        page = ready(visit(360, 780, locale='el-GR')); start = town_files.texts(ROOT / 'data', ROOT / 'site')[f'headline.{self.name}']['el'].split('{n}')[0]
        choose(page, self.name); page.wait_for_function(f"document.getElementById('ttl').textContent.startsWith('{start}')"); ready(page)
        assert not english(page) - {'PDF', *allowed}, english(page)
        assert page.evaluate('document.documentElement.scrollWidth') <= 360 and not page.problems
