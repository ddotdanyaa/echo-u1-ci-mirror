"""ROW-U180.3.2: verify_correspondence wired into main() exits non-zero on missing links."""
import sys
from types import SimpleNamespace

import pytest


def _req(rid, verifiable):
    """A requirement-shaped object: has an ``id`` and a verifiable-link flag the real check reads."""
    return SimpleNamespace(id=rid, verifiable=verifiable)


def test_no_verifiable_correspondence_exits_nonzero(tmp_path, monkeypatch, capsys):
    """A requirement with no verifiable link is printed and the run exits non-zero."""
    import echo_sync.flow_ahead as flow

    reqs = [_req('U180.3.2', False)]

    called = {}

    def fake_chain_report():
        called['chain'] = True
        return True

    monkeypatch.setattr(flow, 'chain_report', fake_chain_report, raising=False)

    assert flow.verify_correspondence(reqs) is False
    out = capsys.readouterr().out
    assert 'U180.3.2: no verifiable correspondence' in out

    with pytest.raises(SystemExit) as exc:
        flow.main(reqs)
    assert exc.value.code == 1
    assert called.get('chain') is True
