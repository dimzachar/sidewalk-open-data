"""The walking routes, "How far in 10 minutes", the pictures under the card and the map inside articles say where a street without a name is, in the words of its card."""
import re
import pytest
from conftest import unfold
from test_embed import article, code, loaded
from test_nameless import TEXT, built, rows, titled
from test_reach import BOX, opened as reach, says, start

LANGS = [('en', 'en-GB'), ('el', 'el-GR')]
def middle(line):
    """A point inside the longest piece of the line, away from the streets at its ends."""
    a, b = max(zip(line, line[1:]), key=lambda p: abs(p[0][0] - p[1][0]) + abs(p[0][1] - p[1][1])); return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
def where(b, l):
    from latin import latin
    names = [latin(n) if l == 'en' else n for n in b['at']]; return TEXT[f"nameless.{b['how']}"][l].replace('{a}', names[0]).replace('{b}', names[-1])
def streets(town, how, also=lambda b: True): return [(s, b) for s, b in built(f'unnamed/{town}').items() if b['how'] == how and also(b)]

def routed(page, town, a, b):
    page.goto('about:blank'); page.goto(f'{page.site}{town}?route={a[1]:.6f},{a[0]:.6f},{b[1]:.6f},{b[0]:.6f}&with=unknown'); page.locator('#wk-list li').first.wait_for(state='attached')
    page.evaluate("document.getElementById('wk-list').closest('details').open = true"); return page.locator('#wk-list li').all_inner_texts()

@pytest.mark.parametrize('l, locale', LANGS)
def test_a_route_says_which_street_without_a_name_it_takes(visit, l, locale):
    all_ = rows('larissa'); page = visit(390, 844, town='larissa', locale=locale); long = lambda b: all_[b['ids'][0]][2]['length_m'] > 70
    (_, one), *_, (_, two) = streets('larissa', 'between', long)
    lines = routed(page, 'larissa', middle(all_[one['ids'][0]][1]), middle(all_[two['ids'][0]][1])); near = TEXT['route.near_unnamed_at'][l]
    assert (page.input_value('#wk-from'), page.input_value('#wk-to')) == tuple(near.replace('{where}', where(b, l)) for b in (one, two))
    known = {v[l] for s, b in built('unnamed/larissa').items() if b['how'] for v in [titled(b, s)]}; plain = TEXT['card.unnamed'][l]; said = [t.split('\n')[0] for t in lines if t.startswith(plain)]; assert said
    for t in said:
        name, m = t.rsplit(', ', 1)
        if name == plain: assert int(re.search(r'\d+', m)[0]) < 60      # only short pieces, which take longer to read than to walk
        else: assert name in known and int(re.search(r'\d+', m)[0]) >= 30
    assert any(t.rsplit(', ', 1)[0] != plain for t in said) and not page.problems
    page.click('#lang'); other = 'el' if l == 'en' else 'en'; page.wait_for_function('t => document.getElementById("wk-from").value === t', arg=TEXT['route.near_unnamed_at'][other].replace('{where}', where(one, other)))
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390 and not page.problems

def test_a_street_that_only_a_point_describes_stays_short_in_a_route(visit):
    town, _, b = next((t, s, b) for t in ('chalkida', 'rethymno', 'florina', 'rafina', 'eleousa', 'larissa', 'chalandri', 'chania') for s, b in streets(t, None))
    page = visit(town=town); c = middle(rows(town)[b['ids'][0]][1]); page.goto('about:blank')
    page.goto(f'{page.site}{town}?route={c[1]:.6f},{c[0]:.6f},{c[1] + .002:.6f},{c[0]:.6f}&with=unknown'); page.wait_for_function("document.getElementById('wk-from')?.value"); assert page.input_value('#wk-from') == TEXT['route.near_unnamed']['en']

def test_the_routes_work_without_the_list(visit):
    all_ = rows('larissa'); (_, one), *_, (_, two) = streets('larissa', 'between'); page = visit(town='larissa'); page.route('**/cant-pass/unnamed/*', lambda r: r.abort())
    lines = routed(page, 'larissa', middle(all_[one['ids'][0]][1]), middle(all_[two['ids'][0]][1])); assert page.input_value('#wk-from') == TEXT['route.near_unnamed']['en'] and any(t.startswith('Unnamed street, ') for t in lines)

@pytest.mark.parametrize('l, locale', LANGS)
def test_how_far_in_ten_minutes_says_where_it_starts(visit, l, locale):
    all_ = rows('rafina'); _, b = max(streets('rafina', 'between'), key=lambda x: all_[x[1]['ids'][0]][2]['length_m']); page = visit(town='rafina', locale=locale); reach(page); start(page, *middle(all_[b['ids'][0]][1]))
    assert f"({TEXT['who-fits.reach.unnamed_at'][l].replace('{where}', where(b, l))})" in says(page) and not page.problems

@pytest.mark.parametrize('l, locale', LANGS)
def test_the_street_to_scale_says_where_it_is(visit, l, locale):
    page = visit(390, 844, town='kos', locale=locale); all_ = rows('kos'); wide = lambda b: [v for k, v in all_[b['ids'][0]][2].items() if k.startswith('survey_sidewalk') and v]
    page.add_init_script("navigator.canShare = () => true; navigator.share = async x => { self.shared = x.text; };")
    _, b = max(streets('kos', 'between', wide), key=lambda x: len(''.join(x[1]['at']))); c = middle(all_[b['ids'][0]][1]); page.goto('about:blank'); page.goto(f"{page.site}#kos/{b['ids'][0]}/{c[1]:.5f},{c[0]:.5f}"); page.locator('#nameless').wait_for(); unfold(page)
    page.click('#feature-street-to-scale summary'); page.click('#feature-street-to-scale .send'); page.wait_for_function('self.shared')
    assert where(b, l) in page.get_attribute('#feature-street-to-scale img', 'alt') and page.evaluate('self.shared').startswith(f"{TEXT['card.unnamed'][l]}, {where(b, l)}, ") and not page.problems

@pytest.mark.parametrize('l', ['en', 'el'])
def test_an_article_says_where_the_street_is(article, site, l):
    all_ = rows('eleousa'); _, b = max(streets('eleousa', 'between'), key=lambda x: len(''.join(x[1]['at']))); c = middle(all_[b['ids'][0]][1])
    page = article(code(site, f"town=eleousa&lang={l}&street={b['ids'][0]}&at={c[1]:.5f},{c[0]:.5f}"), 320, 700); m = loaded(page)
    assert m.locator('h1').inner_text() == TEXT['card.unnamed'][l] and where(b, l) in m.locator('#more').inner_text() and not page.problems and not [u for _, u in page.asked if '/api/' in u]
    assert page.frames[1].evaluate('document.documentElement.scrollWidth') == 320
    if l == 'en': assert not re.search('[α-ω]', m.locator('#more').inner_text())
