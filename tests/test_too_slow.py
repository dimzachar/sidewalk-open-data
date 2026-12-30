"""A test that takes far too long fails with its name, and the tests after it go on (too_slow.py)."""
import os, re, subprocess, sys
from pathlib import Path

SOME = '''
import os, time, pytest
from playwright.sync_api import sync_playwright
from too_slow import pytest_runtest_call, pytest_runtest_setup

def pytest_sessionstart(session):      # the start of a browser is not what is timed here
    global tools, opened; tools = sync_playwright().start(); opened = tools.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH')).new_page(); opened.evaluate('1')
def pytest_sessionfinish(session): tools.stop()
@pytest.fixture
def page(): return opened

# ---- the tests
import pytest

@pytest.fixture
def slow_start(): count()

def count():
    while True: sum(range(1000))
def test_quick(page): assert page.evaluate('1 + 1') == 2
def test_that_reads_for_ever(): count()
def test_that_asks_the_page_for_ever(page):
    while True:
        try: page.evaluate('1 + 1')
        except Exception: pass
def test_that_starts_for_ever(slow_start): pass
def test_after_them(page): assert page.evaluate('1 + 1') == 2
def test_that_waits_for_ever(page): page.evaluate('new Promise(() => {})')
'''

def run(folder, seconds):
    start, tests = SOME.split('# ---- the tests'); (folder / 'conftest.py').write_text(start); (folder / 'test_some.py').write_text(tests)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('PYTEST_', 'SHARD', 'CI'))} | {'PYTHONPATH': str(Path(__file__).parent), 'SECONDS_A_TEST': seconds}
    return subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--rootdir', folder, folder], env=env, cwd=folder, capture_output=True, text=True, timeout=100).stdout

def test_a_test_without_an_end_fails_with_its_name_and_the_others_go_on(tmp_path):
    out = run(tmp_path, '5')
    assert re.search('3 failed, 2 passed,.* 1 error', out), out
    assert set(re.findall(r'::(\w+) is far too slow', out)) == {'test_that_reads_for_ever', 'test_that_asks_the_page_for_ever', 'test_that_starts_for_ever', 'test_that_waits_for_ever'}, out
