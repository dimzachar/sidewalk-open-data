""""Compared with the rest of the town" under a street's card: the shares are worked out again here, from the data."""
from collections import defaultdict
import json, re
from pathlib import Path
import pytest
from test_map import ready

ROOT = Path(__file__).parent.parent
TEXT = json.loads((ROOT / 'site/text/compare-street.json').read_text(encoding='utf8'))
AT = '#feature-street-compare-street'
rows = lambda town: [{**p, 'at': f['geometry']['coordinates'][0]} for f in json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features'] for p in [f['properties']]
                     if p['road_class'] not in ('pedestrian', 'steps') and not p.get('survey_pedestrian_street') and not p.get('survey_steps')]
in_class = lambda w: None if w is None else 'none' if w == 0 else '<1.0' if w < 1 else '1.0-1.5' if w < 1.5 else '1.5-2.1' if w <= 2.1 else '2.1-3.0' if w <= 3 else '>3.0'
plan = lambda w: None if not w else '<6' if w < 6 else '6-9' if w < 9 else '9-13' if w <= 13 else '>13'

def of(town):
    """What to compare in a town: the classes of a stretch, one for each side or one for the street. None is unknown."""
    some = rows(town); has = lambda k: any(p.get(k) is not None for p in some); pair = lambda key, f=lambda v: v: lambda p: [f(p[key.format(d)]) for d in ('left', 'right')]
    if has('survey_sidewalk_narrower_m'):      # metres: for each side, or for two sides of which the source does not say which is which. Missing only in places is not "none"
        least = lambda p, d: '<1.0' if p[f'survey_sidewalk_{d}_min_m'] == 0 and p[f'survey_sidewalk_{d}_max_m'] else in_class(p[f'survey_sidewalk_{d}_min_m'])
        return some, lambda p: [in_class(p[f'survey_sidewalk_{k}_m']) for k in ('narrower', 'wider')] if p['survey_sidewalk_narrower_m'] is not None else [least(p, d) for d in ('left', 'right')]
    if has('survey_sidewalk_left_class_m'): return some, pair('survey_sidewalk_{}_class_m')
    if has('basemap_sidewalk_left_m'): return some, pair('basemap_sidewalk_{}_m', in_class)
    if has('city_plan_street_width_m'): return some, lambda p: [plan(p['city_plan_street_width_m'])]
    if has('property_line_street_width_m'): return some, lambda p: [plan(p['property_line_street_width_m'])]
    return some, lambda p: [p['survey_road_class_m']]

def opened(page, town, p):
    """The comparison of one stretch, which its link opens."""
    lon, lat = p['at']; page.goto('about:blank'); page.goto(f"{page.site}#{town}/{p['id']}/{lat},{lon}"); ready(page)
    page.click(f'{AT} summary'); page.wait_for_selector(f'{AT} > div > *'); return page.locator(AT)

# classes for each side, metres without a side, outlines, planned widths, widths between property lines, and roads only
@pytest.mark.parametrize('town', ['ilioupoli', 'larissa', 'kalamaria', 'patras', 'corfu', 'argos'])
def test_the_shares_are_those_of_the_data(visit, town):
    some, widths = of(town); length = defaultdict(float)
    for p in some:
        for c in widths(p):
            if c: length[c] += p['length_m']
    street = max((p for p in some if all(widths(p))), key=lambda p: p['length_m'])
    page = visit(); box = opened(page, town, street); known = sum(length.values()); items = box.locator('li').all()
    assert {i.get_attribute('data-class') for i in items} == set(length)
    for i in items:
        v = 100 * length[i.get_attribute('data-class')] / known; said = i.locator('> b').last.inner_text()
        assert said == 'under 1%' if v < 1 else abs(int(said.rstrip('%')) - v) <= .51, (said, v)
    assert {i.get_attribute('data-class') for i in items if i.get_attribute('data-here') is not None} == set(widths(street))
    # what comes before the class of the street in the list is what the sentence calls narrower
    order = [i.get_attribute('data-class') for i in items]
    for c, said in zip(sorted(set(widths(street)), key=order.index), sorted(box.locator('> div > p:not(.s)').all_inner_texts(), key=lambda t: re.findall(r'(under 1|\d+)%', t)[0].replace('under 1', '0').zfill(3))):
        less = 100 * sum(length[x] for x in order[:order.index(c)]) / known; got = re.findall(r'(under 1|\d+)%', said)[0]
        assert less < 1 if got == 'under 1' else abs(int(got) - less) <= .51
    total = sum(p['length_m'] * len(widths(p)) for p in some) / 1000
    assert f'{known / 1000:.1f} of {total:.1f} km' in box.inner_text() and not page.problems

def test_an_unknown_side_is_not_compared_and_a_pedestrian_street_neither(visit):
    page = visit(); some, widths = of('ilioupoli')
    street = next(p for p in some if widths(p) == [None, None])
    box = opened(page, 'ilioupoli', street); assert box.inner_text().count('cannot be compared') == 2 and box.locator('li[data-here]').count() == 0 and box.locator('li').count() > 2
    foot = next(f for f in json.loads((ROOT / 'data/ilioupoli.geojson').read_text(encoding='utf8'))['features'] if f['properties']['road_class'] == 'pedestrian')
    box = opened(page, 'ilioupoli', {**foot['properties'], 'at': foot['geometry']['coordinates'][0]}); assert 'no sidewalk to compare' in box.inner_text() and box.locator('li').count() == 0 and not page.problems

def test_it_works_on_a_phone_in_greek_and_says_what_kind_of_width_it_is(visit):
    page = visit(width=390, height=800, locale='el-GR'); box = opened(page, 'athens-6', next(p for p in rows('athens') if p['district'] == '6' and p['survey_sidewalk_left_class_m'] and p['survey_sidewalk_right_class_m']))
    assert 'δημοτική κοινότητα' in box.inner_text() and 'όχι η ελεύθερη ζώνη όδευσης' in box.inner_text()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems
    for lang in ('en', 'el'):
        assert re.search('not from today|όχι από τα σημερινά', TEXT['compare-street.plan'][lang])
        assert re.search('no data here on how wide its sidewalks|δεν υπάρχουν εδώ στοιχεία για το πλάτος των πεζοδρομίων', TEXT['compare-street.note.plan'][lang]) and TEXT['compare-street.note.road'][lang]
