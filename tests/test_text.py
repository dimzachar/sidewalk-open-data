"""The page's text: all of it in site/text.json, site/text/ and the files of the towns, all of it in both languages, saying the same."""
import json, re
import town_files
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')      # stops when a key is there twice
PAGE = town_files.page(ROOT / 'data', ROOT / 'site')
SCRIPTS = PAGE + ''.join(f.read_text(encoding='utf8') for f in sorted([*(ROOT / 'site').glob('*.js'), *(ROOT / 'site/features').glob('*.js')]))
PUBLISHED = town_files.published(ROOT / 'data')
ROWS = [f['properties'] for f in json.loads((ROOT / 'data/segments.geojson').read_text(encoding='utf8'))['features']]
ACCESS = [f['properties'] for f in json.loads((ROOT / 'data/access.geojson').read_text(encoding='utf8'))['features']]
ATHENS = [f['properties'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']]
ATHENS_ACCESS = [f['properties'] for f in json.loads((ROOT / 'data/athens-access.geojson').read_text(encoding='utf8'))['features']]
CHANIA = [f['properties'] for f in json.loads((ROOT / 'data/chania.geojson').read_text(encoding='utf8'))['features']]
CHANIA_ACCESS = [f['properties'] for f in json.loads((ROOT / 'data/chania-access.geojson').read_text(encoding='utf8'))['features']]
TOWNS = town_files.towns(ROOT / 'data')
EVERYWHERE = [f['properties'] for t in TOWNS.values() if 'file' in t for f in json.loads((ROOT / f"data/{t['file']}.geojson").read_text(encoding='utf8'))['features']]
PLACES = json.loads((ROOT / 'data/places.json').read_text(encoding='utf8'))
# texts chosen by a value in the data, as T('start.' + value)
FROM_DATA = {'class': 'road_class', 'surface': 'surface', 'outline': 'outline_check', 'thesis_note': 'thesis_2009_note', 'confidence': 'confidence', 'walk': 'left_side_is',
             'plan': 'plan_state', 'today': 'today_basis'}

numbers = lambda t: sorted(n.replace(',', '.') for n in re.findall(r'\d+(?:[.,]\d+)*', re.sub(r'<[^>]*>', '', t)))
tags = lambda t: sorted(re.findall(r'<[^>]*>', t))
holes = lambda t: sorted(re.findall(r'\{\w+\}', t))

def same(en, el, where):
    """Both languages are there, with the same figures, links and places to fill in."""
    assert en and en.strip(), f'{where} has no English text'
    assert el and el.strip(), f'{where} has no Greek text'
    assert (numbers(en), tags(en), holes(en)) == (numbers(el), tags(el), holes(el)), where

def test_every_text_is_in_both_languages_and_says_the_same():
    for k, v in TEXT.items():
        assert set(v) == {'en', 'el'}, k
        same(v['en'], v['el'], k)
        assert k == 'language.other' or v['en'] in ('{w} m',) or re.search('[α-ωά-ώ]', v['el'], re.I), f'{k} is not Greek'

def test_published_figures_are_described_in_both_languages():
    for name, s in PUBLISHED['sources'].items():
        same(s['title'], s.get('title_el'), name)
    for w in PUBLISHED['widths']:
        for k in ('extent', 'note'):
            if w.get(k):
                same(w[k], w.get(f'{k}_el'), (w['street'], w['status'], k))
    # the page finds the Greek of a note in the dataset by its English
    notes = {w['note'] for w in PUBLISHED['widths']}
    assert not {p[k] for p in ROWS for k in ('existing_note', 'planned_note') if p[k]} - notes

def test_every_value_in_the_data_has_a_text():
    needed = {f'{start}.{p[column]}' for p in ROWS + CHANIA for start, column in FROM_DATA.items() if p.get(column)}
    needed |= {f"walk.{p['right_side_is']}" for p in ROWS}
    needed |= {f"class.{p['road_class']}" for p in EVERYWHERE if p.get('road_class')}
    needed |= {f'{start}.{name}' for name in TOWNS for start in ('area', 'headline')}
    needed |= {f'part.{name}.{part}' for name, t in TOWNS.items() for part in t.get('parts', ())}
    needed |= {f"{start}.{t['about']}" for t in TOWNS.values() for start in ('lead', 'take.credits')}
    needed |= {f'note.{name}' for name, t in TOWNS.items() if t['about'] == 'planned'}
    needed |= {f"place_name.{o['name']}" for o in PLACES if o['name'].isascii()}
    needed |= {f'{k}.{o[k]}' for o in ACCESS for k in ('markings', 'kerb', 'ramp', 'handrail') if o[k]}
    needed |= {f"condition.{p[f'survey_sidewalk_{k}_condition']}" for p in ATHENS for k in ('left', 'right') if p[f'survey_sidewalk_{k}_condition']}
    needed |= {f'way.{o}.athens' for p in ATHENS for k in ('left', 'right') for o in (p[f'survey_obstacles_{k}'] or 'none').split(';') if o != 'none'}
    needed |= {f"{start}.{o.get(k) or 'unknown'}" for o in ATHENS_ACCESS if o['kind'] == 'crossing' for start, k in (('place_kind', 'place'), ('ramps', 'ramps'), ('zebra', 'markings'))}
    needed |= {f'{start}.{o[k]}' for o in ATHENS_ACCESS if o['kind'] == 'ramp' for start, k in (('ramp_state', 'condition'), ('turning', 'turning_space')) if o[k]}
    needed |= {f"side_check.{p['side_check']}" for p in CHANIA if p['side_check'] in ('contradicted', 'unchecked')}
    needed |= {f"{start}{o['rating']}" for o in CHANIA_ACCESS for start in ('ramp_rating.', 'key.steps.ramp_')}
    needed |= {f'{start}{v}' for start, some in (('plan_ramps.', ('none', 'one_end', 'both_ends')), ('key.steps.plan_', ('none', 'one', 'both'))) for v in some}
    assert not needed - set(TEXT)

def test_the_page_asks_only_for_texts_that_exist_and_uses_them_all():
    html = set(re.findall(r'data-t(?:-[a-z-]+)?="([^"$]+)"', SCRIPTS))
    assert not (html | set(re.findall(r"\b(?:T|say)\('([^']+)'[,)]", SCRIPTS))) - set(TEXT)
    starts = tuple(re.findall(r"'([a-z_.]+\.)'\+", SCRIPTS)) + ('key.', 'open.', 'compare.', 'coverage.', 'news.', 'preview.')     # T('start.'+value); test_open_data.py, test_compare.py, test_coverage.py, test_news.py and test_share.py look after the last five
    starts += ('list.',)      # test_streets.py looks after these
    starts += ('notfound.',)      # test_notfound.py looks after these
    titles = {k for f, _ in town_files.features(ROOT / 'data', ROOT / 'site').values() for k in f['text']}      # features.js asks for these
    starts += ('space.',)      # test_space.py looks after these
    starts += ('fold.',)      # test_page_folds.py looks after these
    starts += ('committee.',)      # test_school.py looks after these
    starts += ('search.', 'description')      # test_for_engines.py looks after these
    starts += ('whole-plan.', 'whole-lines.')      # test_whole_plan.py looks after these
    starts += ('proper-sidewalk.',)      # test_proper_sidewalk.py looks after these
    starts += ('legal.',)      # test_legal.py looks after these
    starts += ('way.',)      # test_in_the_way.py and test_spots.py look after these
    starts += ('worst.', 'tabs.')      # test_worst.py and test_place_pick.py look after these
    starts += ('ask-town.side.', 'ask-town.path_')      # test_ask_town.py looks after these
    starts += ('rebuilt.',)      # test_rebuilt.py looks after these
    starts += ('proposed.',)      # test_proposed.py looks after these
    starts += ('city-check.',)      # test_city_check.py looks after these
    starts += ('ramps-drawn.',)      # test_ramps_drawn.py looks after these
    starts += ('plan-works.',)      # test_plan_works.py looks after these
    starts += ('street-works.',)      # test_street_works.py looks after these
    starts += ('state.ramps_', 'state.path_', 'state.obstacles_', 'state.quality_', 'ask-town.state_quality.')      # test_orestiada.py, test_plan_obstacles.py and test_plan_quality.py look after these
    starts += ('obstacles.',)      # test_plan_obstacles.py and test_plan_quality.py look after these
    starts += ('question.text.',)      # test_question.py looks after these
    starts += ('finding.',)      # test_findings.py looks after these
    starts += ('real.', 'when.')      # test_real.py looks after these
    starts += ('survey.', 'edges.')      # ask-town.js puts the name together, and test_ask_town.py looks at it for every town
    starts += ('grades.',)      # test_grades.py looks after these
    titles |= {k for k in TEXT if k.startswith(('stops.', 'schools.'))}      # test_stops.py and test_schools.py look after these
    titles |= {k for k in TEXT if k.startswith('health.')}      # test_health.py looks after these
    titles |= {k for k in TEXT if k.startswith('homes.')}      # test_homes.py looks after these
    titles |= {k for k in TEXT if k.startswith('duel.')}      # test_duel.py looks after these
    starts += ('school.', 'hospital.', 'stop.')      # test_school.py, test_hospital.py and test_stop.py look after these
    titles |= {k for k in TEXT if (own := re.fullmatch(r'(promised\.\w+)\.\w+', k)) and f"'{own[1]}'" in SCRIPTS}      # promised.js asks for the text of the town first
    assert [k for k in TEXT if k not in html | titles and f"'{k}'" not in SCRIPTS and not k.startswith(starts)] == []

def test_the_page_itself_holds_no_text():
    found = []
    class Page(HTMLParser):
        code = False
        def handle_starttag(self, tag, attrs):
            self.code = tag in ('script', 'style')
            found.extend(v for k, v in attrs if k in ('aria-label', 'title', 'placeholder', 'alt') and v)
        def handle_endtag(self, tag): self.code = False
        def handle_data(self, data):
            if not self.code and re.search(r'[^\W\d_]', data): found.append(data.strip())
    Page().feed(PAGE)
    assert found == [], 'move this text to site/text/<feature>.json'

def test_the_worker_refuses_with_reasons_the_page_can_explain():
    given = re.findall(r'reply\(\s*"(\w+)",\s*"([^"]+)"', (ROOT / 'worker/visitors.ts').read_text(encoding='utf8'))
    given = {code: text for code, text in given if code != 'nothing'}     # only a fault is refused like this, and nobody sees it
    assert given == {k.removeprefix('refused.'): v['en'] for k, v in TEXT.items() if k.startswith('refused.')}

def test_no_file_holds_the_leftovers_of_a_merge():
    """Scripts and data with them stop the build. A guide in docs/ was published with both versions and the marks between them."""
    files = [f for d in ('.github', 'data/towns', 'docs', 'migrations', 'scripts', 'site', 'tests', 'worker') for f in (ROOT / d).rglob('*') if f.suffix in ('.css', '.html', '.js', '.json', '.md', '.py', '.sh', '.sql', '.ts', '.yml') and 'vendor' not in f.parts]
    assert len(files) > 300 and [str(f.relative_to(ROOT)) for f in [*files, *ROOT.glob('*.md')] if re.search(r'^(<{7}|>{7}) ', f.read_text(encoding='utf8'), re.M)] == []

def test_a_list_that_offers_its_first_rows_has_as_many_as_the_button_says():
    """"Show the first 12" stood under two lists that open with 10 rows."""
    said = {int(re.search(r'\d+', v)[0]) for v in TEXT['rank.first'].values()}; assert len(said) == 1
    for f in (ROOT / 'site').rglob('*.js'):
        if "T('rank.first')" in (code := f.read_text(encoding='utf8')): assert {int(n) for n in re.findall(r'\bFIRST = (\d+)', code)} == said, f.name
