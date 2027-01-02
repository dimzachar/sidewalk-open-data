"""The MCP server and /api/v1/ are open to everybody, so they must not be able to reach what visitors of the map send. Its answers are tested in tests/worker/mcp.test.ts and api.test.ts."""
import json, re
from pathlib import Path

WORKER = Path(__file__).parent.parent / 'worker'

def test_it_reads_only_the_published_files():
    seen, todo, bindings = set(), ['mcp.ts', 'api.ts'], set()
    while todo:
        name = todo.pop()
        if name in seen: continue
        seen.add(name); code = (WORKER / name).read_text(encoding='utf8')
        todo += re.findall(r'from "\./([\w-]+\.ts)"', code)
        bindings |= set(re.findall(r'\benv\b(?!\s*})(.\w*)', re.sub(r'import .*', '', code)))
    assert seen == {'mcp.ts', 'api.ts', 'bad-streets.ts', 'places.ts', 'streets.ts', 'nearest.ts', 'open-data.ts', 'geometry.ts', 'limits.ts'}
    assert bindings == {'.ASSETS', '.ASKS'}       # neither of the databases, and env is never handed on whole

def test_the_guide_names_every_town_for_non_commercial_use_and_the_sidewalks_of_a_repeated_word():
    root = WORKER.parent; guide = (root / 'docs/mcp.md').read_text(encoding='utf8'); towns = {f.stem: json.loads(f.read_text(encoding='utf8')) for f in (root / 'data/towns').glob('*.json')}
    closed = sorted(t['text'][f'area.{k}']['en'].split(' (')[0] for k, t in towns.items() if 'open_data' in t and t['open_data']['town']['commercial_use'] == 'no')
    listed = re.search(r'they differ\. (.+?) are for non-commercial use only', guide)[1]; assert re.split(r', | and ', listed) == closed
    orestiada = towns['orestiada']; assert f"{orestiada['map']['found']['sidewalks']} sidewalks" in guide and f"{orestiada['map']['found']['sidewalks']} sidewalks" in orestiada['open_data']['sources']['orestiada-marks']['method']['en']
