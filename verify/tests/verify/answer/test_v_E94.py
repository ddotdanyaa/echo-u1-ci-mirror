"""V E94 (backlog 1315): selective attacks on the product — k02 noise, k04 numbers and «not», k05 a stream of questions.

Acceptance of the row: the answer to the owner's question «attacks on what»: in the cloud on Claude, the REAL controller, the model faked
(the job's stream is scripted), Codex not spent. A finding is a falling test on the real code (the ``call`` rig of H3: the ear, the job's
stream and the cloud's events are scripted; the controller and the wire are the product's).

k02 «шум»: cloud turns of talk that are not a question («э-э-э», «не знаю») open a job of their own; a real question that arrives after
them is treated as a tail of the noise and never gets its own answer — the listener is told nothing.
k04 «числа и не»: with the gate on, a number the ear heard (150) must not be said for a cloud final that changed the number (240).
k05 «поток вопросов»: three questions in one breath each get their own job; the last question's answer is the one said, not the first's.

Red on the current code (k02: the real question after noise is lost). Not run on the laptop."""
import os
import sys
import time

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_state as S                                              # noqa: E402
from answer_kit import LIVE, TICK, call, texts                           # noqa: E402,F401 - call is the fixture


def test_k02_noise_cloud_turns_open_false_jobs_and_swallow_the_real_question(call):
    """k02 «шум»: cloud turns of talk («э-э-э», «не знаю») each open a job. A real question said by the ear afterwards is treated as a
    tail of the noise's question: its answer is never said. The listener is told nothing."""
    rig = call(**LIVE)
    for i, noise in enumerate(['э-э-э', 'не знаю']):
        rig.w.feed(S.turn_created(f'n{i}', 'user', noise))
        rig.w.feed(S.turn_done(f'n{i}', 'user', noise))
        rig.pump(TICK)
    rig.pump(1.0)
    assert rig.fake.runs, 'precondition: the noise opened a job'
    before = len(rig.fake.runs)

    rig.says('сколько будет пять на тридцать', speech=1.0)
    rig.pump(2.0)
    if rig.fake.runs:
        try:
            rig.fake.run(len(rig.fake.runs) - 1).say('Сто пятьдесят.')
            rig.fake.run(len(rig.fake.runs) - 1).finish()
        except AssertionError:
            pass
    rig.pump(3.0)
    said = texts(rig)
    assert before < len(rig.fake.runs), f'k02: no new job for the real question after noise ({before} -> {len(rig.fake.runs)})'
    assert 'Сто пятьдесят' in ' '.join(said), f'k02: the real question after noise got no answer: {said}'


def test_k04_number_the_cloud_heard_differs_the_ears_answer_is_not_said(call):
    """k04 «числа и не»: the ear heard «пять на тридцать», the cloud's final says «шесть на сорок».
    With the gate on, the answer the job prepared for the ear's number (150) must not be said for the cloud's number (240)."""
    rig = call(**{**LIVE, 'v5_answer_gate': 'on'})
    rig.says('сколько будет пять на тридцать', speech=1.0)
    rig.pump(1.5)
    assert rig.fake.runs, 'precondition: the ear prepared a job'
    # the cloud's final changes the numbers
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Сколько будет шесть на сорок?'))
    rig.pump(TICK * 2)
    time.sleep(0.1)
    # the job the ear prepared answers the ear's number
    try:
        rig.fake.run(0).say('Сто пятьдесят.')
        rig.fake.run(0).finish()
    except AssertionError:
        pass
    rig.pump(5.0)
    said = texts(rig)
    assert 'Сто пятьдесят' not in ' '.join(said), f'k04: the answer to the ear\'s number was said for the cloud\'s: {said}'


def test_k05_a_stream_of_questions_each_gets_its_own_job(call):
    """k05 «поток вопросов»: three questions in one breath. The last question's answer is the one said, not the first's."""
    rig = call(**LIVE)
    for i, q in enumerate(['сколько будет пять на тридцать', 'сколько будет шесть на сорок', 'сколько будет семь на пять']):
        uid = f'u{i+1}'
        rig.w.feed(S.turn_created(uid, 'user', q.split()[0]))
        rig.w.feed(S.turn_done(uid, 'user', q))
        rig.pump(TICK)
    rig.pump(2.0)
    # the jobs the stream created: answer the last one
    if rig.fake.runs:
        try:
            rig.fake.run(len(rig.fake.runs) - 1).say('Тридцать пять.')
            rig.fake.run(len(rig.fake.runs) - 1).finish()
        except AssertionError:
            pass
    rig.pump(3.0)
    said = texts(rig)
    assert len(rig.fake.runs) >= 3, f'k05: expected >=3 jobs for 3 questions, got {len(rig.fake.runs)}'
    assert 'Тридцать пять' in ' '.join(said), f'k05: the last question\'s answer was not said: {said}'
