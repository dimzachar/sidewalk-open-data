""""See it to scale": who fits on which sidewalk is worked out again here from the dataset, and the picture says no more than that."""
import io, json, re
from collections import Counter
from pathlib import Path
import pytest
from PIL import Image
import town_files
from conftest import many, tap
from test_map import english, ready
from test_share import KINDS, open_street, stretches

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
BOX = '#feature-street-to-scale'
NEED = {'person': .7, 'wheelchair': .9, 'passing': 1.5}

def expected(s, side, need):
    """What the widths of one side allow to say. Where sources disagree, None: test_share.py holds which of them is drawn."""
    w = [w for w in s['widths'] if w['part'] == 'sidewalk' and w['side'] == side and w['state'] == 'existing' and w['kind'] in KINDS]
    if not w: return 'unknown'
    if len(w) > 1: return None
    w, = w; low, high = w['min_m'] or 0, w['max_m']
    if w['figure'] == 'none': return 'none'
    if (high is not None and high <= need) if w['figure'] == 'class' else low < need: return 'narrow'
    if any(o['min_m'] < need for o in s['widths'] if o['part'] == 'sidewalk_at_obstacles' and o['side'] == side): return 'obstacle'
    return 'fits' if low >= need else 'unsure'

def test_who_fits_follows_from_the_widths_of_every_stretch(visit):
    page = ready(visit()); page.add_script_tag(url='picture.js'); said = Counter()
    for town in TOWNS:
        got = many(page, """async ([town, needs]) => { const { verdict } = await import('./features/to-scale.js');
            return (await (await fetch(`data/v1/towns/${town}.json`)).json()).stretches.map(s => { const f = Picture.facts(s); return [f.state, !!f.unsided, needs.map(n => [f.left, f.right].map((w, i) => verdict(w, f.least[i], n)))]; }); }""", [town, list(NEED.values())])
        for s, (state, unsided, found) in zip(stretches(town), got, strict=True):
            if s['on_foot'] or unsided or state == 'planned': continue
            if 'rebuilt_by' in s: assert {is_ for two in found for is_ in two} == {'unknown'}, s['id']; continue      # its widths are from before the works
            for need, two in zip(NEED.values(), found):
                for side, is_ in zip(('left', 'right'), two):
                    want = expected(s, side, need); said[is_] += 1
                    assert want in (None, is_), (s['id'], side, need, is_, want)
    assert set(said) == {'fits', 'narrow', 'none', 'obstacle', 'unsure', 'unknown'} and not page.problems

def test_a_mark_in_the_way_takes_back_only_that_it_is_wide_enough(visit):
    page = ready(visit()); got = page.evaluate("""async () => { const { verdict } = await import('./features/to-scale.js'), w = (min_m, max_m) => ({ figure: 'class', min_m, max_m });
        return [w(1, 2), w(0, 1), w(0, 0.8), null].flatMap(x => [false, true].map(marked => verdict(x, null, .9, marked))); }""")
    assert got == ['fits', 'hindered', 'unsure', 'unsure', 'narrow', 'narrow', 'unknown', 'unknown'] and not page.problems

def scale(page, who):
    page.locator(f'{BOX} summary').first.click(); page.click(f'{BOX} [data-who={who}]')
    page.wait_for_function("([b, w]) => document.querySelector(b + ' .bt')?.download?.endsWith(`-${w}.png`)", arg=[BOX, who])
    return page.get_attribute(f'{BOX} img', 'alt')

@pytest.mark.parametrize('town, fits, who, says', [
    ('dafni-ymittos', lambda s: [expected(s, d, .9) for d in ('left', 'right')] == ['narrow'] * 2, 'wheelchair', ['A wheelchair needs 0.9 m', 'sidewalk: 0.', 'too narrow', 'parked cars']),
    ('rafina', lambda s: s['sidewalk_left'] == 'none' and s['sidewalk_right'] == 'known', 'person', [': none, only the road is left', 'Road: unknown', 'not to scale']),
    ('athens', lambda s: 'unsure' in [expected(s, d, .9) for d in ('left', 'right')], 'wheelchair', ['can’t tell', 'Striped']),
    ('piraeus', lambda s: 'obstacle' in [expected(s, d, .9) for d in ('left', 'right')], 'wheelchair', ['too narrow at the obstacle']),
    ('acharnes', lambda s: s['sidewalk_left'] == 'known' and s['sidewalk_right'] == 'unknown', 'passing', ['sidewalk: unknown.', 'A pram and a passer-by need 1.5 m']),
    ('heraklion', lambda s: s['planned'] == 'known', 'person', ['Planned, not today’s width', 'Whole street, sidewalks included']),
])
def test_the_picture_says_what_is_known_and_what_is_not(visit, town, fits, who, says):
    page = ready(visit()); s = next(s for s in stretches(town) if s['street_name'] and not s['on_foot'] and fits(s)); open_street(page, s); said = scale(page, who)
    assert all(w in said for w in says) and 'Source: ' in said, said
    assert ('Planned' in said) == (town == 'heraklion') and not re.search('undefined|null|NaN|to-scale|sharing\\.', said + page.inner_text(BOX))
    if town == 'heraklion': assert 'wide enough' not in said, 'a planned width is no answer about today'
    assert not page.problems

def test_a_street_without_a_width_has_nothing_to_draw(visit):
    page = ready(visit()); s = next(s for s in stretches('heraklion') if s['street_name'] and not s['widths']); open_street(page, s); page.click(f'{BOX} summary')
    page.wait_for_selector(f'{BOX} .un'); assert page.inner_text(f'{BOX} .un') == TEXT['to-scale.nothing']['en'] and not page.locator(f'{BOX} img').count() and not page.problems

def test_it_works_beside_share_this_street_on_a_phone_in_greek(visit):
    page = ready(visit(320, 700, locale='el-GR'))
    page.evaluate("() => { window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png'; navigator.share = async d => { sent.push([d.files[0].name, d.text]) } }")
    tap(page); scale(page, 'passing'); assert not english(page)
    with page.expect_download() as d: page.click(f'{BOX} .bt')
    image = Image.open(io.BytesIO(Path(d.value.path()).read_bytes())); assert image.size == (1080, 1350) and len(image.convert('RGB').getcolors(10**6)) > 10
    page.click(f'{BOX} .send'); (name, text), = page.evaluate('sent'); assert name.endswith('-passing.png') and '?street=' in text
    page.click('#street-share'); page.locator('#send img').wait_for()      # both use picture.js, which must not run twice
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems
