"""The town summaries and the printed pages: every figure recomputed from the dataset, with its unknown part beside it."""
from conftest import choose, find, details
import json, re
from pathlib import Path
import pytest
from test_map import english, ready

ROWS = [f['properties'] for f in json.loads((Path(__file__).parent.parent / 'data/segments.geojson').read_text(encoding='utf8'))['features']]
NARROW = {'none', '<1.0', '1.0-1.5'}
km = lambda metres: f'{metres / 1000:.1f}'
length = lambda rows: sum(p['length_m'] for p in rows)
sides = lambda p: (p['survey_sidewalk_left_class_m'], p['survey_sidewalk_right_class_m'])

def streets(town):
    return [p for p in ROWS if p['settlement'] == town and p['road_class'] not in ('steps', 'pedestrian') and not p['survey_pedestrian_street']]

def printed(page, button):
    """What comes out of the printer after pressing the button."""
    page.evaluate('() => { window.asked = 0; window.print = () => { window.asked++ } }')
    if button == '#street-print': details(page)       # it is in the fold-out of the card
    page.click(button)
    page.wait_for_function('window.asked > 0'); assert page.evaluate('window.asked') == 1      # paper.js is fetched first
    page.emulate_media(media='print')
    assert page.locator('aside').is_hidden() and page.locator('#map').is_hidden()
    return page.inner_text('#paper')

@pytest.mark.parametrize('town', ['agios-nikolaos', 'elounda'])
def test_each_figure_is_of_what_was_read_and_shows_what_was_not(visit, town):
    page = ready(visit())
    choose(page, town); page.click('#sum summary')
    narrow, none, walks, school = page.locator('#sum-text ul.on > li').all_inner_texts()
    every = streets(town)
    for text, rows, bad in ((narrow, every, NARROW), (none, every, {'none'}), (school, [p for p in every if p['near_school']], NARROW)):
        read = [p for p in rows if all(sides(p))]
        hit = length([p for p in read if set(sides(p)) <= bad])
        assert f'at least {km(hit)} km' in text.lower()
        assert f'Both sides read on {km(length(read))} of {km(length(rows))} km. Unknown: {km(length(rows) - length(read))} km.' in text
        share = re.search(r'(\d+)%', text)
        assert (share and int(share[1])) == (round(100 * hit / length(read)) if length(read) >= 1000 else None)
    walk = [(p['length_m'], s) for p in every for s in sides(p)]
    exists = sum(n for n, s in walk if s and s != 'none'); thin = sum(n for n, s in walk if s in NARROW - {'none'})
    assert f'{km(thin)} of {km(exists)} km' in walks and f'{round(100 * thin / exists)}%' in walks
    assert f'Unknown: {km(sum(n for n, s in walk if not s))} km' in walks
    for text in (narrow, none, walks, school):
        assert 'April 2020' in text
    whole = page.inner_text('#sum-text')
    assert 'not the whole town' in whole and 'no street here is shown to meet the rule' in whole
    assert ('covers only the centre' in whole) == (town == 'elounda')
    assert not page.problems

def test_the_headline_and_the_summary_agree(visit):
    page = ready(visit())
    page.click('#sum summary')
    share = re.search(r'\d+%', page.inner_text('#ttl'))[0]
    assert share in page.locator('#sum-text li').first.inner_text()

def test_the_summary_prints_alone_and_switched_off_reasons_do_not_change_it(visit):
    page = ready(visit())
    page.click('#sum summary'); before = page.inner_text('#sum-text ol')
    page.click('#m-fix'); page.click('#r-school')
    assert page.inner_text('#sum-text ol') == before
    paper = printed(page, '#sum-print')
    assert before in paper and 'Printed on' in paper and 'Municipality of Agios Nikolaos' in paper
    page.emulate_media(media='screen'); page.keyboard.press('Control')
    page.emulate_media(media='print')
    assert page.locator('#paper').is_hidden() and page.locator('aside').is_visible()      # the page itself can be printed again

def test_a_street_prints_every_stretch_with_its_unknown_part(visit):
    page = ready(visit())
    find(page, 'Πλαστήρα')
    name = page.inner_text('#card h3')
    paper = printed(page, '#street-print')
    rows = [p for p in ROWS if p['street_name'] == name and p['settlement'] == 'agios-nikolaos']
    judged = [p for p in rows if p in streets('agios-nikolaos')]; read = [p for p in judged if all(sides(p))]
    assert page.locator('#paper tbody tr').count() == len(rows)
    spots = page.locator('#paper tbody td:nth-child(2)').all_inner_texts()
    assert len(set(spots)) == len(spots), 'two stretches at the same place'
    assert 'for these stretches in the table: ' in paper
    assert f'Unknown: {length(judged) - length(read):.0f} m' in paper and 'Existing, 2021-01' in paper
    assert 'no street here is shown to meet the rule' in paper and not page.problems

def test_a_street_that_was_not_surveyed_prints_as_unknown(visit):
    name = next(n for n in sorted({p['street_name'] for p in streets('agios-nikolaos') if p['street_name']})
                if not any(any(sides(p)) or p['survey_pedestrian_street'] or p['road_class'] in ('steps', 'pedestrian') for p in ROWS if p['street_name'] == n))
    page = ready(visit())
    find(page, name)
    assert page.inner_text('#card h3') == name
    paper = printed(page, '#street-print')
    assert 'its sidewalks are unknown' in paper and 'Neither sidewalk' not in paper

@pytest.mark.parametrize('town', ['agios-nikolaos', 'elounda'])
def test_summary_and_paper_are_all_greek(visit, town):
    page = ready(visit(360, 780, locale='el-GR'))
    choose(page, town); page.click('#sum summary')
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= 360
    for button in ('#sum-print', '#street-print'):
        page.emulate_media(media='screen')
        words = re.sub(r'https?://\S+', '', printed(page, button))
        assert not re.findall(r'\b(?:the|of|km|road|sidewalk|unknown|Printed|undefined|null)\b', words) and '1,5 μ.' in words
