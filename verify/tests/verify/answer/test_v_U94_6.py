"""V U94.6 (М6 speak): the freshness check belongs to the answer owner — the controller — not to a separate judge on the wire (``v5_gate``).
The ``_reply`` with the word «стоп» is gone: a stop goes through the controller's own pause, the transport is only told the wire action.

Real ControlledMedia and wire (rig ``call`` of test_h3_tempo). The rig never attaches a ``v5_gate`` to the wire: the setting ``v5_answer_gate='on'`` must be
enforced by the controller alone. A stale first portion (an answer prepared for a question the listener has since corrected with another number) is not said.
Red now: without the gate on the wire the 'on' setting is not enforced by anyone — the stale answer sounds. The test fails on the behavioural assert, not on an import.
Not run on the laptop."""
import helpers_s6_state as S
from answer_kit import TICK, LIVE, call, texts, asked      # noqa: F401 - call is the fixture


def test_the_controller_refuses_a_stale_answer_when_the_question_changed(call):
    """The listener asks «сколько будет пять на шесть»; the job prepares «Тридцать.»; before it is said the listener corrects
    «нет, семь на восемь». With ``v5_answer_gate='on'`` the stale answer (the number 30 was not asked) must not sound: the
    controller (the answer owner) checks freshness, no separate v5_gate judge on the wire."""
    rig = call(**{**LIVE, 'v5_answer_gate': 'on'})
    asked(rig, 'сколько будет пять на шесть')
    rig.pump(TICK * 2)
    assert rig.fake.runs, 'precondition: a job was opened for the first question'
    # the job prepared the answer to the first form
    rig.fake.run(0).say('Тридцать.')
    rig.fake.run(0).finish()
    rig.pump(TICK)
    # the listener corrects the question: another number -> the prepared answer is stale
    rig.w.feed(S.turn_created('u2', 'user', 'Нет'))
    rig.w.feed(S.turn_done('u2', 'user', 'Нет, семь на восемь'))
    rig.pump(TICK * 3)
    said = texts(rig)
    assert 'Тридцать' not in ' '.join(said), f'U94.6: the stale answer (30) was said for the corrected question: {said}'
