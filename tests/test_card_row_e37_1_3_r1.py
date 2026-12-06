"""ROW-E37.1.3.r1: when one job's answer is heard first, every other job whose answer has begun to sound is stopped
(``('cancel', n)`` from the real ``TailGuard.decide``), even when that job's own outcome is already terminal (``'ok'``)
but its audio is still in flight. Without the fix the heard answer of the loser keeps sounding over the winner.
"""
from echo_sync.tail_guard import Seen, TailGuard


def test_e37_1_stop_heard_answer_sounds():
    guard = TailGuard()
    now = 100.0
    # the question's first job and its twin: both answers began to sound (first_at set);
    # the first job's own job ended ('ok') but its audio is still in flight over the winner.
    twin = Seen(number=2, started=100.0, first_at=101.0, outcome=None, twin=True)
    first = Seen(number=1, started=98.0, first_at=101.5, outcome='ok', twin=False)
    acts = guard.decide(now + 3.0, [first, twin], cloud_silent=True)
    assert ('win', 2) in acts        # the twin's answer was heard first: it wins
    assert ('cancel', 1) in acts     # the first job's heard answer must be stopped
