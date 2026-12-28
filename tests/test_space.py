"""The page about road and sidewalk: exact widths only, no ranking, and figures that anyone can recompute from the towns' own files."""
import csv, re
from pathlib import Path
import pytest
import build_space as S, town_files

ROOT = Path(__file__).parent.parent
TOWNS, _ = S.load(ROOT / 'data', ROOT / '_site')
FILES = town_files.files(ROOT / 'data')
PAGE = (ROOT / '_site/space.html').read_text(encoding='utf8')
MAIN = {l: re.search(rf'<main lang="{l}".*?</main>', PAGE, re.S)[0] for l in ('en', 'el')}
SHOWN = [n for n, t in TOWNS.items() if S.has_figure(t)]

def width(part, low, high=None, side=None, figure='single', kind='surveyed'):
    return {'part': part, 'side': side, 'state': 'existing', 'kind': kind, 'figure': figure, 'min_m': low, 'max_m': low if high is None else high, 'source': 'x'}
def street(*widths, length=100, on_foot=None): return {'on_foot': on_foot, 'length_m': length, 'widths': list(widths)}

def test_every_town_is_on_the_page_in_both_languages():
    for text in MAIN.values():
        for n in FILES: assert f'href="./#{n}"' in text, n
        assert set(re.findall(r'data-town="([^"]+)"', text)) == set(SHOWN)
        assert '{' not in text and 'None' not in text

def test_the_shares_are_those_of_the_towns_own_files():
    """Read again from the columns, not through the open dataset."""
    columns = {'surveyed': [('survey_road_width_m',) * 2, ('survey_sidewalk_left_min_m', 'survey_sidewalk_left_max_m'), ('survey_sidewalk_right_min_m', 'survey_sidewalk_right_max_m')],
               'outline': [('basemap_road_width_m',) * 2, ('basemap_sidewalk_left_m',) * 2, ('basemap_sidewalk_right_m',) * 2]}
    checked = {'chania', 'dafni-ymittos', 'larissa', 'kalamaria', 'thessaloniki'}
    assert checked <= set(SHOWN)
    for n in checked:
        read, walk, road = 0, [0, 0], 0
        with open(ROOT / f'data/{n}.csv', encoding='utf-8-sig') as f:
            for p in csv.DictReader(f):
                if p.get('survey_pedestrian_street') or p.get('survey_steps') or p['road_class'] in ('pedestrian', 'steps'): continue
                v = [[p[c] for c in pair] for pair in columns[TOWNS[n]['m']['kind']]]
                if p.get('survey_sidewalk_narrower_m'): v[1:] = [[p['survey_sidewalk_narrower_m']] * 2, [p['survey_sidewalk_wider_m']] * 2]
                if not all(x for pair in v for x in pair): continue
                length = float(p['length_m']); read += length; road += length * float(v[0][0])
                for i in (0, 1): walk[i] += length * (float(v[1][i]) + float(v[2][i]))
        assert TOWNS[n]['m']['read'] == pytest.approx(read), n
        assert S.share(TOWNS[n]['m']) == pytest.approx([100 * w / (w + road) for w in walk]), n

def test_a_street_counts_only_with_exact_widths_of_one_kind():
    full = street(width('road', 6), width('sidewalk', 1, side='left'), width('sidewalk', 2, side='right'))
    m = S.measure([full, street(width('road', 6), width('sidewalk', 1, side='left')), street(width('road', 6), width('sidewalk', 1, kind='outline'), width('sidewalk', 1)),
                   street(width('road', 5, 7, figure='class'), width('sidewalk', 1), width('sidewalk', 1)), {**full, 'on_foot': 'pedestrian street'}])
    assert m['read'] == 100 and m['all'] == 400 and S.share(m) == pytest.approx((100 / 3, 100 / 3))

def test_missing_sidewalks_alone_never_make_a_share_of_zero():
    """Where sidewalks come in classes, as in Athens, only "none" is exact."""
    bare = street(width('road', 6), width('sidewalk', 0, figure='none'), width('sidewalk', 0, figure='none'))
    assert S.share(S.measure([bare])) == (0, 0)
    assert S.measure([bare, street(width('road', 6), width('sidewalk', 1, 2, figure='class'))]) is None
    assert TOWNS['athens']['m'] is None

def test_a_range_stays_a_range():
    assert S.share(S.measure([street(width('road', 6), width('sidewalk', 1, 2, figure='span'), width('sidewalk', 1, 2, figure='span'))])) == pytest.approx((25, 40))

def test_the_page_ranks_nobody():
    for lang, text in MAIN.items():
        for section in re.findall(r'<section>.*?</section>', text, re.S):
            names = re.findall(r'data-town="([^"]+)"', section)
            assert names == S.by_name(TOWNS, names, lang) and len({TOWNS[n]['m']['kind'] for n in names}) == 1
        assert 'class="place"' not in text

def test_larissa_says_what_was_left_out():
    for lang, text in MAIN.items(): assert FILES['larissa']['space']['note'][lang] in text

def test_a_link_to_a_town_opens_it_and_its_words_can_be_copied(browser, site):
    context = browser.new_context(locale='el-GR', viewport={'width': 360, 'height': 740}, permissions=['clipboard-read', 'clipboard-write'])
    page = context.new_page(); page.goto(site.url + 'space#larissa')
    town = page.locator('#larissa-el'); town.wait_for()
    assert page.locator('#larissa-en').is_hidden() and abs(town.bounding_box()['y']) < 5
    assert page.evaluate('document.documentElement.scrollWidth') <= 360
    town.locator('.copy').click(); page.wait_for_function("document.querySelector('#larissa-el .copy').textContent === 'Αντιγράφηκε'")
    copied = page.evaluate('navigator.clipboard.readText()')
    assert 'Λάρισα' in copied and copied.endswith('/space#larissa')
    page.click('#lang'); assert page.locator('h1:visible').text_content() == 'How much of the street is sidewalk?'
    context.close()

def test_the_comparison_of_towns_links_to_the_page():
    assert 'href="compare"' in (ROOT / '_site/index.html').read_text(encoding='utf8') and 'href="space"' in (ROOT / '_site/compare.html').read_text(encoding='utf8')
