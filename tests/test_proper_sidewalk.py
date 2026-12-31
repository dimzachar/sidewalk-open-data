"""The same street with proper sidewalks: what fits is worked out again here from the dataset, and the total width never changes."""
import io, re
from collections import Counter
from pathlib import Path
import pytest
from PIL import Image
import town_files
from test_map import english, ready
from test_share import KINDS, open_street, stretches
from conftest import many

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
BOX = '#feature-street-proper-sidewalk'
FAR = 999

def parts(s):
    """The three widths of today as (least, most, whether it is a class). None when one is not known, or when sources disagree: test_share.py holds which of them is drawn."""
    def one(part, side):
        w = [w for w in s['widths'] if w['part'] == part and w['side'] == side and w['state'] == 'existing' and w['kind'] in KINDS]
        return (w[0]['min_m'] or 0, FAR if w[0]['max_m'] is None else w[0]['max_m'], w[0]['figure'] == 'class') if len(w) == 1 else None
    got = [one('sidewalk', 'left'), one('sidewalk', 'right'), one('road', None)]
    return None if s['on_foot'] or None in got else got

def expected(left, right, road):
    """What can be drawn when every width in the ranges has to leave 3.5 m of road."""
    def missing(side, to, at): return 0 if side[2] and side[0] >= 2 else max(0, to - side[at])
    for to in (2.05, 1.7):
        if missing(left, to, 0) + missing(right, to, 0) < 1e-9: return 'already'
        if road[0] - missing(left, to, 0) - missing(right, to, 0) >= 3.5 - 1e-9: return f'fits {to}'
    if road[1] - missing(left, 1.7, 1) - missing(right, 1.7, 1) >= 3.5 - 1e-9: return 'unsure'
    if max(left[0], right[0]) >= 1.7: return 'one'
    return 'level' if left[0] + right[0] + road[0] >= 3.5 - 1e-9 else 'tiny' if left[1] + right[1] + road[1] < 3.5 else 'narrow'

def test_what_fits_follows_from_the_widths_of_every_stretch_and_the_total_stays(visit):
    page = ready(visit()); page.add_script_tag(url='picture.js'); seen = Counter()
    for town in TOWNS:
        got = many(page, """async town => { const { plan } = await import('./features/proper-sidewalk.js'), end = v => v === Infinity ? 999 : v;
            return (await (await fetch(`data/v1/towns/${town}.json`)).json()).stretches.map(s => { const f = Picture.facts(s), p = plan(f);
              return { is: p.is, to: p.to, state: f.state, road: p.road?.map(end), sides: p.sides?.map(x => x && x.map(end)), gives: p.gives }; }); }""", town)
        for s, p in zip(stretches(town), got, strict=True):
            if p['is'] != 'unknown': assert p['state'] == 'existing' and not s['on_foot'], s['id']
            if 'rebuilt_by' in s: assert p['is'] == 'unknown', s['id']; continue      # its widths are from before the works
            if not (w := parts(s)): continue
            want = expected(*w); assert want == (f"fits {p['to']}" if p['is'] == 'fits' else p['is']), (s['id'], w, p); seen[want] += 1
            if p['is'] != 'fits': continue
            assert p['road'][0] >= 3.5 and p['gives'][1] > 0
            for new, old in zip(p['sides'], w): assert new is None or (new[0] >= p['to'] and new[0] >= old[0] and new[1] >= old[1]), 'nobody loses a sidewalk'
            if all(a == b for a, b, _ in w):       # exact widths: to the centimetre what it was
                after = sum((new or old)[0] for new, old in zip(p['sides'], w)) + p['road'][0]; assert abs(after - sum(x[0] for x in w)) < .011, (s['id'], w, p)
    assert set(seen) == {'already', 'fits 2.05', 'fits 1.7', 'unsure', 'one', 'level', 'narrow', 'tiny'} and not page.problems

def look(page, town, fits):
    s = next(s for s in stretches(town) if s['street_name'] and (w := parts(s)) and fits(expected(*w), w)); open_street(page, s); page.click(f'{BOX} summary')
    page.wait_for_selector(f'{BOX} .rest', state='attached'); return s, parts(s), page.inner_text(BOX) + ' '.join(page.locator(f'{BOX} img').evaluate_all('v => v.map(e => e.alt)'))

@pytest.mark.parametrize('town, fits, says', [
    ('dafni-ymittos', lambda is_, w: is_ == 'fits 2.05', ['Today: ', 'With proper sidewalks: ', ': 2.05 m', 'The road gives ', 'not a design', 'not how it is used today']),
    ('athens', lambda is_, w: is_ == 'fits 2.05' and w[0][1] == 1, ['under 1.0 m', '2.05 m', 'Striped', 'The road gives 2.1–4.1 m', 'Room then: at least', 'Room today: two']),
    ('larissa', lambda is_, w: is_ == 'level', ['As one level street for people', 'Too narrow for two proper sidewalks', 'emergency vehicles']),
])
def test_the_picture_says_what_gives_way(visit, town, fits, says):
    page = ready(visit()); s, w, said = look(page, town, fits)
    assert all(x in said for x in says) and 'Source: ' in said, said
    assert not re.search(r'undefined|null|NaN|Infinity|999|proper-sidewalk\.|sharing\.|€', said) and not page.problems

@pytest.mark.parametrize('town, wanted', [('dafni-ymittos', 'already'), ('agios-nikolaos', 'unsure'), ('agios-nikolaos', 'narrow'), ('athens', 'one')])
def test_where_nothing_can_be_drawn_it_says_why(visit, town, wanted):
    page = ready(visit()); *_, said = look(page, town, lambda is_, w: is_ == wanted)
    assert TEXT[f'proper-sidewalk.is.{wanted}']['en'].split('{')[0] in said and not page.locator(f'{BOX} img').count() and not page.problems

def test_it_is_offered_wherever_the_road_and_both_sidewalks_are_known_and_nowhere_else(visit):
    page = ready(visit())
    for town, known in (('agios-nikolaos', True), ('piraeus', True), ('chania', True), ('kalamaria', True), ('chania', False)):
        s = next(s for s in stretches(town) if s['street_name'] and not s['on_foot'] and (parts(s) if known else not s['widths'])); open_street(page, s)
        assert page.locator(BOX).is_visible() == known, (town, s['id'])
    assert not page.problems

def test_half_of_a_divided_road_is_not_drawn(visit):
    page = ready(visit())
    assert page.evaluate("""async () => { const T = k => k, at = y => ({ street_name: 'Α', settlement: 'athens', xy: [[23.7, 38 + y], [23.702, 38 + y]] }), p = at(0), box = document.createElement('div');
        await (await import('./features/proper-sidewalk.js')).default.street(box, { street: p, rows: [p, at(.0002)], T, num: String, spell: String }); return box.innerHTML; }""").startswith('<p>proper-sidewalk.is.divided')

def test_it_is_saved_and_sent_on_a_phone_in_greek(visit):
    page = ready(visit(320, 700, locale='el-GR'))
    page.evaluate("() => { window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png'; navigator.share = async d => { sent.push([d.files[0].name, d.text]) } }")
    page.add_init_script("window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png'; navigator.share = async d => { sent.push([d.files[0].name, d.text]) }")
    look(page, 'dafni-ymittos', lambda is_, w: is_ == 'fits 2.05'); assert not english(page)
    with page.expect_download() as d: page.click(f'{BOX} .bt')
    image = Image.open(io.BytesIO(Path(d.value.path()).read_bytes())); assert image.size == (1080, 1350) and len(image.convert('RGB').getcolors(10**6)) > 10
    page.click(f'{BOX} .send'); (name, text), = page.evaluate('sent'); assert name.endswith('σωστά-πεζοδρόμια.png') and '?street=' in text and text.endswith('&here') and 'Γιατί όχι;' in text
    page.click('#street-share'); page.locator('#send img').wait_for()      # both use picture.js, which must not run twice
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems

def test_every_text_is_used_and_every_text_asked_for_exists():
    code = (ROOT / 'site/features/proper-sidewalk.js').read_text(encoding='utf8'); has = {k.removeprefix('proper-sidewalk.') for k in TEXT if k.startswith('proper-sidewalk.')} - {'street'}
    grown = {'is.' + k for k in ('unknown', 'already', 'one', 'unsure', 'narrow', 'tiny', 'divided')} | {'room.' + k for k in re.findall(r"\[(?:[\d.]+|LANE), '(\w+)', '", code)}
    assert has - grown == {k for k in has if f"'{k}'" in code} and grown <= has
    assert {k for a in re.findall(r"\bt\(([^()]*?'[^()]*?)[,)]", code) for k in re.findall(r"'([\w.]+)'", a) if k[-1] != '.'} <= has
