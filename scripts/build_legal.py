"""Write the terms of use, <out_dir>/terms.html, the privacy page, <out_dir>/privacy.html, and <out_dir>/llms.txt, and link the two pages from every other page.
scripts/build_site.py runs build(), and link() at its very end, so that a new page gets the links by itself.

- The texts are in site/text/legal.json. A line that starts with "- " is an item of a list, **...** is bold, `...` is code and [...](...) is a link.
- Who runs the site is in data/operator.json. Without an email there, the pages lead to the project on GitHub.
- UPDATED is the day the texts last changed what they say. Change it together with them.
- What the privacy page says is held against the site by tests/test_legal.py: what the browser keeps, which servers are asked, what the databases and the log hold.
- /llms.txt tells language models what is here, in the form of https://llmstxt.org.
"""
import datetime, html, json, os, re
import page_folds, town_files
from address import SITE
from build_news import MONTHS
from page_folds import fold, folds

SOURCE = 'https://github.com/dimzachar/sidewalk-open-data'
UPDATED = datetime.date(2027, 1, 2)
LANGS = ('en', 'el')
OPEN = {'terms': ('who', 'short'), 'privacy': ('who', 'short')}      # what a page shows at once. The other parts wait in folds
FOLDED = {'terms': ('widths', 'data', 'share', 'code', 'reports', 'programs', 'wrong', 'liability', 'law'),
          'privacy': ('browser', 'location', 'report', 'press', 'faults', 'ip', 'others', 'leave', 'names', 'rights', 'changes')}

def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text); text = re.sub(r'`(.+?)`', r'<code>\1</code>', text)
    return re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: f'<a href="{html.escape(m[2])}">{m[1]}</a>', text)

def blocks(text):
    """Paragraphs and lists as HTML."""
    out = ''
    for block in text.split('\n\n'):
        lines = block.split('\n')
        if all(l.startswith('- ') for l in lines): out += '<ul>' + ''.join(f'<li>{inline(l[2:])}</li>' for l in lines) + '</ul>'
        else: out += f'<p>{inline(block)}</p>'
    return out

def operator(data):
    with open(f'{data}/operator.json', encoding='utf8') as f: return json.load(f)

def words(texts, who, index, lang):
    """What fills the gaps in the texts."""
    T = lambda k: texts[f'legal.{k}'][lang]
    contact = T('contact.email').format(email=f"[{who['email']}](mailto:{who['email']})") if who['email'] else T('contact.github').format(issues=f"[{T('contact.issues')}]({SOURCE}/issues)")
    name = f"[{who['name']}]({who['url']})" if who['url'] else who['name']
    towns = sorted(t['name'][lang] for t in index['towns'].values() if t['commercial_use'] == 'no')
    return {'operator': ', '.join([name, *([who['address']] if who['address'] else [])]), 'contact': contact, 'source': SOURCE, 'towns': ', '.join(towns),
            'credit': f"{texts['title'][lang]}, {SITE.removeprefix('https://')}"}

def content(name, texts, fill, lang):
    T = lambda k: re.sub(r'\{(\w+)\}', lambda m: fill[m[1]], texts[f'legal.{k}'][lang]); esc = html.escape
    part = lambda k: (T(f'{name}.{k}.title'), blocks(T(f'{name}.{k}.text')))
    day = f'<time datetime="{UPDATED}">{UPDATED.day} {MONTHS[lang][UPDATED.month - 1]} {UPDATED.year}</time>'
    return (f'<p><a href="./">{esc(texts["open.back"][lang])}</a></p><h1>{esc(T(name))}</h1><p>{esc(T(f"{name}.lead"))}</p>'
            + ''.join(f'<h2>{esc(title)}</h2>{body}' for title, body in map(part, OPEN[name]))
            + folds(*(fold(esc(title), body, of=f'id="{k}-{lang}"') for k in FOLDED[name] for title, body in [part(k)]))
            + f'<p class="s" style="margin-top:20px">{esc(texts["legal.updated"][lang]).format(day=day)}</p>')

def link(out, texts):
    """Put the links to both pages at the end of every page. The map has them among its pages, and /embed leads to the map."""
    for folder, _, files in os.walk(out):
        for f in files:
            path = os.path.join(folder, f)
            if not f.endswith('.html') or os.path.relpath(path, out) in ('index.html', 'el.html', 'embed.html'): continue
            with open(path, encoding='utf8') as i: page = i.read()
            own = re.search(r'<html lang="(\w+)"', page)[1]
            def foot(m):
                lang = m[1] or own
                return m[0].removesuffix('</main>') + '<p class="legal" style="margin-top:32px">' + ' · '.join(f'<a href="/{p}">{html.escape(texts[f"legal.{p}"][lang])}</a>' for p in OPEN) + '</p></main>'
            page = re.sub(r'<main(?: lang="(\w+)")?[^>]*>.*?</main>', foot, page, flags=re.S)
            with open(path, 'w', encoding='utf8') as o: o.write(page)

def llms(texts, index):
    """What a language model should know before it uses the site. In English, because the data and the tools are."""
    towns, t = index['towns'], lambda k: texts[k]['en']
    strict = [x['name']['en'] for x in towns.values() if x['commercial_use'] == 'no']
    pages = [('streets', t('list.title'), t('list.lead')), ('coverage', t('coverage.title'), t('coverage.lead')), ('compare', t('compare.title'), t('compare.lead')),
             ('homes', t('homes.title'), t('homes.lead')), ('duel', t('duel.title'), t('duel.lead')),
             ('stops', t('stops.title'), 'Bus stops where the sidewalks are narrow or missing.'), ('schools', t('schools.title'), 'The same for schools.'), ('health', t('health.title'), 'The same for hospitals and health centres.'),
             ('space', t('space.title'), 'How each town divides its streets between road and sidewalk.'), ('news', t('news.title'), t('news.lead'))]
    pages[3:3] = [('worst/athens', 'The 10 worst streets of a town, here Athens', 'the streets with the most metres without a wide enough sidewalk on either side. Each list links those of the other towns that have one')]
    pages += [(k, t(f'{k}.title'), f'streets within 150 m of one {what} without a wide enough sidewalk on either side, with a ready letter in Greek. The person sends it, not the site') for k, what in (('school', 'school'), ('hospital', 'hospital or health centre'), ('stop', 'bus stop'))]
    row = lambda name, path, note: f'- [{name}]({SITE}/{path}): {note}'
    return '\n'.join([f"# {t('title')}", '', f'> Street and sidewalk widths of {len(towns)} Greek towns, street by street, each with its source. A free map, open data files and an MCP server.', '',
        'Read this before you use a width:', '',
        '- "none" means that a source recorded that there is no sidewalk. "unknown" means that no source says. Never treat unknown as none or as zero.',
        '- Many widths are ranges. A blank end is open.',
        '- A width whose state is "planned" is a plan, and kind "estimated" is an estimate. Neither is the street today.',
        '- No source measures the clear passage along a whole street, so never say that a street is accessible.',
        '- "marks" say what is in the way on a sidewalk (Athens and Chania only) and its condition (Athens and Irakleio in Attica only), and how many vehicles stood illegally on it in 2019 (Chania only; add up each count_id once). No source gives the width left there, and a side without marks is unknown, not free.',
        '- Lists of worst or bad streets count recorded widths only, never planned ones. A street or town that is not on a list is not known to be good.',
        f'- Terms and credit differ per town. Pass them on. Non-commercial use only: {", ".join(sorted(strict))}.', '',
        '## Data', '',
        row('Index of the open data', 'data/v1/index.json', 'every town with its terms, credit, sources, columns and file addresses. Start here'),
        row('Everything in one download', 'data/v1/greece-street-widths.zip', 'widths, stretches and street lines of all towns, what is in the way on the sidewalks of Athens and Chania, their condition in Athens and Irakleio (Attica), the vehicles counted on those of Chania, and the ramps, crossings and steps of four towns'),
        row('What the municipalities say themselves', 'data/v1/findings.csv', 'what the own plans of 14 municipalities say about their sidewalks, with the plan, page, date and what each figure counts. Cite the municipality for it'),
        row('Accessibility plans', 'data/v1/accessibility-plans.csv', 'how far the accessibility plan of each municipality is by the source that was found, with its address, whether it is the municipality or a news report, and the day it was seen. nothing_found does not mean that there is no plan'),
        row('What the columns mean', 'data', 'every column and word, and the terms of each town'),
        f'- [MCP server]({SOURCE}/blob/master/docs/mcp.md): how to connect to {SITE}/mcp, which answers questions about streets, areas, ramps and crossings, the narrowest sidewalks, the worst streets of a town, and the bad streets around a school, hospital or bus stop, each with its source, its limits and the page with a ready letter to the municipality. It only reads. No account needed',
        f'- [Questions by web address]({SOURCE}/blob/master/docs/api.md): the streets near a point and the narrowest streets of a town by a plain GET request, for apps that do not speak MCP', '',
        '## Pages', '', *(row(name, path, note) for path, name, note in pages), '',
        '## Terms', '',
        row(t('legal.terms'), 'terms', 'what the widths can and cannot tell, and how the data may be used'),
        row(t('legal.privacy'), 'privacy', 'what the site stores'), '',
        '## Optional', '',
        row('Sitemap', 'sitemap.xml', 'every page, in English and Greek'),
        f'- [Code and method]({SOURCE}): how each width was read', ''])

def build(data, page, out):
    texts, who = town_files.texts(data, page), operator(data)
    with open(f'{out}/data/v1/index.json', encoding='utf8') as f: index = json.load(f)
    with open(f'{page}/legal.html', encoding='utf8') as f: template = page_folds.into(f.read())
    for name in OPEN:
        main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(name, texts, words(texts, who, index, l), l)}</main>\n' for l in LANGS)
        fill = {'NAME': name, 'TITLE': texts[f'legal.{name}']['en'], 'DESCRIPTION': texts[f'legal.{name}.lead']['en'], 'SITE': SITE, 'CONTENT': main,
                'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
        with open(f'{out}/{name}.html', 'w', encoding='utf8') as f:
            f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda m: fill[m[1]] if m[1] == 'CONTENT' else html.escape(fill[m[1]]), template))
    os.remove(f'{out}/legal.html')
    with open(f'{out}/llms.txt', 'w', encoding='utf8') as f: f.write(llms(texts, index))
