"""ROW-U180.2.3: ``tools.backlog_register --chain`` must not mark the test звено as passed on local-only evidence.

A requirement whose test is only *mentioned* (a test file names it) but has no cloud
artifact must print the exact string ``тест: mention_only (pass needs cloud)`` in the
per-requirement report, and the test звено must not be printed as ``passed`` unless
``cloud_result_passes(id)`` is True.

The behaviour is driven through the real project module ``tools.backlog_register``
(the real ``test_link_state``, ``cloud_result_passes`` and the ``--chain`` reporting
loop). The data is prepared in the test: one in-memory register row whose ``files``
name a test, and a ``load_tests`` that returns no cloud run table. No data files,
journals, folders or git state are required.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


STAGES = ('implemented', 'verified_shared', 'enabled', 'deployed', 'on_device', 'target_met')


@pytest.fixture
def mention_only_row(monkeypatch):
    """A requirement whose test звено is mentioned (a test file names it) but has no cloud artifact."""
    import tools.backlog_register as br

    row = {
        'id': 'N01',
        'class': 'DONE',
        'files': ['tests/test_w5_instant.py'],
        'what': 'банк мгновенного ответа',
        'rest': '',
        'stages': {k: {'v': 'yes', 'basis': 'снимок'} for k in STAGES},
        'accepted': True,
    }
    # data prep only: the real register reads source files that may be absent in the test tree
    monkeypatch.setattr(br, 'register', lambda tests=None: [row])
    # no cloud run table exists for this requirement
    monkeypatch.setattr(br, 'load_tests', lambda path=None: {})
    return row


def test_test_link_is_mention_only_without_cloud(mention_only_row, capsys):
    import tools.backlog_register as br

    rid = mention_only_row['id']

    # the real test_link_state sees the test mention and the absent cloud artifact
    assert br.test_link_state(rid) == 'mention_only'

    # no cloud artifact: the cloud result does not pass
    assert br.cloud_result_passes(rid) is False

    # the real --chain reporting loop prints the honest, unverified link state
    br.main(['--chain'])
    out = capsys.readouterr().out

    assert 'тест: mention_only (pass needs cloud)' in out

    # the test звено is not printed as passed on local-only evidence
    assert 'тест: passed' not in out
