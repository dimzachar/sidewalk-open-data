""""Write to the municipality": the figures in the text are worked out again here, from the data, for every street of some towns that gets one."""
from collections import defaultdict
import json, math, re
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import again
import pytest
from shapely.geometry import LineString
import town_files
from conftest import ask_once, choose, find, many
from test_ends import divided, next_door
from test_map import ready
from test_whole_street import GAP, in_class, side
from test_figures import amount
from figures import put

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
load = lambda n: again.read(ROOT / 'data' / n)
SOURCES = load('published_widths.json')['sources']
BOX = '#feature-street-ask-town'
REBUILT = town_files.rebuilt(ROOT / 'data')
LETTERS = town_files.letters(ROOT / 'data')
GIVEN = ('kos_mayor@kos.gr', 'dpilis@otenet.gr', 'epikoinonia.ilioupoli.gr@outlook.com', 'neapoli.sykies@ddt.gov.gr', 'dimospyrgou@1489.syzefxis.gov.gr', 'dimosgrevenon@0641.syzefxis.gov.gr',
         'dimspart@otenet.gr', 'dimoszak@otenet.gr', 'katerini@katerini.gr', 'egaleo@egaleo.gr', 'ilion@ilion.gr')      # what these websites give as the address of the whole municipality

OUT = {i: n for i, (kind, n) in town_files.across(ROOT / 'data')[0].items() if kind == 'next_town'}

def tight(c): return c == 'none' or c[0] not in '>≥' and float(c.lstrip('<≤').split('-')[-1]) <= 1.5

WORDS = 430      # the most that a letter may have, so that it is read. Without a limit it grew to 554

def expected(town, district=None):
    """For each stretch that gets a text: (metres without a sidewalk, metres 1.5 m wide or less, metres not read), each side by itself. None where all of it is the middle of a road."""
    t = TOWNS[town]; names = load(t['names'] + '.json') if 'names' in t else {}; by, out = defaultdict(list), {}; away = next_door(town, district)
    for f in load(t.get('file', 'segments') + '.geojson')['features']:
        p = f['properties']; name = p.get('street_name') or names.get(p['id'])
        if name and p['settlement'] == town and district in (None, p.get('district')): by[name, OUT.get(p['id'])].append((p, f['geometry']['coordinates']))      # the part in the next municipality has a letter of its own
    for (name, _), all in by.items():
        k = math.cos(math.radians(all[0][1][0][1])) * 111320; flat = [LineString([(x * k, y * 110950) for x, y in line]) for _, line in all]; left = set(range(len(all)))
        while left:
            street = [left.pop()]
            for a in street:
                for b in [b for b in left if flat[a].distance(flat[b]) <= GAP]: left.discard(b); street.append(b)
            missing = thin = blank = 0; has = []
            for i in street:
                p, line = all[i]
                if p.get('survey_pedestrian_street') or p.get('survey_steps') or p.get('road_class') in ('pedestrian', 'steps') or p['id'] in REBUILT: continue      # a rebuilt one has no letter and counts in none (docs/rebuilt.md)
                v = [side(p, 'left'), side(p, 'right')]
                if not any(v) and p.get('survey_sidewalk_narrower_m') is not None: said = v = [in_class(p['survey_sidewalk_narrower_m']), in_class(p['survey_sidewalk_wider_m'])]
                else: said = [c for s, c in zip(('left', 'right'), v) if not (c in (None, 'none') and divided(line, s, [all[o][1] for o in street if o != i] + away[name]))]
                if any(c and tight(c) for c in v): has.append(p['id'])
                m = p['length_m']; missing += m * said.count('none'); blank += m * said.count(None); thin += m * sum(bool(c) and c != 'none' and tight(c) for c in said)
            for i in has: out[i] = [round(missing), round(thin), round(blank)] if missing or thin else None
    return out

# the feature, called for every stretch under which the page offers it, with the tools that the page hands it
EVERY = '''async ([file, part]) => {
  const { default: feature } = await import('./features/ask-town.js'), town = document.getElementById('town').dataset.town, out = {};
  Object.assign(TEXT, await (await fetch('features/ask-town.json')).json());
  const rows = Data.unpack(await (await fetch(file + '.json')).json()).filter(p => p.settlement === town), tight = c => c === 'none' || !'>≥'.includes(c[0]) && +c.replace(/^[<≤]/, '').split('-').at(-1) <= 1.5;
  if (window.names) for (const p of rows) p.street_name = names[p.id];
  for (const p of rows) {
    if (!p.street_name || p.rebuilt || tools.onFoot(p) || ['pedestrian', 'steps'].includes(p.road_class) || !(tools.sides(p).some(c => c && tight(c)) || p.survey_sidewalk_narrower_m < 1.5)) continue;
    const box = document.createElement('div'); await feature.street(box, { ...tools, tight, town, part, rows, street: p }); out[p.id] = box.querySelector('textarea')?.value ?? null;
  }
  return out; }'''

def number(text, line): m = re.search(rf'^- {line}: ([\d.]+) μ\.$', text, re.M); return amount(m[1]) if m else 0

@pytest.mark.parametrize('town, district', [('agios-nikolaos', None), ('athens', '1'), ('piraeus', None), ('larissa', None), ('thessaloniki', None), ('chania', None), ('lamia', None), ('chalandri', None), ('eleousa', None)])
def test_every_text_says_what_the_data_gives(visit, town, district):
    page = visit(); loader = (ROOT / '_site/features.js').read_text(encoding='utf8') + '\n{const made = Features.panel; Features.panel = o => (window.tools = o, made(o));}'
    page.route('**/features.js', lambda r: r.fulfill(body=loader, content_type='text/javascript'))
    page.goto('about:blank'); page.goto(f'{page.site}#{town}' + (f'-{district}' if district else '')); ready(page); t = TOWNS[town]
    if 'names' in t: page.evaluate("async f => { window.names = await (await fetch(f + '.json')).json(); }", t['names'])
    ask_once(page); got, want = many(page, EVERY, [t.get('file', 'segments') + (f'-{district}' if district else ''), district]), expected(town, district)
    assert got.keys() == want.keys() and any(want.values()); rows = [f['properties'] for f in load(t.get('file', 'segments') + '.geojson')['features']]
    street = {p['id']: p.get('street_name') for p in rows}; outlined = {p['id'] for p in rows if any(p.get(f'outline_sidewalk_{s}_width_m') for s in ('left', 'right'))}
    for i, text in got.items():
        if want[i] is None: assert text is None; continue
        said = [number(text, line) for line in ('χωρίς πεζοδρόμιο', 'πεζοδρόμιο με πλάτος έως 1,5 μ\\.', 'άγνωστο πλάτος')]
        assert all(abs(a - b) <= 1 for a, b in zip(said, want[i])), (i, said, want[i])
        assert not re.search(r'undefined|NaN|null|[{}<>]', text), text
        assert re.search(r'^Πηγή για τα πλάτη: .+ \(.*(\d{4}|ημερομηνία).*\), https?://\S+$', text, re.M), text       # a source, when it is from or that it does not say, and where to read it
        drawn = 'περιγράμματα' in text       # widths worked out from outlines are never passed off as measured on the street
        if t.get('walk_classes') == 'halves': assert (drawn or i not in outlined) and (not drawn or street[i] in {street[o] for o in outlined}), (i, text)       # only a part of this town has them
        else: assert ('δεν μετρήθηκαν επί τόπου' in text) == (t.get('walk_classes') == 'outline')
        assert len(text.split()) <= WORDS, (i, len(text.split()))       # somebody has to read it to its end, on a phone too
        assert 'Μπορεί να έχουν αλλάξει από τότε που καταγράφηκαν' in text and f'/{town}?street=' in text
    assert not page.problems

def opened(page, street):
    find(page, street); page.click(f'{BOX} summary'); page.wait_for_selector('#ask-body'); return page.input_value('#ask-body')

def test_a_study_of_one_street_is_named_as_its_source(visit):
    text = opened(ready(visit()), 'Νικολάου Πλαστήρα'); assert SOURCES['plastira']['title_el'] + ' (01/2021)' in text and SOURCES['plastira']['url'] in text

def test_the_visitor_copies_or_mails_the_text_and_the_page_sends_nothing(visit):
    page = visit(); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); ready(page); text = opened(page, 'Νικολάου Πλαστήρα'); asked = []
    assert text.startswith('Προς τον Δήμο,') and page.get_attribute('#ask-body', 'lang') == 'el'
    page.locator(f'{BOX} #ask-translated summary').click(); assert 'Source of the widths: ' in page.inner_text('#ask-english') and 'To the municipality,' in page.inner_text('#ask-english') and not re.search('[Α-Ωα-ωά-ώ]', page.inner_text('#ask-english'))      # names in Latin letters
    page.on('request', lambda r: asked.append(r.url))
    page.fill('#ask-body', text + '\nΜαρία & Νίκος'); page.click('#ask-copy'); page.wait_for_function("document.getElementById('ask-msg').textContent === 'Copied.'")
    assert page.evaluate('navigator.clipboard.readText()').replace('\r', '') == text + '\nΜαρία & Νίκος'
    page.evaluate("document.addEventListener('click', e => e.preventDefault())"); page.click('#ask-mail'); mail = urlparse(page.get_attribute('#ask-mail', 'href')); q = parse_qs(mail.query)
    assert mail.scheme == 'mailto' and mail.path == LETTERS['agios-nikolaos']['email'] and q['body'][0].replace('\r\n', '\n') == text + '\nΜαρία & Νίκος' and 'Πλαστήρα' in q['subject'][0]
    assert not asked and not page.problems

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
def test_somebody_without_an_answer_gets_a_reminder_with_the_days_of_the_law(visit, locale):
    """docs/no-answer.md has the source of the days."""
    page = visit(locale=locale); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); ready(page); first = opened(page, 'Νικολάου Πλαστήρα'); asked = []
    assert page.locator('#again-body').is_hidden(); page.on('request', lambda r: asked.append(r.url)); page.click('#ask-again summary')
    names = page.locator(f'{BOX} :is(button, a.bt)').evaluate_all('v => v.filter(e => e.checkVisibility()).map(e => e.innerText.trim())'); assert len(names) == len(set(names)) >= 4, names      # the same names twice before
    text = page.input_value('#again-body'); assert page.get_attribute('#again-body', 'lang') == 'el' and '«Αίτημα ελέγχου πεζοδρομίων στον δρόμο Νικολάου Πλαστήρα, Άγιος Νικόλαος»' in text and '[ημερομηνία του πρώτου κειμένου]' in text and '50 ημέρες' in text and '10 ακόμη' in text and 'ν. 2690/1999' in text and len(text.split()) < 120
    link = re.search(r'https?://\S+', text)[0]; assert link in first and '{' not in text
    if locale == 'en-GB': said = page.inner_text('#again-english'); assert '50 days' in said and '10 more' in said and '[date of the first letter]' in said and not re.search('[Α-Ωα-ωά-ώ]', said)
    else: assert page.locator('#again-english').count() == 0 and '50 ημέρες' in page.inner_text('#ask-again')
    assert ('20,000' if locale == 'en-GB' else '20.000') in page.inner_text('#ask-again') and page.locator('#ask-again a[href$="/kefalaio-st/arthro-152"]').count() == 1 and page.locator('#ask-again a[href$="/kefalaio-e/arthro-150"]').count() == 1 and {'en-GB': 'Nobody obliges the ombudsman', 'el-GR': 'Κανείς δεν τον υποχρεώνει'}[locale] in page.inner_text('#ask-again')
    page.fill('#again-body', text + '\nΜαρία & Νίκος'); page.click('#again-copy'); page.wait_for_function("document.getElementById('again-msg').textContent !== ''")
    assert page.evaluate('navigator.clipboard.readText()').replace('\r', '') == text + '\nΜαρία & Νίκος' and page.input_value('#ask-body') == first and page.inner_text('#ask-msg') == ''
    page.evaluate("document.addEventListener('click', e => e.preventDefault())"); page.click('#again-mail'); mail = urlparse(page.get_attribute('#again-mail', 'href')); q = parse_qs(mail.query)
    assert mail.path == LETTERS['agios-nikolaos']['email'] and q['body'][0].replace('\r\n', '\n') == text + '\nΜαρία & Νίκος' and q['subject'][0].startswith('Υπενθύμιση: ') and not asked and not page.problems

def test_every_address_is_a_general_one_with_the_page_where_it_stands():
    for town, x in LETTERS.items():
        assert set(x) - {'email'} == {'page', 'seen'} and re.fullmatch(r'\d{4}-\d\d-\d\d', x['seen']) and urlparse(x['page']).scheme == 'https' and town in TOWNS, town
        if 'email' in x: assert re.fullmatch(r'(proto[ck]oll?o|protocol|protoc|protodp|info|contact|helpdesk|gram|dimos|dserron|zitsa|agankam)@[a-z0-9.-]+\.gr', x['email']) or x['email'] in GIVEN, town       # an office, never a person. A new kind of address is looked at first
    assert json.loads((ROOT / '_site/letter-to.json').read_text(encoding='utf8')) == LETTERS

def test_the_letter_says_where_it_goes_and_works_where_no_address_is_known(visit):
    page = ready(visit(town='athens-1', locale='el-GR')); opened(page, 'Σόλωνος'); link = page.locator('#ask-to a'); assert link.get_attribute('href') == LETTERS['athens']['page'] and page.locator('#ask-mail').count() == 0       # Athens takes requests on a page
    page.click('#lang'); page.wait_for_function("document.querySelector('#ask-to')?.textContent.startsWith('This municipality takes messages')")
    page = ready(visit()); opened(page, 'Νικολάου Πλαστήρα'); x = LETTERS['agios-nikolaos']; assert x['email'] in page.inner_text('#ask-to') and page.get_attribute('#ask-to a', 'href') == x['page'] and '27 December 2026' in page.inner_text('#ask-to')
    page = visit(); page.route('**/letter-to.json', lambda r: r.fulfill(json={})); ready(page); opened(page, 'Νικολάου Πλαστήρα'); assert 'own website' in page.inner_text('#ask-to') and page.locator('#ask-to a').count() == 0
    page.evaluate("document.addEventListener('click', e => e.preventDefault())"); page.click('#ask-mail'); assert page.get_attribute('#ask-mail', 'href').startswith('mailto:?subject=') and not page.problems

def test_a_source_that_gives_only_the_month_gets_no_day(visit):
    page = ready(visit()); opened(page, 'Διονυσίου Σολωμού'); page.locator(f'{BOX} #ask-translated summary').click(); said = page.inner_text('#ask-english'); assert '(January 2021)' in said and '1 January' not in said and not page.problems

def test_it_is_not_offered_where_every_width_is_known_and_none_is_narrow(visit):
    page = ready(visit()); want = expected('agios-nikolaos'); by = defaultdict(list)
    for f in load('segments.geojson')['features']:
        p = f['properties']
        if p['settlement'] == 'agios-nikolaos' and p['street_name']: by[p['street_name']].append(p)
    fine = next(n for n, v in by.items() if not any(p['id'] in want for p in v) and all(side(p, s) for p in v for s in ('left', 'right')))
    find(page, fine); assert page.locator('#feature-street-compare-street').is_visible() and page.locator(BOX).is_hidden()
    find(page, 'Νικολάου Πλαστήρα'); assert page.locator(BOX).is_visible() and page.locator(BOX).get_attribute('open') is None and not page.problems

def unknown_street(town, planned):
    """(name, metres, smallest and largest planned width) of the longest street of the town without any known sidewalk and with a planned width or none, among those whose name is in one place only."""
    by = defaultdict(list)
    for f in load(TOWNS[town]['file'] + '.geojson')['features']:
        if f['properties']['street_name']: by[f['properties']['street_name']].append(f)
    def one(fs):
        k = math.cos(math.radians(fs[0]['geometry']['coordinates'][0][1])) * 111320; lines = [LineString([(x * k, y * 110950) for x, y in f['geometry']['coordinates']]) for f in fs]
        return all(lines[0].distance(l) <= GAP for l in lines)
    fits = [(sum(f['properties']['length_m'] for f in fs), n, [f['properties']['city_plan_street_width_m'] for f in fs if f['properties']['city_plan_street_width_m']]) for n, fs in by.items()
            if not any(f['properties']['road_class'] in ('pedestrian', 'steps') for f in fs) and bool([1 for f in fs if f['properties']['city_plan_street_width_m']]) == planned and one(fs)]
    m, n, w = max(fits); return n, round(m), w

@pytest.mark.parametrize('town, planned', [('kifisia', True), ('patras', True), ('trikala', False)])
def test_a_street_with_no_known_sidewalk_gets_a_text_that_claims_none(visit, town, planned):
    """The plan is never said to be today's street, and what stops the writer is left to them."""
    name, m, w = unknown_street(town, planned); page = ready(visit(town=town)); text = opened(page, name); T = town_files.texts(ROOT / 'data', ROOT / 'site')
    said = lambda key, **v: put(T[f'ask-town.{key}']['el'], 'el', v)
    assert name in text and T['ask-town.trouble']['el'] in text and T['ask-town.ask_unknown']['el'] in text and abs(amount(re.search(r'κανένα τμήμα του δρόμου \(([\d.]+) μ\.\)', text)[1]) - m) <= 1
    for key in ('missing', 'thin', 'unread', 'total'): assert said(key, n='').split(':')[0] not in text       # no figure about its sidewalks
    assert 'σκάλες' not in text
    if planned:
        fine = [f'{x:.1f}'.replace('.', ',') for x in (min(w), max(w))]; assert said('plan', w='–'.join(dict.fromkeys(fine))) in text
        P = town_files.published(ROOT / 'data'); s = {**P['sources'], **P['undated']}[TOWNS[town]['source']]; assert said('plan_source', source=f"{s['title_el']}, {s['url']}") in text
    else: assert T['ask-town.plan']['el'].split('{')[0] not in text
    assert not re.search(r'undefined|NaN|null|[{}<>]', text) and f'/{town}?street=' in text and T['ask-town.own_words']['en'] in page.inner_text(BOX) and not page.problems

UNMEASURED = {t: x.get('access_plan') for t, x in town_files.files(ROOT / 'data').items() if not {'walk', 'obstacles'} & {*x['map']['views']}}
@pytest.mark.parametrize('town, asked', [('kifisia', 'plan_approved'), ('trikala', 'plan_approved'), ('tripoli', 'plan_reported'), ('heraklion', 'plan_works'), ('egaleo', 'plan_works'), ('karditsa', 'plan_any')])
def test_without_widths_the_letter_says_what_is_known_of_the_accessibility_plan(visit, town, asked):
    """Its state and its source below the request, and never a word about a plan that nothing is known of."""
    known = UNMEASURED[town]; assert asked == ('plan_any' if not known else 'plan_approved' if not known['approved'] else 'plan_reported' if 'report' in known else 'plan_works')
    planned = 'city_plan' in ' '.join(k for f in load(TOWNS[town]['file'] + '.geojson')['features'] for k, v in f['properties'].items() if v is not None); name, *_ = unknown_street(town, planned)
    page = ready(visit(town=town)); text = opened(page, name); english = page.locator('#ask-english').text_content(); T = town_files.texts(ROOT / 'data', ROOT / 'site')
    for lang, letter in (('el', text), ('en', english)):
        said = {k: letter.find(T[f'ask-town.{k}'][lang]) for k in ('ask_unknown', 'plan_any', 'plan_approved', 'plan_reported', 'plan_works', 'forward')}
        assert -1 < said['ask_unknown'] < said[asked] < said['forward'] and [k for k in ('plan_any', 'plan_approved', 'plan_reported', 'plan_works') if said[k] > -1] == [asked]
        if known: assert letter.count(known[lang]) == 1 and said['forward'] < letter.index(known[lang]) and f"{known[lang]} {T['ask-town.marked_source'][lang].format(source=known['url'])}" in letter
        assert len(letter.split()) <= WORDS
    assert not page.problems

def test_a_town_with_widths_and_a_file_that_is_missing_ask_nothing_about_the_plan(visit):
    assert json.loads((ROOT / '_site/access-plans.json').read_text(encoding='utf8')) == {t: {k: x['access_plan'][k] for k in ('approved', 'report', 'en', 'el', 'url') if k in x['access_plan']} for t, x in town_files.files(ROOT / 'data').items() if 'access_plan' in x}
    assert 'Προσβασιμότητας' not in opened(ready(visit(town='kalamaria')), 'Αιγαίου')
    page = visit(town='trikala'); page.route('**/access-plans.json', lambda r: r.abort()); ready(page); text = opened(page, unknown_street('trikala', False)[0])
    assert 'Προσβασιμότητας' not in text and '/trikala?street=' in text

def test_a_street_that_is_partly_for_pedestrians_says_what_it_leaves_out(visit):
    """Ermou in Mytilene: the card says 950 m, and the letter is about the part with sidewalks."""
    foot = road = 0
    for f in load('mytilene.geojson')['features']:
        p = f['properties']
        if p['street_name'] == 'Ερμού':
            if p['road_class'] in ('pedestrian', 'steps'): foot += p['length_m']
            else: road += p['length_m']
    text = opened(ready(visit(town='mytilene')), 'Ερμού'); assert foot > 100 < road
    assert abs(amount(re.search(r'του δρόμου \(([\d.]+) μ', text)[1]) - road) <= 1 and abs(amount(re.search(r'πεζόδρομος ή σκάλες, ([\d.]+) μ', text)[1]) - foot) <= 1

def test_a_street_that_is_read_in_part_says_for_how_much_a_width_is_missing(visit):
    page = ready(visit(town='kalamaria')); text = opened(page, 'Αιγαίου'); n, whole = map(amount, re.search(r'Για ([\d.]+) από τα ([\d.]+) μ\. του δρόμου', text).groups())
    assert 0 < n < whole and 'σχέδιο' not in text and 'Πηγή' not in text and not page.problems       # it quotes no width, so it names no source of one

def test_it_fits_on_a_phone_in_greek(visit):
    page = ready(visit(width=320, height=700, locale='el-GR')); opened(page, 'Νικολάου Πλαστήρα')
    assert page.locator('#ask-english').count() == 0
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 320 and not page.problems
