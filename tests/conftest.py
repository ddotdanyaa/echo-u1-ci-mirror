"""h28: ``logging.disable`` is process-wide. A test that silences the log for speed left it silenced for every test after it (test_classifier, test_decision_privacy: «no logs of level INFO»)."""
import logging
import re
import sys
import threading

import pytest


def parse_counters(text):
    """The (passed, failed, skipped, xfailed) of a pytest summary line, in that order.

    Reads the last line that carries the counters (``1 passed, 5 xfailed in 0.79s``,
    ``12922 passed, 5 failed, 632 skipped, 214 xfailed in 2:20:39``, ``no tests ran``):
    the counters may be in any order, separated by commas, and any that are absent are 0.
    Returns None when no counter word is found at all."""
    last = ''
    for line in text.splitlines():
        if re.search(r'\d+ (passed|failed|error|skipped|xfailed|xpassed|deselected)', line):
            last = line
    if not last:
        return None
    counts = {'passed': 0, 'failed': 0, 'skipped': 0, 'xfailed': 0}
    for n, key in re.findall(r'(\d+)\s*(passed|failed|errors?|skipped|xfailed|xpassed|deselected)', last):
        key = 'failed' if key.startswith('error') else key
        if key in counts:
            counts[key] = int(n)
    return counts['passed'], counts['failed'], counts['skipped'], counts['xfailed']


@pytest.fixture(autouse=True)
def _logging_comes_back():
    yield
    logging.disable(logging.NOTSET)


_FIRST = {}


@pytest.fixture(autouse=True)
def _stand_patches_come_back():
    """h31: tools.replay.stand.Stand patches helpers_s6_state.host_kwargs and echo_sync.fast_text.threading until close().
    A test that never closed its Scene (test_c25_a_live, test_c25_b_cases; integ-c19 was half_hour) left them for every test
    after it: 351 false reds in the full run (S14 «given up after 1.64 s», IndexError in test_t_new_classes, h1 fast_text default)."""
    S = sys.modules.get('helpers_s6_state')
    if S is not None:
        _FIRST.setdefault('host_kwargs', S.host_kwargs)
    yield
    S, FT = sys.modules.get('helpers_s6_state'), sys.modules.get('echo_sync.fast_text')
    if S is not None and 'host_kwargs' in _FIRST:
        S.host_kwargs = _FIRST['host_kwargs']
    if FT is not None:
        FT.threading = threading
