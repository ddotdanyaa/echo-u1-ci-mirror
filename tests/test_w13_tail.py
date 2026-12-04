"""W13 item 7: twins of the jobs: 23 of 127 cancelled and the first token later. The first job's median first text is 1.1-1.3 s: a twin at
1.2 s doubles the load just when the first is about to speak. The twin waits 2.0 s, and there is one per question, even after one went."""
from echo_sync import tail_guard as TG
from echo_sync.tail_guard import Seen, TailGuard


def job(n, started=0.0, first=None, outcome=None, twin=False):
    return Seen(n, started, first, outcome, twin)


def test_the_twin_waits_two_seconds():
    assert TG.HEDGE_AFTER_S == 2.0
    g = TailGuard()
    assert g.decide(1.2, [job(1)]) == [] and g.decide(1.99, [job(1)]) == []
    assert g.decide(2.0, [job(1)]) == [('hedge', 1)]


def test_one_twin_per_question_even_after_the_twin_went():
    g = TailGuard()
    assert g.decide(2.0, [job(1)]) == [('hedge', 1)]
    assert g.decide(4.5, [job(1)]) == [], 'the twin was dropped: no second one for the same question'
    g.new_question()
    assert g.decide(9.0, [job(3, 6.5)]) == [('hedge', 3)]
