"""A visitor who is no councillor passes the question for the council on: a message with the link to the Greek report, through their own apps or copied."""
import json
from pathlib import Path
import pytest
import town_files
from test_map import english, ready

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
question = lambda name: '\n\n'.join(json.loads((ROOT / f'_site/{name}-question.json').read_text(encoding='utf8'))['el'])

def fold(visit, town, locale, share=True):
    page = visit(390, 844, town=town, locale=locale); page.add_init_script('navigator.share = async x => { self.shared = x.text; };' if share else 'delete Navigator.prototype.share;')
    page.reload(); ready(page); page.click('#sum > summary'); page.locator('#sum-ask > textarea').wait_for(); return page

@pytest.mark.parametrize('locale', ['en-GB', 'el-GR'])
@pytest.mark.parametrize('town, part', [('rafina', ''), ('athens', '2'), ('volos', '')])
def test_the_message_leads_a_councillor_to_the_same_text_in_greek(visit, town, part, locale):
    lang = locale[:2]; name = f'{town}-{part}' if part else town; page = fold(visit, name, locale); sent = []; page.on('request', lambda r: r.method == 'POST' and sent.append(r.url))
    page.click('.pass-on'); page.wait_for_function('self.shared'); said, link = page.evaluate('self.shared').split('\n')
    place = TEXT[f'area.{town}'][lang] + (f", {TEXT[f'part.{town}.{part}'][lang]}" if part else ''); assert said == TEXT['question.part.message' if part else 'question.message'][lang].replace('{place}', place)
    assert link == f'{page.site}{town}?report{f"&part={part}" if part else ""}&lang=el' and not sent
    page.add_style_tag(content='body{font-family:monospace!important}'); assert page.evaluate('document.documentElement.scrollWidth') <= 390
    page.goto('about:blank'); page.goto(link); page.wait_for_function('t => document.querySelector("#sum-ask textarea")?.value === t', arg=question(name)); assert page.evaluate('document.documentElement.lang') == 'el' and not page.problems

def test_it_is_copied_where_the_browser_cannot_send(visit):
    page = fold(visit, 'rafina', 'el-GR', share=False); page.context.grant_permissions(['clipboard-read', 'clipboard-write']); page.click('.pass-on'); line = page.locator('#sum-ask [role=status]')
    page.wait_for_function('t => document.querySelector("#sum-ask [role=status]").textContent === t', arg=TEXT['question.message_copied']['el']); assert page.evaluate('navigator.clipboard.readText()').endswith('rafina?report&lang=el')
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw Error('no'); }; }"); page.click('.pass-on'); line.locator('input').wait_for(); assert line.locator('input').input_value().endswith('rafina?report&lang=el')
    assert english(page) <= {'CC', 'BY', 'VMC'} and not page.problems
