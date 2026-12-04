"""c22-reviewfix, c22-break P08: three slow or failed jobs of the fast channel in a row put it out for a while, never for the rest of the call
(«никогда не молчать»). After BREAKER_COOL_S the next question gets ONE trial job: a text closes the breaker (the failures count from 0
again), a trial with nothing puts it out for another cool-down. The tail guard and ``shutdown`` stay what they were: out for the call."""
import pytest

from echo_sync import fast_text as FT
from test_h1_fast_text import manager, until


def fail_job(fast, fake, n):
    assert fast.prepare('Что такое инерция %d' % n)
    fake.run(n).fail()
    assert until(lambda: fast.job is None or fast.job.done)
    fast.poll()


def trip(fast, fake, clock):
    for n in range(FT.BREAKER):
        fail_job(fast, fake, n)
        clock.advance(1)
    assert fast.off


def test_three_failed_jobs_put_the_channel_out_for_a_while_not_for_the_call():
    fast, fake, clock = manager()
    trip(fast, fake, clock)
    assert not fast.prepare('Что такое масса'), 'out during the cool-down'
    clock.advance(FT.BREAKER_COOL_S)
    assert not fast.off and fast.prepare('Что такое масса'), 'the channel never came back'
    run = fake.run(FT.BREAKER)
    run.say('Масса — мера инертности тела.') if hasattr(run, 'say') else run.script.put(('delta', 'Масса — мера инертности тела.'))
    run.finish()
    assert until(lambda: fast.job.done)
    fast.poll()
    assert fast.failures == 0 and not fast.off
    fast.close()


def test_a_trial_with_nothing_puts_it_out_again_and_it_comes_back_again():
    fast, fake, clock = manager()
    trip(fast, fake, clock)
    clock.advance(FT.BREAKER_COOL_S)
    fail_job(fast, fake, FT.BREAKER)                        # the trial says nothing: out again at once
    assert fast.off and not fast.prepare('Что такое масса')
    clock.advance(FT.BREAKER_COOL_S)
    assert fast.prepare('Что такое масса'), 'a second trip is not the end of the call either'
    fast.close()


def test_the_tail_guard_and_a_shutdown_stay_out_for_the_call():
    fast, fake, clock = manager()
    fast.shutdown()
    clock.advance(FT.BREAKER_COOL_S * 10)
    assert fast.off and not fast.prepare('Что такое масса')


def test_half_an_hour_loses_no_answer_to_the_breaker(monkeypatch):
    """The stand of c22-break (half_hour seed 24): three slow first words in a row (jobs 3-5, the third at 54 s of the stand) put the channel
    out; every question after it is answered again. Before the fix the six questions after the trip were all lost (P08); the one at 30 s is
    older than the trip and is none of the breaker's (it stays in c22-break's list)."""
    from tools.replay import half_hour
    trips = []
    account = FT.FastText._account

    def watched(self, job):
        was = self._off
        account(self, job)
        if self._off and not was:
            trips.append(job.number)
    monkeypatch.setattr(FT.FastText, '_account', watched)
    result = half_hour.one(24, minutes=6, questions=12)
    assert trips, 'precondition: the breaker trips in this seed'
    lost = [e for e in result['events'] if e[0] == 'unanswered']
    assert not [e for e in lost if e[1] > 54], lost
