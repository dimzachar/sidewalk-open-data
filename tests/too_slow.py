"""A test that takes far too long is stopped and fails with its name, so that its own pull request shows it.

Without this one such test passes when its machine is quick, and on the next runs it holds a whole part of the tests until GitHub ends it after 15 minutes
without saying why. Nothing goes online meanwhile.
The slowest of all tests took 58 seconds at most in 31 runs on GitHub (30 December 2026), whose machines differ by up to 1.6 times in speed: the limit is three times that.
It holds where CI is set, as GitHub does, because a computer that does other work at the same time says nothing about a test. SECONDS_A_TEST=180 before the command sets it elsewhere.
"""
import os, signal, time
import greenlet, pytest
from playwright._impl import _sync_base

LIMIT = float(os.environ.get('SECONDS_A_TEST') or (180 if os.environ.get('CI') else 0))      # 0: no limit
LATER = min(60, LIMIT)      # how much longer one wait for the page may take, before it is stopped too

def _in_playwright(frame):
    while frame and 'playwright' not in frame.f_code.co_filename: frame = frame.f_back
    return bool(frame)

def _limited(item, part):
    """Run a test, or what it needs before it starts, for LIMIT seconds at most."""
    if not LIMIT: return (yield)
    says = f'{item.nodeid} is far too slow: {part} took more than {LIMIT:g} seconds and was stopped. Read and work out once what it does again and again (tests/too_slow.py).'
    start, test, sync, over = time.monotonic(), greenlet.getcurrent(), _sync_base.SyncBase._sync, False
    def stop(): pytest.fail(says, pytrace=False)
    def next_call(self, awaitable):
        if greenlet.getcurrent() is not test: return sync(self, awaitable)
        getattr(awaitable, 'close', lambda: None)(); stop()
    def alarm(_, frame):
        nonlocal over; over = True
        if not _in_playwright(frame) or time.monotonic() - start >= LIMIT + LATER: stop()
        # inside a call to the browser: an error there would end the browser for all tests that follow, so the test is stopped at its next call
        _sync_base.SyncBase._sync = next_call; signal.setitimer(signal.ITIMER_REAL, max(.01, start + LIMIT + LATER - time.monotonic()))
    before = signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, LIMIT)
    try: result = yield
    finally: signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, before); _sync_base.SyncBase._sync = sync
    if over: stop()
    return result

@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item): return (yield from _limited(item, 'getting ready for it'))

@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item): return (yield from _limited(item, 'it'))
