""""I can't pass here": a press counts for the whole street, the number says what it is, and it stands where a visitor sends or prints something about the street."""
import json, re
from collections import defaultdict
from pathlib import Path
import pytest
import town_files
from conftest import find, stretch
from test_map import english, ready
from test_report import report, section

ROOT = Path(__file__).parent.parent
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
STREET = 'Νικολάου Πλαστήρα'
built = lambda name: json.loads((ROOT / f'_site/cant-pass/{name}.json').read_text(encoding='utf8'))

def numbers(page, *rows):
    """Answers as the site would with these presses, so that the tests of other files never see them."""
    page.route('**/api/cant-pass?*', lambda r: r.fulfill(json=[list(x) for x in rows]))

def answers(page, status, body):
    sent = []; page.route('**/api/cant-pass', lambda r: (sent.append(json.loads(r.request.post_data)), r.fulfill(status=status, json=body))); return sent

def test_every_named_street_can_be_pressed_and_same_names_are_told_apart():
    for town, t in TOWNS.items():
        names = json.loads((ROOT / f"data/{t['names']}.json").read_text(encoding='utf8')) if 'names' in t else {}; on = defaultdict(set)
        for f in json.loads((ROOT / f"data/{t.get('file', 'segments')}.geojson").read_text(encoding='utf8'))['features']:
            p = f['properties']; name = p.get('street_name') or names.get(p['id'])
            if p['settlement'] == town and name: on[name].add(p['id'])
        known, same = built(f'names/{town}'), built(town); known.pop('', None); same.pop('|', None); assert known.keys() == on.keys() and {n for n, s in known.items() if s} == same.keys(), town
        for name, spots in same.items(): assert len(spots) > 1 and list(spots) == known[name] and sorted(i for ids in spots.values() for i in ids) == sorted(on[name]), (town, name)

def test_the_page_and_the_worker_have_the_same_least_number():
    least = {re.search(r'\bLEAST = (\d+)', (ROOT / f).read_text(encoding='utf8'))[1] for f in ('site/cant-pass.js', 'worker/cant-pass.ts')}; assert least == {'10'}
    assert all('10' in TEXT['legal.privacy.press.text'][l] for l in ('en', 'el'))

def test_the_page_says_the_most_presses_of_a_day_that_the_worker_counts():
    most = re.search(r'PRESSES_A_DAY = (\d+)', (ROOT / 'worker/cant-pass.ts').read_text())[1]
    assert all(re.findall(r'\d+', t) == [most] for t in TEXT['cant-pass.full'].values()) and f'{most} a day for one street' in (ROOT / 'README.md').read_text()

def test_a_press_is_stored_once_and_remembered(visit, site):
    page = ready(visit(390, 844)); find(page, STREET); b = page.locator('#cant-press'); b.click(); page.wait_for_function("document.getElementById('cant-msg').textContent.startsWith('Counted')")
    assert 'from 10 presses' in page.inner_text('#cant-msg') and b.is_disabled() and page.locator('#cant-n').count() == 0       # one press gives no number
    assert [(r['town'], r['count']) for r in site.sql('reports', f"SELECT * FROM cant_pass WHERE street = '{STREET}'")] == [('agios-nikolaos', 1)]
    page.click('#lang'); page.wait_for_function("document.querySelector('#cant-press').disabled"); assert page.inner_text('#cant-msg') == TEXT['cant-pass.yours']['el'] and not english(page)
    page.reload(); ready(page); find(page, STREET); page.wait_for_function("document.querySelector('#cant-press').disabled"); assert not page.problems
    page.evaluate("localStorage.removeItem('cannot_pass')"); page.reload(); ready(page); find(page, STREET); page.click('#cant-press')       # the same connection on the same day
    page.wait_for_function("document.getElementById('cant-msg').textContent === '" + TEXT['cant-pass.again']['el'] + "'"); assert page.locator('#cant-press').is_enabled()
    assert site.sql('reports', f"SELECT count FROM cant_pass WHERE street = '{STREET}'") == [{'count': 1}]

def test_numbers_that_come_after_the_press_do_not_replace_its_answer(visit):
    page = visit(); held = []; page.route('**/api/cant-pass?*', held.append); answers(page, 201, {'n': None, 'since': '2026-12-27'}); ready(page); find(page, STREET); page.click('#cant-press')
    counted = "document.getElementById('cant-msg').textContent.startsWith('Counted')"; page.wait_for_function(counted); assert len(held) == 1
    held[0].fulfill(json=[]); page.wait_for_load_state('networkidle'); page.wait_for_timeout(200); assert page.evaluate(counted) and page.locator('#cant-press').is_disabled() and page.locator('#cant-next').count() == 1 and not page.problems

@pytest.mark.parametrize('status, body, says, over', [(201, {'n': None, 'since': '2026-12-27'}, 'cant-pass.thanks_few', True), (201, {'n': 10, 'since': '2026-12-27'}, 'cant-pass.thanks', True), (500, {}, 'cant-pass.failed', False)])
def test_a_press_on_its_way_is_kept_when_the_view_changes(visit, status, body, says, over):
    page = visit(); numbers(page); held = []; page.route('**/api/cant-pass', held.append); ready(page); find(page, STREET); page.click('#cant-press'); page.wait_for_function("document.querySelector('#cant-press').disabled")
    page.evaluate("document.getElementById('cant-press').old = true"); page.locator('.views button:not(.tool):visible:not([aria-pressed=true])').first.click()
    page.wait_for_function("(b => b && !b.old && b.disabled)(document.getElementById('cant-press'))")       # a new card, and nobody can press again
    assert len(held) == 1; held[0].fulfill(status=status, json=body); page.wait_for_function('t => document.getElementById("cant-msg").textContent === t', arg=TEXT[says]['en'].replace('{n}', '10'))
    page.wait_for_load_state('networkidle'); assert page.locator('#cant-press').is_disabled() == over and page.locator('#cant-next').count() == over and page.locator('#cant-n').count() == bool(body.get('n')) and len(held) == 1 and len(page.problems) == (not over)       # the refusal itself is in the browser's log

@pytest.mark.parametrize('locale, number', [('en-GB', '212 times for this street since 27 December 2026'), ('el-GR', '212 φορές για αυτόν τον δρόμο από τις 27/12/2026')])
def test_the_number_says_what_it_is_on_the_card_and_in_the_letter(visit, locale, number):
    page = visit(390, 844, locale=locale); numbers(page, [STREET, '', 212, '2026-12-27']); ready(page); find(page, STREET); page.locator('#cant-n').wait_for()
    assert TEXT['cant-pass.short'][locale[:2]] in page.inner_text('#cant-n')
    assert number in page.inner_text('#cant-n') and page.locator('#cant-n').count() == 1
    page.click('#feature-street-ask-town summary'); page.wait_for_selector('#ask-body'); letter = page.input_value('#ask-body')
    assert '212 φορές για αυτόν τον δρόμο από τις 27/12/2026' in letter and TEXT['cant-pass.means']['el'] in letter
    other = 'Ακτή Ιωσήφ Κουνδούρου'; find(page, other); page.wait_for_load_state('networkidle'); assert page.locator('#cant-n').count() == 0 and page.locator('#cant-press').is_enabled()
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_the_message_of_a_shared_street_has_the_number(visit):
    page = visit(); numbers(page, [STREET, '', 212, '2026-12-27']); page.add_init_script("navigator.canShare = () => true; navigator.share = async x => { self.shared = x.text; };"); page.reload(); ready(page); find(page, STREET)
    page.click('#street-share'); page.click('#share-send'); page.wait_for_function('self.shared'); text = page.evaluate('self.shared')
    assert 'pressed 212 times for this street since 27 December 2026.\nhttp' in text and not page.problems

def test_a_press_sends_the_name_of_the_street_and_nothing_else(visit):
    page = visit(); numbers(page); sent = answers(page, 201, {'n': 10, 'since': '2026-12-27'}); ready(page); find(page, STREET); page.click('#cant-press'); page.locator('#cant-n').wait_for()
    assert sent == [{'town': 'agios-nikolaos', 'street': STREET, 'spot': ''}] and '10 times' in page.inner_text('#cant-n') and page.evaluate("localStorage.getItem('cannot_pass')") == json.dumps([f'agios-nikolaos|{STREET}|'], ensure_ascii=False)
    assert not page.problems

def test_two_streets_with_one_name_have_numbers_of_their_own(visit):
    name, spots = next((n, s) for n, s in built('acharnes' if built('acharnes') else 'elefsina').items()); town = 'acharnes' if built('acharnes') else 'elefsina'; (a, on), (b, off) = list(spots.items())[:2]
    page = visit(town=town); numbers(page, [name, a, 31, '2026-12-27']); page.reload(); sent = answers(page, 201, {'n': None, 'since': '2026-12-27'})
    stretch(page, town, lambda p: p['id'] in on); page.locator('#cant-n').wait_for(); assert '31 times' in page.inner_text('#cant-n')
    stretch(page, town, lambda p: p['id'] in off); page.click('#cant-press'); page.wait_for_function("document.getElementById('cant-msg').textContent.startsWith('Counted')")
    assert sent == [{'town': town, 'street': name, 'spot': b}] and page.locator('#cant-n').count() == 0

@pytest.mark.parametrize('status, code, says', [(429, 'minute', 'refused.minute'), (500, None, 'cant-pass.failed'), (409, 'again', 'cant-pass.again'), (429, 'full', 'cant-pass.full')])
def test_a_refusal_is_said_and_can_be_tried_again(visit, status, code, says):
    page = ready(visit()); answers(page, status, {'code': code}); find(page, STREET); page.click('#cant-press'); page.wait_for_function('t => document.getElementById("cant-msg").textContent === t', arg=TEXT[says]['en'])
    assert page.locator('#cant-press').is_enabled() and page.evaluate("localStorage.getItem('cannot_pass')") is None

def test_a_number_that_does_not_come_changes_nothing(visit):
    page = visit(); page.route('**/api/cant-pass?*', lambda r: r.abort()); ready(page); find(page, STREET); page.wait_for_load_state('networkidle')
    assert page.locator('#cant-press').is_enabled() and page.locator('#cant-n').count() == 0

@pytest.mark.parametrize('town, locale', [('agios-nikolaos', 'en-GB'), ('athens-1', 'el-GR')])
def test_the_report_lists_the_most_pressed_streets_and_still_fits(visit, town, locale):
    names = [n for n, s in built('names/' + town.removesuffix('-1')).items() if not s]; page = visit(town=town, locale=locale)
    here = ['Ακαδημίας', 'Σόλωνος', 'Πανεπιστημίου', 'Σταδίου', 'Ερμού', 'Αθηνάς', 'Αιόλου'] if '-' in town and town.startswith('athens') else names[:7]
    here = [n for n in here if n in names]; numbers(page, *([n, '', 100 - i, '2026-12-27'] for i, n in enumerate(here)), ['Οδός που δεν υπάρχει', '', 999, '2026-12-27'])
    assert len(report(page)) <= 4
    got = section(page, 'cant-pass').locator('tbody tr').all_text_contents(); assert len(got) == min(5, len(here)) and '100' in got[0] and '999' not in ''.join(got) and not page.problems

def test_a_report_without_presses_has_no_such_section(visit):
    page = visit(town='rafina'); numbers(page); report(page); assert section(page, 'cant-pass').count() == 0 and not page.problems

def test_a_press_under_the_old_name_of_a_street_is_remembered(visit):
    page = visit(town='kastoria'); numbers(page); page.evaluate("localStorage.setItem('cannot_pass', '[\"kastoria|Kύκνων|\"]')"); page.reload()
    stretch(page, 'kastoria', lambda p: p['street_name'] == 'Κύκνων'); page.wait_for_function("document.querySelector('#cant-press')?.disabled")
    assert page.inner_text('#cant-msg') == TEXT['cant-pass.yours']['en'] and not page.problems
