"""The poster of a street: one A4 page that says no more than the sources do, with a code that opens the same street."""
import io, json, re
from pathlib import Path
import pymupdf
import pytest
from PIL import Image
import town_files, zxingcpp
from address import SITE as ADDRESS
from conftest import tap
from test_map import ready
from test_share import both, first, open_street, stretches

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
DATA = json.loads((ROOT / '_site/data/v1/index.json').read_text(encoding='utf8'))['towns']
at = lambda s, part: [w for w in s['widths'] if w['part'] == part]

def poster(page):
    """What the poster of the open street says, and where its code leads."""
    page.click('#street-share'); page.click('#poster-make'); img = page.locator('#send img[data-link]'); img.wait_for()
    return img.get_attribute('alt'), img.get_attribute('data-link')

@pytest.mark.parametrize('town, fits, has, hasnt', [
    ('athens', lambda s: {(w['side'], w['max_m']) for w in at(s, 'sidewalk')} == {('left', 1.0), ('right', 2.0)}, ['under 1.0 m', '1.0–2.0 m', 'Striped', 'total width', 'recorded 2022'], ['Both sidewalks', 'Planned']),
    ('rafina', lambda s: both(s, 'none'), ['On either side: No sidewalk', 'Licence of the widths: CC-BY-3.0-GR', 'September 2021'], ['Striped', 'total width']),
    ('heraklion', lambda s: s['planned'] == 'known', ['Planned, not today’s width', 'Whole street, sidewalks included: '], ['total width', 'No sidewalk']),
    ('heraklion', lambda s: s['planned'] == 'unknown', ['Sidewalks: Width not known', 'No source with a width was found'], ['Planned', 'Licence']),
    ('piraeus', lambda s: any(w['min_m'] == .72 for w in at(s, 'sidewalk_at_obstacles')), ['left at an obstacle: 0.72 m', ': unknown'], ['Planned']),
    ('larissa', lambda s: any(not w['side'] for w in at(s, 'sidewalk')), ['One sidewalk: ', 'does not say which side', 'Not for commercial use'], ['North', 'South']),
    ('athens', lambda s: s['on_foot'] == 'pedestrian street', ['Pedestrian street'], ['wheelchair']),
    ('corfu', lambda s: s['widths'], ['between property lines'], ['Planned', 'total width']),
])
def test_the_poster_says_what_the_source_says(visit, town, fits, has, hasnt):
    page = ready(visit()); s = next(s for s in stretches(town) if s['street_name'] and (town in ('athens', 'corfu') or not s['on_foot']) and fits(s))
    open_street(page, s); said, _ = poster(page)
    assert said.startswith(page.evaluate('n => latin(n)', s['street_name'])) and all(w in said for w in has) and not any(w in said for w in hasnt), said
    assert DATA[town]['credit']['en'] in said and 'Poster made on' in said and ('needs 0.9 m of free space' in said) == ('Pedestrian' not in said)
    assert not re.search('accessible|passable|undefined|null|NaN', said) and not page.problems

def test_the_code_leads_to_the_street_at_the_sites_own_address(visit):
    page = ready(visit(locale='el-GR')); s = first('athens', lambda s: s['street_name'] == 'Ακαδημίας'); open_street(page, s); shown = page.url
    said, link = poster(page); own = page.input_value('#share-link')
    assert link == ADDRESS + '/' + own[len(page.site):] + '&here&lang=el' and page.site not in link and said.startswith('Ακαδημίας. Αθήνα, ')
    data = page.evaluate("async () => Array.from(new Uint8Array(await (await fetch(document.querySelector('img[data-link]').src)).arrayBuffer()))")
    image = Image.open(io.BytesIO(bytes(data)))
    for seen in (image, image.convert('L').resize((620, 877))):      # also in grey, and as small as a phone sees it from a distance
        assert [c.text for c in zxingcpp.read_barcodes(seen)] == [link]
    page.goto('about:blank'); page.goto(link.replace(ADDRESS + '/', page.site)); page.wait_for_url(re.compile(re.escape(shown.split('#')[1]))); ready(page)
    page.locator('#cant.asked').wait_for(); assert 'Κάποιος' not in page.inner_text('#cant')       # its reader stands there, and nobody sent them a link
    assert page.inner_text('#card h3') == 'Ακαδημίας' and not page.problems

def test_it_prints_and_saves_as_one_a4_page(visit):
    page = ready(visit(360, 780)); tap(page); poster(page)
    assert page.evaluate('document.documentElement.scrollWidth') <= 360
    with page.expect_download() as d: page.click('#poster-save')
    assert d.value.suggested_filename.endswith('-A4.pdf')
    saved = pymupdf.open(d.value.path(), filetype='pdf'); assert saved.metadata['title'] == page.evaluate("latin(document.querySelector('#card h3').textContent)")
    page.evaluate('() => { window.print = () => { window.printed = true; }; }'); page.click('#poster-print'); page.wait_for_function('window.printed')
    printed = pymupdf.open(stream=page.pdf(prefer_css_page_size=True), filetype='pdf')
    for pdf in (saved, printed):
        assert len(pdf) == 1 and [round(v / 72 * 25.4) for v in pdf[0].rect[2:]] == [210, 297]
        assert [i[2:4] for i in pdf[0].get_images()] == [(2480, 3507)]
    page.click('#ttl'); assert not page.evaluate("document.documentElement.classList.contains('paper')") and not page.problems

def test_the_map_and_the_code_keep_their_place_on_every_poster(visit):
    """The longest names and texts of each town, in Greek, which is the longer language."""
    page = ready(visit(locale='el-GR')); page.add_script_tag(url='picture.js')
    small = page.evaluate("""async towns => { const { room } = await import('./poster.js'), out = []; for (const f of ['later-poster.json', 'later-picture.json']) Object.assign(TEXT, (await (await fetch(f)).json()).text);
        const all = await (await fetch('data/v1/index.json')).json(), num = (n, d) => n.toLocaleString('el-GR', { minimumFractionDigits: d || 0 });
        for (const town of towns) { const rows = (await (await fetch(`data/v1/towns/${town}.json`)).json()).stretches.filter(s => s.street_name), seen = new Map();
            for (const s of rows) { const f = Picture.facts(s), k = Picture.message(f)[0]; if (!seen.has(k) || seen.get(k).s.street_name.length < s.street_name.length) seen.set(k, { s, f }); }
            for (const { s, f } of seen.values()) { const t = { T, num, lang: 'el', name: s.street_name, rows: [] }, high = room(t, { ...s, settlement: town, xy: s.line }, { s, f, x: Picture.texts(t, s, f, all), town: all.towns[town] }); if (high < 500) out.push([town, s.id, high]); } }
        return out; }""", list(TOWNS))
    assert not small and not page.problems

def test_a_poster_that_cannot_be_made_can_be_tried_again(visit):
    page = ready(visit()); tap(page); page.click('#street-share'); stop = lambda r: r.abort()
    page.route('**/later-poster.json', stop); page.click('#poster-make')
    page.wait_for_function("t => document.getElementById('share-pic').textContent.includes(t)", arg=TEXT['poster.failed']['en'])
    page.unroute('**/later-poster.json', stop); page.click('#poster-make'); page.locator('#send img[data-link]').wait_for()
