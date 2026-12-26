"""The picture of a town says what the page says about it, and a planned width is never shown as one of today."""
import io, json, re
from pathlib import Path
import pytest
from PIL import Image
import build_town_pictures as B, town_files
from test_map import english, ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
told = lambda town: json.loads((SITE / f'pictures/{town}.json').read_text(encoding='utf8'))
planned = lambda t: 'plan' in t['views'] and 'walk' not in t['views']
kilometres = lambda text: float(text.split()[0].replace(',', '.'))

def test_every_town_has_a_picture_in_both_languages():
    for town in TOWNS:
        for lang, x in told(town).items():
            file = SITE / x['file'].split('?')[0]; image = Image.open(file)
            assert image.size == (1200, 630) and file.stat().st_size < 300_000, x['file']      # WhatsApp leaves out the picture of a link when it is much larger
            assert TEXT[f'area.{town}'][lang] in x['alt'] and x['say'].rstrip('.') in x['alt'] and not re.search(r'[{}]|None|nan', x['alt']), x['alt']
            used = [c for _, c in image.convert('RGB').getcolors(1200 * 630)]
            for name in ('w1', 'w3', 'unknown'):      # the colours of the page, as nearly as a small file holds them
                colour = bytes.fromhex(B.palette(ROOT / 'site')[name][1:])
                assert min(max(abs(a - b) for a, b in zip(colour, c)) for c in used) <= 3, (x['file'], name)

def test_the_pictures_of_planned_widths_say_so():
    for town, t in TOWNS.items():
        for lang, x in told(town).items():
            band = TEXT['preview.picture.band'][lang]
            assert (x['band'], band in x['alt']) == ((band, True) if planned(t) and not t.get('property_lines') else ('', False)), town

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_the_figure_is_the_one_on_the_page(visit, locale):
    """For every town, against the headline and the line under it, or against the kilometres of the legend where the headline has no figure."""
    page = visit(locale=locale); lang = locale[:2]; wrong = []
    for town, t in TOWNS.items():
        x = told(town)[lang]; page.goto('about:blank'); page.goto(f'{page.site}#{town}'); ready(page); title, share = page.inner_text('#ttl'), page.inner_text('#share')
        flat = lambda s: re.sub(r'\s+', ' ', s).rstrip('.')
        if planned(t):
            if flat(share) not in flat(x['alt']): wrong.append((town, share, x['alt']))
            page.click('#m-plan') if page.locator('#m-plan').is_visible() else None
            km = {k: kilometres(page.locator(f'#k-{k} b').last.inner_text()) for k in ('w1', 'w2', 'w3', 'w4')}
            seen = 100 * (km['w1'] + km['w2']) / sum(km.values())
            if abs(seen - int(re.search(r'(\d+)%', x['say'])[1])) > (.6 if sum(km.values()) > 20 else 2.5): wrong.append((town, km, x['say']))
        elif t.get('parts'):      # its headlines are about a part, and /compare has the whole
            row = re.search(rf'data-town="{town}".*?<b>(\d+)%</b>.*?<p class="s">(.*?)</p>', (SITE / 'compare.html').read_text(encoding='utf8'), re.S)
            if f'{row[1]}%' not in x['say']: wrong.append((town, row[1], x['say']))
        elif flat(title) != flat(x['say']) or flat(share) not in flat(x['alt']) and town != 'elounda': wrong.append((town, title, share, x['alt']))      # Elounda's line has a second figure
    assert not wrong and not page.problems

def test_a_width_at_the_limit_counts_as_on_the_page():
    of = lambda figure, low, high: B.narrow({'figure': figure, 'min_m': low, 'max_m': high}, 1.5)
    assert of('none', 0, 0) and of('class', 1, 1.5) and of('class', None, 1.5) and of('single', 1.49, 1.49) and of('span', 1.2, 3)
    assert not of('class', 1.5, 2.1) and not of('class', 1.5, None) and not of('single', 1.5, 1.5)

def test_a_text_that_does_not_fit_stops_the_build():
    with pytest.raises(SystemExit, match='no room'): B.write(None, 'Πεζοδρόμιο ' * 40, 0, 0, 600, (20, 18), 200, 2, '#000000')

def test_a_visitor_can_save_and_send_the_picture(visit):
    page = ready(visit(360, 780, locale='el-GR'))
    page.evaluate("() => { window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png' && d.files[0].size > 10000; navigator.share = async d => { sent.push([d.files[0].name, d.text]) } }")
    fold = page.locator('#feature-town-town-picture'); fold.locator('summary').click(); fold.locator('#town-send').wait_for()
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= 360
    assert fold.locator('img').get_attribute('alt') == told('agios-nikolaos')['el']['alt'] and page.input_value('#town-link') == f'{page.site}agios-nikolaos'
    with page.expect_download() as d: page.click('#town-save')
    assert Image.open(io.BytesIO(Path(d.value.path()).read_bytes())).size == (1200, 630)
    page.click('#town-send'); (name, text), = page.evaluate('sent')
    assert name == 'agios-nikolaos.png' and text == f"{told('agios-nikolaos')['el']['say']}\n{page.site}agios-nikolaos"
    page.click('#lang'); page.wait_for_function("document.querySelector('#feature-town-town-picture img')?.src.includes('-en.png')")
    assert not page.problems
