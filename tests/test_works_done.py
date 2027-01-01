"""The finished works that the question to the municipal council names: only those of data/rebuilt/, each with its month and source, and never one of the streets that the same question complains about."""
import json, re
from pathlib import Path
import pytest
import town_files
from test_map import ready
from test_report import report

ROOT = Path(__file__).parent.parent
TEXT = town_files.texts(ROOT / 'data', ROOT / 'site')
WORKS = {p.stem: json.loads(p.read_text(encoding='utf8'))['works'] for p in sorted((ROOT / 'data/rebuilt').glob('*.json'))}
SAID = {'el': 'Έργα σε πεζοδρόμια που ολοκληρώθηκαν: ', 'en': 'Finished works on sidewalks: '}
question = lambda name: json.loads((ROOT / f'_site/{name}-question.json').read_text(encoding='utf8'))

@pytest.mark.parametrize('town', WORKS)
def test_every_finished_work_stands_there_with_its_month_and_source_and_no_other(town):
    for lang, text in question(town).items():
        (line,) = [x for x in '\n'.join(text).split('\n') if SAID[lang] in x]; assert re.match(r'\d\. ', line)
        told = {}
        for names, month, year, source in re.findall(r'(?:[·;] )?([^·;(]+?), (?:ως τον|by) (\S+) (\d{4}) \(([^)]*)\)(?=[·;] |\. )', line.split(': ', 1)[1]): told[f'{month} {year}', source] = len(names.split(', '))
        # the three newest by name; those of one month and source stay together, so a month that does not fit is left out whole, and the newest month is always there
        groups = [[w for w in WORKS[town] if (w['done'], w['source']['en']) == k] for k in sorted({(w['done'], w['source']['en']) for w in WORKS[town]}, reverse=True)]
        while len(groups) > 1 and sum(map(len, groups)) > 3: groups.pop()
        here = [w for g in groups for w in g]; want = {}
        for w in here: key = f"{TEXT['rebuilt.month.' + w['done'][5:]][lang]} {w['done'][:4]}", w['source'][lang]; want[key] = want.get(key, 0) + 1
        assert told == want and all(w['url'] in text[-2] and w.get('named', w)['url'] in text[-2] for w in here)
        rest = re.search(r'(?:άλλα )?(\d+) (?:πιο πριν|more before)\. ', line); assert int(rest[1] if rest else 0) == len(WORKS[town]) - len(here)
        if lang == 'el': assert all(w['street'] in line for w in here)
        listed = [x for x in '\n'.join(text).split('\n') if re.match(r'\d\. .*: [\d.]+ (?:μ\.|m\b)', x)]; assert ('πιο πάνω;' in line or 'those above?' in line) == bool(listed)
        if lang == 'el': assert not {w['street'] for w in WORKS[town]} & {re.match(r'\d\. (.*?): ', x)[1] for x in listed}

def test_a_town_without_finished_works_says_nothing_of_them():
    for p in (ROOT / '_site').glob('*-question.json'):
        if (town := p.name.removesuffix('-question.json')) not in WORKS: assert not any(s in p.read_text(encoding='utf8') for s in SAID.values()), town

@pytest.mark.parametrize('locale', ['el-GR', 'en-GB'])
@pytest.mark.parametrize('town', WORKS)
def test_the_report_with_them_stays_on_four_pages(visit, town, locale):
    page = ready(visit(town=f'{town}-1' if town == 'athens' else town, locale=locale)); sheets = report(page, *(['#sum-all'] if town == 'athens' else [])); assert len(sheets) <= 4 and not page.problems
    assert SAID[locale[:2]].split(' ')[0] in ' '.join(p.get_text() for p in sheets)
