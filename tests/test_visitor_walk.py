"""What visitors misread when they tried the whole site on 2026-12-27, kept from coming back."""
import re
from pathlib import Path
import pytest
import town_files
from test_map import ready

ROOT = Path(__file__).parent.parent

@pytest.mark.parametrize('town', ['acharnes', 'chalkida', 'kos', 'piraeus', 'athens-1'])
def test_the_key_names_only_colours_that_are_on_the_map(visit, town):
    page = ready(visit(town=town), False)
    for view in page.locator('.views button:not(.tool):visible').all():
        view.click(); page.wait_for_function('b => b.getAttribute("aria-pressed") === "true"', arg=view.element_handle())
        rows = page.locator('#keys .k').all_inner_texts(); assert rows and not [r for r in rows if r.endswith('\n0.0 km')], (town, rows)
    assert not page.problems

def test_corfu_is_never_said_to_have_planned_widths(visit):
    for locale, words in (('en-GB', 'between property lines'), ('el-GR', 'όρια των ιδιοκτησιών')):
        page = ready(visit(locale=locale, town='corfu'), False); said = page.inner_text('#no-fix')
        assert words in said and not re.search('planned|προβλεπ', page.inner_text('aside'), re.I) and not page.problems

def test_the_choice_between_two_routes_is_hidden_when_there_is_one(visit):
    page = ready(visit(town='athens-1'), False)
    assert page.evaluate("""() => { const e = document.createElement('div'); e.className = 'seg two'; e.hidden = true; document.body.append(e); return getComputedStyle(e).display }""") == 'none'

def test_the_counts_of_towns_and_municipalities_stand_together():
    page = (ROOT / '_site/coverage.html').read_text(encoding='utf8'); towns = len(town_files.towns(ROOT / 'data'))
    assert f'are on the map, with {towns} towns.' in page and f'είναι στον χάρτη, με {towns} πόλεις.' in page
