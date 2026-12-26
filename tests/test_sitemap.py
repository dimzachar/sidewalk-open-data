"""What search engines are told: every page that a visitor can read, once, with its other language."""
import re
import xml.etree.ElementTree as ET
from pathlib import Path
import build_sitemap as B, town_files

ROOT = Path(__file__).parent.parent
SITE = ROOT / '_site'
TOWNS = town_files.towns(ROOT / 'data')
S, X = '{http://www.sitemaps.org/schemas/sitemap/0.9}', '{http://www.w3.org/1999/xhtml}'
ROWS = {u.find(f'{S}loc').text: {a.get('hreflang'): a.get('href') for a in u.findall(f'{X}link')} for u in ET.parse(SITE / 'sitemap.xml').getroot()}
file = lambda url: SITE / f"{url.removeprefix(B.SITE + '/') or 'index'}.html"

def test_every_page_is_listed_and_every_address_is_a_page():
    listed = [file(u) for u in ROWS]
    pages = {f for f in SITE.rglob('*.html') if not re.search(r'location\.replace\(|noindex', f.read_text(encoding='utf8'))}      # the others only lead on to the map, or ask to stay out
    assert len(listed) == len(set(listed)) and set(listed) == pages
    assert f'{B.SITE}/404' not in ROWS and {f'{B.SITE}/', f'{B.SITE}/compare', f'{B.SITE}/streets', f'{B.SITE}/streets/el/athens'} <= set(ROWS)

def test_greek_and_english_pages_name_each_other_as_the_pages_themselves_do():
    for url, other in ROWS.items():
        text = file(url).read_text(encoding='utf8')
        assert other == dict(re.findall(r'<link rel="alternate" hreflang="(\w+)" href="([^"]+)">', text)), url
        if '/streets/' in url:
            lang = url.removeprefix(f'{B.SITE}/streets/')[:2]
            assert set(other) == {'en', 'el'} and other[lang] == url and all(ROWS[o] == other for o in other.values()) and f'<html lang="{lang}">' in text

def test_a_page_in_one_language_only_claims_no_other():
    assert B.versions('x/en/a', {'x/en/a'}) == [] == B.versions('compare', {'compare'})
    assert B.versions('x/en/a', {'x/en/a', 'x/el/a'}) == [('en', 'x/en/a'), ('el', 'x/el/a')]

def test_the_live_site_serves_both_files(site):
    robots = site.get('robots.txt').read().decode()
    assert re.search(r'^Sitemap: (.+)$', robots, re.M)[1] == f'{B.SITE}/sitemap.xml' and 'Disallow' not in robots
    answer = site.get('sitemap.xml')
    assert 'xml' in answer.headers['Content-Type'] and answer.read() == (SITE / 'sitemap.xml').read_bytes()
