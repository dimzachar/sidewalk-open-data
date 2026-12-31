"""The fold-outs of the pages beside the map (/stops, /schools, /school, /health, /hospital, /stop, /homes, /duel, /compare, /space, /coverage, /athens-districts, /data, /news, /terms, /privacy, /worst and /streets), so that all of them look and work alike.

A page opens with its answer. What explains it, such as the method and the sources, waits in a fold, and nothing is left out:
- a link to a place inside a fold, as /space#larissa, opens it;
- on paper every fold is open, and a text field stands there with all its lines, because a browser prints only those in its window.
A page asks for them with into(template) before it fills the template in.
tabs() joins the pages that are easily taken for each other: a visitor chooses among them there, not on the map.
"""
import html

TABS = (('schools', 'health', 'stops'), ('homes', 'duel'), ('compare', 'space'))      # pages about nearly the same thing. The map page links only the first of each

STYLE = '''/* scripts/page_folds.py */
.written{display:none}@media print{textarea:has(+.written){display:none}.written{display:block;border:1px solid;padding:10px;white-space:pre-wrap;overflow-wrap:anywhere}}
.tabs{container-type:inline-size;margin:6px 0 20px;border-bottom:2px solid var(--ink)}.tabs>div{display:flex}@container(width<17em){.tabs>div{flex-wrap:wrap}}.tabs a{flex:1 1 auto;display:flex;align-items:center;justify-content:center;min-height:46px;padding:4px 8px;text-align:center;text-decoration:none;line-height:1.2;font-weight:600;border-radius:4px 4px 0 0}.tabs a:hover{text-decoration:underline}.tabs [aria-current]{background:var(--ink);color:var(--land)}
@media print{.tabs{display:none}}@media(forced-colors:active){.tabs [aria-current]{forced-color-adjust:none;background:Highlight;color:HighlightText}}
.fold{border-top:1px solid var(--line)}.fold>summary{display:flex;align-items:center;gap:0 12px;min-height:54px;padding:8px 0;cursor:pointer;list-style:none}.fold>summary::-webkit-details-marker{display:none}
.fold>summary::after{content:"";flex:none;width:8px;height:8px;margin:0 4px 4px 0;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg)}.fold[open]>summary::after{transform:rotate(225deg);margin:4px 4px 0 0}
.fold>summary>:is(h2,h3){flex:1;margin:0;font-size:18px;line-height:1.3;font-weight:600}.fold>summary>b{font-size:18px;font-variant-numeric:tabular-nums}.fold>summary:hover>:is(h2,h3){text-decoration:underline}.fold>div{padding:4px 0 24px}
.folds{margin-top:28px;border-bottom:1px solid var(--line)}
@media print{details::details-content{content-visibility:visible;block-size:auto;opacity:1}.fold>summary::after{display:none}.fold>summary{break-after:avoid}}
'''

SCRIPT = '''<script>
// scripts/page_folds.py: a link to a place inside a fold opens it, and paper gets every fold open and every text field whole
const unfold=()=>{const id=decodeURIComponent(location.hash.slice(1)),e=id&&(document.getElementById(id)||document.getElementById(`${id}-${document.documentElement.lang}`));if(!e)return;for(let d=e.closest('details')||e.querySelector('details');d;d=d.parentElement.closest('details'))d.open=true;e.scrollIntoView()};
addEventListener('hashchange',unfold);unfold();
let shut=[];addEventListener('beforeprint',()=>{shut=[...document.querySelectorAll('details:not([open])')];for(const d of shut)d.open=true;
for(const t of document.querySelectorAll('textarea')){const p=document.createElement('div');p.className='written';p.lang=t.lang;p.textContent=t.value;t.after(p)}});addEventListener('afterprint',()=>{for(const d of shut)d.open=false;for(const p of document.querySelectorAll('.written'))p.remove()});
</script>'''

def into(template):
    """The template of a page with what its folds need."""
    return template.replace('</style>', STYLE + '</style>', 1).replace('</body>', SCRIPT + '</body>', 1)

def tabs(page, texts, lang):
    """The links between the pages of one group, above the title of each. With large text or an enlarged page they stand below each other (17em in STYLE), and on every phone with the usual text beside each other."""
    group = next(g for g in TABS if page in g); T = lambda key: html.escape(texts[f'tabs.{key}'][lang])
    return f'<nav class="tabs" aria-label="{T(group[0] + ".group")}"><div>' + ''.join(f'<a href="{p}"{" aria-current=\"page\"" if p == page else ""}>{T(p)}</a>' for p in group) + '</div></nav>'

def fold(title, body, level=2, figure='', of=''):
    """One fold. title, body and figure are HTML, of holds attributes for it, such as an id."""
    return f'{open_fold(title, level, figure, of)}{body}</div></details>'

def open_fold(title, level=2, figure='', of=''):
    """The start of a fold, for a page that writes its body piece by piece and ends it with </div></details>."""
    return f'<details class="fold"{of and " " + of}><summary><h{level}>{title}</h{level}>{f"<b>{figure}</b>" if figure != "" else ""}</summary><div>'

def folds(*parts):
    """Folds one below the other. Those that are empty are left out."""
    return '<div class="folds">' + '\n'.join(p for p in parts if p) + '</div>'
