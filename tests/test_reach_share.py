""""Share this result" of "How far in 10 minutes?": the link opens the same answer and never tells the server the point, and the picture does not hold it."""
import re
import pytest
from test_map import english, ready
from test_reach import BOX, opened, says, start

AT = {'dafni-ymittos': (23.7355, 37.95), 'athens-1': (23.7277, 37.9755), 'acharnes': (23.7335, 38.0833)}

def shared(page, town, who):
    opened(page, who); start(page, *AT[town]); page.click(f'{BOX} [data-reach=share]'); page.locator('#reach-link').wait_for()
    return page.input_value('#reach-link')

def picture(page):
    page.locator('#reach-save').wait_for(); return page.get_attribute(f'{BOX} img', 'alt')

@pytest.mark.parametrize('town, who, big', [('dafni-ymittos', 'passing', None), ('athens-1', 'together', None), ('acharnes', 'passing', '0%')])
def test_the_link_opens_the_same_answer_and_the_server_never_sees_the_point(visit, town, who, big):
    page = visit(town=town); sent = shared(page, town, who); said = says(page); alt = picture(page)
    name, _, part = town.partition('-1'); assert re.fullmatch(re.escape(f'{page.site}{name}#') + ('-1' if town == 'athens-1' else '') + rf'/reach/[\d.]+,[\d.]+/{who}', sent)
    assert 'holds the starting point' in page.inner_text(BOX)
    assert (big or re.search(r'\d+%', said)[0]) + ' of what you reach on foot' in alt and re.search(r'from here \((.+?)\)', said)[1] in alt and 'not counted' in alt and 'Widths' in alt
    asked = []; page.on('request', lambda r: asked.append(f'{r.url} {r.post_data} {r.headers.get("referer")}')); page.goto('about:blank'); page.goto(sent); page.locator(f'{BOX} .k[data-reach=sure]').wait_for()
    assert says(page) == said and page.get_attribute(f'{BOX} [data-who={who}]', 'aria-pressed') == 'true' and page.locator('.wk-mark').count() == 1
    lat = re.search(r'reach/([\d.]+)', sent)[1]; assert asked and not [a for a in asked if lat in a.split('#')[0] or 'reach/' in a.split('#')[0]] and not page.problems

def test_the_picture_and_what_is_sent_with_it_do_not_hold_the_point(visit):
    page = visit(town='dafni-ymittos'); page.evaluate("() => { navigator.canShare = () => true; navigator.share = async x => { window.sent = { text: x.text, name: x.files[0].name }; }; }")
    shared(page, 'dafni-ymittos', 'wheelchair'); alt = picture(page); page.click('#reach-send'); page.wait_for_function('window.sent'); sent = page.evaluate('window.sent')
    for text in (alt, sent['text'], sent['name']): assert '37.9' not in text and '23.7' not in text and 'reach/' not in text
    assert sent['text'].endswith(f'\n{page.site}dafni-ymittos') and sent['name'] == 'dafni-ymittos-Sofokli-Venizelou-wheelchair.png'
    # another choice is another answer, so what was shared before is gone
    page.click(f'{BOX} [data-who=passing]'); page.wait_for_function("!document.querySelector('#reach-link')"); assert not page.problems

def test_where_most_is_unknown_there_is_no_picture(visit):
    page = visit(town='rafina'); opened(page, 'wheelchair')
    # a footpath, whose width nobody recorded
    from test_reach import load
    a, b = next(f['geometry']['coordinates'] for f in load('footpaths/rafina') if f['properties']['kind'] == 'path' and len(f['geometry']['coordinates']) == 2 and abs(f['geometry']['coordinates'][0][1] - f['geometry']['coordinates'][1][1]) > .0003)
    start(page, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); assert 'Can’t tell' in says(page)
    page.click(f'{BOX} [data-reach=share]'); page.get_by_text('There is no picture').wait_for(); assert page.input_value('#reach-link') and page.locator('#reach-save').count() == 0 and not page.problems

@pytest.mark.parametrize('bad', ['dafni-ymittos#/reach/10,10/passing', 'dafni-ymittos#/reach/37.95,23.73/nobody', 'dafni-ymittos#/reach/37.95/passing', 'thessaloniki#/reach/40.63,22.94/passing', 'heraklion#/reach/35.33,25.13/passing'])
def test_a_link_that_leads_nowhere_still_opens_the_town(visit, bad):
    page = visit(town='dafni-ymittos'); page.goto('about:blank'); page.goto(page.site + bad); ready(page, False); page.wait_for_timeout(400)
    assert page.locator(f'{BOX} .k[data-reach=sure]').count() == 0 and page.evaluate("document.getElementById('town').dataset.town") == bad.split('#')[0] and not page.problems

def test_it_fits_a_phone_in_greek(visit):
    page = visit(width=320, height=700, locale='el-GR', town='dafni-ymittos'); shared(page, 'dafni-ymittos', 'passing'); alt = picture(page)
    assert '58% όσων φτάνετε με τα πόδια' in alt and 'Σοφοκλή Βενιζέλου' in alt and not english(page) - {'Walkable', 'Athens', 'OpenStreetMap'}
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not page.problems
