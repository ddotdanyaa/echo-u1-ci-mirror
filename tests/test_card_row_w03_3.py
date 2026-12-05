import re

import pytest

import report


STAGES = ['code', 'integration', 'deploy', 'process', 'device']

VERIFY_RE = re.compile(r'^tests/.*::.*$')

FINGERPRINT_NODE = 'tests/test_fingerprint_process.py::test_fingerprint_uses_proc_not_deploy_log'


def test_report_has_five_separate_facts_with_verify_links():
    rows = report.build_stage_report(pid=12404)
    assert isinstance(rows, list)
    assert len(rows) == 5
    stages = [r['stage'] for r in rows]
    assert stages == STAGES
    for r in rows:
        assert r['fact'], f"stage {r['stage']}: empty fact"
        assert VERIFY_RE.match(r['verify']), f"stage {r['stage']}: bad verify {r['verify']!r}"
    code_row = next(r for r in rows if r['stage'] == 'code')
    assert code_row['verify'] == FINGERPRINT_NODE
    integ_row = next(r for r in rows if r['stage'] == 'integration')
    assert integ_row['verify'] == report.VERIFY_NODE['integration']
    assert 'deploy.log' not in code_row['fact']
    assert 'echo_settings.json' not in code_row['fact']
