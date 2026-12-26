"""Try scripts/signals.sh with a stand-in for Cloudflare's command. GitHub's logs are public, so no report may show in them."""
import gzip, json, os, subprocess
from pathlib import Path
import pytest

SCRIPT = Path(__file__).parent.parent / 'scripts/signals.sh'
SECRET = 'a visitor wrote this'
FAKE = '''#!/bin/bash
shift 2; printf '%s\\n' "$*" >> calls
case "$*" in
  "d1 list"*) echo '[{"name":"sidewalk-reports","uuid":"the-id"}]' ;;
  "d1 query"*) cat answer.json ;;
esac
'''

@pytest.fixture
def signals(tmp_path):
    tools = tmp_path / 'bin'; tools.mkdir()
    (tools / 'npx').write_text(FAKE); (tools / 'npx').chmod(0o755)
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=test', '-keyout', 'key', '-out', 'crt'], cwd=tmp_path, check=True, capture_output=True)
    def go(*args, answer):
        (tmp_path / 'answer.json').write_text(answer)
        r = subprocess.run([SCRIPT, *args], cwd=tmp_path, capture_output=True, text=True,
                           env={**os.environ, 'PATH': f'{tools}:{os.environ["PATH"]}', 'SIGNALS_CERT': str(tmp_path / 'crt')})
        return r.returncode, r.stdout, r.stdout + r.stderr
    go.dir = tmp_path
    return go

def test_reports_are_printed_only_encrypted(signals):
    rows = json.dumps([{'results': [{'id': 1, 'note': SECRET}]}])
    code, out, log = signals('read', answer=rows)
    assert code == 0 and SECRET not in log and out.startswith('-----BEGIN CMS-----')
    opened = subprocess.run(['openssl', 'cms', '-decrypt', '-binary', '-inform', 'PEM', '-inkey', 'key'], cwd=signals.dir, input=out.encode(), capture_output=True, check=True)
    assert json.loads(gzip.decompress(opened.stdout)) == json.loads(rows)

def test_an_unexpected_answer_is_not_printed(signals):
    code, _, log = signals('read', answer=SECRET)
    assert code == 1 and SECRET not in log

def test_a_report_is_answered(signals):
    code, _, log = signals('answer', '7', 'fixed', "It's 'measured' again", answer='[{"results":[{"row":"answered"}]}]')
    body = json.loads((signals.dir / 'calls').read_text().splitlines()[-1].split('--body ')[1])
    assert code == 0 and body['params'] == ['fixed', "It's 'measured' again", '7'], log

@pytest.mark.parametrize('args', [('7; DROP', 'fixed', 'why'), ('7', 'new', 'why'), ('7', 'fixed', '')])
def test_a_wrong_answer_is_refused(signals, args):
    code, _, _ = signals('answer', *args, answer='[]')
    assert code == 1 and 'd1 query' not in (signals.dir / 'calls').read_text()

def test_the_key_is_not_in_the_repository():
    files = subprocess.run(['git', 'grep', '-lE', 'BEGIN ([A-Z]+ )?PRIVATE' + ' KEY'], cwd=SCRIPT.parent, capture_output=True, text=True).stdout
    assert not files
