"""How a text writes its numbers, one way everywhere. Greek has a point for thousands and a comma for decimals: 1.187 and 1.575,0. site/number.js is the same for the scripts of the pages, and tests/test_figures.py holds the two
against each other and looks through every text. Never use it for what programs read: the open data, addresses and coordinates keep 1575.0."""
import re

PLAIN = re.compile(r'(year|page)s?|y|due|approved')      # what these names of a text's gaps hold is no amount: a year (also the one of an approval, or in which a time was up) or a page has no point

def figure(v, lang, d=None):
    """A number, or its digits as a text with a decimal point. d: how many decimals."""
    s = v if isinstance(v, str) else f'{v:.{d}f}' if d is not None else str(v) if isinstance(v, int) else f'{v:g}' if abs(v) < 1e5 else str(v)
    if lang != 'el': return s
    whole, _, rest = s.partition('.')
    return re.sub(r'(?<=\d)(?=(\d{3})+$)', '.', whole) + (f',{rest}' if rest else '')

def put(text, lang, v):
    """A text with its {gaps} filled. A number, or a text of nothing but digits, is written as above."""
    def one(k):
        x = v[k]; amount = isinstance(x, (int, float)) or isinstance(x, str) and re.fullmatch(r'\d{4,}', x)
        return figure(x, lang) if amount and not PLAIN.fullmatch(k) else str(x)
    return re.sub(r'\{(\w+)\}', lambda m: one(m[1]), text)
