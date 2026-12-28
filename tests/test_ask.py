"""What the MCP server says about bad streets is what the pages say: scripts/build_ask.py copies, and counts nothing. The answers are tested in tests/worker/mcp.test.ts."""
import json
from pathlib import Path
import build_ask as A, town_files

SITE = Path(__file__).parent.parent / '_site'
read = lambda path: json.loads((SITE / path).read_text(encoding='utf8'))
INDEX = read('ask/index.json')

def test_every_list_and_every_place_of_the_pages_is_there():
    assert set(INDEX['worst']) == {f.stem for f in (SITE / 'embed/worst').glob('*.json')}
    for kind in A.KINDS: assert set(INDEX[kind.places]) == {f.stem for f in (SITE / kind.name).glob('*.json')}, kind.name

def test_the_figures_are_those_of_the_pages():
    for town in INDEX['worst']:
        page, here = read(f'embed/worst/{town}.json'), read(f'ask/{town}.json')['worst']
        for l in A.LANGS: assert [(r['bad'], r['none'], r['widths'], '.' + r['href']) for r in here[l]['rows']] == [(r['bad'], r['none'], r['widths'], r['href']) for r in page[l]['rows']] and here[l]['rule'] == page[l]['rule']
    for kind in A.KINDS:
        for town in INDEX[kind.places]:
            page, here = read(f'{kind.name}/{town}.json'), read(f'ask/{town}.json')[kind.places]
            assert [(p['at'], p['metres'], [r[:4] for r in p['streets']]) for p in here['places']] == [(p['at'], p['metres'], [r[:4] for r in p['streets']]) for p in page['places']] and here['widths'] == page['widths'], (kind.name, town)

def test_only_recorded_widths_and_every_link_leads_to_a_page():
    sources = read('data/v1/index.json')['towns']
    for town in {t for k, v in INDEX.items() if k != 'site' for t in v}:
        assert any((w['part'], w['state']) == ('sidewalk', 'existing') for w in sources[town]['widths']), town
        told = read(f'ask/{town}.json')
        if 'worst' in told: assert set(told['worst']['en']['sources']) <= set(sources[town]['sources']) and (SITE / f'worst/{town}.html').is_file() and (SITE / f'el/worst/{town}.html').is_file()
        for kind in A.KINDS:
            for p in told.get(kind.places, {'places': []})['places']: assert not p['streets'] or (SITE / f"{kind.name}/{town}/{'-'.join(map(str, p['at']))}.html").is_file(), (town, p['name'])

def test_no_two_towns_share_a_name():
    """The tools take the name of a town in place of its key."""
    names = [n for t in read('data/v1/index.json')['towns'].values() for n in t['name'].values()]; assert len(names) == len(set(names))
