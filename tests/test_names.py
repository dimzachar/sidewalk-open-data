"""The street names on the map."""
import csv
from pathlib import Path
import pytest
from conftest import find, details
from test_map import ready

DATA = Path(__file__).parent.parent / 'data'

def names(page, zoom):
    """The names on the map after pressing a zoom button, each with points along it. The map may start to move late: names that were written before that are not meant."""
    page.evaluate("""() => {if(self.wrote===undefined){const under=Names.prototype._under;self.scale=()=>document.querySelector('.leaflet-control-scale-line').textContent;
        Names.prototype._under=function(...a){under.apply(this,a);self.wrote=this.shown;self.wroteAt=this._map._animatingZoom||self.scale()}}self.wrote=null;self.before=self.scale()}""")
    page.click('.leaflet-control-zoom-' + zoom); page.wait_for_function('self.wrote?.length && self.wroteAt !== true && self.wroteAt !== self.before'); page.wait_for_timeout(400)
    return page.evaluate('self.wrote')

def opened(visit, town):
    page = visit(); page.goto('about:blank'); page.goto(page.site + '#' + town); return ready(page)

@pytest.mark.parametrize('town, file', [('athens-1', 'athens'), ('larissa', 'larissa'), ('agios-nikolaos', 'segments')])
def test_the_map_shows_the_names_of_the_data_and_none_touches_another(visit, town, file):
    page = opened(visit, town); shown = names(page, 'in')
    known = {r['street_name'] for r in csv.DictReader((DATA / f'{file}.csv').open(encoding='utf-8-sig'))}
    assert len(shown) >= 5 and {n['name'] for n in shown} <= known
    for i, a in enumerate(shown):
        for b in shown[:i]:
            assert min(max(abs(x - u), abs(y - v)) for x, y in a['points'] for u, v in b['points']) >= 14, (a['name'], b['name'])
    assert not page.problems

def test_small_streets_are_named_only_from_near(visit):
    page = opened(visit, 'athens-1'); near = {n['name'] for n in names(page, 'in')}
    for _ in range(3): far = {n['name'] for n in names(page, 'out')}
    assert 'Σταδίου' in near | far and len(far) < len(near)

def test_a_name_does_not_stand_in_the_way_of_its_street(visit):
    page = opened(visit, 'athens-1'); box = page.locator('#map').bounding_box()
    for n in names(page, 'in'):
        x, y = n['points'][len(n['points']) // 2]
        x, y = page.evaluate("([x,y])=>{const m=document.querySelector('.leaflet-map-pane').getBoundingClientRect();return [m.x+x,m.y+y]}", [x, y])
        if box['x'] + 80 < x < box['x'] + box['width'] - 80 and box['y'] + 80 < y < box['y'] + box['height'] - 80: break
    page.mouse.click(x, y); page.wait_for_function('n => document.querySelector("#card h3")?.textContent === n', arg=n['name'])

SPELT = {'Ευαγγελιστρίας': 'Evangelistrias', 'Ελευθερίου Βενιζέλου': 'Eleftheriou Venizelou', 'Μπότσαρη Μάρκου': 'Botsari Markou', 'Αγχιάλου': 'Anchialou', 'Λαμπράκη': 'Lampraki', 'Ναυαρίνου': 'Navarinou',
    'Αϋφαντή': 'Ayfanti', 'Μαΐου': 'Maiou', 'Ψαρών': 'Psaron', '25ης Μαρτίου': '25is Martiou', '25ΗΣ ΜΑΡΤΙΟΥ': '25is Martiou', 'ΡΟΥΣΒΕΛΤ ΦΡ.': 'Rousvelt Fr.', 'ΝΒ 6': 'NV 6', 'Α΄ Πάροδος Χίου': "A' Parodos Chiou", 'John Kennedy': 'John Kennedy'}

def test_latin_letters_follow_the_greek_standard(visit):
    assert visit().evaluate('names => names.map(latin)', list(SPELT)) == list(SPELT.values())

def test_the_english_page_writes_latin_letters_and_the_greek_page_greek_ones(visit):
    page = opened(visit, 'larissa'); shown = names(page, 'in')
    assert shown and not any('Α' <= c <= 'ω' for n in shown for c in n['text'])
    page.click('#lang'); shown = names(page, 'out')
    assert shown and all(n['text'] == n['name'] for n in shown)

def test_a_street_is_found_by_the_spelling_on_the_map_and_by_the_greek_one(visit):
    page = ready(visit())
    for typed, street in {'Angelou Sikelianou': 'Αγγέλου Σικελιανού', 'Αγγέλου Σικελιανού': 'Αγγέλου Σικελιανού', 'Aggelou Sikelianou': 'Αγγέλου Σικελιανού', 'Eleftheriou Venizelou': 'Ελευθερίου Βενιζέλου'}.items():
        page.fill('#town', typed); page.locator('#town-list li[data-street]').first.wait_for()
        assert street in page.locator('#town-list li[data-street]').evaluate_all('all => all.map(e => e.dataset.street)'), typed
    find(page, 'Ελευθερίου Βενιζέλου'); assert 'Eleftheriou Venizelou' in page.inner_text('#card .top+p')
    page.click('#lang'); assert 'Eleftheriou' not in details(page)

def test_the_lists_write_streets_as_the_map_does_and_change_with_the_language(visit):
    """"Fix first" and a list of problems."""
    page = ready(visit()); page.click('#m-fix'); page.click('#find-ends summary'); page.wait_for_selector('#find-ends .rk')
    lists = lambda: page.locator('#rank .rk b, #find-ends .rk b').all_inner_texts()
    english = lists(); assert len(english) > 15 and all(n.isascii() for n in english)
    page.click('#lang'); page.wait_for_function("n => document.querySelector('#rank .rk b').textContent !== n", arg=english[0])
    greek = lists(); assert greek != english and page.evaluate('names => names.map(n => latin(n))', greek) == english and not page.problems

def test_the_way_of_a_walking_route_is_in_latin_letters(visit):
    page = ready(visit()); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    for box, name in (('#wk-from', 'Εργατικής Εστίας'), ('#wk-to', 'Πλαστήρα')): page.fill(box, name); page.press(box, 'Enter')
    page.locator('#wk-out').wait_for(); page.click('#wk-streets > summary'); way = page.locator('#wk-list b').all_inner_texts()
    assert 'Ergatikis Estias' in way and all(n.isascii() for n in way) and not page.problems

def test_the_boxes_of_the_walking_route_offer_latin_names_and_take_both_spellings(visit):
    page = ready(visit()); page.click('#walk summary'); page.wait_for_function("document.querySelector('#wk-names option')")
    offered = lambda: page.evaluate("[...document.querySelectorAll('#wk-names option')].map(o => o.value)")
    english = offered(); assert 'Ergatikis Estias' in english and not any('Α' <= c <= 'ώ' for n in english for c in n)
    def ways(*ends):
        for box, name in zip(('#wk-from', '#wk-to'), ends): page.fill(box, name); page.press(box, 'Enter')
        page.locator('#wk-out').wait_for(); found = [page.input_value('#wk-from'), page.input_value('#wk-to'), page.inner_text('#wk-tab')]
        page.click('#wk-clear'); return found
    want = ways('Εργατικής Εστίας', 'Λατούς'); assert want[:2] == ['Ergatikis Estias', 'Latous']
    assert ways('Ergatikis Estias', 'Latous') == want and ways('ergatikis', 'latous')[0] == want[0]
    page.click('#lang'); assert 'Εργατικής Εστίας' in offered() and ways('Ergatikis Estias', 'Λατούς')[:2] == ['Εργατικής Εστίας', 'Λατούς'] and not page.problems
