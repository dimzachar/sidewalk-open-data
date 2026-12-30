"""Try scripts/deploy.sh with stand-ins for Cloudflare's command and for the live site."""
import http.server, json, os, shutil, subprocess, threading, time
from pathlib import Path
import pytest

ROOT = Path(__file__).parent.parent
SHA, OLD = 'a' * 40, '11111111-2222-3333-4444-555555555555'
CONFIG = '.cloudflare/output/v1/workers/default/worker.config.json'
FAKE = '''#!/bin/bash
shift 2; echo "$*" >> calls
case "$*" in
  "d1 list"*) cat databases.json ;;
  "d1 create"*) echo "[{\\"name\\":\\"$4\\",\\"uuid\\":\\"id-$4\\"}]" > databases.json ;;
  "d1 query"*) [ ! -f reported ] || echo '[{"results":[{"row":"found"}]}]' ;;
  "workers deployments list"*) cat deployments.json ;;
  "deploy"*) [ ! -f refuse ] || exit 1; [ ! -f partly ] || { echo '[{"versions":[{"version_id":"new","percentage":100}]}]' > deployments.json; exit 1; }; echo "Deployed https://sidewalk-map.example.workers.dev" ;;
esac
'''

@pytest.fixture
def deploy(tmp_path):
    live = {}
    (tmp_path / 'data').mkdir(); (tmp_path / 'data/site.json').write_text('{"address": "https://sidewalk-map.example.workers.dev", "before": []}')
    class Live(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            self.send_response(200); self.end_headers()
            added = '<script src="/cdn-cgi/beacon.js">' if (tmp_path / 'added').exists() and self.headers['Host'].startswith('map.example') else ''
            body = {'/privacy': 'We count nobody' + added, '/api/health': json.dumps(live), '/': '<script src="vendor/leaflet/leaflet.js">\n' + 'text\n' * 15000, '/segments.json': json.dumps({'n': 2460, 'cols': {'id': ['x-0000'] * 2460}})}[self.path].encode()
            for i in range(0, len(body), 16384):        # in pieces, as over a real connection
                self.wfile.write(body[i:i + 16384]); self.wfile.flush(); time.sleep(.02)
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if self.path == '/mcp':
                self.send_response(200); self.end_headers()
                text = 'Something went wrong' if (tmp_path / 'speechless').exists() else json.dumps({'stretches': [{'id': 'ath-0'}]}, separators=(',', ':'))
                return self.wfile.write(json.dumps({'result': {'content': [{'type': 'text', 'text': text}]}}).encode())
            ok = self.path == '/api/report' and body['segment'] == 'x-0000' and SHA in body['note'] and not (tmp_path / 'full').exists()
            if ok: (tmp_path / 'reported').touch()
            busy = (tmp_path / 'busy').read_text() if (tmp_path / 'busy').exists() else ''
            self.send_response(429 if busy else 201 if ok else 500); self.end_headers()
            if busy: self.wfile.write(json.dumps({'code': busy, 'error': 'Too many'}, separators=(',', ':')).encode())
    server = http.server.HTTPServer(('127.0.0.1', 0), Live); threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp_path / CONFIG).parent.mkdir(parents=True)
    (tmp_path / CONFIG).write_text(json.dumps({'env': {'VERSION': {'value': 'dev'}, 'REPORTS': {'name': 'sidewalk-reports'}, 'BACKUPS': {'name': 'sidewalk-backups'}}}))
    (tmp_path / 'databases.json').write_text('[]'); (tmp_path / 'deployments.json').write_text(json.dumps([{'versions': [{'version_id': OLD, 'percentage': 100}]}]))
    shutil.copytree(ROOT / 'migrations', tmp_path / 'migrations')
    tools = tmp_path / 'bin'; tools.mkdir()
    (tools / 'npx').write_text(FAKE)
    (tools / 'curl').write_text(f'#!/bin/bash\nurls=("${{@/https:\\/\\/sidewalk-map.example.workers.dev/http://127.0.0.1:{server.server_port}}}"); urls=("${{urls[@]/https:\\/\\/map.example/http://map.example:{server.server_port}}}")\n[ ! -f unconnected ] || [[ "$*" != *https://map.example* ]] || exit 6\nexec {shutil.which("curl")} --noproxy "*" --resolve "map.example:{server.server_port}:127.0.0.1" "${{urls[@]}}"\n')
    for f in tools.iterdir(): f.chmod(0o755)
    def go(**health):
        live.clear(); live.update(health)
        r = subprocess.run([ROOT / 'scripts/deploy.sh', SHA], cwd=tmp_path, capture_output=True, text=True,
                           env={**os.environ, 'PATH': f'{tools}:{os.environ["PATH"]}', 'TRIES': '2', 'WAIT': '0', 'GITHUB_OUTPUT': str(tmp_path / 'output')})
        return r.returncode, r.stdout + r.stderr, (tmp_path / 'calls').read_text()
    go.dir = tmp_path
    yield go
    server.shutdown()

def test_a_healthy_version_stays_online(deploy):
    code, log, calls = deploy(ok=True, version=SHA)
    assert code == 0, log
    env = json.loads((deploy.dir / CONFIG).read_text())['env']
    assert env['VERSION']['value'] == SHA and env['REPORTS']['id'] == 'id-sidewalk-reports' and env['BACKUPS']['id'] == 'id-sidewalk-backups'
    assert calls.index('d1 migrations apply id-sidewalk-reports --dir migrations/reports') < calls.index('deploy --prebuilt')
    assert 'workers.dev' in (deploy.dir / 'output').read_text() and 'deployments create' not in calls

@pytest.mark.parametrize('health', [{'ok': False, 'version': SHA}, {'ok': True, 'version': 'older'}, {}], ids=['unhealthy', 'not-this-version', 'no-answer'])
def test_an_unhealthy_version_is_rolled_back(deploy, health):
    code, log, calls = deploy(**health)
    assert code == 1 and 'Went back' in log
    assert f'workers deployments create --worker sidewalk-map --strategy percentage --versions [{{"version_id":"{OLD}","percentage":100}}]' in calls

def test_older_scripts_that_do_not_come_hold_nothing_up(deploy):
    code, log, calls = deploy(ok=True, version=SHA)      # there is no folder of files here, and no such list
    assert code == 0 and 'are not kept' in log and 'deploy --prebuilt' in calls

def test_the_older_scripts_go_where_the_files_of_the_build_are():
    folder = '.cloudflare/output/v1/workers/default/assets'; assert folder in (ROOT / 'scripts/deploy.sh').read_text() and (ROOT / folder / 'v/index.json').is_file()

def test_a_refused_upload_changes_nothing(deploy):
    (deploy.dir / 'refuse').touch()
    code, _, calls = deploy(ok=True, version=SHA)
    assert code and 'deployments create' not in calls

def test_a_half_finished_upload_is_rolled_back(deploy):
    (deploy.dir / 'partly').touch()
    code, log, calls = deploy(ok=True, version=SHA)
    assert code == 1 and 'Went back' in log and f'"version_id":"{OLD}"' in calls

def test_a_version_that_cannot_save_reports_is_rolled_back(deploy):
    (deploy.dir / 'full').touch()
    code, log, calls = deploy(ok=True, version=SHA)
    assert code == 1 and 'does not save' in log and 'deployments create' in calls

@pytest.mark.parametrize('limit', ['today', 'minute'])
def test_too_many_reports_from_others_do_not_roll_back(deploy, limit):
    (deploy.dir / 'busy').write_text(limit)
    code, log, calls = deploy(ok=True, version=SHA)
    assert code == 0 and 'deployments create' not in calls, log

def test_a_version_whose_mcp_server_does_not_answer_is_rolled_back(deploy):
    (deploy.dir / 'speechless').touch()
    code, log, calls = deploy(ok=True, version=SHA)
    assert code == 1 and 'does not answer' in log and 'deployments create' in calls

@pytest.fixture
def moved(deploy):
    (deploy.dir / 'data/site.json').write_text('{"address": "https://map.example", "before": ["sidewalk-map.example.workers.dev", "www.map.example"]}')
    return deploy

def test_a_move_goes_online_when_the_new_address_shows_the_same_site(moved):
    code, log, calls = moved(ok=True, version=SHA)
    assert code == 0 and 'deploy --prebuilt' in calls, log

@pytest.mark.parametrize('trouble, said', [('unconnected', 'does not answer'), ('added', 'Web Analytics')])
def test_a_move_waits_for_the_new_address(moved, trouble, said):
    (moved.dir / trouble).touch(); (moved.dir / 'calls').touch()
    code, log, calls = moved(ok=True, version=SHA)
    assert code == 1 and said in log and calls == '', log
