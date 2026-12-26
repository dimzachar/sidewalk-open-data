"""Write the page for an address that does not exist, <out_dir>/404.html, in both languages. scripts/build_site.py runs it.
Cloudflare shows it by itself, because cloudflare.config.ts says so, and that does not start the Worker."""
import html, re
import town_files

def build(data, page, out):
    texts, esc, main = town_files.texts(data, page), html.escape, ''
    for lang in ('en', 'el'):
        T = lambda k: esc(texts[k][lang])
        main += (f'<main lang="{lang}"{"" if lang == "en" else " hidden"}><h1>{T("notfound.title")}</h1><p>{T("notfound.lead")}</p>'
                 f'<p><a class="bt" href="/">{T("notfound.map")}</a></p><p><a href="/coverage">{T("coverage.link")}</a></p></main>\n')
    with open(f'{page}/404.html', encoding='utf8') as f: template = f.read()
    fill = {'TITLE': esc(texts['notfound.title']['en']), 'CONTENT': main, 'OTHER_EN': esc(texts['language.other']['en']), 'OTHER_EL': esc(texts['language.other']['el'])}
    with open(f'{out}/404.html', 'w', encoding='utf8') as f: f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda m: fill[m[1]], template))
