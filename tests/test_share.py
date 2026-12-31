"""Sharing a street: a link that finds it again after a rebuild, and a picture that says no more than the sources do."""
import html, io, json, re
from collections import Counter
from pathlib import Path
import pytest
from PIL import Image
import town_files
from conftest import many, tap, unfold
from test_map import english, ready

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS, TEXT = town_files.towns(ROOT / 'data'), town_files.texts(ROOT / 'data', ROOT / 'site')
read = lambda f: json.loads((SITE / f).read_text(encoding='utf8'))
stretches = lambda town: read(f'data/v1/towns/{town}.json')['stretches']
DISTRICT = {f['properties']['id']: f['properties']['district'] for f in json.loads((ROOT / 'data/athens.geojson').read_text(encoding='utf8'))['features']}
KINDS = {'study', 'surveyed', 'outline', 'proposal', 'city_plan'}

def first(town, fits):
    return next(s for s in stretches(town) if s['street_name'] and not s['on_foot'] and fits(s))

def open_street(page, s, id=None, at=None):
    """Follow the link that people send, as if the page had made it."""
    line = s['line']; k = len(line) // 2
    lat, lon = at or ((line[k][1] + line[k - 1][1]) / 2, (line[k][0] + line[k - 1][0]) / 2)
    part = f"&part={DISTRICT[s['id']]}" if s['town'] == 'athens' else ''
    page.goto('about:blank'); page.goto(f"{page.site}{s['town']}?street={id or s['id']}&at={lat:.5f},{lon:.5f}{part}")
    page.wait_for_url(re.compile('/#'))
    page.wait_for_function("document.getElementById('msg') && !document.getElementById('msg').dataset.t?.startsWith('loading') && (document.querySelector('#card h3') || document.getElementById('msg').textContent)"); unfold(page)

def picture(page):
    page.click('#street-share'); page.locator('#send img').wait_for()
    return page.get_attribute('#send img', 'alt')

both = lambda s, state: s['sidewalk_left'] == s['sidewalk_right'] == state

@pytest.mark.parametrize('town', ['agios-nikolaos', 'athens', 'lamia', 'heraklion'])
def test_the_link_on_the_card_opens_the_same_stretch(visit, town):
    page = ready(visit()); S = stretches(town); s = S[len(S) // 2]
    open_street(page, s)
    shown = page.url
    assert f"/{s['id']}/" in shown
    page.click('#street-share'); link = page.input_value('#share-link')
    assert link.startswith(f"{page.site}{town}?street={s['id']}&at=") and '#' not in link
    page.goto('about:blank'); page.goto(link); page.wait_for_url(shown); ready(page)
    assert not page.problems

def test_a_link_finds_the_street_by_its_place_when_the_ids_have_moved(visit):
    page = ready(visit()); S = stretches('lamia'); s, other = S[10], S[200]
    for id in ('gone-1', other['id']):
        open_street(page, s, id=id)
        assert f"/{s['id']}/" in page.url
    open_street(page, s, at=(38.95, 22.40))      # nothing is near
    assert page.inner_text('#msg') == TEXT['sharing.gone']['en'] and page.input_value('#town') == 'Lamia' and page.url.endswith('#lamia')

def test_the_address_follows_the_street_only_after_a_link_to_one(visit):
    page = ready(visit())
    page.locator('#pub .go:not([disabled])').first.click()
    assert page.url.endswith('/#agios-nikolaos')
    s = stretches('agios-nikolaos')[0]; open_street(page, s); page.click('#g-town > summary'); page.click('#g-sources > summary')
    page.locator('#pub .go:not([disabled])').first.click()
    assert '/#agios-nikolaos/' in page.url and f"/{s['id']}/" not in page.url

def test_the_ends_of_a_class_are_not_rounded(visit):
    """A class such as 1.55-2.0 has the two figures that the source printed."""
    page = ready(visit()); page.add_script_tag(url='picture.js'); seen = set()
    for town in ('ilioupoli', 'rethymno', 'serres', 'athens'):
        got = many(page, """async town => { const index = await (await fetch('data/v1/index.json')).json(), t = { T: (k, v) => v?.w || '', num: (v, d) => d == null ? String(v) : v.toFixed(d), lang: 'en', name: '' };
            return (await (await fetch(`data/v1/towns/${town}.json`)).json()).stretches.map(s => { const f = Picture.facts(s); return f.whole || f.foot ? [] : Picture.texts(t, s, f, index).labels.map(l => l[1]); }); }""", town)
        for s, labels in zip(stretches(town), got, strict=True):
            if 'rebuilt_by' in s: assert not re.search(r'\d', ''.join(labels)), s['id']; continue      # its widths are from before the works
            for w, label in zip([next((w for w in s['widths'] if (w['part'], w['side']) == ('sidewalk', d)), None) for d in ('left', 'right')], labels[::2]):
                if w and w['figure'] == 'class': assert re.findall(r'[\d.]+', label) == re.findall(r'[\d.]+', w['as_published']), (s['id'], label); seen.add(w['as_published'])
    assert {'2.05-3.7', '1.55-2.0', '1.65-2.05', '1.0-2.0'} <= seen and not page.problems

def test_the_sentence_and_the_widths_of_every_stretch_hold(visit):
    """For every stretch of every town: which sentence the picture gets, and which widths it draws, against the dataset."""
    page = ready(visit()); page.add_script_tag(url='picture.js'); said = Counter()
    for town in TOWNS:
        got = many(page, """async town => (await (await fetch(`data/v1/towns/${town}.json`)).json()).stretches.map(s => {const f = Picture.facts(s);
            return [Picture.message(f), f.state, [f.left, f.right, f.road, f.whole, ...f.least].filter(Boolean).map(w => [w.state, w.kind])]})""", town)
        for s, ((say, *n), state, used) in zip(stretches(town), got, strict=True):
            say = say.removeprefix('sharing.say.'); said[say] += 1
            if 'rebuilt_by' in s and not s['on_foot']: assert say == 'rebuilt' and n == ['/'.join(reversed(s['rebuilt_by'].split('-')))] and not used, s['id']; continue      # its widths are from before the works
            assert say != 'rebuilt', s['id']
            walks = [s['sidewalk_left'], s['sidewalk_right']]
            unsided = sorted((w for w in s['widths'] if w['part'] == 'sidewalk' and not w['side']), key=lambda w: w['min_m'])      # Larissa does not say which side these are on
            if unsided and not s['on_foot']: assert walks == ['unknown', 'unknown']; walks = ['known', 'known']; s = {**s, 'widths': [w for w in s['widths'] if w not in unsided] + [{**w, 'side': d} for w, d in zip(unsided, ('left', 'right'), strict=True)]}
            known = [w for w in s['widths'] if w['kind'] in KINDS and w['state'] == 'existing' and w['part'] != 'street' and (w['part'] == 'road' or not s['on_foot'])]
            if s['town'] == 'corfu':      # its only widths are between property lines
                assert used == [['existing', 'property_lines']] * len(s['widths']) and say == ('property' if s['widths'] else 'unknown' if not s['on_foot'] else say), s['id']; continue
            assert all(k in KINDS and st == state for st, k in used), s['id']
            if state == 'planned': assert not known and say in ('whole', 'planned', 'steps', 'pedestrian'), s['id']
            else: assert bool(known) == bool(used), s['id']
            if s['on_foot']: assert say in ('steps', 'pedestrian', 'whole'), s['id']; continue
            missing = {w['side'] for w in s['widths'] if w['figure'] == 'none' and w['state'] == 'existing'}      # sources can disagree, as at Σολωμού
            if say == 'none': assert len(missing) == 2, s['id']
            if say in ('one_side', 'none_one'): assert missing and ('unknown' in walks) == (say == 'none_one'), s['id']
            if both(s, 'none'): assert say == 'none', s['id']
            if say == 'unknown': assert walks == ['unknown', 'unknown'], s['id']
            if say in ('both_under', 'one_under'):
                tops = [min(w['max_m'] for w in s['widths'] if (w['part'], w['side'], w['state']) == ('sidewalk', side, 'existing') and w['max_m'] is not None and w['max_m'] <= n[0]) for side in ('left', 'right')
                        if any((w['part'], w['side'], w['state']) == ('sidewalk', side, 'existing') and w['max_m'] is not None and w['max_m'] <= n[0] for w in s['widths'])]
                assert len(tops) >= (2 if say == 'both_under' else 1), s['id']
            if say in ('obstacle', 'narrows'):
                part = 'sidewalk_at_obstacles' if say == 'obstacle' else 'sidewalk'
                assert n[0] < 1.5 and n[0] in [w['min_m'] for w in s['widths'] if w['part'] == part], s['id']
    assert len(said) >= 12 and not page.problems

@pytest.mark.parametrize('town, fits, words', [
    ('rafina', lambda s: both(s, 'none'), ['No sidewalk on either side', ': none', 'recorded by September 2021']),
    ('heraklion', lambda s: s['planned'] == 'known', ['Planned, not today’s width', 'Whole street, sidewalks included', 'published 21 May 2026']),
    ('heraklion', lambda s: s['planned'] == 'unknown', ['No sidewalk width found', 'Road: unknown', 'No source with a width was found']),
    ('acharnes', lambda s: s['sidewalk_left'] == 'known' and s['sidewalk_right'] == 'unknown', ['sidewalk: unknown', 'recorded by January 2022']),
    ('chania', lambda s: both(s, 'known'), ['Municipality of Chania', 'recorded 2019']),
])
def test_the_picture_names_its_source_and_leaves_the_unknown_unknown(visit, town, fits, words):
    page = ready(visit()); s = first(town, fits)
    open_street(page, s); said = picture(page)
    assert page.evaluate('n => latin(n)', s['street_name']) in said and TEXT[f'area.{town}']['en'] in said and all(w in said for w in words), said
    assert ('Planned' in said) == (s['planned'] == 'known' and both(s, 'unknown') and s['road'] == 'unknown')
    assert not re.search('accessible|passable|undefined|null|NaN', said) and not page.problems

def test_the_picture_can_be_saved_and_sent_with_its_link(visit):
    page = ready(visit(360, 780, locale='el-GR'))
    page.evaluate("() => { window.sent = []; navigator.canShare = d => d.files[0].type == 'image/png'; navigator.share = async d => { sent.push([d.files[0].name, d.text]) } }")
    tap(page); picture(page)
    assert not english(page) and page.evaluate('document.documentElement.scrollWidth') <= 360
    with page.expect_download() as d: page.click('#share-save')
    image = Image.open(io.BytesIO(Path(d.value.path()).read_bytes()))
    assert image.size == (1080, 1350) and len(image.convert('RGB').getcolors(10**6)) > 10
    page.click('#share-send'); (name, text), = page.evaluate('sent')
    assert name.endswith('.png') and page.input_value('#share-link') in text
    page.click('#street-share')
    assert page.locator('#send').is_hidden() and not page.problems

@pytest.mark.parametrize('locale, name', [('en-GB', 'Akadimias'), ('el-GR', 'Ακαδημίας')])
def test_the_picture_has_the_name_in_the_letters_of_the_page(visit, locale, name):
    page = ready(visit(locale=locale)); open_street(page, first('athens', lambda s: s['street_name'] == 'Ακαδημίας'))
    assert picture(page).startswith(f'{name}. ')
    assert page.get_attribute('#share-save', 'download') == f'athens-{name}.png' and not page.problems

def test_the_link_is_there_when_the_picture_cannot_be_made(visit):
    page = ready(visit(block='/squares/')); tap(page); page.click('#street-share')
    page.wait_for_function("document.getElementById('share-msg').textContent.includes('could not be made')")
    assert '?street=' in page.input_value('#share-link')

def test_every_town_has_a_page_for_social_apps():
    for town, t in TOWNS.items():
        page = (SITE / f'{town}.html').read_text(encoding='utf8')
        tag = dict((k, html.unescape(v)) for k, v in re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)">', page))
        kind = 'today' if 'walk' in t['views'] else 'property' if town == 'corfu' else 'planned' if 'plan' in t['views'] else 'roads'
        assert tag['og:title'] == TEXT[f'preview.title.{kind}']['el'].replace('{town}', TEXT[f'area.{town}']['el'])
        assert ('Planned' in tag['og:description']) == (kind == 'planned')
        assert re.fullmatch(rf'https://[^/]+/pictures/{town}-el\.png\?v=\w+', tag['og:image']) and 'og:url' not in tag      # with og:url, Facebook drops the street
    assert Image.open(SITE / 'share.png').size == (1200, 630)

def test_a_picture_is_made_after_the_site_was_updated_under_an_open_page(visit):
    """The files with the map squares are cut anew by every build, so one that the page knows of can be gone."""
    page = ready(visit()); asked = []
    def gone(route):
        asked.append(route.request.url)
        return route.fulfill(status=404, body='') if len(asked) == 2 else route.fallback()      # the first picture gets its square, the second not at once
    page.route('**/squares/*-*.json', gone)
    tap(page); picture(page)
    said = page.evaluate("""async () => { const get = async u => { const r = await fetch(u); if (!r.ok) throw Error(u); return r.json(); }; return (await Picture.near(get, [25.7165, 35.1905])).length }""")
    assert said > 0 and len(asked) == 3
