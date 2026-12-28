"""The MCP server is open to everybody, so it must not be able to reach what visitors of the map send. Its answers are tested in tests/worker/mcp.test.ts."""
import re
from pathlib import Path

WORKER = Path(__file__).parent.parent / 'worker'

def test_it_reads_only_the_published_files():
    seen, todo, bindings = set(), ['mcp.ts'], set()
    while todo:
        name = todo.pop()
        if name in seen: continue
        seen.add(name); code = (WORKER / name).read_text(encoding='utf8')
        todo += re.findall(r'from "\./([\w-]+\.ts)"', code)
        bindings |= set(re.findall(r'\benv\b(?!\s*})(.\w*)', re.sub(r'import .*', '', code)))
    assert seen == {'mcp.ts', 'bad-streets.ts', 'open-data.ts', 'geometry.ts', 'limits.ts'}
    assert bindings == {'.ASSETS', '.ASKS'}       # neither of the databases, and env is never handed on whole
