"""V4 U94 (backlog 1735, epic): the UNIFIED engine — one owner per decision. The call of 13.11 08:11 (class K7): a portion nobody repeated
stayed «waiting» and every later question was judged against it and dropped as unrelated speech. The fix that the sub-rows U94.1/.3/.5/.7/.8/.10/.11
build makes the engine take the new utterance to the model and give it its own answer; the waiting portion does not sound over it.

This test drives the REAL ControlledMedia (rig ``call`` of H3: the ear, the job's stream and the cloud's events are scripted; the controller and
the wire are the product's). It is red on the current code: the new utterance never reaches the model (``rig.fake.runs`` does not grow). Not run on the laptop."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_state as S                                              # noqa: E402
from answer_kit import LIVE, TICK, call, texts                           # noqa: E402,F401 - call is the fixture

QUESTION = 'Что такое солнечное затмение?'
PORTION = 'Солнечное затмение — это когда Луна закрывает Солнце от наблюдателя на Земле.'
NEW_TALK = 'Солнечное затмение длится несколько минут или дольше'
NEW_ANSWER = 'Полная фаза длится от силы семь минут.'
CLEAR_Q = 'В каком месяце солнечное затмение бывает чаще?'
CLEAR_A = 'Чаще всего в апреле и в октябре.'


def test_the_0811_call_new_utterance_reaches_the_model(call):
    """The 08:11 call: after a portion waits (nobody repeated it), a new utterance on the same theme
    (no question word) must reach the model — a new job opens. The waiting portion must not sound over it."""
    rig = call(**LIVE)
    rig.says(QUESTION, speech=1.0)
    rig.pump(2.0)
    assert rig.fake.runs, 'precondition: the first question opened a job'
    before = len(rig.fake.runs)
    try:
        rig.fake.run(len(rig.fake.runs) - 1).say(PORTION)
        rig.fake.run(len(rig.fake.runs) - 1).finish()
    except AssertionError:
        pass
    rig.pump(3.0)
    said = texts(rig)
    assert said, f'precondition: the first portion was not said: {said}'

    rig.says(NEW_TALK, speech=1.0)
    rig.pump(2.0)
    after = len(rig.fake.runs)
    assert before < after, f'U94: the new utterance never reached the model ({before} -> {after})'
    rig.pump(3.0)
    said_after = texts(rig)
    assert PORTION not in ' '.join(said_after[-2:]), f'U94: the waiting portion sounded over the new utterance: {said_after[-2:]}'


def test_a_clear_question_after_a_waiting_portion_gets_a_fresh_answer(call):
    """Control: a clear question (question word) after a waiting portion must also reach the model and get its own answer."""
    rig = call(**LIVE)
    rig.says(QUESTION, speech=1.0)
    rig.pump(2.0)
    assert rig.fake.runs, 'precondition: the first question opened a job'
    before = len(rig.fake.runs)
    try:
        rig.fake.run(len(rig.fake.runs) - 1).say(PORTION)
        rig.fake.run(len(rig.fake.runs) - 1).finish()
    except AssertionError:
        pass
    rig.pump(3.0)

    rig.says(CLEAR_Q, speech=1.0)
    rig.pump(2.0)
    after = len(rig.fake.runs)
    assert before < after, f'U94 control: the clear question never reached the model ({before} -> {after})'
    rig.pump(3.0)
    said_after = texts(rig)
    assert CLEAR_A in ' '.join(said_after), f'U94 control: the clear question got no fresh answer: {said_after}'
