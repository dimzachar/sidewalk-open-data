"""The report of a town for a council meeting: at most four A4 pages that say what the site says, and nothing where the town has no data."""
import base64, io, json, math, re
from pathlib import Path
import numpy as np
import pymupdf
import pytest
from PIL import Image
from playwright.sync_api import expect
import town_files, zxingcpp
from address import SITE as ADDRESS
from conftest import choose
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
WALKED = [n for n, t in TOWNS.items() if 'walk' in t['views']]
flat = lambda t: re.sub(r'\s+', ' ', t).strip()

def report(page, button='#sum-print'):
    """Presses the button and gives the pages that come out of the printer."""
    ready(page)
    page.evaluate("() => { window.asked = 0; window.print = () => { window.asked++; }; document.getElementById('sum').open = true; }")
    page.click(button); page.wait_for_function('window.asked === 1', timeout=60000)
    return pymupdf.open(stream=page.pdf(prefer_css_page_size=True), filetype='pdf')

def section(page, name): return page.locator(f'#paper-{name}')
def text(at): return flat(at.evaluate('e => e.textContent'))
def streets(at): return at.locator('tbody tr').evaluate_all("v => v.map(r => r.querySelector('b').textContent)")
def rows(page, fold):
    """The streets that a list of the page shows, in its order."""
    page.wait_for_selector(f'{fold} .rk', state='attached'); return page.locator(f'{fold} .rk').evaluate_all("v => v.map(r => r.querySelector('b').textContent)")

@pytest.mark.parametrize('town, locale', [('athens-1', 'el-GR'), ('rafina', 'en-GB'), ('agios-nikolaos', 'en-GB'), ('larissa', 'en-GB')])
def test_every_figure_and_list_is_the_one_on_the_site(visit, town, locale):
    page = ready(visit(town=town, locale=locale)); name, part, _ = town.partition('-1'); lang = locale[:2]; report(page)
    ttl, share = page.locator('#ttl').text_content(), page.locator('#sum-text ul li').all_text_contents()
    paper = flat(page.evaluate("document.getElementById('paper').textContent")); asked = text(section(page, 'question')); assert paper.replace(asked, '').count(flat(ttl)) == 1 and flat(page.locator('#paper .say').text_content()) == flat(ttl) + '.'
    for line in share: assert flat(line).replace(flat(ttl) + '.', '').strip() in paper.replace('μ. .', 'μ.'), line       # the summary, whose first line is the headline of the report
    page.keyboard.press('Control'); page.click('#m-fix'); page.wait_for_selector('#rank .rk', state='attached')
    fix = section(page, 'fix'); assert streets(fix) == rows(page, '#rank')[:10]
    assert fix.locator('td.n').all_text_contents() == page.locator('#rank .rk > span:last-child').all_text_contents()[:10]
    for i, line in enumerate(page.locator('#sum-text ol li').all_text_contents()): assert flat(line).startswith(f"{streets(fix)[i]}, {fix.locator('td.n').all_text_contents()[i]} "), line       # the summary's own first streets
    assert text(page.locator('#left')) in text(fix)
    if name != 'larissa':
        page.click('#feature-problem-short-gaps summary'); gaps = rows(page, '#feature-problem-short-gaps'); assert streets(section(page, 'gaps')) == gaps[:6]
        unread = streets(section(page, 'unread'))
        if name == 'agios-nikolaos': page.locator('#find-unread').wait_for(state='hidden'); assert unread == [] and page.locator('#find-unread .n').text_content() == ''       # no long street has one side unread: neither place lists any
        else: page.click('#find-unread summary'); assert unread == rows(page, '#find-unread')[:2 if name == 'athens' else 4] != []
    for kind in ('schools', 'health'):
        at = section(page, kind); listed = page.evaluate("""async ([kind, town]) => { const d = new DOMParser().parseFromString(await (await fetch(kind)).text(), 'text/html');
            const of = l => d.querySelector(`#${kind}-${town}-${l}`), f = of('en'); return f && { n: f.querySelectorAll('.rows>li').length, says: [f, of('el')].map(e => e.querySelector('.rows+p').textContent) } }""", [kind, name])
        if name == 'larissa': assert at.count() == 0 and section(page, 'closed').count() == 1; continue      # its terms
        if not listed: continue
        said = text(at); numbers = re.findall(r'\d+', flat(listed['says'][lang == 'el']))[:3]; assert ' '.join(numbers[:2]) in ' '.join(re.findall(r'\d+', said)) and numbers[0] == str(listed['n'])
        here = int(re.search(r'(?:district|κοινότητα): (\d+)', said)[1]) if part else listed['n']; assert at.locator('tbody tr').count() == min(5, here)
        if part: assert here == page.evaluate("async ([kind, town, part]) => (await (await fetch(`${town}-${kind}-beside.json`)).json()).rows.filter(o => o.part === part).length", [kind, name, part[1:]])
    assert not page.problems

def test_the_whole_of_athens_fits_on_four_pages_in_greek(visit): assert len(report(visit(town='athens-1', locale='el-GR'), '#sum-all')) <= 4

@pytest.mark.parametrize('ask, town, title', [('rafina?report', 'rafina', 'Report to quote or print'), ('athens?part=2&report=1&lang=el', 'athens-2', 'Αναφορά')])
@pytest.mark.parametrize('size', [(390, 800), (1300, 800)])
def test_a_link_opens_the_report_with_its_button_in_view(visit, ask, town, title, size):
    page = visit(*size); page.goto('about:blank'); page.goto(page.site + ask); page.wait_for_selector('#sum-print:focus'); page.wait_for_load_state('networkidle')
    assert page.url.endswith('#' + town) and title in page.inner_text('#sum summary') and page.inner_text('#sum-text').strip()
    expect(page.locator('#sum-print')).to_be_in_viewport(); assert not page.problems
    page.evaluate('() => { window.asked = 0; window.print = () => { window.asked++; }; }'); page.keyboard.press('Enter'); page.wait_for_function('window.asked === 1', timeout=60000)

def test_the_whole_of_athens_has_its_own_figures_and_streets(visit):
    page = ready(visit(town='athens-3')); assert len(report(page, '#sum-all')) <= 4
    paper = page.evaluate("document.getElementById('paper').textContent"); share = re.search(r'\d+%', page.inner_text('#figure'))[0]
    assert share in page.locator('#paper .say').text_content() and 'district' not in page.locator('#paper .say').text_content() and 'In this district' not in paper
    page.keyboard.press('Control'); page.click('#m-fix'); page.wait_for_selector('#fix-city [data-city=all]', state='attached'); page.click('#fix-city [data-city=all]'); page.wait_for_function("document.querySelector('#left').textContent.includes('1010.7')")
    assert streets(section(page, 'fix')) == rows(page, '#rank')[:10] and text(page.locator('#left')).split('The map')[0].split('903')[-1][:40] in text(section(page, 'fix')) and not page.problems

@pytest.mark.parametrize('town, has, hasnt', [('heraklion', ['plan'], ['fix', 'gaps', 'schools', 'health', 'unread']), ('argos', [], ['plan', 'fix', 'gaps', 'schools', 'health', 'unread']), ('corfu', [], ['plan', 'fix']),
                                              ('chalandri', ['fix', 'unread'], ['plan', 'gaps']), ('thessaloniki', ['fix', 'unread'], ['gaps']), ('piraeus', ['fix'], ['plan', 'unread'])])
def test_a_section_without_data_is_left_out(visit, town, has, hasnt):
    page = ready(visit(town=town)); report(page); paper = page.evaluate("document.getElementById('paper').textContent")
    assert [n for n in has if not section(page, n).count()] == [] and [n for n in hasnt if section(page, n).count()] == []
    if town == 'heraklion': assert 'Planned widths, not today’s' in paper and 'These are planned widths' in paper and 'what to fix first' in paper
    asked = section(page, 'question'); rest = paper.replace(asked.text_content(), '') if asked.count() else paper      # the question for the council asks what is planned, in any town
    assert ('No source with' in paper) == (town not in WALKED) and ('lanned' in rest) == (town == 'heraklion')
    if town in WALKED: assert '0.0' not in section(page, 'fix').locator('td.n').all_text_contents()      # nothing says why to look at such a street
    assert not page.problems

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('part', [0, 1, 2])      # one visitor may ask only so often in a minute
def test_every_town_fits_on_four_pages_and_says_what_it_does_not_know(visit, locale, part):
    page = ready(visit(locale=locale)); lang = locale[:2]
    for town in list(TOWNS)[part::3]:
        choose(page, town); page.wait_for_function("t => document.getElementById('town').dataset.town === t && !document.getElementById('msg').dataset.t", arg=town)
        pdf = report(page); assert 1 <= len(pdf) <= 4, (town, len(pdf)); assert [round(v / 72 * 25.4) for v in pdf[0].rect[2:]] == [210, 297]
        paper = flat(page.evaluate("document.getElementById('paper').textContent")); assert not re.search(r'undefined|null|NaN|\{\w+\}|μ\.\.', paper), town
        assert flat(TEXT['council.not_said'][lang]) in paper and flat(re.sub('<.*?>', '', page.locator('#credits').text_content())) in paper, town
        if section(page, 'plan').count():       # what the colours of the map count is said beside the figure without pedestrian streets and steps
            figure = flat(page.locator('#keys .k b+b').first.text_content()).split(' ')[0]; assert figure in re.findall(r'\d+[.,]\d', text(section(page, 'plan').locator('p.s').first)), (town, figure)
        if lang == 'en': assert 'Municipality of Agios Nikolaos' not in paper or town in ('agios-nikolaos', 'elounda'), town      # the source of another town
        if town in WALKED: assert ('no street here is shown to meet the rule' if lang == 'en' else 'για κανέναν δρόμο εδώ δεν προκύπτει ότι τηρεί τον κανόνα') in paper.replace('Άρα', ''), town
        if lang == 'el': assert not re.findall(r'\b(?:the|of|km|road|sidewalk|unknown|widths)\b', re.sub(r'(?:https?://|sidewalk-map)\S+', '', paper)), town
        page.keyboard.press('Control')
    assert not page.problems

def test_the_code_leads_to_the_town_also_from_a_grey_print(visit):
    page = ready(visit(town='athens-2', locale='el-GR')); pdf = report(page); assert 'Αθήνα' in page.title()
    p = pdf[0].get_pixmap(dpi=200); image = Image.open(io.BytesIO(p.tobytes('png'))).convert('L')
    link = ADDRESS + '/athens?part=2&lang=el'; assert [c.text for c in zxingcpp.read_barcodes(image)] == [link]
    colours = page.evaluate("""() => { const i = document.querySelector('#paper figure img'), c = document.createElement('canvas'); c.width = i.naturalWidth; c.height = i.naturalHeight; const x = c.getContext('2d'); x.drawImage(i, 0, 0);
        const d = x.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let k = 0; k < d.length; k += 4) if (d[k] !== d[k + 1] || d[k] !== d[k + 2]) n++; return n; }""")
    assert colours == 0       # nothing on the map needs colour
    page.goto('about:blank'); page.goto(link.replace(ADDRESS + '/', page.site)); page.wait_for_url(re.compile('#athens-2$')); ready(page); assert '2η' in page.inner_text('#ttl') and not page.problems

def test_the_page_is_itself_again_after_printing(visit):
    page = ready(visit(390, 800)); was = page.title(); report(page); assert page.title() != was
    page.emulate_media(media='screen'); page.keyboard.press('Control'); page.emulate_media(media='print')
    assert page.locator('#paper').is_hidden() and page.title() == was and page.locator('#sum-all').is_hidden()

@pytest.mark.parametrize('town, said, unsaid', [
    ('kos-el', ['1 ο δρόμος της επόμενης λίστας', 'στις 26 Δεκεμβρίου 2026:', 'μαζί με τους πεζόδρομους, δεν μπορούσαν να κριθούν'], ['1–1', '2026-12-26:']),       # one street in its list
    ('piraeus-en', ['At the narrowest points of 1 side of a block: nothing left on 1', 'on 26 December 2026:', '1–5 the streets of the next list', 'could not be judged'], ['of 1 sides', '2026-12-26:'])])
def test_the_list_of_streets_reads_well_with_one_street_or_one_side_and_gives_its_day_in_words(visit, town, said, unsaid):
    name, lang = town.split('-'); page = visit(town=name, locale={'el': 'el-GR', 'en': 'en-GB'}[lang]); report(page); paper = flat(page.evaluate("document.getElementById('paper').textContent"))
    for x in said: assert x in paper, x
    for x in unsaid: assert x not in paper, x
    assert not page.problems

@pytest.mark.parametrize('town, pages', [('chaidari', 3), ('elefsina', 4), ('rafina', 4), ('athens-6', 4)])
@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
def test_a_report_says_a_thing_once_and_keeps_its_short_tables_whole(visit, town, pages, locale):
    """Chaidari's last page held four lines, and every report gave the kilometres that were read twice, one under the other."""
    page = visit(town=town, locale=locale); lang = locale[:2]; pdf = report(page); sheets = [flat(p.get_text()) for p in pdf]; assert len(pdf) <= pages
    paper = flat(page.evaluate("document.getElementById('paper').textContent")); start = TEXT['brief.basis'][lang].split('{')[0]; assert paper.count(start) == 1
    assert flat(TEXT['fix.zero'][lang]) not in paper and flat(re.sub('<.*?>', '', TEXT['brief.clear'][lang])) in paper      # the one says of streets that are not listed what the other says of all of them
    assert paper.count('OpenStreetMap, which may lack' if lang == 'en' else 'OpenStreetMap, όπου μπορεί να λείπουν') == 0 and flat(TEXT['fix.places'][lang].split('{bus_stop}')[1].lstrip('. ')) in paper
    judged = [list(map(int, re.findall(r'\d+', x.replace('.', '').replace(',', '')))) for x in section(page, 'fix').locator('td .s:not(.hinder)').all_text_contents()]; assert all(n < of for n, of in judged)      # said only where a part is unknown
    for name in ('gaps', 'schools', 'health', 'unread'):
        for at in section(page, name).locator('table').all():
            names = [flat(x) for x in at.locator('tbody b').all_text_contents()]; assert any(all(x in s for x in names) for s in sheets), (name, names)
    assert not page.problems

def test_the_two_sides_of_a_street_beside_a_school_are_said_once_where_they_are_the_same(visit):
    page = visit(town='elefsina', locale='en-GB'); report(page); rows = [flat(x) for x in section(page, 'schools').locator('tbody tr').all_text_contents()]
    assert 'Both sides: under 1.5 m' in rows[1] and 'side: under' not in rows[1].replace('Both sides: under', '')
    assert 'North side: no sidewalk · South side: under 1.5 m' in rows[0] and not page.problems      # they differ

# --- towns that lie far apart

APART = {n: t['apart'] for n, t in TOWNS.items() if 'apart' in t}

def test_every_town_with_a_frame_has_streets_in_it():
    for town, places in APART.items():
        lines = [f['geometry']['coordinates'] for f in json.loads((ROOT / f'data/{town}.geojson').read_text(encoding='utf8'))['features']]
        near = [min(range(len(places)), key=lambda i: math.hypot((places[i]['at'][1] - x) * math.cos(math.radians(y)), places[i]['at'][0] - y)) for (x, y), *_ in lines]
        assert set(near) == set(range(len(places))) and all(p['en'] and p['el'] for p in places), town

@pytest.mark.parametrize('town, frames', [('paionia', 3), ('elefsina', 2), ('rafina', 0)])
def test_towns_far_apart_have_a_frame_each_on_the_map(visit, town, frames):
    """A frame is a black line from the top of the picture to its bottom. Streets are never one."""
    page = visit(town=town); report(page)
    im = Image.open(io.BytesIO(base64.b64decode(page.locator('#paper figure img').get_attribute('src').split(',')[1]))).convert('L'); dark = np.array(im) < 140
    inner = np.flatnonzero(dark[:, 24:-24].all(0)); assert (len(np.split(inner, np.flatnonzero(np.diff(inner) > 1) + 1)) + 1 if len(inner) else 0) == frames
    assert not page.problems

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_a_town_with_planned_widths_only_fits_on_one_sheet(visit, locale):
    page = ready(visit(town='patras', locale=locale)); assert len(report(page)) == 2 and section(page, 'plan').locator('tbody tr').count() == 10 and not page.problems

def test_no_street_to_look_at_first_shows_zero_points(visit):
    page = ready(visit(town='corinth')); report(page); points = section(page, 'fix').locator('td.n').all_text_contents()      # Athinon, 21 of 1170 m under 1.5 m, once stood there with 0.0
    assert points and '0.0' not in points and page.locator('#paper figcaption b').text_content() == f'1–{len(points)}' and not page.problems

@pytest.mark.parametrize('town, narrow', [('pyli', 'up to 1.5 m'), ('chalkida', 'under 1.5 m')])
def test_the_limit_is_said_as_in_the_headline_and_an_address_can_be_typed(visit, town, narrow):
    page = ready(visit(town=town)); report(page); key = text(page.locator('#paper figcaption'))
    assert f'Both sidewalks {narrow} or missing' in key and f'Narrow here means {narrow}.' in text(section(page, 'schools'))
    printed = section(page, 'read').locator('a').evaluate_all("v => v.map(a => [a.href, getComputedStyle(a, '::after').content, a.dataset.typed])")
    greek = [typed for href, _, typed in printed if '%CE' in href.upper()]; assert greek and all('%' not in typed for typed in greek)
    assert all(page.evaluate('t => new URL(t).href', typed).lower() == href.lower() for href, _, typed in printed)      # typed as printed, it opens the same page
    assert not page.problems

def test_a_single_place_is_not_counted_as_of_the_1():
    for f in (ROOT / '_site').glob('*-beside.json'):
        about = json.loads(f.read_text(encoding='utf8')).get('about', {}); assert not re.search(r'of the 1 |judged: 0\b', about.get('en', '')) and not re.search(r'(?:τα|τις) 1 |κριθούν: 0\b', about.get('el', '')), f.name
