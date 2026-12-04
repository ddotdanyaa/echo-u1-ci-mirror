"""U20-S6: the refusal anchored to the question's drop deadline (``refuse_anchor``), and the monitor ``drop_before_refusal`` in every mode."""
import logging

import pytest

import helpers_s6_fault as F
from test_answer_watchdog import Call
from test_w5_tail import channel, open_question

from echo_sync import tail_guard as TG
from echo_sync.controlled_media import ANSWER_WAIT_SECONDS, REFUSE_BEFORE_DROP_SECONDS
from echo_sync.settings import resolve


def test_the_flag_is_off_by_default_and_has_two_values():
    assert resolve({})['refuse_anchor'] == 'job'
    assert resolve({'refuse_anchor': 'question'})['refuse_anchor'] == 'question'
    assert resolve({'refuse_anchor': 'x'})['refuse_anchor'] == 'job'


def test_the_deadline_is_the_final_plus_the_wait_and_the_refusal_is_half_a_second_before_it(tmp_path):
    call = Call(tmp_path)
    call.ask(said_for=3.0)
    final = call.clock.now
    assert call.controller.answer_deadline() == pytest.approx(final + ANSWER_WAIT_SECONDS)
    assert call.controller.refuse_deadline() == pytest.approx(final + 7.5)
    assert REFUSE_BEFORE_DROP_SECONDS == 0.5


def test_no_deadline_without_an_open_question(tmp_path):
    assert Call(tmp_path).controller.answer_deadline() is None


def test_tail_guard_job_counts_from_the_job_and_question_from_the_given_moment():
    fast, fake, clock = channel()
    open_question(fast)
    seen = [TG.Seen(1, 1000.0, None, None, False)]
    guard = TG.TailGuard()
    assert guard.decide(1000.0 + 7.5, seen) == [('hedge', 1)]
    guard = TG.TailGuard(); guard.hedged = True
    assert ('refuse', 1) not in guard.decide(1000.0 + 7.5, seen)
    assert ('refuse', 1) in guard.decide(1000.0 + TG.REFUSE_AFTER_S, seen)
    guard = TG.TailGuard(); guard.hedged = True
    assert ('refuse', 1) not in guard.decide(1000.0 + 7.4, seen, refuse_at=1000.0 + 7.5)
    assert ('refuse', 1) in guard.decide(1000.0 + 7.5, seen, refuse_at=1000.0 + 7.5)


def test_in_question_mode_the_channel_refuses_at_the_controllers_moment():
    fast, fake, clock = channel()
    fast.refuse_at = lambda: 1000.0 + 7.5
    open_question(fast)
    clock.t = 1000.0 + 7.4
    assert [e for e in fast.poll() if e['kind'] == 'text'] == []
    clock.t = 1000.0 + 7.6
    assert [e['text'] for e in fast.poll() if e['kind'] == 'text'] == [TG.REFUSAL]


def test_in_job_mode_the_refusal_is_unchanged():
    fast, fake, clock = channel()
    open_question(fast)
    clock.t = 1000.0 + TG.REFUSE_AFTER_S + 0.1
    assert [e['text'] for e in fast.poll() if e['kind'] == 'text'] == [TG.REFUSAL]


@pytest.mark.parametrize('anchor', ['job', 'question'])
def test_the_monitor_logs_a_drop_before_the_refusal_in_every_mode(tmp_path, caplog, anchor):
    call = Call(tmp_path, settings={'refuse_anchor': anchor}) if False else Call(tmp_path)
    call.controller.refuse_anchor = anchor
    call.controller.refusal_pending = lambda: True
    call.ask()
    with caplog.at_level(logging.INFO):
        call.run(ANSWER_WAIT_SECONDS + 2)
    lines = [r.getMessage() for r in caplog.records if 'drop_before_refusal' in r.getMessage()]
    assert len(lines) == 1 and f'anchor={anchor}' in lines[0]


def test_the_monitor_is_silent_when_no_refusal_is_pending(tmp_path, caplog):
    call = Call(tmp_path)
    call.controller.refusal_pending = lambda: False
    call.ask()
    with caplog.at_level(logging.INFO):
        call.run(ANSWER_WAIT_SECONDS + 2)
    assert not [r for r in caplog.records if 'drop_before_refusal' in r.getMessage()]
