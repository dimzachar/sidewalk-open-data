"""Write the page about what is new on the map, <out_dir>/news.html, and the same as a feed for each language, news-en.xml and news-el.xml.
scripts/build_site.py runs it. Each item is a file of its own, so two pull requests never change the same one:

data/news/<date>-<name>.json
kind     "town" for places that were added, "feature" for something new to do or see
towns    the towns it is about, by the name of their file in data/towns/. The page links to each
page     instead of towns: the page to open, such as "compare", or "." for the map
en, el   one or two short sentences for visitors, with the same figures in both languages
"""
import datetime, email.utils, html, json, os, re, sys
import page_folds, town_files
from page_folds import fold

SITE = 'https://sidewalk-map.q2wz0v.workers.dev'
KINDS = ('feature', 'town')
FIRST = 5      # so many of the newest are open to read. The others wait in folds, by day and kind
MONTHS = {'en': 'January February March April May June July August September October November December'.split(),
          'el': 'Ιανουαρίου Φεβρουαρίου Μαρτίου Απριλίου Μαΐου Ιουνίου Ιουλίου Αυγούστου Σεπτεμβρίου Οκτωβρίου Νοεμβρίου Δεκεμβρίου'.split()}

def load(data):
    """Every item, the newest day first."""
    known, items = set(town_files.files(data)), []
    for n in sorted(os.listdir(f'{data}/news')):
        with open(f'{data}/news/{n}', encoding='utf8') as f: x = json.load(f)
        def stop(why): sys.exit(f'data/news/{n} {why}. The start of scripts/build_news.py says what goes in it.')
        named = re.fullmatch(r'(\d{4}-\d\d-\d\d)-[a-z0-9-]+\.json', n)
        if not named: stop('is not named <date>-<name>.json')
        try: day = datetime.date.fromisoformat(named[1])
        except ValueError: stop('has a date that does not exist')
        if x.get('kind') not in KINDS: stop('has no "kind" that the page knows')
        if not x.get('en') or not x.get('el'): stop('needs a text in both languages')
        if bool(x.get('towns')) == bool(x.get('page')): stop('needs either "towns" or a "page"')
        if gone := set(x.get('towns', ())) - known: stop(f'names a town that is not on the map: {min(gone)}')
        items.append({**x, 'id': n[:-5], 'day': day})
    return sorted(items, key=lambda x: x['day'], reverse=True)

def links(item): return [f'./#{t}' for t in item['towns']] if 'towns' in item else ['./' if item['page'] == '.' else './' + item['page']]

def build(data, page, out):
    items, texts, esc = load(data), town_files.texts(data, page), html.escape
    for x in items:
        if x.get('page', '.') != '.' and not os.path.exists(f"{out}/{x['page']}.html"): sys.exit(f"data/news/{x['id']}.json links to a page that is not there: {x['page']}")
    main = ''
    for lang in ('en', 'el'):
        T = lambda key: texts[key][lang]
        lines = [f'<p><a href="./">{esc(T("open.back"))}</a></p><h1>{esc(T("news.title"))}</h1><p>{esc(T("news.lead"))}</p><p class="s"><a href="news-{lang}.xml">{esc(T("news.feed"))}</a></p>']
        left = FIRST
        for day in dict.fromkeys(x['day'] for x in items):
            lines.append(f'<h2><time datetime="{day}">{day.day} {MONTHS[lang][day.month - 1]} {day.year}</time></h2>')
            for kind in KINDS:
                found = [x for x in items if (x['day'], x['kind']) == (day, kind)]
                if not found: continue
                rows = []
                for x in found:
                    names = [T(f'area.{t}') for t in x['towns']] if 'towns' in x else [T('news.map' if x['page'] == '.' else 'news.page')]
                    rows.append(f'<li data-item="{x["id"]}"><p>{esc(x[lang])}</p><p class="s">' + ' '.join(f'<a href="{a}">{esc(n)}</a>' for a, n in zip(links(x), names)) + '</p></li>')
                first, rest = rows[:left], rows[left:]; left -= len(first)
                if first: lines.append(f'<h3>{esc(T("news." + kind))}</h3><ul>{"".join(first)}</ul>')
                if rest: lines.append(fold(esc(T(f'news.{"more." if first else ""}{kind}')), f'<ul>{"".join(rest)}</ul>', 3, len(rest)))
        main += f'<main lang="{lang}"{"" if lang == "en" else " hidden"}>' + '\n'.join(lines) + '</main>\n'
        feed = ''.join(f'<item><title>{esc(x[lang])}</title><link>{SITE}{links(x)[0][1:]}</link><guid isPermaLink="false">{x["id"]}</guid>'
                       f'<pubDate>{email.utils.format_datetime(datetime.datetime.combine(x["day"], datetime.time(), datetime.timezone.utc))}</pubDate></item>\n' for x in items)
        with open(f'{out}/news-{lang}.xml', 'w', encoding='utf8') as f:
            f.write(f'<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel><title>{esc(T("news.title"))}</title><link>{SITE}/news</link>'
                    f'<description>{esc(T("news.lead"))}</description><language>{lang}</language>\n{feed}</channel></rss>\n')
    with open(f'{page}/news.html', encoding='utf8') as f: template = page_folds.into(f.read())
    fill = {'TITLE': texts['news.title']['en'], 'DESCRIPTION': texts['news.lead']['en'], 'SITE': SITE, 'CONTENT': main, 'FEED_EN': texts['news.title']['en'], 'FEED_EL': texts['news.title']['el'],
            'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
    with open(f'{out}/news.html', 'w', encoding='utf8') as f:
        f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda m: fill[m[1]] if m[1] == 'CONTENT' else esc(fill[m[1]]), template))
