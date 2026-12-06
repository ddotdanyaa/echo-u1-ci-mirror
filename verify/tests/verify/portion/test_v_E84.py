"""V4 E84 (backlog 1275): the guard of the good: a repeat is counted, the next portion comes fast, one NEXT is one step, a request to hear again leaves the cursor. Real ControlledMedia (rig ``call``) over an
answer of three portions in play. Not run on the laptop. A red test here is a defect card for the family P (the portion): the guard is a gate of every package of that family."""
import helpers_s6_state as S
from portion_kit import LIVE_RULES, TICK, call, index      # noqa: F401 - call is the fixture

ASKED = 'Как отразить покупку материалов'
ANSWER = 'Купили материалы на десять тысяч рублей. Дебет счёта материалов, кредит счёта денег. Потом проводка закрывается.'


def start(rig):
    rig.asks('u1', ASKED, 0, ANSWER)
    rig.pump(0.3)


def say(rig, uid, text):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(TICK * 2)


def test_a_good_repeat_is_counted_and_the_next_portion_comes_fast(call):
    rig = call(**LIVE_RULES)
    start(rig)
    first = rig.cues()[0].text
    before, cues = index(rig), len(rig.cues())
    at = rig.w.clock.t
    say(rig, 'u2', S.relaxed(first))
    rig.pump(0.5)           # inside the wait of the auto repeat: only what the repeat caused is counted
    assert len(rig.cues()) == cues + 1, ('the next portion is said once after the repeat', [c.text for c in rig.cues()])
    nxt = rig.cues()[cues]
    assert nxt.text != first and index(rig) == before + 1, ('the cursor went on by one', index(rig), before)
    assert nxt.t - at <= 2.5, ('the next portion after a counted repeat is fast', nxt.t - at)


def test_a_request_to_hear_again_keeps_the_cursor_and_says_the_same_portion(call):
    rig = call(**LIVE_RULES)
    start(rig)
    first = rig.cues()[0].text
    before, cues = index(rig), len(rig.cues())
    say(rig, 'u2', 'повтори')
    rig.pump(0.5)
    assert index(rig) == before, 'the cursor does not move on a request to hear again'
    assert len(rig.cues()) == cues + 1 and rig.cues()[cues].text == first, [c.text for c in rig.cues()]


def test_one_next_is_one_step(call):
    rig = call(**LIVE_RULES)
    start(rig)
    before = index(rig)
    say(rig, 'u2', 'дальше')
    rig.pump(0.5)
    assert index(rig) == before + 1, ('one «дальше» moves the cursor by one portion, not two', before, index(rig))
