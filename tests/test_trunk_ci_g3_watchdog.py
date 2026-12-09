"""Trunk gate (fac-187): the g3 matrix is one long test under --timeout=1200; the faulthandler dump of all threads must not fire
before it. A dump at 300 s crashed python 3.12 with code 139 on a green matrix (09.12 00:59-01:38 UTC, 3 of 6 Trunk runs: PRs 828, 840
removed from the queue for nothing)."""
import re
from pathlib import Path

CI = Path(__file__).resolve().parents[1] / '.github' / 'workflows' / 'trunk-ci.yml'


def test_the_g3_watchdog_does_not_fire_before_the_matrix_timeout():
    text = CI.read_text(encoding='utf-8')
    g3 = re.search(r'args\+=\((--timeout=(\d+)[^)]*G3_FILE[^)]*)\)', text)
    assert g3, 'the g3 branch of trunk-ci.yml is gone'
    limit = int(g3.group(2))
    dump = re.search(r'faulthandler_timeout=(\d+)', g3.group(1))
    assert dump and int(dump.group(1)) > limit, f'g3: faulthandler_timeout must be above --timeout={limit}: {g3.group(1)}'
