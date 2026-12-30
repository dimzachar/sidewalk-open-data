"""Greek names in Latin letters, as ELOT 743 writes them: the same rules as site/latin.js, for pictures and addresses that the build makes.
tests/test_share_area.py holds the two against each other."""
import html, re, unicodedata

ONE = dict(zip('αβγδεζηικλμνξοπρσςτυφω', 'avgdeziiklmnxoprsstyfo'), θ='th', χ='ch', ψ='ps')
VOWEL = {'α': 'a', 'ε': 'e', 'η': 'i'}

def _spell(word):
    s = unicodedata.normalize('NFC', word).lower()
    s = re.sub('ο[υύ]', 'ou', s)
    s = re.sub('([αεη])[υύ](.?)', lambda m: VOWEL[m[1]] + ('f' if not m[2] or m[2] in 'θκξπσςτφχψ' else 'v') + m[2], s)
    s = re.sub('^μπ|μπ$', 'b', re.sub('γ(?=[γξχ])', 'n', s))
    s = unicodedata.normalize('NFC', re.sub('[\u0300-\u036f]', '', unicodedata.normalize('NFD', s)))
    return re.sub('[α-ως]', lambda m: ONE[m[0]], s)

def latin(name):
    capitals = name == name.upper() and re.search(r'[^\W\d_]{4}', name)
    def write(m):
        word = m[0]; before = name[m.start() - 1:m.start()]
        if not re.search('[\u0370-\u03ff\u1f00-\u1fff]', word): return word
        s = _spell(word)
        if before.isdigit() and len(word) > 1: return s
        if len(word) > 1 and word == word.upper() and not capitals: return s.upper()
        return s[0].upper() + s[1:] if word[0] != word[0].lower() else s
    return re.sub('(?:[^\\W\\d_]|[\u0300-\u036f])+', write, name).replace('΄', "'")

def greek(name, lang):
    """What an element of an English page needs in its tag to have its name read out in Greek by a screen reader, or nothing."""
    return ' lang="el"' if lang != 'el' and re.search('[Ͱ-Ͽἀ-῿]', name) else ''
def voiced(name, lang):
    """A name as HTML, marked the same way where it has no element of its own."""
    return f'<span{greek(name, lang)}>{html.escape(name)}</span>' if greek(name, lang) else html.escape(name)

def spelled(name, lang):
    """A name as HTML for a list: in Latin letters on an English page, with the Greek one as its title, as on the map (spell in site/index.html)."""
    other = name if lang == 'el' else latin(name)
    return html.escape(name) if other == name else f'<span title="{html.escape(name)}">{html.escape(other)}</span>'

def slug(name):
    """The name as a part of an address: Πλατεία Αμερικής is plateia-amerikis."""
    return re.sub('[^a-z0-9]+', '-', latin(name).lower()).strip('-')
