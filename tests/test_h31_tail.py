"""h31: three bugs of the tail guard found by critics (F20, F21, F22), on the real FastText with scripted streams."""
import types

from test_w5_tail import channel, open_question, until

from echo_sync import fast_text as FT
from echo_sync import tail_guard as TG


def kinds(events):
    return [(e['kind'], e['text']) for e in events]


def start_twin(fast, fake, clock):
    open_question(fast)
    assert until(lambda: len(fake.runs) == 1)
    clock.t += TG.HEDGE_AFTER_S + 0.1
    fast.poll()
    assert until(lambda: len(fake.runs) == 2)


# -- F20 ------------------------------------------------------------------------------------------------------------------------
def test_f20_the_refusal_is_provisional_and_both_jobs_stay_alive():
    fast, fake, clock = channel()
    start_twin(fast, fake, clock)
    clock.t = 1000.0 + TG.REFUSE_AFTER_S + 0.1
    events = fast.poll()
    assert kinds(events) == [('text', TG.REFUSAL)], 'a refusal is text, not an end'
    assert events[0].get('provisional') is True
    assert not fake.runs[0].cancelled.is_set() and not fake.runs[1].cancelled.is_set()
    assert fast.job is not None


def test_f20_a_real_text_of_the_twin_after_the_refusal_replaces_it():
    fast, fake, clock = channel()
    start_twin(fast, fake, clock)
    clock.t = 1000.0 + TG.REFUSE_AFTER_S + 0.1
    fast.poll()
    clock.t += 1.5
    fake.runs[1].script.put(('delta', 'Инерция — это свойство тела.'))
    assert until(lambda: fast.twin is not None and fast.twin.first_at is not None)
    events = fast.poll()
    texts = [e for e in events if e['kind'] == 'text']
    assert ''.join(e['text'] for e in texts) == 'Инерция — это свойство тела.'
    assert texts[0].get('replaces') is True and not any(e['kind'] == 'done' for e in events)
    assert fake.runs[0].cancelled.is_set()


def test_f20_at_give_up_with_nothing_the_turn_ends_without_failing():
    fast, fake, clock = channel()
    start_twin(fast, fake, clock)
    clock.t = 1000.0 + TG.REFUSE_AFTER_S + 0.1
    fast.poll()
    clock.t = 1000.0 + TG.GIVE_UP_S + TG.HEDGE_AFTER_S + 0.5
    events = []
    for _ in range(4):
        events += fast.poll()
    assert [e['kind'] for e in events] == ['done'], kinds(events)


# -- F21 ------------------------------------------------------------------------------------------------------------------------
def test_f21_a_failed_first_job_does_not_orphan_the_live_twin():
    fast, fake, clock = channel()
    start_twin(fast, fake, clock)
    clock.t = 1004.0
    fake.runs[0].script.put(('error', 'boom'))
    assert until(lambda: fast.job.outcome is not None)
    assert fast.poll() == [], 'no failed while the twin runs'
    assert fast.job is not None
    fake.runs[1].script.put(('delta', 'Инерция — это свойство тела.'))
    assert until(lambda: fast.twin.first_at is not None)
    clock.t += 0.5
    events = fast.poll()
    assert ''.join(e['text'] for e in events if e['kind'] == 'text') == 'Инерция — это свойство тела.'
    assert len(fake.runs) == 2


def test_f21_failed_is_emitted_when_the_twin_has_also_ended_with_no_text():
    fast, fake, clock = channel()
    start_twin(fast, fake, clock)
    clock.t = 1004.0
    fake.runs[0].script.put(('error', 'boom'))
    assert until(lambda: fast.job.outcome is not None)
    assert fast.poll() == []
    fake.runs[1].script.put(('error', 'boom'))
    assert until(lambda: fast.twin.outcome is not None)
    events = fast.poll()
    assert [e['kind'] for e in events] == ['failed']
    assert fast.job is None


def test_f21_the_transport_bound_follows_give_up_when_the_guard_is_on():
    controller = types.SimpleNamespace(fast_exchanges=lambda: [], fast_in_play=lambda: None, settings={}, ear_ended=None, source_segment_id=None)
    seen = {}
    for guard in ('on', 'off'):
        seen[guard] = FT.for_call({'fast_text': 'on', 'tail_guard': guard}, controller, credentials=lambda: ('t', 'a'))
    assert seen['on'].tail is not None and seen['on'].stream.first_text_s == TG.GIVE_UP_S
    assert seen['off'].stream.first_text_s == FT.FIRST_TEXT_S
    for channel_ in seen.values():
        channel_.close()


# -- F22 ------------------------------------------------------------------------------------------------------------------------
def fail_three(fast, fake, clock):
    for n in range(3):
        open_question(fast, f'Что такое инерция {n}?')
        assert until(lambda: len(fake.runs) == n + 1)
        fake.runs[n].script.put(('error', 'response_failed'))
        assert until(lambda: fast.job.outcome is not None)
        fast.poll()


def test_f22_model_errors_take_the_half_open_breaker_path():
    fast, fake, clock = channel()
    t0 = clock.t
    fail_three(fast, fake, clock)
    assert fast.off and fast.reopen_at == t0 + FT.BREAKER_COOL_S
    clock.t += FT.BREAKER_COOL_S + 1
    assert open_question(fast, 'Что такое масса?') == 'started', 'a trial job after the cool-down'


def test_f22_the_channel_always_comes_back_even_after_an_hour():
    fast, fake, clock = channel()
    fail_three(fast, fake, clock)
    clock.t += 3600
    assert open_question(fast, 'Что такое масса?') == 'started'
    fake.runs[-1].script.put(('error', 'response_failed'))
    assert until(lambda: fast.job.outcome is not None)
    fast.poll()
    assert fast.off, 'the trial that fails closes it again'
    clock.t += FT.BREAKER_COOL_S + 1
    assert open_question(fast, 'Что такое сила?') == 'started'


def test_f22_a_refusal_of_the_sign_in_also_comes_back():
    fast, fake, clock = channel()
    open_question(fast)
    assert until(lambda: len(fake.runs) == 1)
    fake.runs[0].script.put(('error', 'http_401'))
    assert until(lambda: fast.job.outcome is not None)
    fast.poll()
    clock.t += FT.BREAKER_COOL_S + 1
    assert open_question(fast, 'Что такое масса?') == 'started'


def test_the_refusal_is_not_later_than_the_controller_gives_up():
    """h31 triage: with the refusal at 11 s the controller had dropped the question at 8 s, and the apology was never said."""
    from echo_sync import controlled_media as CM
    assert TG.REFUSE_AFTER_S <= CM.ANSWER_WAIT_SECONDS
