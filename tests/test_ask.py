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
        page, here = read(f'embed/worst/{town}.json'), read(f'ask/worst/{town}.json')
        for l in A.LANGS: assert [(r['bad'], r['none'], r['widths'], '.' + r['href']) for r in here[l]['rows']] == [(r['bad'], r['none'], r['widths'], r['href']) for r in page[l]['rows']] and here[l]['rule'] == page[l]['rule']
    for kind in A.KINDS:
        for town in INDEX[kind.places]:
            page, here = read(f'{kind.name}/{town}.json'), read(f'ask/{kind.places}/{town}.json')
            assert [(p['at'], p['metres'], [r[:4] for r in p['streets']]) for p in here['places']] == [(p['at'], p['metres'], [r[:4] for r in p['streets']]) for p in sorted(page['places'], key=lambda p: -p['metres'][0])] and here['widths'] == page['widths'], (kind.name, town)

def test_only_recorded_widths_and_every_link_leads_to_a_page():
    sources = read('data/v1/index.json')['towns']
    for town in {t for k, v in INDEX.items() if k not in ('site', 'unnamed', 'question') for t in v}:
        assert any((w['part'], w['state']) == ('sidewalk', 'existing') for w in sources[town]['widths']), town
        if town in INDEX['worst']: assert set(read(f'ask/worst/{town}.json')['en']['sources']) <= set(sources[town]['sources']) and (SITE / f'worst/{town}.html').is_file() and (SITE / f'el/worst/{town}.html').is_file()
        for kind in A.KINDS:
            for p in read(f'ask/{kind.places}/{town}.json')['places'] if town in INDEX[kind.places] else []: assert not p['streets'] or (SITE / f"{kind.name}/{town}/{'-'.join(map(str, p['at']))}.html").is_file(), (town, p['name'])

def test_the_question_for_the_council_is_named_only_where_the_report_has_one():
    towns = read('data/v1/index.json')['towns']; assert set(INDEX['question']) == {t for t in towns if (SITE / f'{t}-question.json').is_file() and read(f'{t}-question.json')}
    for town, districts in INDEX['question'].items():
        assert (SITE / f'{town}.html').is_file() and districts == len(list(SITE.glob(f'{town}-[0-9]*-question.json'))), town

def test_no_two_towns_share_a_name():
    """The tools take the name of a town in place of its key."""
    names = [n for t in read('data/v1/index.json')['towns'].values() for n in t['name'].values()]; assert len(names) == len(set(names))

def test_every_place_stands_on_a_line_of_its_own():
    """The Worker reads only the lines it needs, within the 10 ms of the free plan, so nothing but the places may grow with a town."""
    for kind in A.KINDS:
        for town in INDEX[kind.places]:
            head, *lines, end = (SITE / f'ask/{kind.places}/{town}.json').read_text(encoding='utf8').splitlines(); assert end == ']}' and head.endswith(',"places":[')
            assert [json.loads(l.removesuffix(',')) for l in lines] == read(f'ask/{kind.places}/{town}.json')['places'] and len(head.encode()) < 60_000, town
            assert all(f'"at":[{",".join(map(str, json.loads(l.removesuffix(","))["at"]))}],' in l for l in lines)

def test_words_leave_out_accents_and_the_ending_of_a_number(): assert A.words('66ο Γυμνάσιο Αθηνών') == ['66', 'γυμνασιο', 'αθηνων'] and A.words('7i LYKAVITTOU') == ['7', 'lykavittou'] and A.words('Αγ. Ιωάννης') == ['αγ', 'ιωαννησ']

def test_every_stretch_without_a_name_has_the_words_of_the_map():
    """The words of the button "I can't pass here" and of the letters (nameless.py), so that no tool says it in another way."""
    import nameless
    for town in INDEX['unnamed']:
        numbers, *words = read(f'ask/unnamed/{town}.json'); found = read(f'cant-pass/unnamed/{town}.json')
        assert set(numbers) == {i for b in found.values() for i in b['ids']}
        rows = {spot: {'id': b['ids'][0], 'street_name': None} for spot, b in found.items()}; nameless.tell(SITE, town, rows.values())
        for spot, b in found.items():
            [n] = {numbers[i] for i in b['ids']}; said = rows[spot]['nameless']
            for l, there in zip(A.LANGS, words): assert there[n] in (said[l], f"{said[l]} ({spot.replace(',', ', ')})")
        for there in words: assert len(set(there)) == len(there), town      # two streets never have the same words

def test_only_a_town_whose_names_are_kept_apart_has_stretches_without_a_name_or_words():
    for town in read('data/v1/index.json')['towns']:
        said = read(f'ask/unnamed/{town}.json')[0] if town in INDEX['unnamed'] else {}; apart = {i for s in read(f'data/v1/streets/{town}.json').values() for i in s['ids']}
        assert all(s['street_name'] or s['id'] in said or s['id'] in apart for s in read(f'data/v1/towns/{town}.json')['stretches']), town
