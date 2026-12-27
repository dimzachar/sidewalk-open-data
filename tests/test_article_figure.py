"""Somebody who comes from an article finds the figure of the article on the page, in the article's language."""
import json, re
from pathlib import Path
import pytest
import town_files
from test_map import ready

ROOT = Path(__file__).parent.parent
TOWNS = town_files.towns(ROOT / 'data')
shown = lambda town, lang: json.loads((ROOT / f'_site/embed/{town}.json').read_text(encoding='utf8'))[lang]

def comes_from(visit, town, lang, locale, query=''):
    """Open the map of an article, and follow its link to the page."""
    page = visit(width=390, height=844, locale=locale, town=''); page.goto(f'{page.site}embed?town={town}&lang={lang}{query}'); page.wait_for_selector('html[data-ready]')
    page.goto(page.evaluate("document.getElementById('open').href")); page.wait_for_url('**#' + town + '**'); return ready(page, False)

@pytest.mark.parametrize('town, lang, locale', [('athens', 'el', 'en-GB'), ('athens', 'en', 'en-GB'), ('heraklion', 'el', 'el-GR'), ('corfu', 'el', 'en-GB'), ('piraeus', 'el', 'en-GB')])
def test_the_page_says_the_figure_of_the_article(visit, town, lang, locale):
    page = comes_from(visit, town, lang, locale); words = shown(town, lang)
    assert page.evaluate('document.documentElement.lang') == lang
    figure = page.locator('#figure'); text = page.inner_text('#ttl') + ' ' + (figure.inner_text() if figure.is_visible() else '')
    assert set(re.findall(r'\d+', words['figure'])) <= set(re.findall(r'\d+', text)) and not page.problems

def test_every_town_has_the_figure_of_its_map_in_articles():
    for town, t in TOWNS.items():
        if 'file' not in t: continue        # Agios Nikolaos and Elounda have it in their headline
        own = json.loads((ROOT / f'_site/about-{town}.json').read_text(encoding='utf8'))['text'].get(f'whole.{town}')
        assert bool(own) == bool(t.get('parts') or t['views'] == ['plan']), town
        for lang in ('en', 'el'):
            if own: assert shown(town, lang)['figure'] in own[lang] and '{' not in own[lang], town

def test_the_line_goes_when_another_town_opens(visit):
    from conftest import choose
    page = ready(visit(town='athens-4'), False); assert '48%' in page.inner_text('#figure')
    page.click('#lang'); assert page.inner_text('#figure') == 'Σε όλο τον δήμο είναι 48%.'
    choose(page, 'lamia'); page.wait_for_function("location.hash === '#lamia'"); ready(page, False); assert page.locator('#figure').is_hidden() and not page.problems

def test_a_street_of_an_article_keeps_its_language(visit):
    page = comes_from(visit, 'athens', 'el', 'en-GB', '&street=ath-7028&at=37.99377,23.73041&part=6')
    page.wait_for_selector('#card h3'); assert '/el#athens-6/' in page.url and 'Δυτικό πεζοδρόμιο' in page.inner_text('#card')

def test_the_page_of_the_districts_says_why_its_share_is_smaller():
    page = (ROOT / '_site/athens-districts.html').read_text(encoding='utf8')
    assert shown('athens', 'en')['figure'] + ' in the whole municipality' in page and shown('athens', 'el')['figure'] + ' σε όλο τον δήμο' in page
