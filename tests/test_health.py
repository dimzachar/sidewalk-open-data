"""The page of the hospitals and health centres with only narrow or missing sidewalks. test_schools.py tests the rules that the two pages share."""
import json, re
from pathlib import Path
import pytest
from conftest import greek_name
import build_health as H, town_files
from test_stops import at, street

ROOT = Path(__file__).parent.parent
TOWNS, CLOSED, _, _ = H.load(ROOT / 'data', ROOT / '_site')
FILES, TEXT = town_files.files(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
PAGE = (ROOT / '_site/health.html').read_text(encoding='utf8')
PLACES = {f.stem: [p for p in json.loads(f.read_text(encoding='utf8'))['places'] if p['kind'] == 'health'] for f in (ROOT / 'data/places').glob('*.json')}

def test_only_health_services_count_and_never_the_practice_of_one_doctor():
    row = [street('a', (0, 0), (60, 0), 'none', '<1.5')]; place = lambda kind, osm: {'kind': kind, 'name': 'x', 'osm': osm, 'xy': at(30, 6)}
    assert H.town_health(row, [place('health', 'node/1')])['count']['listed'] == 1
    assert H.town_health(row, [place('health', None)])['count']['listed'] == 1      # the municipality's own places have no id
    assert not any(H.town_health(row, [place('school', 'node/1'), place('health', next(iter(H.PRACTICES)))])['count'].values())

def test_every_practice_left_out_is_still_in_the_data():
    assert set(H.PRACTICES) <= {p['osm'] for places in PLACES.values() for p in places}, 'this one can go from PRACTICES'

def test_no_listed_place_has_a_wide_side_in_the_towns_own_columns():
    """Read again from the dataset, not through the open dataset."""
    assert sum(len(t['listed']) for t in TOWNS.values()) > 5
    for n, t in TOWNS.items():
        rows = {f['properties']['id']: f['properties'] for f in json.loads((ROOT / f"data/{FILES[n]['map'].get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']}
        for x in t['listed']:
            assert x['streets']
            for s, sides in x['streets']:
                assert all(v in ('none', 'narrow') for _, v, _ in sides)
                p = rows[s['id']]; classes = [p.get(f'survey_sidewalk_{side}_class_m') for side in ('left', 'right')]
                if p.get('existing_source'): continue      # a study goes before the survey
                assert not any(c and c != 'none' and (c[0] in '>≥' or float(re.findall(r'[\d.]+', c)[-1]) > t['limit']) for c in classes), (n, x['name'], classes)

def test_no_place_is_listed_in_two_towns():
    spots = [tuple(x['xy']) for t in TOWNS.values() for x in t['listed']]
    assert len(spots) == len(set(spots))

def test_the_page_has_every_town_and_place_in_both_languages():
    for lang in ('en', 'el'):
        main = re.search(rf'<main lang="{lang}".*?</main>', PAGE, re.S)[0]
        for n, t in TOWNS.items(): assert (f'data-town="{n}"' in main) == bool(sum(t['count'].values())), n
        assert main.count('<li data-missing') == sum(len(t['listed']) for t in TOWNS.values()) and '{' not in main and 'None' not in main
        for link in ('href="stops"', 'href="schools"', *(f'href="./#{n}"' for n in CLOSED)): assert link in main
    assert not re.search('accessible|προσβάσιμ', PAGE) and '/health"' in PAGE and 'href="health"' in (ROOT / '_site/schools.html').read_text(encoding='utf8')
    script = ''.join((ROOT / f'scripts/{n}.py').read_text(encoding='utf8') for n in ('build_schools', 'build_health', 'build_stops'))
    for k in TEXT:
        if k.startswith('health.'): assert k.removeprefix('health.') in script or f"'{k.split('.')[-1]}'" in script, k

@pytest.mark.parametrize('locale, lang, width', [('en-GB', 'en', 1280), ('el-GR', 'el', 390)])
def test_visitors_reach_it_from_the_map_and_open_a_street(visit, locale, lang, width):
    page = visit(locale=locale, width=width)
    page.click('#g-town > summary'); page.click('#g-pages > summary'); page.click('a[data-t="panel.places"]'); page.click(f'main[lang={lang}] .tabs a[href$="health"]'); page.wait_for_url('**/health'); page.wait_for_selector(f'main[lang={lang}] h1')
    assert page.inner_text('main:visible h1') == TEXT['health.heading'][lang] and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.click('main:visible details[data-town="athens"] > summary'); link = page.locator('main:visible details[data-town="athens"] li a').first; name = greek_name(link)
    link.click(); page.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=name)
    assert page.get_attribute('#town', 'data-town') == 'athens' and page.problems == []
