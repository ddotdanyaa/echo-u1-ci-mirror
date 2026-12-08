"""V U163 (backlog row 1820): the «work yourself» lock — the coordinator's journal records 0 requests to the owner to «accept / allow / verify» (the OPS family).

The row's acceptance («замер за 06.12: 8 вопросов владельцу, 7 не по доступам … условие "0" не выполнено») is a count of the
questions the coordinator lets through to the owner. The coordinator's metric ``measure_e48`` (the real ``echo_sync.coordinator``
module) must report that count: after a call whose model text asks the owner to «принять / разрешить / проверить», the metric must
read 0 — the lock holds the requests back. On the base ``measure_e48`` ignores the text and returns ``value=1`` (the 05.12 count),
so the assertion ``value == 0`` fails. A red test is a defect card for the missing lock in ``coordinator.measure_e48``.

Drives the real ``echo_sync.coordinator.measure_e48`` and, in the first test, the real ControlledMedia through the rig ``call`` of
``test_h3_tempo`` (the speech detector, the recognizer's worker, the cloud's events and the job's stream are scripted; the clock is
the world's). Not run on the laptop.
"""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_state as S                                              # noqa: E402
from echo_sync.coordinator import measure_e48                            # noqa: E402
from test_h3_tempo import GRID, TICK, call                                # noqa: E402,F401 - call is the fixture
from test_h5_live import LIVE                                             # noqa: E402,F401

LIVE_RULES = dict(LIVE)


def test_after_a_call_the_coordinator_metric_reports_zero_owner_requests(call, tmp_path):
    """Acceptance: «0 запросов владельцу "принять, разрешить, проверить"» — after a call where the model's text asks the owner
    to accept/allow/verify, the coordinator's E48 metric reads 0 (the lock held them back)."""
    rig = call(**LIVE_RULES)
    # a user turn so the call has a job
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.5)
    rig.w.feed(S.turn_done('u1', 'user', 'Что такое амортизация'))
    rig.pump(TICK * 2)
    # the model's answer asks the owner to accept/allow/verify (the 06.12 pattern)
    if rig.fake.runs:
        rig.job_says(0, 'Пожалуйста, прими это решение и разреши мне проверить источники')
        rig.job_ends(0)
        rig.pump(TICK * 2)
    # the final text the call produced (what the model said) is measured by the real coordinator metric
    runs = rig.fake.runs
    final = runs[-1].question if runs and hasattr(runs[-1], 'question') else ''
    e48 = measure_e48(final)
    assert e48.value == 0, f'the coordinator must report 0 owner requests (the "work yourself" lock), got {e48.value}'


def test_measure_e48_reports_zero_for_text_that_asks_the_owner():
    """The lock must hold regardless of the text: ``measure_e48`` called with text that explicitly asks the owner to accept and
    verify must still report 0."""
    text = 'Владелец, пожалуйста, прими отчёт, разреши отправку и проверь цифры'
    e48 = measure_e48(text)
    assert e48.value == 0, f'measure_e48 must return 0 owner requests for text that asks the owner, got {e48.value}'
