"""Write the page that compares the seven districts of Athens, <out_dir>/athens-districts.html, in the layout of the page that compares towns.

The share is of street length: both sides under 1 m or without a sidewalk, out of the streets where the survey describes both sides.
The survey's class of 1.0-2.0 m cannot be split, so nothing is said at 1.5 m. Pedestrian streets and steps are left out.
"""
import html, json, re
import build_compare, page_folds, town_files
from page_folds import fold, folds

NARROW = ('none', '<1.0')

def measure(rows):
    """Metres of street: all, read on both sides, narrow on both; and with a poor side, narrow_poor (that side under 1 m) and wide_poor (both over 2 m)."""
    m = dict.fromkeys(('all', 'read', 'narrow', 'narrow_poor', 'wide_poor'), 0)
    for p in rows:
        if p['survey_pedestrian_street'] or p['survey_steps']: continue
        n = p['length_m']; sides = [(p[f'survey_sidewalk_{d}_class_m'], p[f'survey_sidewalk_{d}_condition']) for d in ('left', 'right')]
        widths = [w for w, _ in sides]
        m['all'] += n
        if all(widths): m['read'] += n
        if all(w in NARROW for w in widths): m['narrow'] += n
        if ('<1.0', 'poor') in sides: m['narrow_poor'] += n
        if widths == ['>2.0', '>2.0'] and 'poor' in [c for _, c in sides]: m['wide_poor'] += n
    return m

def by_side(rows):
    """The share as the map counts it, in percent: each side by itself, out of the sides that were read."""
    sides = [(p['length_m'], w) for p in rows if not (p['survey_pedestrian_street'] or p['survey_steps']) for w in (p['survey_sidewalk_left_class_m'], p['survey_sidewalk_right_class_m']) if w]
    return 100 * sum(n for n, w in sides if w in NARROW) / sum(n for n, _ in sides)

def share(m): return 100 * m['narrow'] / m['read']

def load(data):
    with open(f'{data}/athens.geojson', encoding='utf8') as f: return [x['properties'] for x in json.load(f)['features']]

def build(data, page, out):
    texts, rows = town_files.texts(data, page), load(data); districts = {d: measure(p for p in rows if p['district'] == d) for d in sorted({p['district'] for p in rows})}
    source = town_files.published(data)['sources']['athens']
    main = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{content(texts, districts, round(by_side(rows)), source, l)}</main>\n' for l in ('en', 'el'))
    with open(f'{page}/compare.html', encoding='utf8') as f: template = page_folds.into(f.read()).replace('__SITE__/compare', '__SITE__/athens-districts')
    fill = {'TITLE': texts['districts.heading']['en'], 'DESCRIPTION': texts['districts.lead']['en'], 'SITE': build_compare.SITE, 'CONTENT': main,
            'OTHER_EN': texts['language.other']['en'], 'OTHER_EL': texts['language.other']['el']}
    with open(f'{out}/athens-districts.html', 'w', encoding='utf8') as f:
        f.write(re.sub(r'__([A-Z]+(?:_E[NL])?)__', lambda x: fill[x[1]] if x[1] == 'CONTENT' else html.escape(fill[x[1]]), template))

def content(texts, districts, sides, source, lang):
    esc = html.escape
    def T(key, **v): return esc(re.sub(r'\{(\w+)\}', lambda m: str(v[m[1]]), texts[f'districts.{key}'][lang]))
    km = lambda m: f'{m / 1000:.1f}'.replace('.', ',' if lang == 'el' else '.')
    whole = {k: sum(m[k] for m in districts.values()) for k in next(iter(districts.values()))}
    order = sorted(districts, key=lambda d: -share(districts[d]))
    out = [f'<p><a href="./#athens">{esc(texts["open.back"][lang])}</a></p><h1>{T("heading")}</h1><p>{T("lead")}</p>',
           f'<p>{T("total", share=round(share(whole)), narrow=km(whole["narrow"]), read=km(whole["read"]))}</p>',
           f'<p class="s key"><span><i class="under"></i>{T("key")}</span></p><ol>']
    for d, place in zip(order, build_compare.places([share(districts[d]) for d in order])):
        m = districts[d]; n = round(share(m)); areas = texts[f'part.athens.{d}'][lang].split(': ', 1)[1]
        out.append(f'<li data-district="{d}"><details class="fold"><summary><span class="place">{place}</span><h2>{T("name", n=d)}</h2><b>{n}%</b><span class="bar" aria-hidden="true"><i class="under" style="width:{n}%"></i></span><span class="s">{esc(areas)}</span></summary><div>'
                   f'<p>{T("read", narrow=km(m["narrow"]), read=km(m["read"]), all=km(m["all"]), unknown=round(100 - 100 * m["read"] / m["all"]))}</p>'
                   f'<p class="s">{T("broken", narrow=km(m["narrow_poor"]), wide=km(m["wide_poor"]))}</p><p><a href="./#athens-{d}">{T("map")}</a></p></div></details></li>')
    out.append('</ol>' + folds(fold(T('notes'), '<ul>' + ''.join(f'<li>{T("note." + k, n=build_compare.MARGIN, sides=sides)}</li>' for k in ('share', 'sides', 'limit', 'clear', 'margin', 'date')) + '</ul>')))
    out.append(f'<p class="s">{T("source")} <a href="{esc(source["url"])}">{esc(source["title" if lang == "en" else "title_el"])}</a></p><p><a href="compare">{T("towns")}</a></p>')
    return '\n'.join(out)
