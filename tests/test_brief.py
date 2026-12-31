"""The summary of every town with a file of its own: each figure recomputed from the dataset, with what the source covers and leaves unknown beside it."""
import json, re
from pathlib import Path
import town_files
from conftest import choose
from test_map import TEXT, ready

DATA = Path(__file__).parent.parent / 'data'
TOWNS = {n: t for n, t in town_files.towns(DATA).items() if 'file' in t and 'walk' in t['views']}
OPEN = town_files.open_data(DATA)
opened = lambda page, town: page.wait_for_function(f"document.getElementById('town').dataset.town == '{town}' && !document.getElementById('msg').dataset.t")
plain = lambda t: re.sub(r'<[^>]*>', '', t)
size = lambda m: f'{m:.0f} m' if m < 1000 else f'{m / 1000:.1f} km'
length = lambda rows: sum(p['length_m'] for p in rows)

def widest(town, p, side):
    """The most a sidewalk can measure where the source is narrowest, 0 for none, None for unknown; and whether the source allows exactly that."""
    c = p.get(f'survey_sidewalk_{side}_class_m')
    if c: return (0, True) if c == 'none' else (float(c[1:]), c[0] == '≤') if c[0] in '<≤' else (99, True) if c[0] in '>≥' else (float(c.split('-')[1]), False)
    if p.get('survey_sidewalk_narrower_m') is not None: return p[f"survey_sidewalk_{'narrower' if side == 'left' else 'wider'}_m"], True      # which is on which side does not matter here
    low, high = p.get(f'survey_sidewalk_{side}_min_m'), p.get(f'survey_sidewalk_{side}_max_m')
    w = next((w for w in (p.get(f'outline_sidewalk_{side}_width_m'), p.get(f'basemap_sidewalk_{side}_m'), p.get(f'visit_sidewalk_{side}_min_m'), low) if w is not None), None)
    return None if w is None else (0.001 if w == 0 and high else w, True)

def streets(town, part=None):
    rows = [f['properties'] for f in town_files.inside(DATA, json.loads((DATA / f"{TOWNS[town]['file']}.geojson").read_text(encoding='utf8'))['features'])]
    return [p for p in rows if part in (None, p.get('district')) and not p.get('survey_pedestrian_street') and not p.get('survey_steps') and p.get('road_class') not in ('pedestrian', 'steps')]

def summary(page, town):
    choose(page, town); opened(page, town)
    if not page.locator('#sum').get_attribute('open') == '': page.click('#sum summary')
    if page.locator('#sum-text > details').count(): page.click('#sum-text > details > summary')      # how to read the figures
    return page.inner_text('#sum-text'), page.locator('#sum-text ul.on > li').all_inner_texts()

def test_every_town_with_sidewalk_widths_has_a_summary_and_the_others_say_that_they_have_none(visit):
    page = ready(visit())
    for town, t in town_files.towns(DATA).items():
        choose(page, town); opened(page, town)
        assert page.locator('#sum').is_visible() and ('No sidewalk widths were found' in page.locator('#sum-text').text_content()) == ('walk' not in t['views']), town
    assert not page.problems

def test_each_figure_is_of_what_was_read_and_shows_what_was_not(visit):
    page = ready(visit())
    for town, t in TOWNS.items():
        whole, lines = summary(page, town)
        every = streets(town, min(t['parts']) if 'parts' in t else None)
        limit = 1.0 if t['walk_classes'] == 'metre' else 1.65 if t['walk_classes'] in ('from_165', 'to_165') else 1.5
        def thin(p, s):
            w = widest(town, p, s)
            return w[0] < limit or w[0] == limit and not w[1]
        sides = lambda p: [widest(town, p, s) for s in ('left', 'right')]
        both = [p for p in every if None not in sides(p)]; read = length(both); share = lambda n: round(100 * n / read)
        known = f'Both sides read on {size(read)} of {size(length(every))}. Unknown: {size(length(every) - read)}.'
        narrow = length([p for p in both if thin(p, 'left') and thin(p, 'right')])
        none = length([p for p in both if sides(p) == [(0, True)] * 2])
        missing = any((0, True) in sides(p) for p in every)
        few = read < 1000 and not narrow       # both sides read on a few metres: "on no street" would sound like news about the town
        assert few == (f'read on only {size(read)} of {size(length(every))}, too little to say' in whole), town
        if few: assert 'On no street' not in whole, town
        else:
            found = next(x for x in lines if 'both sides have a sidewalk' in x or 'do both sides have a sidewalk' in x)
            assert known in found, town
            assert f'at least {size(narrow)} of streets' in found if narrow else 'On no street' in found, town
            if narrow: assert (f'{share(narrow)}% of the {size(read)}' in found) == (read >= 1000), town
            assert ('or none at all' in found) == missing, town
        found = next((x for x in lines if 'no sidewalk on either side' in x), '')
        assert bool(found) == bool(none), town
        if none: assert f'At least {size(none)} of streets' in found and known in found and ('less than 1%' if share(none) == 0 else f'{share(none)}%') in found, town
        assert missing or 'No missing sidewalk is recorded here' in whole, town
        half = [(p['length_m'], p, s) for p in every for s in ('left', 'right')]; seen = [x for x in half if widest(town, x[1], x[2])]
        if 'obstacles' not in t['views']:
            assert f'{round(100 * sum(n for n, p, s in seen if thin(p, s)) / sum(n for n, *_ in seen))}%' in lines[0], town
            assert f'Read: {size(sum(n for n, *_ in seen))} of {size(sum(n for n, *_ in half))}.' in lines[0], town
        assert lines[0].startswith(page.inner_text('#ttl')), town       # the summary and the top of the page say the same
    assert not page.problems

def test_orestiada_where_both_sides_were_read_on_74_metres_is_not_said_to_have_no_narrow_street(visit):
    page = ready(visit()); whole, lines = summary(page, 'orestiada')
    assert 'Both sides of a street were read on only 74 m of 12.0 km' in lines[1] and 'On no street' not in whole and not page.problems

def test_the_limits_of_each_source_stand_in_its_summary(visit):
    page = ready(visit())
    for town, t in TOWNS.items():
        whole, _ = summary(page, town); o = OPEN['towns'][town]; used = o['sources']
        assert o['coverage']['en'] in whole and OPEN['sources'][used.get('survey') or used['outline']]['method']['en'] in whole, town
        assert 'no street here is shown to meet the rule' in whole and 'April 2020' not in whole, town
        assert ('Measured for this map on a municipal drawing, not on the street' in whole) == ('survey' not in used), town
        assert page.locator('#sum-text a').last.get_attribute('href').startswith('https://'), town

def test_what_only_some_sources_need_said(visit):
    page = ready(visit())
    whole, _ = summary(page, 'athens')
    assert 'A sidewalk in its class 1.0–2.0 m may or may not reach 1.5 m' in whole and 'this district only' in whole and 'under 1.5 m wide' not in whole
    page.select_option('#part', '3'); page.wait_for_function("document.getElementById('sum-text').innerText.includes('Thiseio')")
    assert 'In district 3 of Athens' in page.inner_text('#sum-text')
    whole, _ = summary(page, 'rethymno'); assert 'up to 1.65 m wide' in whole and 'may or may not reach 1.5 m' in whole
    whole, _ = summary(page, 'florina'); assert 'up to 1.5 m wide' in whole          # its class "1.1-1.5" holds sidewalks of exactly 1.5 m
    whole, _ = summary(page, 'chania'); assert 'narrows to under 1.5 m' in whole     # the source gives the narrowest point
    whole, _ = summary(page, 'elefsina'); assert 'usable width' in whole
    whole, _ = summary(page, 'serres'); assert 'mostly picked sidewalks over 1.5 m' in whole
    whole, lines = summary(page, 'piraeus'); assert 'nothing is left' in lines[0] and 'says nothing about the rest of the block' in lines[0]
    assert not page.problems

def test_all_of_it_is_greek_and_fits_a_phone(visit):
    page = ready(visit(360, 780, locale='el-GR'))
    for town in TOWNS:
        whole, _ = summary(page, town)
        assert not re.findall(r'\b(?:the|of|km|sidewalk|unknown|undefined|null|NaN)\b|\d\.\d+ (?:μ|χλμ)', whole), town
        assert '..' not in whole and page.evaluate('document.documentElement.scrollWidth') <= 360, town
    assert not page.problems
