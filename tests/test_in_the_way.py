"""What hinders a wheelchair in Athens, as the survey marked it: on the card of a street, and in the letter to the municipality."""
from collections import Counter
import json, re
from pathlib import Path
import pytest
import town_files
from conftest import unfold
from test_ask_town import BOX
from test_map import english, ready
from figures import put
from test_figures import amount

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
OWN = town_files.findings(ROOT / 'data')['athens']['url']      # the address of what the municipality itself finds, beside that of the survey
FEATURES = json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']
ROWS = [f['properties'] for f in FEATURES]
KINDS = ('poles', 'damage', 'trees', 'levels', 'buildings', 'private', 'utility_boxes', 'stalls', 'stops', 'kiosks', 'tables', 'benches')
SIDES = ('left', 'right')

def kinds(p, d):
    v = p[f'survey_obstacles_{d}']; return v.split(';') if v not in (None, 'none') else []
def is_poor(p, d): return p[f'survey_sidewalk_{d}_condition'] == 'poor'
def told(p, d):
    """What the texts for the municipality name of a side: not "serious damage" where it is rated poor, because the rating is about that."""
    return [k for k in kinds(p, d) if k != 'damage' or not is_poor(p, d)]
def said_of(p, d):
    """The same in the words of the letter about a street, the condition first."""
    return ', '.join([TEXT['condition.poor']['el']] * is_poor(p, d) + [TEXT[f'way.{k}.athens']['el'] for k in told(p, d)])
METRES = r'(?:ισχύει για|ένα σημείο, σε) ([\d.]+) μ\.'      # of what is in the way, without or after the condition
wide = lambda p: all(p[f'survey_sidewalk_{d}_class_m'] == '>2.0' for d in SIDES)
walked = lambda p: p['street_name'] and p['road_class'] not in ('pedestrian', 'steps')
ONCE = {n for n, k in Counter(p['street_name'] for p in ROWS).items() if k == 1}      # the letter is about a whole street, so here that is one stretch

def stretch(page, district, wanted):
    """Open the first stretch of a district for which wanted(its row) holds, by its link."""
    f = next(f for f in FEATURES if f['properties']['district'] == district and walked(f['properties']) and wanted(f['properties'])); (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
    page.goto('about:blank'); page.goto(f"{page.site}#athens-{district}/{f['properties']['id']}/{(b + d) / 2:.5f},{(a + c) / 2:.5f}")
    page.wait_for_function("n => document.querySelector('#card h3')?.textContent === n", arg=f['properties']['street_name']); unfold(page); return f['properties']

def test_the_data_names_only_what_the_survey_explains_and_never_without_a_sidewalk():
    for p in ROWS:
        for d in SIDES:
            v = p[f'survey_obstacles_{d}']; k = kinds(p, d)
            assert v is None or v == 'none' or k == [x for x in KINDS if x in k], p['id']      # known kinds, each once, in one order
            assert v is None or p[f'survey_sidewalk_{d}_class_m'] != 'none' and not p['survey_pedestrian_street'] and not p['survey_steps'], p['id']
            assert v != '', p['id']

def test_the_shares_are_those_of_the_surveys_own_files():
    """Its files mark poles on 46% of the length of the block sides, damage on 40%, trees on 28%, level differences on 23% and utility boxes on 14%. Pedestrian streets are left out here."""
    km = Counter(); read = 0
    for p in ROWS:
        for d in SIDES:
            if p[f'survey_obstacles_{d}']: read += p['length_m']
            for k in kinds(p, d): km[k] += p['length_m']
    for k, share in (('poles', .464), ('damage', .396), ('trees', .284), ('levels', .227), ('utility_boxes', .135)): assert abs(km[k] / read - share) < .1, k

def test_the_names_say_no_less_than_the_legend_of_the_survey():
    """Its A_2109 is also bollards, its A_21014 only the lack of a suitable ramp, and its A_2112 every stop of public transport."""
    for k, words in {'poles': ('bollards', 'κολωνάκια'), 'levels': ('suitable ramp', 'κατάλληλη ράμπα'), 'stops': ('public transport', 'ΜΜΜ')}.items():
        for lang, word in zip(('en', 'el'), words): assert word in TEXT[f'way.{k}.athens'][lang]

@pytest.mark.parametrize('lang, locale', [('en', 'en-GB'), ('el', 'el-GR')])
def test_the_card_names_it_for_each_side_with_what_is_not_known(visit, lang, locale):
    page = visit(390, 844, town='athens-1', locale=locale); ready(page, False)
    p = stretch(page, '1', lambda p: len(kinds(p, 'left')) > 3 and 0 < len(kinds(p, 'right')) < 3)
    said = page.inner_text('#in-way'); T = lambda key, **v: put(TEXT[key][lang], lang, v)
    for d in SIDES:
        k = kinds(p, d); assert ', '.join(T(f'way.{o}.athens') for o in k[:2]) + (f' +{len(k) - 2}' if len(k) > 2 else '') in said
        assert page.get_attribute(f'#in-way .sd[data-side={d}]', 'aria-label') == T('walk.' + p[d + '_side_is'])       # the number says which side it is
    assert '2022' in said and T('way.line.athens', sides='').split('. ')[-1] in said and said.startswith(re.sub('<[^>]+>', '', T('way.line.athens', sides='§').split('§')[0]).strip()) and page.locator('#in-way').count() == 1
    if lang == 'el': assert not english(page) - {'Walkable', 'Athens'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_nothing_is_said_where_nothing_is_marked_or_known(visit):
    page = visit(town='athens-1'); ready(page, False)
    for v in ('none', None):
        stretch(page, '1', lambda p: all(p[f'survey_obstacles_{d}'] == v and p[f'survey_guide_path_{d}'] is None or v and p[f'survey_obstacles_{d}'] == v and p[f'survey_guide_path_{d}'] == 'none' and p[f'survey_sidewalk_{d}_class_m'] != '>2.0' for d in SIDES) and all(p[f'survey_sidewalk_{d}_class_m'] for d in SIDES))
        assert page.locator('#in-way').count() == 0
    assert not page.problems

def letter(page):
    page.click(f'{BOX} > summary'); page.wait_for_selector('#ask-body'); return page.input_value('#ask-body')

def test_a_street_with_wide_sidewalks_gets_a_letter_that_names_what_is_in_the_way(visit):
    page = visit(town='athens-1'); ready(page, False)
    p = stretch(page, '1', lambda p: p['street_name'] in ONCE and wide(p) and told(p, 'left') and told(p, 'right'))
    text = letter(page); m = 2 * p['length_m']; assert 'μετακινηθούν' not in text      # a building or a row of trees is not moved
    assert abs(amount(re.search(METRES, text)[1]) - m) <= 1 and 'https://walkable.cityofathens.gr/' in text and '2022' in text
    same = said_of(p, 'left') == said_of(p, 'right')      # then it is said once, of both sides
    for d in SIDES: assert f"{TEXT['ask-town.both' if same else 'walk.' + p[d + '_side_is']]['el']}: {said_of(p, d)}" in text
    assert 'ούτε πόσο πλάτος μένει εκεί' in text and TEXT['ask-town.ask_state' if any(is_poor(p, d) for d in SIDES) else 'ask-town.ask_marked']['el'] in text and TEXT['ask-town.trouble']['el'] in text
    assert 'δεν έχει το σημερινό πλάτος' not in text and 'χωρίς πεζοδρόμιο:' not in text and not re.search(r'undefined|NaN|null|[{}<>]|\n\n\n', text)
    assert TEXT['ask-town.own_words_marked']['en'] in page.inner_text(BOX) and not page.problems

def test_the_letter_about_a_narrow_street_names_it_after_the_widths(visit):
    page = visit(town='athens-6'); ready(page, False)
    p = stretch(page, '6', lambda p: p['street_name'] in ONCE and p['survey_sidewalk_left_class_m'] == '<1.0' and told(p, 'left') and p['survey_obstacles_right'] == 'none')
    text = letter(page); widths, marked = text.index('Πηγή για τα πλάτη'), text.index('τι δυσκολεύει την κίνηση')
    assert widths < marked and abs(amount(re.search(METRES, text)[1]) - p['length_m']) <= 1 and TEXT['ask-town.ask']['el'] in text and not re.search(r'undefined|NaN|null|[{}<>]', text)
    assert f"{TEXT['walk.' + p['left_side_is']]['el']}: {said_of(p, 'left')}" in text and not page.problems

def test_a_long_street_says_at_which_block_each_is(visit):
    """Fylis in district 6 is 1.9 km long, with something else in the way at each block. Acharnon also has things that can be moved, so its letter has room for two blocks (test_loose_things.py)."""
    page = visit(town='athens-6', locale='el-GR'); ready(page, False); stretch(page, '6', lambda p: p['street_name'] == 'Φυλής' and kinds(p, 'left')); text = letter(page)
    rows = re.findall(r'^- (.+) \(([\d.]+) μ\.\): .*(?:' + '|'.join(TEXT[f'way.{k}.athens']['el'] for k in KINDS) + ')', text, re.M); all = [p for p in ROWS if p['street_name'] == 'Φυλής' and p['district'] == '6']
    total = sum(p['length_m'] for p in all for d in SIDES if told(p, d)); said = amount(re.search(METRES, text)[1])
    # the three are chosen by the metres of both sides, and the figure beside each is its length: the letter says both, and that the sum is of the whole street
    assert 'και στις δύο πλευρές μαζί, με το μήκος τους:' in text
    assert len(rows) == 3 and max(amount(m) for _, m in rows) < 520 and 0 < said <= total + 1 and TEXT['ask-town.marked_worst']['el'] in text and not page.problems

def hindered(p, need):
    """Whether something is marked on every side that is wide enough, and whether there is such a side."""
    least = {'>2.0': 2, '1.0-2.0': 1}; wide = [d for d in SIDES if least.get(p[f'survey_sidewalk_{d}_class_m'], 0) >= need]
    return bool(wide), bool(wide) and all(kinds(p, d) for d in wide)

def test_the_wheelchair_view_says_on_how_many_km_no_wide_side_is_free(visit):
    page = visit(390, 844, town='athens-1'); ready(page); page.click('#m-who-fits'); box = page.locator('#feature-map-who-fits'); some = [p for p in ROWS if p['district'] == '1' and p['road_class'] not in ('pedestrian', 'steps')]
    for who, need in (('wheelchair', .9), ('passing', 1.5), ('together', 2)):
        box.locator(f'[data-who={who}]').click(); n, all_ = map(float, re.search(r'On ([\d.]+) of these ([\d.]+) km', box.locator('.un').inner_text()).groups())
        for i, got in ((1, n), (0, all_)): assert abs(got - sum(p['length_m'] for p in some if hindered(p, need)[i]) / 1000) <= .051, who
        assert 0 < n < all_ and str(all_) in box.locator('[data-found=fits]').inner_text()       # the colour stays
    page.click('#lang'); page.wait_for_function("document.querySelector('#feature-map-who-fits .un').textContent.includes('δεν σημαίνει ότι μπορείτε να περάσετε')"); assert not english(page) - {'Walkable', 'Athens'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_a_route_says_for_how_many_metres_its_own_side_has_something_in_the_way(visit):
    """Along one block where only one side is marked: the figure is there exactly when the list names that side."""
    page = visit(town='athens-1'); ready(page); seen = set()
    tried = [f for f in FEATURES if f['properties']['district'] == '1' and walked(f['properties']) and f['properties']['length_m'] > 60 and bool(kinds(f['properties'], 'left')) != bool(kinds(f['properties'], 'right')) and all(f['properties'][f'survey_obstacles_{d}'] for d in SIDES)
             and all(f['properties'][f'survey_sidewalk_{d}_class_m'] == '>2.0' for d in SIDES)][:12]
    for f in tried:
        p = f['properties']; (a, b), (c, d) = f['geometry']['coordinates'][0], f['geometry']['coordinates'][-1]
        page.goto('about:blank'); page.goto(f'{page.site}#athens-1/route/{b},{a},{d},{c}/unknown'); page.locator('#wk-out').wait_for(); rows = page.locator('#wk-list li').all_text_contents()
        if len(rows) != 1: continue
        side = next(d for d in SIDES if TEXT['route.side.' + p[d + '_side_is']]['en'] in rows[0]); said = 'in a wheelchair’s way' in page.inner_text('#wk-note'); seen.add(said)
        assert said == bool(kinds(p, side)), (p['id'], rows, page.inner_text('#wk-note'))
    assert seen and not page.problems

def test_the_file_for_the_routes_has_the_marks_of_each_side(visit):
    page = visit(town='athens-1'); ready(page); page.evaluate("document.getElementById('walk').open = true"); page.wait_for_function("typeof Walk !== 'undefined'")
    got = dict(page.evaluate("async () => Walk.unpack((await (await fetch('athens-walk.json')).json()).streets, 'athens').map(p => [p.id, p.in_way])"))
    assert got == {p['id']: [bool(kinds(p, d)) for d in SIDES] for p in ROWS} and not page.problems

def test_another_town_says_nothing_about_it(visit):
    page = visit(); ready(page); assert page.locator('#in-way').count() == 0
    found = page.evaluate("Object.keys(TEXT).filter(k => k.startsWith('way.'))"); assert not found and not page.problems       # its texts come with Athens

def test_the_short_form_keeps_the_limits_of_the_long_one():
    """A letter that has already named the survey says less of it, but still that one point is enough, that each side counts by itself, and that a figure is of whole sides of blocks."""
    for lang, point, each, block in (('en', 'at one point or more', 'counting each side by itself', 'the whole side of a block'), ('el', 'σε τουλάχιστον ένα σημείο', 'μετρώντας κάθε πλευρά χωριστά', 'ολόκληρη την πλευρά του τετραγώνου')):
        for key in ('marked', 'marked_again', 'poor', 'poor_again'): assert all(x in TEXT[f'ask-town.{key}'][lang] for x in (*[point] * key.startswith('marked'), each, block)), (key, lang)
        assert point in TEXT['ask-town.marked_also'][lang], lang
        for key in ('guide', 'guide_again'): assert block in TEXT[f'ask-town.{key}'][lang], (key, lang)
