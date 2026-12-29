"""What the municipality's own plan finds about its sidewalks (finding in data/towns/<town>.json), as one line of /worst/<town>, of the town's row on /compare, where /grade/<town> leads, and of the
grade on the map. The report of the town (site/report.js) shows the same words."""
import html

def said(finding, lang, why=True):
    """The finding, which names the plan and its page. why: also why it differs from the share that stands above it. A page without a share leaves that out."""
    return ' '.join([finding[lang]] + ([finding['why'][lang]] if why and 'why' in finding else []))

def line(texts, finding, lang, why=True):
    """The same for a page, with the address of the plan."""
    if not finding: return ''
    return f'<p class="own">{texts["council.own"][lang].replace("{text}", html.escape(said(finding, lang, why)))} <a href="{html.escape(finding["url"])}">{html.escape(texts["finding.plan"][lang])}</a></p>'
