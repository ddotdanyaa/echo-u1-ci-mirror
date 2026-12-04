"""w5-tail (E61, E55.1): the policy of echo_sync/tail_guard.py on its own, and on the real FastText with a scripted stream.
The wiring in fast_text.py is a patch of the report (the file is the coordinator's): its tests are marked xfail(strict) until the patch is applied, so the day it lands they must be unmarked."""
import queue
import threading
import time

import pytest

from echo_sync import fast_text as FT
from echo_sync import tail_guard as TG
from echo_sync.tail_guard import Seen, TailGuard, kind_of


def job(n, started=0.0, first=None, outcome=None, twin=False):
    return Seen(n, started, first, outcome, twin)


# -- policy -------------------------------------------------------------------------------------------------------------------
def test_no_twin_before_the_wait_and_one_after():
    g = TailGuard()
    h = TG.HEDGE_AFTER_S      # W13 item 7: 2.0 s (was 1.2)
    assert g.decide(h - 0.01, [job(1)]) == []
    assert g.decide(h, [job(1)]) == [('hedge', 1)]
    assert g.decide(h + 0.3, [job(1), job(2, h, twin=True)]) == [], 'one twin per question'


def test_a_job_that_speaks_in_time_costs_nothing_more():
    g = TailGuard()
    assert g.decide(0.9, [job(1, first=0.7)]) == [('win', 1)] and g.twins == 0


def test_the_first_to_speak_wins_and_the_other_is_cut_once():
    g = TailGuard()
    jobs = [job(1), job(2, 1.2, first=2.0, twin=True)]
    assert g.decide(2.0, jobs) == [('win', 2), ('cancel', 1)]
    assert g.decide(2.1, jobs) == []
    g.new_question()
    assert g.decide(2.2, [job(3, 2.0, first=2.1), job(4, 2.0, first=2.1, twin=True)]) == [('win', 3), ('cancel', 4)], 'a tie goes to the first job'


def test_the_limit_of_twins_per_call():
    g = TailGuard(limit=2)
    for n in range(4):
        g.new_question()
        acts = g.decide(TG.HEDGE_AFTER_S + 0.1, [job(n)])
        assert bool(acts) == (n < 2)


def test_a_stall_of_the_net_never_puts_the_channel_out():
    g = TailGuard()
    for n in range(10):
        assert g.note_done(n * 12.0, 'timeout', 'first_text') == 'stall'
    assert g.allow_job(200.0) and not g.off
    assert not g.allow_twin(200.0), 'no twins into a dead net'
    g.note_done(201.0, 'ok', chars=40)
    assert g.allow_twin(201.0)


def test_network_exceptions_are_stalls_and_the_models_own_errors_are_not():
    assert kind_of('error', 'ReadTimeout') == kind_of('error', 'ConnectError') == kind_of('error', 'no_terminal_event') == 'stall'
    assert kind_of('error', 'response_failed') == 'error' and kind_of('error', 'http_500') == 'error'
    assert kind_of('error', 'http_401') == 'auth' and kind_of('error', 'http_429') == 'quota'


def test_errors_of_the_model_in_a_row_switch_it_off_and_a_text_resets_them():
    g = TailGuard()
    g.note_done(0, 'error', 'http_500'); g.note_done(1, 'error', 'http_500')
    g.note_done(2, 'ok', chars=10)
    g.note_done(3, 'error', 'http_500'); g.note_done(4, 'error', 'http_500')
    assert not g.off
    g.note_done(5, 'ok', chars=0)                    # an ending with no text is the third
    assert g.off


def test_a_refusal_of_the_sign_in_is_final_and_the_quota_is_a_pause():
    g = TailGuard()
    g.note_done(0, 'error', 'http_429')
    assert not g.allow_job(10.0) and g.allow_job(61.0)
    g.note_done(70, 'error', 'http_401')
    assert g.off and not g.allow_job(1000.0)


def test_the_honest_refusal_comes_once_and_only_when_the_cloud_is_silent():
    g = TailGuard()
    both = [job(1), job(2, 1.2, twin=True)]
    r = TG.REFUSE_AFTER_S
    assert ('refuse', 1) not in g.decide(r - 0.1, both)
    assert ('refuse', 1) in g.decide(r, both, cloud_silent=True)
    assert not [a for a in g.decide(r + 1.0, both) if a[0] == 'refuse']
    g2 = TailGuard()
    assert g2.decide(9.0, [job(1)], cloud_silent=False) == [('hedge', 1)]


def test_the_job_is_let_go_at_the_limit_and_not_at_four_seconds():
    g = TailGuard()
    assert [a for a in g.decide(4.5, [job(1)]) if a[0] == 'expire'] == []
    assert ('expire', 1) in g.decide(12.0, [job(1)])


def test_a_late_twin_text_after_a_failed_first_still_wins():
    g = TailGuard()
    assert g.decide(3.0, [job(1, outcome='error'), job(2, 1.2, first=3.0, twin=True)]) == [('win', 2)]


# -- the real channel ---------------------------------------------------------------------------------------------------------
class Run:
    def __init__(self, request, cancelled):
        self.request, self.cancelled, self.script, self.ended = request, cancelled, queue.Queue(), threading.Event()

    def generate(self):
        try:
            while True:
                try:
                    kind, value = self.script.get(timeout=0.01)
                except queue.Empty:
                    if self.cancelled.is_set():
                        return
                    continue
                if kind == 'delta':
                    yield value
                elif kind == 'end':
                    return
                else:
                    raise RuntimeError(value)
        finally:
            self.ended.set()


class Fake:
    def __init__(self):
        self.runs = []

    def __call__(self, request, cancelled):
        self.runs.append(Run(request, cancelled))
        return self.runs[-1].generate()


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def until(cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.005)
    return False


def channel(guard=True):
    fake, clock = Fake(), Clock()
    fast = FT.FastText(fake, instructions=lambda: 'POLICY', history=lambda: [], clock=clock, wake=lambda: None)
    if guard:
        fast.tail = TailGuard()
    return fast, fake, clock


def open_question(fast, text='Что такое инерция?'):
    return fast.release(qid='q1', turn='t1', epoch=1, question=text)


NEEDS_PATCH = lambda f: f  # w6-integ: the fast_text.py patch of reports/w5-tail.md is applied


def test_today_three_silent_jobs_switch_the_channel_off_for_the_call():
    """The fact the patch changes (E55.1), on the code as it is."""
    fast, fake, clock = channel(guard=False)
    for n in range(3):
        open_question(fast, f'Что такое инерция {n}?')
        clock.t += 4.1
        fast.poll()
    assert fast.off


@NEEDS_PATCH
def test_a_stall_of_twelve_seconds_does_not_switch_the_channel_off():
    fast, fake, clock = channel()
    for n in range(3):
        open_question(fast, f'Что такое инерция {n}?')
        clock.t += 12.1
        fast.poll()
    assert not fast.off and open_question(fast, 'Что такое масса?') == 'started'


@NEEDS_PATCH
def test_the_twin_is_started_after_1_2_s_and_its_text_wins():
    fast, fake, clock = channel()
    open_question(fast)
    assert until(lambda: len(fake.runs) == 1)
    clock.t += TG.HEDGE_AFTER_S + 0.1      # W13 item 7: the twin waits HEDGE_AFTER_S
    fast.poll()
    assert until(lambda: len(fake.runs) == 2) and fake.runs[0].request == fake.runs[1].request
    fake.runs[1].script.put(('delta', 'Инерция — это свойство.'))
    time.sleep(0.05)
    clock.t += 0.1
    events = fast.poll()
    assert ''.join(e['text'] for e in events if e['kind'] == 'text') == 'Инерция — это свойство.'
    assert fake.runs[0].cancelled.is_set() and not fake.runs[1].cancelled.is_set()


@NEEDS_PATCH
def test_nothing_by_the_limit_gives_the_refusal_and_not_silence():
    fast, fake, clock = channel()
    open_question(fast)
    clock.t += TG.HEDGE_AFTER_S + 0.1
    fast.poll()
    clock.t = 1000.0 + TG.REFUSE_AFTER_S + 0.1
    events = fast.poll()
    assert [(e['kind'], e['text']) for e in events] == [('text', TG.REFUSAL)]      # h31 (F20): provisional, the jobs live till GIVE_UP_S
    assert fast.poll() == [] and not fast.off


@NEEDS_PATCH
def test_the_flag_is_off_by_default_and_needs_fast_text():
    from echo_sync.settings import resolve
    assert resolve({})['tail_guard'] == 'off' and resolve({'tail_guard': 'on'})['tail_guard'] == 'off'
    assert resolve({'fast_text': 'on', 'tail_guard': 'on'})['tail_guard'] == 'on'


@NEEDS_PATCH
def test_the_pause_of_the_quota_refuses_new_jobs_and_ends():
    fast, fake, clock = channel()
    fast.tail.note_done(clock.t, 'error', 'http_429')
    assert open_question(fast) == 'off'
    clock.t += 61
    assert open_question(fast) == 'started'
