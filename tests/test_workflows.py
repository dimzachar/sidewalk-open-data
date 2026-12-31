"""Hold the workflows to what keeps the site safe when somebody else opens a pull request. Their code runs on GitHub's machines, so it must find no key there and be able to change nothing."""
import re
from pathlib import Path
import pytest

FILES = sorted((Path(__file__).parent.parent / '.github/workflows').glob('*.y*ml'))
MASTER = "github.ref == 'refs/heads/master'"

def split(text):
    """The part above the jobs, and the text of each job, without comments."""
    text = re.sub(r'(^|\s)#.*', r'\1', text); head, jobs = re.split(r'^jobs:\s*$', text, flags=re.M)
    parts = re.split(r'^  ([\w-]+):\s*$', jobs, flags=re.M)
    return head, dict(zip(parts[1::2], parts[2::2]))

@pytest.fixture(params=FILES, ids=lambda f: f.name)
def flow(request): return split(request.param.read_text(encoding='utf8'))

def test_no_workflow_gives_a_strangers_change_the_rights_of_the_repository(flow):
    # both run with the secrets, also for a pull request from a copy of the repository
    assert not re.search(r'pull_request_target|workflow_run\b', flow[0])

def test_the_token_can_only_read(flow):
    head, jobs = flow
    assert re.search(r'^permissions:\n  contents: read$', head, re.M)
    for text in (head, *jobs.values()): assert not re.search(r':\s*write\b|write-all', text)

def test_a_secret_is_only_in_a_job_that_runs_on_master(flow):
    head, jobs = flow
    assert 'secrets' not in head
    for name, text in jobs.items():
        if re.search(r'\bsecrets\b', text):
            condition = re.search(r'^    if: (.*)$', text, re.M)
            assert condition and MASTER in condition[1] and '||' not in condition[1].split(MASTER)[1], name

def test_no_command_is_put_together_from_what_a_stranger_wrote(flow):
    # a title or the name of a branch inside ${{ }} becomes part of the command
    for text in flow[1].values(): assert not re.search(r'\$\{\{[^}]*(github\.event\.(pull_request|issue|comment|review|head_commit)|github\.head_ref)', text)

def test_the_actions_are_githubs_own(flow):
    for text in flow[1].values(): assert all(a.startswith('actions/') for a in re.findall(r'uses:\s*(\S+)', text))

def test_these_tests_see_the_jobs_with_secrets():
    found = {(f.name, name) for f in FILES for name, text in split(f.read_text(encoding='utf8'))[1].items() if 'secrets.' in text}
    assert {('publish.yml', 'publish'), ('nightly.yml', 'signals')} <= found
