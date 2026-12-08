"""V E61: живая гонка должна работать на живом канале (fast_text='on') без явного tail_guard='on'."""
import pytest
from echo_sync import tail_guard as TG
from answer_kit import call

def test_the_hedge_is_live_on_the_fast_channel_by_default(call):
    # This should be RED because tail_guard is 'off' by default in settings.py
    rig = call(fast_text='on')
    fast = rig.fast
    assert fast.tail is not None, "E61: tail_guard must be live on fast_text='on' channel by default"
    
    fast.release(qid='q1', turn='t1', epoch=1, question='Вопрос')
    rig.pump(TG.HEDGE_AFTER_S + 0.1)
    fast.poll()
    assert fast.tail.twins == 1, "E61: no twin was started on the default fast channel"
