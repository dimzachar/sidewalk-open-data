"""GitHub shares the test files between machines, and none may be left out."""
from pathlib import Path
import pytest
from conftest import shares

HERE = Path(__file__).parent

@pytest.mark.parametrize('parts', [1, 2, 6, 7])
def test_every_file_is_on_one_machine(parts):
    given = [f for s in shares(parts) for f in s]; assert sorted(given) == sorted(f.name for f in HERE.rglob('test_*.py')) and all(shares(parts))

def test_the_workflow_starts_every_part():
    flow = (HERE.parent / '.github/workflows/publish.yml').read_text(encoding='utf8'); parts = len(shares(6))
    assert f"part: [{', '.join(str(n + 1) for n in range(parts))}]" in flow and 'SHARD: ${{ matrix.part }}/' + str(parts) in flow
