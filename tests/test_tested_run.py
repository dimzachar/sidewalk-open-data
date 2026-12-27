"""Try scripts/tested_run.sh with a stand-in for GitHub: a merge skips the second test run only when the same files passed before it."""
import json, os, subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
TREE = 'c' * 40
RUN = {'id': 7, 'path': '.github/workflows/publish.yml', 'event': 'pull_request', 'head_repository': {'full_name': 'dim/map'}, 'repository': {'full_name': 'dim/map'}}
FAKE = '''#!/bin/bash
# gh api <path> --jq <filter>
file=$(echo "$2" | tr '/?&=' '____'); [ -f "$file" ] || exit 1; jq -r "$4" "$file"
'''

@pytest.fixture
def ask(tmp_path):
    def go(runs=(RUN,), jobs=('success',), expired=False, artifacts=True):
        put = lambda path, x: (tmp_path / ''.join('_' if c in '/?&=' else c for c in f'repos/dim/map/actions/{path}')).write_text(json.dumps(x))
        if artifacts: put(f'artifacts?name=build-{TREE}&per_page=20', {'artifacts': [{'expired': expired, 'workflow_run': {'id': r['id']}} for r in runs]})
        for r in runs:
            put(f"runs/{r['id']}", r); put(f"runs/{r['id']}/jobs?per_page=100", {'jobs': [{'name': 'test 1/6', 'conclusion': 'success'}, *({'name': 'test', 'conclusion': c} for c in jobs)]})
        gh = tmp_path / 'gh'; gh.write_text(FAKE); gh.chmod(0o755)
        return subprocess.run([ROOT / 'scripts/tested_run.sh', TREE], cwd=tmp_path, capture_output=True, text=True, check=True, env={**os.environ, 'PATH': f"{tmp_path}:{os.environ['PATH']}", 'GITHUB_REPOSITORY': 'dim/map'}).stdout
    return go

def test_the_same_files_that_passed_are_not_tested_again(ask): assert ask() == 'run=7\n'

@pytest.mark.parametrize('case', [{'runs': ()}, {'artifacts': False}, {'expired': True}, {'jobs': ('failure',)}, {'jobs': (None,)}, {'jobs': ()}, {'jobs': ('success', 'failure')},
                                  {'runs': [{**RUN, 'event': 'push'}]}, {'runs': [{**RUN, 'path': '.github/workflows/other.yml'}]}, {'runs': [{**RUN, 'head_repository': {'full_name': 'somebody/map'}}]}, {'runs': [{**RUN, 'head_repository': None}]}])
def test_in_any_other_case_everything_is_tested(ask, case): assert ask(**case) == 'run=\n'

def test_a_later_run_counts_when_the_first_is_of_a_copy(ask): assert ask(runs=[{**RUN, 'id': 6, 'head_repository': {'full_name': 'somebody/map'}}, RUN]) == 'run=7\n'
