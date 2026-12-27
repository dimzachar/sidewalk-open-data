"""A feature is a file in site/features/, and changes no shared file. Tried here with one that is not on the site."""
import json, re
import town_files
from conftest import choose, find, tap
from test_map import ready
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
HEAD = {'on': ['town', 'street'], 'view': 'walk', 'towns': ['agios-nikolaos', 'lamia', 'heraklion']}
WORDS = {f'probe.{k}': {'en': en, 'el': el} for k, en, el in (('title', 'Probe', 'Δοκιμή'), ('street', 'Probe of a street', 'Δοκιμή δρόμου'), ('count', 'Stretches: {n}', 'Τμήματα: {n}'))}
SCRIPT = '''// %s
export default {
  town(box, { town, rows, T, marks }) { box.textContent = town + ' ' + T('probe.count', { n: rows.length }); L.circleMarker([35.19, 25.71], { renderer: L.svg(), className: 'probe-mark' }).addTo(marks); },
  street(box, { street }) { box.textContent = street.street_name; },
};
''' % json.dumps(HEAD)

@pytest.fixture
def folder(tmp_path):
    """A copy of what the build reads of site/, with the feature in it."""
    for d in ('features', 'text'): (tmp_path / d).mkdir()
    (tmp_path / 'features/probe.js').write_text(SCRIPT, encoding='utf8'); (tmp_path / 'text/probe.json').write_text(json.dumps(WORDS), encoding='utf8')
    return tmp_path

def test_the_build_finds_a_feature_by_its_file(folder):
    (head, texts) = town_files.features(ROOT / 'data', folder)['probe']
    assert head == {**HEAD, 'text': {k: WORDS[k] for k in ('probe.title', 'probe.street')}} and texts == {'probe.count': WORDS['probe.count']}

@pytest.mark.parametrize('first, says', [
    ('/* probe */', 'does not say in its first line'), ('// probe', 'does not say in its first line'), ('// {"on": ["sky"]}', 'does not know'), ('// {"on": "town"}', 'does not know'), ('// {"on": ["town"], "vew": "walk"}', 'does not know'),
    ('// {"on": ["town"], "needs": "narrow"}', 'only under a street'), ('// {"on": ["street"], "needs": "wide"}', 'only under a street'),
    ('// {"on": ["town"], "view": "wlak"}', 'the view wlak'), ('// {"on": ["town"], "towns": ["atlantis"]}', 'not on the map')])
def test_a_mistake_in_the_first_line_stops_the_build(folder, first, says):
    (folder / 'features/probe.js').write_text(first + '\n', encoding='utf8')
    with pytest.raises(SystemExit, match=says): town_files.features(ROOT / 'data', folder)

def test_a_feature_without_a_title_stops_the_build(folder):
    (folder / 'text/probe.json').unlink()
    with pytest.raises(SystemExit, match='needs the text probe.title'): town_files.features(ROOT / 'data', folder)

def test_the_site_has_the_files_of_each_feature():
    listed = town_files.features(ROOT / 'data', ROOT / 'site'); html = (SITE / 'index.html').read_text(encoding='utf8')
    for name, (_, texts) in listed.items():
        assert (SITE / f'features/{name}.js').read_bytes() == (ROOT / f'site/features/{name}.js').read_bytes() and json.loads((SITE / f'features/{name}.json').read_text(encoding='utf8')) == texts
        assert f'"{name}.' not in html, 'its texts are fetched with it, not with the page'

@pytest.fixture
def probe(visit, folder):
    """The page with the feature on it, as the build would make it. page.asked lists the files of features that were fetched."""
    def go(**how):
        page = visit(**how); page.asked = []; page.broken = False
        (head, texts) = town_files.features(ROOT / 'data', folder)['probe']
        only = head.pop('towns', None)      # the build tells it to the towns themselves
        if only: head['only'] = 1
        def entry(route):
            x = json.loads((SITE / re.search(r'about-[\w-]+\.json', route.request.url)[0]).read_text(encoding='utf8'))
            for n, t in x['towns'].items(): t['only'] = ['probe'] if only and n in only else []
            route.fulfill(json=x)
        page.route('**/about-*.json', entry)
        loader = (ROOT / 'site/features.js').read_text(encoding='utf8').replace('__FEATURES__', json.dumps({'probe': head}))
        def answer(route):
            name = re.search(r'features/([\w.]+)', route.request.url)[1]; page.asked.append(name)
            if page.broken: return route.abort()
            route.fulfill(body=SCRIPT if name.endswith('.js') else json.dumps(texts), content_type='text/javascript' if name.endswith('.js') else 'application/json')
        page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript')); page.route('**/features/probe*', answer)
        page.goto('about:blank'); page.goto(page.site + '#agios-nikolaos'); return ready(page)
    return go

def test_a_feature_is_fetched_when_it_is_opened_and_follows_the_visitor(probe):
    page = probe(); town, street = page.locator('#feature-town-probe'), page.locator('#feature-street-probe')
    assert town.inner_text() == 'Probe' and street.is_hidden() and page.asked == []      # no street is chosen yet
    tap(page); assert street.inner_text() == 'Probe of a street' and page.asked == []
    town.locator('summary').click(); page.wait_for_selector('.probe-mark', state='attached')
    n = page.evaluate("fetch('segments.json').then(r => r.json()).then(d => Data.unpack(d).filter(p => p.settlement === 'agios-nikolaos').length)")
    assert town.locator('div').inner_text() == f'agios-nikolaos Stretches: {n}' and sorted(page.asked) == ['probe.js', 'probe.json']
    street.locator('summary').click(); find(page, 'Πλαστήρα'); assert 'Πλαστήρα' in street.locator('div').inner_text()
    choose(page, 'lamia'); page.wait_for_function("document.querySelector('#feature-town-probe div').textContent.startsWith('lamia ')")
    page.click('#lang'); page.wait_for_function("document.querySelector('#feature-town-probe').innerText.includes('Τμήματα')"); assert street.is_hidden() and town.locator('summary').inner_text() == 'Δοκιμή'
    town.locator('summary').click(); page.wait_for_function("!document.querySelector('.probe-mark')")
    assert len(page.asked) == 2 and not page.problems

def test_a_feature_stays_away_where_it_does_not_belong(probe):
    page = probe(); at = page.locator('#feature-town-probe')
    for town, there in (('elounda', False), ('heraklion', False), ('lamia', True)):       # not in its list; in its list, but without the view; both
        choose(page, town); page.wait_for_function('t => document.getElementById("town").dataset.town === t', arg=town); ready(page)
        assert at.is_visible() == there, town

def test_a_list_of_problems_lands_under_the_heading_with_its_count_and_its_view(visit, folder):
    page = visit(); head = {**HEAD, 'on': ['problem']}
    script = SCRIPT.replace(json.dumps(HEAD), json.dumps(head)).replace('town(box', 'count: ({ town }) => (town === "lamia" ? 0 : 7), problem(box')
    (folder / 'features/probe.js').write_text(script, encoding='utf8'); head, texts = town_files.features(ROOT / 'data', folder)['probe']
    loader = (ROOT / 'site/features.js').read_text(encoding='utf8').replace('__FEATURES__', json.dumps({'probe': head}))
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.route('**/features/probe*', lambda r: r.fulfill(body=script, content_type='text/javascript') if '.js?' in r.request.url or r.request.url.endswith('.js') else r.fulfill(body=json.dumps(texts), content_type='application/json'))
    page.goto('about:blank'); page.goto(page.site + '#agios-nikolaos'); ready(page); at = page.locator('#problems #feature-problem-probe'); at.scroll_into_view_if_needed()
    page.wait_for_function("document.querySelector('#feature-problem-probe .n').textContent === '7 streets'")
    page.click('#m-road'); at.locator('summary').click(); page.wait_for_selector('.probe-mark', state='attached')
    assert page.get_attribute('#m-walk', 'aria-pressed') == 'true' and at.evaluate('e => e.open')
    page.click('#m-road'); page.wait_for_function("!document.querySelector('.probe-mark')"); assert not at.evaluate('e => e.open')
    choose(page, 'lamia'); page.wait_for_function("document.getElementById('feature-problem-probe').classList.contains('none')"); assert at.is_hidden() and not page.problems

def test_a_feature_that_does_not_load_can_be_tried_again(probe):
    page = probe(); page.broken = True; at = page.locator('#feature-town-probe'); at.locator('summary').click()
    page.wait_for_function("document.querySelector('#feature-town-probe div').textContent.includes('did not load')")
    page.broken = False; at.locator('summary').click(); at.locator('summary').click(); page.wait_for_selector('.probe-mark', state='attached')
    assert 'Stretches' in at.locator('div').inner_text() and not page.locator('#keys').is_hidden()
