"""A town is added with files of its own: data/towns/<town>.json and docs/towns/<town>.md. No shared file changes."""
import json, re, shutil
import town_files
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
FILES = {town: t for town, t in town_files.files(ROOT / 'data').items() if 'order' in t}          # towns without a place of their own in the lists would stand among the one added here

@pytest.fixture
def data(tmp_path):
    (tmp_path / 'towns').mkdir()
    for town in FILES: shutil.copy(ROOT / f'data/towns/{town}.json', tmp_path / 'towns')
    for f in ('published_widths.json', 'open_data_sources.json'): shutil.copy(ROOT / 'data' / f, tmp_path)
    return tmp_path

def corfu():
    """A town that is not on the map, made from Lamia's file."""
    t = json.loads((ROOT / 'data/towns/lamia.json').read_text(encoding='utf8').replace('lamia', 'corfu').replace('Lamia', 'Corfu').replace('στη Λαμία', 'στην Κέρκυρα').replace('Λαμία', 'Κέρκυρα'))
    del t['order']
    return t

def write(data, name, t): (data / f'towns/{name}.json').write_text(json.dumps(t, ensure_ascii=False), encoding='utf8')

def test_a_new_file_is_enough_for_a_new_town(data):
    write(data, 'corfu', corfu()); T = town_files.texts(data, ROOT / 'site')
    assert list(town_files.towns(data)) == [*FILES, 'corfu'] and T['area.corfu']['el'] == 'Κέρκυρα'
    assert 'Rafina, Chalandri, Corfu and parts of' in T['description']['en'] and 'στη Ραφήνα, στο Χαλάνδρι, στην Κέρκυρα, σε μέρος' in T['description']['el']
    assert '<div id="about-corfu" hidden>' in town_files.page(data, ROOT / 'site')
    assert 'corfu' in town_files.published(data)['sources'] and 'corfu' in town_files.open_data(data)['towns'] and 'Corfu accessibility plan' in town_files.pages(data)

@pytest.mark.parametrize('change, says', [
    (lambda t: t.pop('text'), 'no "text"'), (lambda t: t.pop('described'), 'no "described"'), (lambda t: t.pop('open_data'), 'no "open_data"'),
    (lambda t: t['text'].update({'area': {'en': 'x', 'el': 'x'}}), 'without the name of the town'),
    (lambda t: t['sources'].update({'athens': {}}), 'the source athens, which is somewhere else too')])
def test_a_mistake_in_a_file_stops_the_build(data, change, says):
    t = corfu(); change(t); write(data, 'corfu', t)
    with pytest.raises(SystemExit, match=says): town_files.published(data)

def test_a_key_that_is_there_twice_stops_the_build(data):
    (data / 'towns/corfu.json').write_text('{"map": {}, "map": {}}', encoding='utf8')
    with pytest.raises(SystemExit, match='key twice'): town_files.files(data)

def test_a_page_that_cannot_be_checked_is_one_of_the_pages(data):
    t = corfu(); page = 'Corfu accessibility plan'; t['unchecked'] = {page: 'why'}; write(data, 'corfu', t)
    assert town_files.unchecked(data)[page] == 'why'
    t['unchecked'] = {'Corfu': 'why'}; write(data, 'corfu', t)
    with pytest.raises(SystemExit, match='no town has: Corfu'): town_files.unchecked(data)

@pytest.mark.parametrize('name, key, says', [('bridges', 'bridges.title', None), ('bridges', 'title.bridges', 'does not start with "bridges."'), ('town', 'town.map', 'both have the text town.map')])
def test_a_feature_brings_its_texts_in_a_file_of_its_own(tmp_path, name, key, says):
    (tmp_path / 'text').mkdir(); shutil.copy(ROOT / 'site/text.json', tmp_path)
    (tmp_path / f'text/{name}.json').write_text(json.dumps({key: {'en': 'Bridges', 'el': 'Γέφυρες'}}), encoding='utf8')
    if not says:
        assert town_files.texts(ROOT / 'data', tmp_path)[key]['el'] == 'Γέφυρες'
        return
    with pytest.raises(SystemExit, match=says): town_files.texts(ROOT / 'data', tmp_path)

def test_every_town_has_a_page_about_it():
    pages = {f.stem: f.read_text(encoding='utf8') for f in (ROOT / 'docs/towns').glob('*.md')}
    together = {'agios-nikolaos', 'elounda'} | set(re.findall('rafina|acharnes|elefsina', 'rafina-acharnes-elefsina'))       # the first two are in README.md
    assert set(FILES) - set(pages) <= together and all('## Terms' in t for t in pages.values())
    for name, text in pages.items():
        for link in re.findall(r'\]\((?!http)([^)#]+)', text): assert (ROOT / 'docs/towns' / link).exists(), (name, link)

def test_every_section_and_source_that_a_town_names_exists():
    page = town_files.page(ROOT / 'data', ROOT / 'site'); sources = town_files.published(ROOT / 'data')['sources']
    for town, t in FILES.items():
        assert f'<div id="about-{t["map"]["about"]}"' in page, town
        assert t['map'].get('source', 'survey') in sources, town
        assert t['described']['in'] in ('whole', 'part', 'crete', 'planned'), town
        assert (t['described']['in'] == 'planned') == ('plan' in t['map']['views'] and 'walk' not in t['map']['views']), town
