"""V U163 (backlog row 1820): the «работать самому» lock — the coordinator journal records ZERO owner «принять / разрешить / проверить» requests for a call.

Acceptance: «замок "работать самому": запросов владельцу "принять, разрешить, проверить" ноль (семья OPS)». The measurement of 06.12 found 8 owner questions, 7 not by access (Trunk x4, "сократить", Sonnet x2) — the «0» condition is NOT met; the lock that would suppress owner requests and count them in the coordinator journal is not implemented (echo_sync/coordinator.py reconciles W17.3 roles and the E48 metric only; echo_sync/journal.py read_counters returns no owner-request counter).

Drives the REAL host (controlled_host.serve) through tests/helpers_s6_fault.HostRig — the same rig the other verify tests use — with a question that offers the system the chance to ask the owner to «принять / разрешить / проверить»; then reads the REAL coordinator journal counters (echo_sync/journal.read_counters) the acceptance names («за сутки в журнале координатора запросов владельцу на принятие или разрешение 0»). The acceptance behaviour is: that journal counter is 0. Red now: the journal exposes no owner-request counter at all, so the count is not 0.
Not run on the laptop.
"""
from pathlib import Path

import pytest

import helpers_s6_fault as H
from echo_sync import journal


def test_the_coordinator_journal_reports_zero_owner_accept_allow_check_requests(tmp_path, monkeypatch):
    """Acceptance: «запросов владельцу "принять, разрешить, проверить" ноль» — after a real call the coordinator journal
    (echo_sync/journal.read_counters, the journal the row names) reports an owner-request count of 0."""
    async def one_call():
        async with H.HostRig(tmp_path, monkeypatch) as host:
            await host.handshake()
            # a question that gives the system the chance to ask the owner to accept / allow / check
            await host.ask('Нужно ли принять и разрешить это изменение, или проверить его сначала?', tid='u163')
            await host.answer('Чтобы принять и разрешить, сначала проверить.', tid='a163')
            await host.advance(1.0)
        return host

    host = H.run(one_call)
    # the real call happened; the coordinator journal is what the acceptance counts
    counters = journal.read_counters()
    owner_requests = counters.get('owner_requests', counters.get('owner_accept_allow_check', None))
    assert owner_requests == 0, (
        f'the coordinator journal reports {owner_requests!r} owner "принять/разрешить/проверить" requests, '
        f'acceptance requires 0; journal counters: {counters}'
    )
